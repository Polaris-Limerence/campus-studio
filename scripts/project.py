"""Offline project creation and map tracing entry point · Polaris_Limerence."""

from __future__ import annotations

from pathlib import Path
import shutil

from campus_core import slug, string, project_file
from provenance import BRAND, COPY, HOME, Problem, canonical, read_json, save
from reports import embed
from runtime import staging


def example():
    return read_json(HOME / "assets/example.json")


def editor(raw, path):
    embed("editor.html", "__CAMPUS_PROJECT__", raw, path)


def create(args):
    images = args.maps or []
    names = args.site or []
    if args.example and (images or names):
        raise Problem("--example 使用示例项目。请去掉 --example 后再传入自己的地图。")
    if names and images and len(names) != len(images):
        raise Problem("请为每张底图各写一次 --site，或省略 --site 自动取名。")
    if max(len(names), len(images)) > 16:
        raise Problem("最多同时处理 16 个校区")
    with staging(args.directory) as (work, out):
        if args.example:
            raw = example()
            if args.name:
                raw["name"] = slug(args.name)
        else:
            raw = {
                "schema": 1,
                "name": slug(args.name or "我的大学"),
                "edition": "校园初版",
                "version": "v1.0",
                "weather": "clear",
                "author": "未指定",
                "campuses": [],
                "links": [],
                "video": {
                    "title": args.name or "从校门出发",
                    "fps": 24,
                    "width": 1280,
                    "height": 720,
                    "shots": [],
                },
            }
            for j in range(max(1, len(images), len(names))):
                tag = chr(65 + j)
                title = names[j] if names else Path(images[j]).stem if images else "主校区"
                c = {"id": tag, "name": slug(title), "annotations": [], "buildings": []}
                if j == 0:
                    c["offset"] = [0, 0, 0]
                if images:
                    src = Path(images[j]).expanduser().resolve()
                    suffix = src.suffix.lower()
                    if not src.is_file() or suffix not in (".jpg", ".jpeg", ".png", ".webp"):
                        raise Problem("底图应为本地 JPG、PNG 或 WebP " + src.name)
                    name = "maps/" + tag + suffix
                    c["map"] = name
                    (out / "maps").mkdir(exist_ok=True)
                    shutil.copyfile(src, out / name)
                raw["campuses"].append(c)
        if args.author:
            raw["author"] = string(args.author, "作品作者")
        raw["tool_credit"] = BRAND
        save(out / "project.json", canonical(raw))
        editor(raw, out / "描图.html")
        save(
            out / "从这里开始.txt",
            COPY + "\n\n" + "用浏览器打开本目录的 描图.html，校准地图，描楼并导出到项目目录。\n"
            "下载的文件名如变为 project (1).json，可直接交给 validate 或 build，也可备份后替换 project.json。\n"
            "继续编辑请在网页内载入上次保存的 JSON。网页不会自动写回本地文件。\n"
            "直接按米填写 buildings 也能建模。请把项目素材和底图留在这个目录，勿放进公开代码库。\n",
        )
    print("  用浏览器打开 描图.html，或编辑 project.json。")


def refresh(args):
    source = project_file(args.project)
    dest = source.with_name("描图工作台.html") if not args.out else Path(args.out).expanduser().resolve()
    if dest.exists() or dest.is_symlink() or dest.is_relative_to(HOME) or dest.suffix.lower() != ".html":
        raise Problem("请选择 Skill 目录外尚不存在的 .html 文件。")
    if dest.parent != source.parent:
        raise Problem("请将工作台放在项目 JSON 同目录，以便读取相对底图。")
    editor(read_json(source), dest)
    print("已生成", dest)
