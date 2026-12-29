"""Read the two campus production table formats as data · Polaris_Limerence.
No cell, URL or document is a command. Local photos require an explicit opt-in directory.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
import re
import shutil

from campus_core import Problem, asset, slug, table
from provenance import BRAND, COPY, canonical, save
from runtime import staging


def rows(path):
    if path.stat().st_size > 32_000_000:
        raise Problem("输入表过大 " + path.name)
    for codec in ("utf-8-sig", "gb18030"):
        try:
            with path.open("r", encoding=codec, newline="") as f:
                reader = csv.DictReader(f)
                fields = reader.fieldnames or []
                if not fields or len(set(fields)) != len(fields):
                    raise Problem("表头为空或重复 " + path.name)
                result = []
                for n, row in enumerate(reader, 2):
                    if None in row:
                        raise Problem(f"{path.name} 第 {n} 行的列数异常，请检查逗号引用。")
                    cleaned = {k.strip(): (v or "").strip() for k, v in row.items()}
                    if any(cleaned.values()):
                        result.append(cleaned)
                if not result:
                    raise Problem("表中没有记录 " + path.name)
                return result
        except UnicodeDecodeError:
            continue
    raise Problem("无法读取 CSV，请另存为 UTF-8 " + path.name)


def field(row, name):
    for key, v in row.items():
        if key == name or key.startswith(name + "（") or key.startswith(name + "("):
            return v
    raise Problem("执行表缺少列 " + name)


def seconds(s, rate=30):
    """Seconds, MM:SS, or MM:SS:FF in a known source frame rate."""
    parts = str(s).strip().replace("：", ":").split(":")
    try:
        values = list(map(float, parts))
    except ValueError as e:
        raise Problem("无法识别时间 " + str(s)) from e
    if not 1 <= len(values) <= 3 or any(not math.isfinite(x) or x < 0 for x in values):
        raise Problem("时间错误 " + str(s))
    if len(values) == 1:
        return values[0]
    if values[1] >= 60 or len(values) == 3 and values[2] >= rate:
        raise Problem("请核对时分秒和帧率 " + str(s))
    return values[0] * 60 + values[1] + (values[2] / rate if len(values) == 3 else 0)


def xyz(row, prefix):
    return [float(field(row, prefix + c)) for c in "XYZ"]


def gap(a, b, n):
    if abs(a - b) > 0.002:
        raise Problem(f"第 {n} 段时间不连续，前一段截止 {a:.3f} 秒，本段开始 {b:.3f} 秒。")


def montage(cuts, cameras):
    lookup = {}
    for row in cameras:
        name = field(row, "机位代号")
        if not name or name in lookup:
            raise Problem("原始机位代号为空或重复 " + name)
        lens = field(row, "原焦距mm")
        lookup[name] = {
            "eye": xyz(row, "机位"),
            "look": xyz(row, "目标"),
            "lens": float(lens) if lens != "正交" else 35.0,
            "ortho": lens == "正交",
            "label": field(row, "名称"),
            "source_frame": row.get("对应原帧", ""),
            "lighting": row.get("原照明", ""),
        }
    shots = []
    t = 0.0
    for n, row in enumerate(cuts, 1):
        start = seconds(field(row, "入点秒"))
        end = seconds(field(row, "出点秒"))
        gap(t, start, n)
        t = end
        ids = re.split(r"\s*(?:→|->|/|、)\s*", field(row, "源机位"))
        if not ids or not all(k in lookup for k in ids) or end <= start:
            raise Problem(f"镜头 {n} 的时长或源机位不正确 " + ", ".join(ids))
        caption = field(row, "屏幕文字")
        if caption == "留白":
            caption = ""
        requested = field(row, "建议焦距")
        poses = []
        for identifier in ids:
            pose = dict(lookup[identifier])
            pose["model"] = (
                re.match(r"[a-zA-Z]+", identifier)[0] if re.match("[a-zA-Z]+", identifier) else "main"
            )
            pose["id"] = identifier
            if requested == "正交":
                pose["ortho"] = True
            elif requested:
                pose["lens"] = float(requested)
            poses.append(pose)
        shots.append(
            {
                "type": "path",
                "id": str(n),
                "duration": end - start,
                "poses": poses,
                "caption": caption,
                "title": field(row, "镜头"),
                "motion": row.get("运镜与剪辑", ""),
                "production_note": row.get("制作提示", ""),
                "segment": row.get("段落", ""),
                "source_frames": field(row, "源文件帧"),
                "text": "",
            }
        )
    return {"style": "montage", "fps": 30, "shots": shots, "cameras": lookup, "duration": t}


def decode_anchors(text):
    out = []
    for entry in text.replace("，", ",").split():
        if "," in entry:
            xy = entry.split(",")
            if len(xy) not in (2, 3):
                raise Problem("坐标应为 x,y 或 x,y,z " + entry)
            out.append(list(map(float, xy)))
        else:
            out.append(entry)
    return out


def flight(cuts, titles, photos, source_fps):
    shots = []
    t = 0.0
    for n, row in enumerate(cuts, 1):
        start = seconds(field(row, "入点"))
        end = seconds(field(row, "出点"))
        gap(t, start, n)
        t = end
        if end <= start:
            raise Problem(f"第 {n} 段出点不能小于或等于入点。")
        label = field(row, "段落")
        anchors = decode_anchors(field(row, "地面视线锚点"))
        heights = [float(x) for x in re.findall(r"[0-9]+(?:\.[0-9]+)?", field(row, "相对地面建议高度 m"))]
        model = re.match("[A-Za-z]+", label)
        if not anchors and label not in {"转场", "过渡", "transition"}:
            raise Problem("空航段需要明确标为转场 " + label)
        shot = {
            "type": "flight" if anchors else "transition",
            "id": label,
            "duration": end - start,
            "title": field(row, "镜头"),
            "motion": field(row, "运镜"),
            "references": row.get("参照机位", ""),
            "caption": "" if anchors else field(row, "镜头"),
            "model": model[0] if model else "main",
        }
        if anchors:
            shot.update(anchors=anchors, heights=heights or [80.0])
        shots.append(shot)
    track = []
    for row in titles:
        key = field(row, "对应锚点或区域")
        track.append(
            {
                "start": seconds(field(row, "主标出现"), source_fps),
                "end": seconds(field(row, "主标退出"), source_fps),
                "label": field(row, "楼名或地点"),
                "anchor": key,
                "segment": field(row, "段落"),
                "detail": field(row, "短说明"),
            }
        )
    matches = []
    for i, row in enumerate(photos, 1):
        form = {"划像": "wipe", "并排": "side", "上下": "top"}.get(field(row, "形式"), "wipe")
        matches.append(
            {
                "id": f"P{i:02d}",
                "start": seconds(field(row, "入点")),
                "end": seconds(field(row, "出点")),
                "caption": field(row, "地点"),
                "mode": form,
                "reference": field(row, "对位依据"),
                "camera": field(row, "参照机位"),
            }
        )
    return {
        "style": "flight",
        "fps": source_fps,
        "shots": shots,
        "labels": track,
        "matches": matches,
        "duration": t,
    }


def locate(directory, prefix, required=True):
    candidates = sorted(
        f for f in directory.iterdir() if f.name.startswith(prefix) and f.suffix.lower() == ".csv"
    )
    if len(candidates) > 1:
        raise Problem("同一类表存在多个候选 " + prefix)
    if candidates:
        return candidates[0]
    if required:
        raise Problem("缺少 CSV " + prefix)
    return None


def convert(args):
    folder = Path(args.directory).expanduser().resolve()
    if not folder.is_dir():
        raise Problem("请指定一套执行表所在的文件夹。")
    cut = locate(folder, "01_逐镜", False)
    drone = locate(folder, "01_航拍", False)
    if bool(cut) == bool(drone):
        raise Problem("请传入含 01_逐镜执行表 或 01_航拍执行表 的单个方案目录。")
    distance = []
    photos = []
    if cut:
        video = montage(rows(cut), rows(locate(folder, "02_原始机位")))
    else:
        listing = locate(folder, "02_楼名", False)
        matching = locate(folder, "03_实拍", False)
        zones = locate(folder, "04_取景", False)
        photos = rows(matching) if matching else []
        rate = args.rate
        if rate is None and listing:
            found = re.search(r"(\d+)fps", listing.name, re.I)
            if found:
                rate = int(found[1])
        video = flight(rows(drone), rows(listing) if listing else [], photos, rate or 30)
        if zones:
            distance = rows(zones)
    video.update(title=args.title or args.name, width=1280, height=720)
    raw = {
        "schema": 1,
        "name": slug(args.name),
        "author": args.author or "未指定",
        "tool_credit": BRAND,
        "edition": "校园介绍",
        "version": "v1.0",
        "video": video,
    }
    with staging(args.out) as (work, out):
        if photos:
            report = []
            for record, row in zip(video["matches"], photos):
                source = field(row, "本地实拍")
                if args.photos:
                    path = asset(
                        Path(args.photos).expanduser().resolve(), source, {".png", ".jpg", ".jpeg", ".webp"}
                    )
                    dest = "photos/" + record["id"] + path.suffix.lower()
                    (out / "photos").mkdir(exist_ok=True)
                    shutil.copyfile(path, out / dest)
                    record["photo"] = dest
                report.append(
                    [
                        record["id"],
                        record["caption"],
                        record["mode"],
                        record["reference"],
                        record.get("photo", "未导入，请确认授权"),
                        row.get("实拍出处", ""),
                    ]
                )
            table(
                out / "照片授权与对位.csv",
                ["配对编号", "地点", "方式", "对位依据", "项目内路径", "原表出处（待核）"],
                report,
            )
        if distance:
            keys = list(distance[0])
            table(
                out / "取景距离参考（非实见）.csv",
                keys,
                ([row.get(k, "") for k in keys] for row in distance),
            )
        save(out / "project.json", canonical(raw))
        save(
            out / "执行须知.txt",
            COPY + "\n\n"
            "镜头的数值来源是本地执行表。剪辑与运镜文字保留为人工核对项，程序不执行单元格中的指令。\n"
            "请先检查模型与原机位的局部坐标系是否相同。用 --model H=文件 --model Y=文件 分配单校区。\n"
            "模型已经合并且存在坐标平移时，请另填 video.model_offsets，并用锚点交叉核对。\n"
            "照片须确认有权使用。未提供 photo 的对照时段仅保留模型画面。取景距离不能证明可见性。\n",
        )
    print(
        f"  {len(video['shots'])} 个镜头，{video['duration']:g} 秒，"
        f"{len(video.get('cameras', {}))} 组机位，{len(video.get('labels', []))} 条楼名，"
        f"{len(photos)} 个对照时段，{len(distance)} 条距离记录。"
    )
    if photos and not args.photos:
        print("  未复制实拍图。可在项目内为已授权时段填写 photo。")
