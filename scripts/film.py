"""Read-only Blender cinematography and H.264 assembly · Polaris_Limerence."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

from campus_core import Problem, asset, code
from provenance import BRAND, COPY, canonical, digest, read_json, save
from runtime import ffmpeg_path, font_path, inside_blender
from story import AUDIO, choose_frames, compile_story, write_story
from titles import Edit, face, pillow


def resolve_models(args, by_model, blend=None):
    paths = {}
    for pair in getattr(args, "model", []) or []:
        prefix, sep, path = pair.partition("=")
        if not path or not sep:
            raise Problem("--model 要求 代号=路径，例如 H=东校区.blend")
        tag = code(prefix, "模型代号")
        if tag in paths:
            raise Problem("重复指定模型 " + tag)
        paths[tag] = path
    default = blend or getattr(args, "blend", None)
    modes = defaultdict(list)
    for tag, cuts in by_model.items():
        chosen = paths.get(tag, default)
        if not chosen:
            raise Problem("没有为 " + tag + " 指定场景。请给出 --blend 或 --model 代号=路径。")
        source = Path(chosen).expanduser().resolve()
        if not source.is_file() or source.suffix.lower() not in (".blend", ".json"):
            raise Problem("未找到可用的 .blend 或场景索引 " + str(source))
        if source.suffix.lower() == ".json":
            if not args.proof or args.engine != "studio":
                raise Problem("场景索引只用于 --proof --engine studio 构图预演。成片请指定真实 .blend。")
            if any(c["type"] == "walk" or "start_frame" in c or "end_frame" in c for c in cuts):
                raise Problem("索引中没有室内或动画，请改用完整 .blend。")
        modes[source].extend(cuts)
    if set(paths) - set(by_model):
        raise Problem("模型代号未在分镜中使用 " + str(sorted(set(paths) - set(by_model))))
    return modes


def film_checks(story, root, args, work):
    pillow()
    font = font_path(args.font)
    face(font, 24).getbbox("校园")
    ff = ffmpeg_path()
    enc = subprocess.run(
        [ff, "-hide_banner", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30
    )
    if enc.returncode or b"libx264 " not in enc.stdout:
        raise Problem("当前 FFmpeg 缺少 libx264 编码器，无法写出兼容的 MP4。")
    if story["audio"]:
        source = asset(root, story["audio"], AUDIO)
        code = subprocess.run(
            [
                ff,
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(source),
                "-map",
                "0:a:0",
                "-t",
                "0.15",
                "-f",
                "null",
                "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        if code.returncode:
            raise Problem("无法读取音轨，请检查格式与音频流。")
    small = story["width"] * story["height"]
    units = sum(
        min(3 if story["proof"] else story["total"], c["limit"] - c["first"]) for c in story["cuts"]
    )
    estimate = units * small * 1.12 + 37 * 1024**2
    free = shutil.disk_usage(work).free
    if free < estimate:
        raise Problem(
            f"本次视频可能需要 {estimate / (1024**3):.1f} GB 临时空间。可用空间不足，请先用 --proof 或分段输出。"
        )
    return font


def generate(story, by_model, args, work, folder, blend=None):
    from time import monotonic

    start = monotonic()
    timeline = {}
    for i, (path, cuts) in enumerate(resolve_models(args, by_model, blend).items()):
        result = work / f"projection{i}.json"
        if path.suffix.lower() == ".json":
            story["proxy"] = True
        job = {
            "blend": str(path),
            "proxy": path.suffix.lower() == ".json",
            "engine": args.engine,
            "device": args.device,
            "adaptive_flight": bool(args.engine == "cycles" and args.final and args.samples is None),
            "fps": story["fps"],
            "motion_blur": getattr(args, "motion_blur", False),
            "samples": args.samples
            if args.samples is not None
            else {"studio": 5, "eevee": 16, "cycles": 24}[args.engine],
            "frames_dir": str(folder),
            "report": str(result),
            "cuts": cuts,
            **{k: story[k] for k in ("width", "height", "labels", "offsets", "anchor_positions")},
        }
        print("  源文件", path.name, flush=True)
        if job["proxy"]:
            from layout import preview

            folder.mkdir(exist_ok=True)
            slate = preview({**job, "frames_dir": folder}, font_path(args.font))
        else:
            inside_blender("film", args, job, work)
            slate = read_json(result, limit=512_000_000)["frames"]
        timeline.update(slate)
    print(f"  共渲染 {len(timeline)} 个机位帧，耗时 {monotonic() - start:.1f} 秒。")
    return timeline


def validate_movie(ff, path, expected, need_audio):
    # Count decoded frames rather than relying on the duration field or a header-only probe.
    command = [ff, "-v", "error", "-xerror", "-nostdin", "-i", str(path), "-map", "0:v:0"]
    if need_audio:
        command += ["-map", "0:a:0"]
    command += ["-fps_mode", "passthrough", "-progress", "pipe:1", "-f", "null", "-"]
    check = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    values = re.findall(rb"(?m)^frame=\s*(\d+)", check.stdout)
    if check.returncode or not values or int(values[-1]) != expected:
        raise Problem("成片解码或总帧数检验失败 " + check.stderr.decode("utf8", "replace")[-340:])
    meta = subprocess.check_output(
        [ff, "-v", "error", "-nostdin", "-i", str(path), "-f", "ffmetadata", "pipe:1"]
    )
    if BRAND.encode() not in meta:
        raise Problem("视频工具署名缺失。")
    return int(values[-1])


def encode(story, edit, root, out, work, args):
    ff = ffmpeg_path()
    fps = story["fps"]
    file = ("分镜快检" if story["proof"] else "校园介绍") + ".mp4"
    target = out / file
    command = [
        ff,
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{story['width']}x{story['height']}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
    ]
    if story["audio"]:
        command += [
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(asset(root, story["audio"], AUDIO)),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-af",
            f"volume={story['audio_gain']},apad",
            "-shortest",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
        ]
    else:
        command += ["-map", "0:v:0", "-an"]
    # No inherited metadata from a supplied recording.
    command += [
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        "-c:v",
        "libx264",
        "-preset",
        "medium" if args.final else "veryfast",
        "-crf",
        "16" if args.final else "19",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        str(args.threads),
        "-vf",
        "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-metadata",
        "title=" + story["title"],
        "-metadata",
        "artist=" + story["author"],
        "-metadata",
        "comment=" + COPY + " / " + edit.mark,
        "-metadata",
        "encoded_by=" + BRAND,
        "-movflags",
        "+faststart+use_metadata_tags",
        "-t",
        f"{story['total'] / fps:.9f}",
        str(target),
    ]
    log = work / "encoder.log"
    broken = None
    with log.open("wb") as handle:
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=handle)
        try:
            with proc.stdin:
                for shot in story["shots"]:
                    for i in range(shot["first"], shot["limit"]):
                        frame = edit.compose(shot, i)
                        proc.stdin.write(frame.tobytes())
        except BrokenPipeError as e:
            broken = e
        except BaseException:
            proc.terminate()
            proc.wait()
            raise
        result = proc.wait()
    if result or broken:
        raise Problem("FFmpeg 合成失败 " + log.read_text("utf8", "replace")[-780:])
    count = validate_movie(ff, target, story["total"], bool(story["audio"]))
    print(f"  {file} 已逐帧解码核对，{count} 帧。")
    return {
        "file": file,
        "sha256": digest(target),
        "decoded_frames": count,
        "duration_seconds": round(count / fps, 5),
        "fps": fps,
        "has_audio": bool(story["audio"]),
        "resolution": [story["width"], story["height"]],
        "proof": story["proof"],
        "engine": args.engine,
        "mark": BRAND,
        "tool": COPY,
        "project": edit.mark,
        "layout_only": bool(story.get("proxy")),
    }


def render(raw, root, args, work, out, plan=None, network=None, blend=None):
    story = compile_story(raw, root, args, plan, network)
    frames, by_model = choose_frames(story)
    specs = resolve_models(args, by_model, blend)
    if any(p.suffix.lower() == ".json" for p in specs):
        story["proxy"] = True
        story["alerts"].append("机位预演仅显示索引范围框或定位柱，不能用于确认真实遮挡或成片。")
    write_story(story, out)
    font = film_checks(story, root, args, work)
    folder = work / "renders"
    meta = generate(story, by_model, args, work, folder, blend)
    if set(meta) != set(map(str, set(frames.values()))):
        raise Problem("机位序列缺少帧")
    mark = hashlib.sha256(canonical(raw)).hexdigest()[:16]
    edit = Edit(story, root, folder, meta, frames, font, mark)
    result = encode(story, edit, root, out, work, args)
    edit.extras(out)
    save(
        out / "相机与标注.json",
        canonical(
            {
                "tool": COPY,
                "frame_base": 0,
                "project_id": mark,
                "mode": "proof" if story["proof"] else "movie",
                "frames": meta,
                "proof_mapping": frames if story["proof"] else None,
            }
        ),
    )
    counts = Counter(r["status"] for r in meta.values() if r.get("status"))
    result["projection_frames"] = dict(counts)
    save(out / "成片核对.json", canonical(result))
    return result
