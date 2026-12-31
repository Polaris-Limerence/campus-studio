"""Frame-accurate edit decisions, captions, and scene-to-model mapping · Polaris_Limerence."""

from __future__ import annotations

from collections import defaultdict
import math
import re

from campus_core import (
    SHOTS,
    WEATHERS,
    Problem,
    asset,
    code,
    integer,
    items,
    number,
    place,
    slug,
    string,
    table,
    triple,
)
from geometry import passage
from provenance import BRAND, COPY, canonical, save

TYPES = (*SHOTS, "flight", "transition")
PHOTO = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO = {".m4a", ".mp3", ".wav", ".ogg", ".flac", ".aac", ".opus"}
ZERO = [0.0, 0.0, 0.0]


def selected_frames(first, limit, proof=False):
    if not proof or limit - first <= 3:
        return list(range(first, limit))
    return [first, first + (limit - first) // 2, limit - 1]


def choose_frames(story):
    """Return output→source plus a table of real frame numbers to render."""
    mapping = {}
    by_model = defaultdict(list)
    for cut in story["cuts"]:
        if cut["type"] == "transition":
            continue
        first, limit = cut["first"], cut["limit"]
        selected = selected_frames(first, limit, story["proof"])
        by_model[cut["model"]].append({**cut, "frames": selected})
        for frame in range(first, limit):
            mapping[frame] = frame if not story["proof"] else min(selected, key=lambda f: abs(f - frame))
    return mapping, by_model


def optional(item, key, maxlen=120):
    value = item.get(key, "")
    if not value:
        return ""
    return string(value, key, maxlen)


def automatic(plan):
    if not plan:
        raise Problem("现有 .blend 请指定 video.shots 中的镜头，或先用 inspect 查找相机。")
    result = []
    for site in plan["sites"]:
        selected = [b for b in site["buildings"] if b["use"] != "street"]
        selected = sorted(selected, key=lambda b: 0 if b["use"] == "gate" else 1) or site["buildings"]
        for n, b in enumerate(selected):
            name = b["id"]
            role = "push" if b["use"] == "gate" else ("reveal", "orbit", "fly")[n % 3]
            result.append(
                {"type": role, "target": name, "duration": 4.2, "caption": b["name"], "text": site["name"]}
            )
    return result


def split_poses(poses):
    groups = []
    for pose in poses:
        key = pose["model"]
        if not groups or groups[-1][0] != key:
            groups.append((key, []))
        groups[-1][1].append(pose)
    return groups


def parse_resolution(value):
    match = re.fullmatch(r"([1-9]\d+)[xX×]([1-9]\d+)", str(value).strip())
    if not match:
        raise Problem("分辨率示例 1280x720 或 720x1280")
    return tuple(int(v) for v in match.groups())


def photo_path(root, data):
    if not data.get("photo"):
        return ""
    asset(root, data["photo"], PHOTO)
    return data["photo"]


def compile_story(raw, root, args, plan=None, network=None):
    if not isinstance(raw, dict) or raw.get("schema") != 1:
        raise Problem("请使用 schema 1 的校园项目或视频项目。")
    video = raw.get("video", {})
    if not isinstance(video, dict):
        raise Problem("video 需要是对象")
    name = slug(raw.get("name"))
    title = string(video.get("title", name), "视频标题", 80)
    proof = bool(getattr(args, "proof", False))
    fps = integer(
        args.fps if args.fps is not None else (12 if proof else video.get("fps", 24)), "fps", 6, 60
    )
    size = (video.get("width", 1280), video.get("height", 720))
    if proof:
        size = (800, 450) if size[0] >= size[1] else (450, 800)
    if args.size:
        size = parse_resolution(args.size)
    cap = 4096 if args.final and not proof else 1920
    width, height = [integer(v, "宽度或高度", 240, cap) for v in size]
    if width % 2 or height % 2:
        raise Problem("H.264 视频宽、高需为偶数")
    if not 0.36 <= width / height <= 3.0:
        raise Problem("横竖比超出可读范围")
    # A storyboard specifies the order. Output timing rounds cumulative boundaries just once.
    original = items(video, "shots") or automatic(plan)
    if len(original) > 2500:
        raise Problem("单次镜头数过多，请分章节输出。")
    offsets = {code(k): triple(v, k) for k, v in video.get("model_offsets", {}).items()}
    alias = {string(k, "锚点名称", 112): triple(v, k) for k, v in video.get("anchor_positions", {}).items()}
    models = network["models"] if network else {}
    shots = []
    cuts = []
    alerts = []
    labels = []
    matches = []
    timeline = [(0.0, 0)]
    seconds = 0.0

    def frame(t):
        return int(math.floor(t * fps + 0.5000001))

    for ordinal, entry in enumerate(original, 1):
        tag = str(entry.get("id", ordinal))
        kind = entry.get("type", "orbit")
        if kind not in TYPES:
            raise Problem(f"镜头 {tag} 类型不支持。可选 " + ", ".join(TYPES))
        duration = number(entry.get("duration", 4), "duration", 0.04, 86400)
        first = timeline[-1][1]
        seconds += duration
        limit = first + fps if proof else frame(seconds)
        if limit - first < 1:
            raise Problem(f"镜头 {tag} 少于一帧")
        if limit > 2_000_000:
            raise Problem("超过单次输出限制，请分章生成。")
        timeline.append((seconds, limit))
        key = code(entry.get("model", "main"), "镜头模型代号")
        target = optional(entry, "target", 100)
        default_text = models.get(target, {}).get("building", {}).get("name", "")
        caption = optional(entry, "caption") if "caption" in entry else default_text
        motion = optional(entry, "motion", 1500)
        shot = {
            "id": tag,
            "type": kind,
            "first": first,
            "limit": limit,
            "target": target,
            "caption": caption,
            "text": optional(entry, "text", 240),
            "title": optional(entry, "title", 240),
            "motion": motion,
            "n": ordinal,
            "model": key,
            "source_end": seconds,
            "source_start": seconds - duration,
        }
        shots.append(shot)
        c = {k: shot[k] for k in ("id", "type", "first", "limit", "target", "model", "n")}
        c["lens"] = number(entry.get("lens", 27.0 if kind != "walk" else 18.0), "lens", 8, 300)
        c["weather"] = entry.get("weather", getattr(args, "weather", None)) or video.get("weather")
        if c["weather"] and c["weather"] not in WEATHERS:
            raise Problem("镜头天气不支持 " + str(c["weather"]))
        if "dusk" in entry or "dusk" in video:
            t = entry.get("dusk", video.get("dusk"))
            pair = t if isinstance(t, list) else [t, t]
            if len(pair) != 2:
                raise Problem("dusk 需要一个值或起止两值")
            c["dusk"] = [number(v, "dusk", 0, 1) for v in pair]
            if c["weather"] and c["weather"] != "clear":
                raise Problem("日暮过渡请使用 clear，固定日落可直接选 sunset")
            c["weather"] = "clear"
        if "exposure" in entry or "exposure" in video:
            c["exposure"] = number(entry.get("exposure", video.get("exposure")), "exposure", -4, 4)
        if kind == "transition":
            cuts.append(c)
            continue
        if target in models:
            c["building"] = models[target]["building"]
        if kind == "walk":
            room = str(entry.get("room", "101"))
            if target not in models or room not in models[target]["rooms"]:
                raise Problem(f"镜头 {tag} 找不到 {target} 的房间 {room}。请使用已核验的房间路线。")
            b = c["building"]
            pts = passage(models[target], room)
            h = number(entry.get("eye_height", 1.58), "eye_height", 0.65, 1.78)
            c["points"] = [place([x, y, z + h], b["center"], b["angle"]) for x, y, z in pts]
            c["room"] = room
            shot["room"] = room
            length = sum(math.dist(a, z) for a, z in zip(pts, pts[1:]))
            if length / duration > 4.0:
                alerts.append(
                    f"{tag} 走访速度约 {length / duration:.1f} m/s，建议时长不少于 {math.ceil(length / 2.1)} 秒。"
                )
        elif kind == "camera":
            c["camera"] = string(entry.get("camera"), "相机名", 180)
            for k in ("start_frame", "end_frame"):
                if k in entry:
                    c[k] = integer(entry[k], k, -100000, 1000000)
        elif kind == "flight":
            c["anchors"] = [
                triple(x, "飞行锚点") if isinstance(x, list) else string(x, "飞行锚点", 112)
                for x in entry.get("anchors", [])
            ]
            c["heights"] = [number(x, "飞行高度", 2, 9000) for x in entry.get("heights", [85])]
            if not c["anchors"] or not c["heights"]:
                raise Problem(f"镜头 {tag} 缺少锚点或高度")
            c["distance"] = number(entry.get("distance", 0), "distance", 0, 20000)
        elif kind == "path" or entry.get("poses") or entry.get("eye"):
            values = entry["poses"] if "poses" in entry else [entry]
            if not isinstance(values, list) or not values:
                raise Problem(f"镜头 {tag} 缺少 poses")
            poses = []
            for sample in values:
                subkey = code(sample.get("model", key))
                eye = place(triple(sample.get("eye"), "eye"), offsets.get(subkey, ZERO))
                look = place(triple(sample.get("look"), "look"), offsets.get(subkey, ZERO))
                if math.dist(eye, look) < 0.035:
                    raise Problem("相机和目标点重合 " + tag)
                poses.append(
                    {
                        "eye": eye,
                        "look": look,
                        "model": subkey,
                        "lens": number(sample.get("lens", c["lens"]), "lens", 8, 300),
                        "ortho": bool(sample.get("ortho", False)),
                        "ortho_scale": number(
                            sample.get("ortho_scale", math.dist(eye, look) * 1.035),
                            "正交尺度",
                            0.05,
                            100000,
                        ),
                    }
                )
            groups = split_poses(poses)
            for i, (model, sequence) in enumerate(groups):
                x = first + (limit - first) * i // len(groups)
                y = first + (limit - first) * (i + 1) // len(groups)
                if y <= x:
                    raise Problem("镜头不足以切换两个机位 " + tag)
                cuts.append(
                    {
                        **c,
                        "type": "path",
                        "model": model,
                        "poses": sequence,
                        "first": x,
                        "limit": y,
                        "drift": number(
                            entry.get("drift", 0.043 if kind == "path" else 0.0), "drift", -0.5, 0.5
                        ),
                    }
                )
            shot["model"] = "/".join(x[0] for x in groups)
            if kind == "compare":
                matches.append(
                    {
                        "start": first,
                        "end": limit,
                        "caption": caption,
                        "photo": photo_path(root, entry),
                        "mode": entry.get("mode", "wipe"),
                    }
                )
            continue
        else:
            if not target and "center" not in entry:
                raise Problem("请为镜头设置 target，或给出中心点 center " + tag)
            if "center" in entry:
                c["center"] = triple(entry["center"], "center")
                c["dimensions"] = triple(entry.get("dimensions", [26, 14, 13]), "dimensions")
            for k in ["angle", "distance", "height", "sweep"]:
                if k in entry:
                    c[k] = number(entry[k], k, -720 if k in ("angle", "sweep") else 0.2, 50000)
            if kind == "compare":
                matches.append(
                    {
                        "start": first,
                        "end": limit,
                        "caption": caption,
                        "photo": photo_path(root, entry),
                        "mode": entry.get("mode", "wipe"),
                    }
                )
        cuts.append(c)
    if all(x["type"] == "transition" for x in shots):
        raise Problem("至少需要一个实景镜头")

    def translated(t):
        value = number(t, "时间轴", 0.0, seconds + 0.001)
        for (a, x), (b, y) in zip(timeline, timeline[1:]):
            if value <= b + 0.000001:
                return x + int((value - a) / (b - a) * (y - x) + 0.5)
        return timeline[-1][1]

    for field, output in (("labels", labels), ("matches", matches)):
        for row in items(video, field):
            a = translated(row.get("start"))
            z = translated(row.get("end"))
            if z <= a:
                if proof:
                    z = min(a + 1, timeline[-1][1])
                    if z <= a:
                        continue
                else:
                    raise Problem("楼名或对照结束时间须晚于开始时间并至少持续一帧。")
            if field == "labels":
                output.append(
                    {
                        "start": a,
                        "end": z,
                        "label": string(row.get("label"), "楼名", 108),
                        "detail": optional(row, "detail"),
                        "anchor": optional(row, "anchor"),
                    }
                )
            else:
                output.append(
                    {
                        "start": a,
                        "end": z,
                        "caption": optional(row, "caption"),
                        "photo": photo_path(root, row),
                        "mode": row.get("mode", "wipe"),
                    }
                )
    for m in matches:
        if m["mode"] not in ("side", "top", "wipe"):
            raise Problem("对照模式为 side、top 或 wipe")
    missing = sum(not x["photo"] for x in matches)
    if missing:
        alerts.append(f"有 {missing} 个时段未指定授权图片，保留模型画面。")
    audio = video.get("audio")
    if audio:
        if proof:
            alerts.append("分镜快检缩短了时长，不使用原音轨。")
            audio = None
        else:
            asset(root, audio, AUDIO)
    return {
        "project": name,
        "title": title,
        "author": string(raw.get("author", "未指定"), "作品作者"),
        "subtitle": optional(video, "subtitle", 180),
        "style": video.get("style", "tour"),
        "offsets": offsets,
        "anchor_positions": alias,
        "mark": BRAND,
        "proof": proof,
        "alerts": alerts,
        "width": width,
        "height": height,
        "fps": fps,
        "total": timeline[-1][1],
        "shots": shots,
        "cuts": cuts,
        "labels": labels,
        "matches": matches,
        "audio": audio,
        "audio_gain": number(video.get("audio_gain", 1.0), "audio_gain", 0, 4),
    }


def timecode(n, fps):
    ms = int(n * 1000 / fps + 0.5)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_story(story, out):
    fps = story["fps"]
    table(
        out / "逐镜执行表.csv",
        [
            "序号",
            "镜号",
            "入点秒",
            "出点秒（不含）",
            "首帧（从1起）",
            "末帧（含）",
            "模型",
            "动作",
            "对象",
            "房号",
            "画面",
            "标题",
            "字幕",
            "运镜备注",
        ],
        (
            [
                s["n"],
                s["id"],
                round(s["first"] / fps, 6),
                round(s["limit"] / fps, 6),
                s["first"] + 1,
                s["limit"],
                s["model"],
                s["type"],
                s["target"],
                s.get("room", ""),
                s["title"],
                s["caption"],
                s["text"],
                s["motion"],
            ]
            for s in story["shots"]
        ),
    )
    table(
        out / "楼名时间表.csv",
        ["入点秒", "出点秒（不含）", "楼名", "锚点", "说明"],
        (
            [round(e["start"] / fps, 6), round(e["end"] / fps, 6), e["label"], e["anchor"], e["detail"]]
            for e in story["labels"]
        ),
    )
    if story["matches"]:
        table(
            out / "实拍对照表.csv",
            ["入点秒", "出点秒（不含）", "地点", "方式", "素材"],
            (
                [
                    round(e["start"] / fps, 6),
                    round(e["end"] / fps, 6),
                    e["caption"],
                    e["mode"],
                    "已提供" if e["photo"] else "保留模型",
                ]
                for e in story["matches"]
            ),
        )
    subs = []
    if story["labels"]:
        times = [(e["start"], e["end"], e["label"]) for e in story["labels"]]
    else:
        times = [
            (s["first"], s["limit"], "\n".join(v for v in [s["caption"], s["text"]] if v))
            for s in story["shots"]
        ]
    for a, b, line in times:
        if not line:
            continue
        subs.append(f"{len(subs) + 1}\n{timecode(a, fps)} --> {timecode(b, fps)}\n{line}\n")
    if subs:
        subs[-1] = subs[-1].rstrip() + "\nCampus Studio · " + BRAND + "\n"
        save(out / "字幕.srt", "\n".join(subs) + "\n")
    info = {
        k: v
        for k, v in story.items()
        if k not in ("cuts", "shots", "matches", "labels", "audio", "offsets", "anchor_positions")
    }
    info.update(
        shots=len(story["shots"]),
        duration=story["total"] / fps,
        tool=COPY,
        audio_supplied=bool(story["audio"]),
        labels=len(story["labels"]),
    )
    save(out / "影片参数.json", canonical(info))
    print(
        f"  {len(story['shots'])} 个镜头，{story['total']} 帧，{story['total'] / fps:.2f} 秒，"
        f"{story['width']} × {story['height']}，{fps} fps。"
    )
    for alert in story["alerts"]:
        print("  提醒", alert)
