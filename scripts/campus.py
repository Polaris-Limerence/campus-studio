#!/usr/bin/env python3
"""Campus Studio · Polaris_Limerence. Run from any working directory, with host Python."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import os

from campus_core import Problem, compile_plan, project_file, slug, string, table
from provenance import (
    BRAND,
    COPY,
    HOME,
    TRUST,
    backup_key,
    canonical,
    fingerprint,
    new_key,
    read_json,
    save,
    seal,
    trusted,
    verify,
    verify_asset,
)
from reports import register, reports, make_models, names
from runtime import doctor, inside_blender, publish, staging


def positive(minimum, maximum):
    def check(s):
        try:
            n = int(s)
        except ValueError:
            raise argparse.ArgumentTypeError("需要整数")
        if not minimum <= n <= maximum:
            raise argparse.ArgumentTypeError(f"数值须介于 {minimum} 与 {maximum} 之间")
        return n

    return check


def options():
    parser = argparse.ArgumentParser(
        prog="campus",
        description="从底图制作校园模型和介绍片　·　" + COPY,
        epilog="第一次使用可先运行 doctor，再运行 demo --out ../校园示例 --proof。",
    )
    parser.add_argument("--version", action="version", version=COPY)
    cmds = parser.add_subparsers(dest="command", required=True, title="命令")

    def cmd(name, title):
        return cmds.add_parser(name, help=title, description=title + "　·　" + BRAND)

    def source(p):
        p.add_argument("project", help="project.json 或所在项目目录")

    def destination(p, required=True):
        p.add_argument("--out", "-o", required=required, help="新建输出目录，拒绝覆盖已有文件")
        p.add_argument("--key", help="可选的本机签名私钥路径，禁止将私钥放入项目或公开目录")

    def deps(p):
        p.add_argument("--blender", help="Blender 可执行文件，也可设置 BLENDER_EXE")
        p.add_argument("--font", help="本地中文字体 .ttf/.ttc/.otf，也可设置 CAMPUS_FONT")
        p.add_argument(
            "--threads", type=positive(1, 256), default=min(6, os.cpu_count() or 4), help="CPU 线程上限"
        )
        p.add_argument("--verbose", action="store_true", help="显示 Blender 日志")

    def video(p, render=True):
        p.add_argument("--proof", action="store_true", help="每镜缩到一秒，抽取机位检查构图，不带音频")
        p.add_argument("--size", help="视频分辨率，如 1280x720 或 720x1280")
        p.add_argument("--fps", type=positive(6, 60), help="成片帧率")
        p.add_argument("--final", action="store_true", help="成片编码，允许显式指定超过 1920 的分辨率")
        if render:
            p.add_argument(
                "--engine",
                choices=["studio", "eevee", "cycles"],
                default="studio",
                help="预览、实时或路径追踪",
            )
            p.add_argument("--samples", type=positive(1, 4096), help="采样数，默认 5 / 16 / 24")
            p.add_argument(
                "--device",
                choices=["cpu", "optix", "cuda", "hip", "metal", "oneapi"],
                default="cpu",
                help="Cycles 计算后端，默认 CPU",
            )
            p.add_argument(
                "--weather",
                choices=["clear", "cloud", "overcast", "mist", "sunset", "rain", "night"],
                help="视频中 CS 天气的默认设置，Eevee 或 Cycles 可见",
            )

    p = cmd("doctor", "检查 Python、Blender、字体和视频工具")
    deps(p)
    p = cmd("init", "创建项目和离线地图描图工作台")
    p.add_argument("directory", help="新项目目录")
    p.add_argument("--example", action="store_true", help="填入双校区虚构示例，适合直接修改")
    p.add_argument("--name", help="学校名")
    p.add_argument("--author", help="作品作者，和工具署名分别记录")
    p.add_argument("--map", dest="maps", action="append", help="本地 JPG、PNG、WebP，可重复")
    p.add_argument("--site", action="append", help="校区名称，可重复，顺序与 --map 相同")
    p = cmd("editor", "用最新 JSON 生成新的离线工作台")
    source(p)
    p.add_argument("--out", "-o", help="项目目录内新的 .html 路径")
    p = cmd("validate", "检查校准、冲突、房间通行和建筑细节")
    source(p)
    destination(p, False)
    p = cmd("audit", "重开已搬运或微调的整组校园模型，另存检查报告")
    source(p)
    destination(p)
    deps(p)
    p.add_argument("--models", required=True, help="包含同版单校区和合并版的目录")
    p = cmd("build", "一次生成同版单校区、联动版、独立版和通行报告")
    source(p)
    destination(p)
    deps(p)
    video(p)
    p.add_argument("--film", action="store_true", help="同时输出校园介绍片")
    p = cmd("demo", "生成可编辑的虚构双校区与带水印的示例视频")
    destination(p)
    deps(p)
    video(p)
    p.add_argument("--no-film", action="store_true", help="只生成模型和房间导览")
    p = cmd("inspect", "只读提取现有 .blend 中的楼栋、机位、相对库和时间标记")
    p.add_argument("blend", help="本地可信 .blend")
    p.add_argument("--all-objects", action="store_true", help="同时列出普通网格，可能很大")
    destination(p)
    deps(p)
    p = cmd("import-plan", "将逐镜或航拍 CSV 文件夹转为视频项目")
    p.add_argument("directory", help="一套方案 CSV 所在的目录")
    p.add_argument("--name", required=True, help="学校名")
    p.add_argument("--title", help="片名")
    p.add_argument("--author", help="作品作者")
    p.add_argument("--rate", type=positive(1, 120), help="原楼名时间表帧率，默认由表名识别")
    p.add_argument("--photos", help="仅在已确认可使用时，指定含原表照片相对路径的本地根目录")
    p.add_argument("--out", "-o", required=True, help="新视频项目目录，不自动复制原模型")
    p = cmd("story", "仅输出执行表、时间轴和字幕，便于先审分镜")
    source(p)
    destination(p)
    video(p, False)
    p = cmd("film", "对已有模型拍摄介绍片，无需重建 .blend")
    source(p)
    destination(p)
    deps(p)
    video(p)
    p.add_argument("--blend", help="默认 .blend 文件，或仅在 --proof 时传入场景索引.json")
    p.add_argument(
        "--model",
        action="append",
        help="按代号指定模型，可重复，例如 --model H=东校区.blend。快检也可以传场景索引",
    )
    p = cmd("keygen", "为自己的版本生成新的 Ed25519 密钥对，不改变发布者公钥")
    p.add_argument("--secret", required=True, help="从未使用过的私钥路径，放在仓库外")
    p.add_argument("--public", required=True, help="新公钥 .pub 路径")
    p.add_argument(
        "--windows", action="store_true", help="用当前 Windows 账户保护私钥，默认加密 PEM 需交互口令"
    )
    p = cmd("backup-key", "把本机私钥另存为口令加密的跨平台备份")
    p.add_argument("--key", required=True, help="原私钥路径")
    p.add_argument("--out", required=True, help="全新的私钥备份路径，放在仓库外")
    p = cmd("seal", "制作文件清单，给明示的发布副本签名")
    p.add_argument("directory", help="校园交付目录，或配合 --source 指定 Skill 根目录")
    p.add_argument("--source", action="store_true", help="签名 Skill 源码树")
    p.add_argument("--replace", action="store_true", help="明确替换当前清单，发布前须复核更改")
    p.add_argument("--key", required=True, help="发布者本机私钥路径")
    p = cmd("verify", "核对清单签名和目录中每个文件")
    p.add_argument("directory")
    p.add_argument("--public", default=str(TRUST), help="可信发布者公钥，默认为随包公钥")
    p.add_argument("--fingerprint", help="从独立渠道取得的公钥 SHA-256 指纹")
    p.add_argument("--file", help="仅比对单个文件是否在可信签名内，支持文件改名后核对")
    p.add_argument("--allow-unsigned", action="store_true", help="也允许校对未签名目录的文件摘要")
    p = cmd("pack", "先核验再打包，只收入清单文件、清单和签名")
    p.add_argument("directory")
    p.add_argument("--out", "-o", required=True, help="待发布目录外新的 .zip 文件")
    p.add_argument("--public", default=str(TRUST), help="可信公钥")
    p.add_argument("--fingerprint", help="从独立渠道取得的指纹")
    p.add_argument("--allow-unsigned", action="store_true", help="允许对已核对摘要的未签名项目打包")
    p = cmd("fingerprint", "显示指定或随包公钥的 SHA-256 指纹")
    p.add_argument("--public", default=str(TRUST))
    return parser


def inspect(args):
    source = Path(args.blend).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".blend":
        raise Problem("请传入可信的本地 .blend 文件")
    with staging(args.out) as (work, out):
        dest = out / "场景索引.json"
        inside_blender(
            "inspect",
            args,
            {"blend": str(source), "report": str(dest), "all_objects": args.all_objects},
            work,
        )
        info = read_json(dest, limit=1024**3)
        table(
            out / "锚点.csv",
            ["编号", "对象", "类型", "X", "Y", "Z"],
            ([v["id"], v["name"], v["type"], *v["center"]] for v in info["anchors"]),
        )
        table(
            out / "相机.csv",
            ["名称", "焦距 mm", "类型", "X", "Y", "Z", "向量X", "向量Y", "向量Z"],
            ([v["name"], v["lens"], v["kind"], *v["eye"], *v["direction"]] for v in info["cameras"]),
        )
        print(
            f"  {info['objects']} 个对象，{len(info['anchors'])} 个锚点或记录，{len(info['cameras'])} 台相机。"
        )
        publish(out, {"mode": "inspect", "file": source.name}, args.key)


def project_action(args):
    from film import render
    from story import compile_story, write_story

    demo = args.command == "demo"
    if demo:
        path = HOME / "assets/example.json"
        args.film = not args.no_film
        if args.fps is None:
            args.fps = 12
        if not args.size:
            args.size = "832x468"
    else:
        path = project_file(args.project)
    raw = read_json(path)
    root = path.parent
    if not isinstance(raw, dict):
        raise Problem("项目根节点应为对象")
    plan = None
    data = None
    if args.command not in ("film", "story") or raw.get("campuses"):
        plan = compile_plan(raw, None if args.command == "audit" else root)
        data = register(plan)
    if args.command == "validate" and not args.out:
        if args.key:
            raise Problem("要对核查结果签名，请同时指定 --out。")
        return
    if getattr(args, "proof", False) and getattr(args, "final", False):
        raise Problem("--proof 与 --final 请选用其中一个。")
    if getattr(args, "device", "cpu") != "cpu" and args.engine != "cycles":
        raise Problem("--device 需配合 --engine cycles 使用")
    if (
        args.command == "build"
        and not args.film
        and any((args.proof, args.final, args.size, args.fps, args.weather))
    ):
        raise Problem("视频参数请配合 build --film 使用，或在 project.json 修改模型天气。")
    meta = {
        "mode": args.command,
        "name": slug(raw.get("name")),
        "author": string(raw.get("author", "未指定"), "作品作者"),
        "project_id": hashlib.sha256(canonical(raw)).hexdigest()[:16],
    }
    if plan:
        meta.update(version=plan["version"], edition=plan["edition"], summary=data["summary"])
    with staging(args.out) as (work, out):
        if args.command == "story":
            story = compile_story(raw, root, args, plan, data)
            write_story(story, out)
        elif args.command == "film":
            meta["video"] = render(raw, root, args, work, out, plan, data)
        elif args.command == "audit":
            folder = Path(args.models).expanduser().resolve()
            singles, unions = names(plan)
            missing = [row["file"] for row in singles + unions if not (folder / row["file"]).is_file()]
            if missing:
                raise Problem("缺少原始模型文件 " + "、".join(missing))
            save(work / "routes.json", canonical(data))
            job = {
                "plan": plan,
                "output": str(out),
                "model_folder": str(folder),
                "singles": singles,
                "unions": unions,
                "routes": str(work / "routes.json"),
                "room_counts": {key: len(net["rooms"]) for key, net in data["models"].items()},
            }
            inside_blender("audit", args, job, work)
        else:
            reports(plan, data, out)
            if args.command in ("build", "demo"):
                if args.film:
                    compile_story(raw, root, args, plan, data)
                master, meta["models"] = make_models(plan, root, args, work, out, data)
                if demo:
                    save(out / "project.json", canonical(raw))
                if args.film:
                    meta["video"] = render(raw, root, args, work, out, plan, data, master)
                save(
                    out / "打开说明.txt",
                    COPY + "\n\n"
                    "建议先打开 " + master.name + "。建筑按编号和楼层组织。\n"
                    "联动版应与全部单校区文件放在同一目录。用独立版可单文件搬运。\n"
                    "场景自定义属性 CS · 天气 有 1 至 7 个选项，在渲染模式查看。\n"
                    "浏览器打开 房间导览.html，可选楼层、搜索房号或用途。具体假设见 建筑与参考依据.csv。\n"
                    "发布清单变动后将无法通过原验签，编辑请先另存副本。\n",
                )
        publish(out, meta, args.key)


def run(args):
    cmd = args.command
    if cmd == "doctor":
        doctor(args)
    elif cmd in ("init", "editor"):
        from project import create, refresh

        (create if cmd == "init" else refresh)(args)
    elif cmd == "import-plan":
        from importer import convert

        convert(args)
    elif cmd == "inspect":
        inspect(args)
    elif cmd == "keygen":
        print("新公钥指纹", new_key(args.secret, args.public, args.windows))
    elif cmd == "backup-key":
        print("备份完成，公钥指纹", backup_key(args.key, args.out))
    elif cmd == "pack":
        from distribute import package

        print(
            "已复核并打包",
            package(args.directory, args.out, args.public, args.fingerprint, args.allow_unsigned),
        )
    elif cmd == "fingerprint":
        print(fingerprint(trusted(args.public)))
    elif cmd == "seal":
        info = seal(args.directory, args.key, args.source, args.replace)
        print(f"已签名 {len(info['files'])} 个文件　{info['public_key_sha256']}")
    elif cmd == "verify":
        if args.file:
            if args.allow_unsigned:
                raise Problem("单文件核对必须有可信签名")
            names = verify_asset(args.directory, args.file, args.public, args.fingerprint)
            print("已核对签名及单文件，原始文件名", "、".join(names))
            return
        info = verify(args.directory, args.public, args.allow_unsigned, args.fingerprint)
        print(
            "签名与文件均通过" if info["signature"] == "ed25519" else "摘要匹配，未签名，无法据此确认身份",
            len(info["files"]),
            "个文件",
            info.get("public_key_sha256") or "",
        )
    else:
        project_action(args)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    op = options()
    args = op.parse_args()
    try:
        run(args)
    except KeyboardInterrupt:
        print("已中断。原文件未覆盖。", file=sys.stderr)
        return 130
    except (
        OSError,
        Problem,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        csv.Error,
        subprocess.SubprocessError,
        OverflowError,
    ) as exc:
        if getattr(args, "verbose", False):
            raise
        print("未完成　" + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    # An explicitly activated venv takes priority. Ordinary commands never install packages.
    if sys.prefix == sys.base_prefix and os.environ.get("CAMPUS_SYSTEM_PYTHON") != "1":
        from setup_env import BIN, installed

        if installed():
            raise SystemExit(
                subprocess.call([str(BIN), "-B", str(Path(__file__).resolve()), *sys.argv[1:]])
            )
    raise SystemExit(main())
