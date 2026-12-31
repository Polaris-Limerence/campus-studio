"""Transport, safe publication and environment probes · Polaris_Limerence."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from contextlib import contextmanager
from importlib import metadata

from campus_core import output_path
from provenance import BRAND, COPY, HOME, Problem, canonical, seal, save


def blender_path(option=None):
    manual = option or os.environ.get("BLENDER_EXE")
    if manual:
        hit = shutil.which(manual)
        if not hit and Path(manual).is_file():
            hit = str(Path(manual).resolve())
        if not hit:
            raise Problem("无法运行指定的 Blender " + str(manual))
        return hit
    hit = shutil.which("blender")
    if hit:
        return hit
    roots = [
        Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Blender Foundation",
        Path("/Applications"),
    ]
    if os.name == "nt":
        roots += [
            Path(HOME.anchor) / "Program Files" / "Blender Foundation",
            Path(Path.cwd().anchor) / "Program Files" / "Blender Foundation",
        ]
    for root in roots:
        for pattern in ["Blender */blender.exe", "Blender*.app/Contents/MacOS/Blender"]:
            hit = sorted(root.glob(pattern), reverse=True)
            if hit:
                return str(hit[0])
    raise Problem("未找到 Blender。请安装后加到 PATH，或加 --blender 及可执行文件路径。")


def ffmpeg_path():
    manual = os.environ.get("CAMPUS_FFMPEG")
    if manual:
        resolved = shutil.which(manual)
        if not resolved:
            raise Problem("CAMPUS_FFMPEG 未指向可执行文件")
        return resolved
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError, OSError):
        path = shutil.which("ffmpeg")
        if path:
            return path
        raise Problem("缺少 FFmpeg。请安装 requirements.txt 或指定 CAMPUS_FFMPEG。")


def font_path(option=None):
    manual = option or os.environ.get("CAMPUS_FONT")
    if manual:
        values = [manual]
    else:
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        values = [
            fonts / "msyh.ttc",
            fonts / "simhei.ttf",
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        ]
    for path in values:
        if Path(path).is_file():
            return str(Path(path).resolve())
    raise Problem("未找到中文字体，请安装 Noto Sans CJK 或用 --font 指定本地中文字体。")


def doctor(args):
    print(COPY)
    print("Python", sys.version.split()[0], sys.executable)
    errors = []
    if sys.version_info < (3, 10):
        errors.append("Python 需 3.10 或以上")
    for label, probe in [
        (
            "Blender",
            lambda: (
                subprocess.check_output(
                    [blender_path(args.blender), "--version"], stderr=subprocess.STDOUT, timeout=30
                )
                .decode("utf8", "replace")
                .splitlines()[0]
            ),
        ),
        ("中文字体", lambda: font_path(args.font)),
        (
            "FFmpeg",
            lambda: (
                subprocess.check_output([ffmpeg_path(), "-version"], timeout=15)
                .decode("utf8", "replace")
                .splitlines()[0]
                .split(" Copyright")[0]
            ),
        ),
        ("Pillow", lambda: metadata.version("Pillow")),
        ("cryptography", lambda: metadata.version("cryptography")),
    ]:
        try:
            info = probe()
            print("  ✓", label, info)
        except (
            OSError,
            Problem,
            metadata.PackageNotFoundError,
            subprocess.SubprocessError,
            IndexError,
        ) as exc:
            print("  ×", label, str(exc))
            errors.append(label)
    if errors:
        raise Problem("缺少或无法使用的组件 " + ", ".join(errors) + "。请参考 README 的安装与排错。")


def inside_blender(task, args, job, work):
    """No shell expansion, downloaded add-ons or inherited host package paths."""
    path = work / (task + ".json")
    save(path, canonical({**job, "task": task}))
    cmd = [
        blender_path(args.blender),
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        "--threads",
        str(args.threads),
        "--python-exit-code",
        "4",
        "--python",
        str(HOME / "scripts/blender_job.py"),
        "--",
        str(path),
    ]
    env = os.environ.copy()
    for key in [
        "PYTHONPATH",
        "PYTHONHOME",
        "PYTHONSTARTUP",
        "BLENDER_USER_SCRIPTS",
        "BLENDER_SYSTEM_SCRIPTS",
    ]:
        env.pop(key, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["BLENDER_USER_CONFIG"] = str(work / "blender_config")
    env["BLENDER_USER_EXTENSIONS"] = str(work / "extensions")
    tail = deque(maxlen=18)
    found = False
    print("  Blender ·", task, flush=True)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        cwd=work,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        with proc.stdout:
            for line in proc.stdout:
                line = line.rstrip()
                if not line:
                    continue
                tail.append(line[:620])
                if line.startswith("CAMPUS_OK " + task):
                    found = True
                if args.verbose or line.startswith(("BUILD ", "AUDIT ", "SHOT ", "FRAMES ")):
                    print("   ", line, flush=True)
        code = proc.wait()
    except BaseException:
        proc.terminate()
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        raise
    if code or not found:
        raise Problem("Blender 执行失败 " + task + "。以下是末尾诊断。\n" + "\n".join(tail))


@contextmanager
def staging(requested):
    dest = output_path(requested)
    with tempfile.TemporaryDirectory(prefix=".campus-", dir=dest.parent) as base:
        work = Path(base)
        out = work / "delivery"
        out.mkdir()
        yield work, out
        if dest.exists() or dest.is_symlink():
            raise Problem("输出路径已存在，请更换新目录 " + str(dest))
        out.rename(dest)
    print("已完成", dest)


def publish(out, meta, args):
    save(out / "CAMPUS.json", canonical({"tool": COPY, "watermark": BRAND, **meta}))
    state = seal(out, vault=args.vault, kit=args.kit)
    if args.vault:
        print("  交付目录已签名，公钥指纹", state["public_key_sha256"])
    else:
        print("  已写入工具署名及摘要清单。本次未签名。")
