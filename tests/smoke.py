"""Manual portable integration test · Polaris_Limerence.
No user data, no signing keys and no network access. Private temporary directories only.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "campus.py"
ASSETS = ROOT / "assets"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run(root):
    def call(*args):
        subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)], cwd=root, check=True)

    call("doctor")
    demo = root / "样例 batch"
    call("demo", "--proof", "--size", "640x360", "--threads", "3", "--out", demo)
    call("verify", demo, "--allow-unsigned")
    reports = read(demo / "模型复检.json")["files"]
    if len(reports) != 4 or reports[-1]["rooms"] != 168 or reports[-1]["dependencies"]:
        raise RuntimeError("合并版数量、房间或自包含检查失败")
    for report in reports:
        look = report["look"]
        if (
            look["version"] != "1.9"
            or len(look["packed_skies"]) != 2
            or look["samples"] != 24
            or [row[3] for row in look["rig_tests"]][:3] != [4.3, 2.4735, 0.647]
        ):
            raise RuntimeError("飞行光影预设、太阳过渡或贴图不匹配")
    if reports[-1]["look"]["library_lights"] == 0 or reports[-2]["look"] != reports[-1]["look"]:
        raise RuntimeError("联动与独立版飞行面材或分层照明不同")
    if len(reports[-2]["dependencies"]) != 2:
        raise RuntimeError("联动版依赖异常")
    if read(demo / "成片核对.json")["decoded_frames"] != 72:
        raise RuntimeError("分镜快检帧数异常")
    bundle = root / "sample.zip"
    call("pack", demo, "--out", bundle, "--allow-unsigned")
    moved = root / "relocated" / demo.name
    with zipfile.ZipFile(bundle) as f:
        # This archive was just created from our own synthetic demo.
        f.extractall(moved.parent)
    call("verify", moved, "--allow-unsigned")
    call("audit", moved, "--models", moved, "--out", root / "复核", "--threads", "3")
    if read(root / "复核" / "模型复检.json")["files"] != reports:
        raise RuntimeError("搬运前后模型复检结果不同")
    independent = moved / reports[-1]["file"]
    call("inspect", independent, "--out", root / "模型检查", "--threads", "3")
    for name in ("flight", "montage"):
        project = root / (name + "-project")
        call("import-plan", ASSETS / "tables" / name, "--name", "栖川学院", "--out", project)
        call(
            "film",
            project,
            "--blend",
            root / "模型检查" / "场景索引.json",
            "--proof",
            "--out",
            root / (name + "-rehearsal"),
            "--threads",
            "2",
        )
        if not read(root / (name + "-rehearsal") / "成片核对.json")["layout_only"]:
            raise RuntimeError("索引预演缺少标记")
    call("verify", moved, "--allow-unsigned")
    print("Campus Studio · Polaris_Limerence　集成检查完成")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="在临时位置实际生成并检查双校区示例")
    parser.add_argument("--work-root", help="可写临时文件夹，建议在仓库外同卷执行")
    args = parser.parse_args()
    if args.work_root:
        base = Path(args.work_root).expanduser().resolve()
        if base.is_relative_to(ROOT):
            parser.error("请选择仓库外目录")
        base.mkdir(exist_ok=True, parents=True)
    else:
        base = None
    with tempfile.TemporaryDirectory(prefix="cs-smoke-", dir=base) as work:
        run(Path(work).resolve())
