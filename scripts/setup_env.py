"""Create one private runtime outside the source tree, only on explicit invocation.
Campus Studio · Polaris_Limerence
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

BASE = Path.home() / ".campus-studio" / "runtime-1"
BIN = BASE / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MARK = BASE / "campus-studio-runtime.txt"
TEXT = "Campus Studio runtime 1 · Polaris_Limerence\n"


def installed():
    return (
        BIN.is_file()
        and (BASE / "pyvenv.cfg").is_file()
        and MARK.is_file()
        and MARK.read_text("utf8") == TEXT
    )


def start():
    ap = argparse.ArgumentParser(description="首次安装校园工作室依赖，使用用户目录下的独立 Python 环境。")
    ap.add_argument("--update", action="store_true", help="更新此前由本脚本创建的独立环境")
    ap.add_argument("--wheels", help="可选的本地 wheel 文件夹，不访问包索引")
    args = ap.parse_args()
    if sys.version_info < (3, 10):
        ap.error("请使用 Python 3.10 或以上。")
    if (
        BASE.exists()
        and not installed()
        and any(BASE.iterdir())
        and not (BASE / "campus-installing.txt").is_file()
    ):
        ap.error("目标目录已有其他内容，请使用自己的 venv 按 requirements.txt 安装。")
    if installed() and not args.update:
        print("已有独立环境", BIN)
        return
    print("独立环境", BASE, flush=True)
    BASE.mkdir(exist_ok=True, parents=True)
    flag = BASE / "campus-installing.txt"
    flag.write_text(TEXT, encoding="utf8")
    if not (BASE / "pyvenv.cfg").is_file():
        venv.EnvBuilder(with_pip=True).create(str(BASE))
    requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
    cmd = [
        str(BIN),
        "-I",
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--only-binary=:all:",
        "-r",
        str(requirements),
    ]
    if args.wheels:
        cmd += ["--no-index", "--find-links", str(Path(args.wheels).expanduser().resolve())]
    if args.update:
        cmd += ["--upgrade"]
    subprocess.run(cmd, check=True)
    subprocess.run([str(BIN), "-I", "-c", "import PIL, imageio_ffmpeg, cryptography"], check=True)
    MARK.write_text(TEXT, encoding="utf8")
    flag.unlink()
    print("已安装独立环境。接下来可运行 python scripts/campus.py doctor。")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        start()
    except (OSError, subprocess.CalledProcessError) as exc:
        print("安装未完成。可修复后重试，或选择手动 venv 方式。", str(exc), file=sys.stderr)
        raise SystemExit(2)
