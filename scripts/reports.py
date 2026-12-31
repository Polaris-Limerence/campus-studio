"""Room register, local path viewer, calibration and geometry report · Polaris_Limerence."""

from __future__ import annotations

import json
from architecture import build_geometry
from campus_core import Problem, place, table
from geometry import passage
from provenance import COPY, HOME, canonical, save


def embed(file, name, data, target):
    """Inline JSON can contain arbitrary project strings, including '</script>'."""
    template = (HOME / "assets" / file).read_text("utf8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    if template.count(name) != 1:
        raise Problem("工作台模板未通过检查 " + file)
    save(target, template.replace(name, payload))


def register(plan):
    models = {}
    rooms = 0
    parts = 0
    samples = 0
    for site in plan["sites"]:
        for b in site["buildings"]:
            draft, network = build_geometry(b)
            tag = b["id"]
            n = len(network["rooms"])
            models[tag] = network
            network["furniture"] = dict(draft.furniture)
            network["parts"] = len(draft)
            network["building"] = {
                key: b[key]
                for key in (
                    "campus",
                    "id",
                    "use",
                    "name",
                    "center",
                    "angle",
                    "levels",
                    "size",
                    "storey",
                    "source",
                )
            }
            parts += len(draft)
            rooms += n
            samples += network["checks"].get("samples", 0)
    summary = {
        "sites": len(plan["sites"]),
        "buildings": len(models),
        "rooms": rooms,
        "interior_buildings": sum(bool(net["rooms"]) for net in models.values()),
        "building_parts": parts,
        "passage_samples": samples,
    }
    print(
        "  {sites} 个校区，{buildings} 个建筑或场地，{rooms} 个房间，{passage_samples} 个通行采样点。".format(
            **summary
        )
    )
    for note in plan["alerts"]:
        print("  提醒", note)
    return {
        "tool": COPY,
        "project": plan["name"],
        "project_id": plan["project_id"],
        "summary": summary,
        "models": models,
    }


def names(plan):
    def filename(name, part=""):
        return f"{name} {plan['version']}（{plan['edition']}{part}）.blend"

    singles = [{"site": s["id"], "file": filename(s["name"])} for s in plan["sites"]]
    unions = []
    if len(singles) > 1:
        title = "双校区" if len(singles) == 2 else "多校区"
        unions = [
            {"file": filename(title, "·联动版"), "linked": True},
            {"file": filename(title, "·独立版"), "linked": False},
        ]
    values = [q["file"].casefold() for q in singles + unions]
    if len(values) != len(set(values)):
        raise Problem("文件名冲突，请修改校区名或版本说明")
    return singles, unions


def reports(plan, data, out):
    table(out / "建筑与参考依据.csv", ["校区", "楼号", "名称", "用途", "校核说明或来源"], plan["sources"])
    entries = []
    buildings = []
    for tag, net in data["models"].items():
        b = net["building"]
        checks = net["checks"]
        buildings.append(
            [
                b["campus"],
                tag,
                b["name"],
                len(net["rooms"]),
                net["parts"],
                *(round(x, 4) for x in b["center"]),
                b["angle"],
                *(checks.get(k, "") for k in ["min_headroom", "min_door", "max_step", "samples"]),
            ]
        )
        for key, room in net["rooms"].items():
            loc = net["nodes"][room["node"]][:3]
            xyz = place(loc, b["center"], b["angle"])
            path = passage(net, key)
            entries.append(
                [
                    b["campus"],
                    tag,
                    b["name"],
                    room["floor"],
                    key,
                    room["label"],
                    *(round(x, 4) for x in xyz),
                    len(path),
                    b["source"],
                ]
            )
    table(
        out / "房间索引.csv",
        [
            "校区",
            "楼号",
            "楼名",
            "层",
            "房号",
            "空间用途",
            "X东 m",
            "Y北 m",
            "Z地面 m",
            "从入口途经点数",
            "参考",
        ],
        entries,
    )
    table(
        out / "建筑核对.csv",
        [
            "校区",
            "楼号",
            "楼名",
            "已采样房间",
            "建筑构件",
            "X东 m",
            "Y北 m",
            "Z m",
            "正面方位角（数学角）",
            "最小采样净高 m",
            "最小门宽 m",
            "最大步高 m",
            "采样点数",
        ],
        buildings,
    )
    meta = {
        "tool": COPY,
        "name": plan["name"],
        "id": plan["project_id"],
        "author": plan["author"],
        "version": plan["version"],
        "edition": plan["edition"],
        "origin": plan["origin"],
        "look": plan["look"],
        "sites": [
            {k: s[k] for k in ("id", "name", "offset", "location", "extent", "calibration") if k in s}
            for s in plan["sites"]
        ],
        "alerts": plan["alerts"],
        "summary": data["summary"],
    }
    save(out / "项目核对.json", canonical(meta))
    save(out / "房间路线.json", canonical(data))
    embed("routes.html", "__CAMPUS_ROUTES__", data, out / "房间导览.html")


def make_models(plan, root, args, work, out, data):
    from runtime import font_path, inside_blender

    singles, unions = names(plan)
    job = {
        "plan": {k: v for k, v in plan.items() if k not in ("video", "sources")},
        "output": str(out),
        "root": str(root),
        "font": font_path(args.font),
        "singles": singles,
        "unions": unions,
        "routes": str(out / "房间路线.json"),
        "room_counts": {k: len(n["rooms"]) for k, n in data["models"].items()},
    }
    inside_blender("build", args, job, work)
    inside_blender("audit", args, job, work)
    path = out / (unions[-1] if unions else singles[0])["file"]
    return path, [row["file"] for row in singles + unions]
