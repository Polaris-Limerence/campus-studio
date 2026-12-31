"""Campus Studio · Polaris_Limerence. Portable survey data, map calibration and validation."""

from __future__ import annotations

import csv
import hashlib
import io
import math
from pathlib import Path
import re

from provenance import BRAND, HOME, Problem, canonical, is_link, save

USES = {
    "teaching": "教学楼",
    "dorm": "宿舍",
    "library": "图书馆",
    "lab": "实验楼",
    "office": "办公楼",
    "canteen": "食堂",
    "hall": "报告厅",
    "sports": "体育馆",
    "gate": "校门",
    "street": "校外建筑",
    "park": "操场",
}
STYLES = ("brick", "stone", "white", "slate", "sand")
WEATHERS = ("clear", "cloud", "overcast", "mist", "sunset", "rain", "night")
SHOTS = ("orbit", "push", "fly", "reveal", "walk", "compare", "camera", "path", "still")
VERSION_RE = re.compile(r"v?[0-9]{1,3}\.[0-9]{1,3}$")


def number(v, path, a=-200_000, b=200_000):
    if isinstance(v, bool) or not isinstance(v, (float, int)) or not (a <= v <= b):
        raise Problem(f"{path} 应为 {a} 到 {b} 之间的数字，收到 {str(v)[:60]}")
    return float(v)


def integer(v, path, a, b):
    z = number(v, path, a, b)
    if int(z) != z:
        raise Problem(path + " 需要整数")
    return int(z)


def string(value, path, maximum=100):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > maximum
        or any(ord(c) < 32 for c in value)
    ):
        raise Problem(f"{path} 需要 1 至 {maximum} 个字符的单行文本")
    return value.strip()


def slug(value, path="名称"):
    value = string(value, path, 64)
    if (
        re.search(r'[<>:"/\\|?*]', value)
        or value.endswith((".", " "))
        or value in (".", "..")
        or re.fullmatch(r"(?i)(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\..*)?", value)
    ):
        raise Problem(f"{path} 不能用作跨平台文件名 {value}")
    return value


def code(value, field="编号"):
    if not isinstance(value, str) or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,23}", value):
        raise Problem(f"{field} 须以字母开头，可含数字、短横线、下划线，最长 24 位。")
    return value


def vector(v, path, dim=(2, 3), limit=200_000):
    if not isinstance(v, (list, tuple)) or len(v) not in dim:
        raise Problem(f"{path} 需要 {dim} 维坐标")
    return [number(x, path, -limit, limit) for x in v]


def triple(v, path):
    p = vector(v, path)
    return (p + [0.0])[:3]


def items(record, field):
    out = record.get(field, [])
    if not isinstance(out, list) or not all(isinstance(x, dict) for x in out):
        raise Problem(f"{field} 应为对象列表")
    return out


def rotate(p, angle):
    a = math.radians(angle)
    return (math.cos(a) * p[0] - math.sin(a) * p[1], math.sin(a) * p[0] + math.cos(a) * p[1])


def place(p, center, angle=0.0):
    x, y = rotate(p, angle)
    return [
        center[0] + x,
        center[1] + y,
        (center[2] if len(center) > 2 else 0) + (p[2] if len(p) > 2 else 0),
    ]


def bounds(b):
    w, d = b["size"]
    return [
        place([w * i / 2, d * j / 2], b["center"], b["angle"])
        for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]


def overlaps(a, b, tolerance=0.02):
    for angle in [a["angle"], a["angle"] + 90, b["angle"], b["angle"] + 90]:
        left = [rotate(x, -angle)[0] for x in bounds(a)]
        right = [rotate(x, -angle)[0] for x in bounds(b)]
        if max(left) <= min(right) + tolerance or max(right) <= min(left) + tolerance:
            return False
    return True


def enu(location, origin):
    """WGS84 ellipsoid to common east, north, up tangent coordinates, in metres."""

    def xyz(pt):
        if not isinstance(pt, list) or len(pt) not in (2, 3):
            raise Problem("location 应依次提供 WGS84 经度、纬度及可选高程")
        lon = math.radians(number(pt[0], "经度", -180, 180))
        lat = math.radians(number(pt[1], "纬度", -90, 90))
        h = number(pt[2], "高程", -500, 10000) if len(pt) == 3 else 0.0
        f = 1 / 298.257223563
        e2 = f * (2 - f)
        n = 6378137 / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        planar = (n + h) * math.cos(lat)
        return (planar * math.cos(lon), planar * math.sin(lon), (n * (1 - e2) + h) * math.sin(lat))

    a = xyz(origin)
    c = xyz(location)
    lon, lat = map(math.radians, origin[:2])
    dx, dy, dz = (c[i] - a[i] for i in range(3))
    horiz = dx * math.cos(lon) + dy * math.sin(lon)
    return [
        -dx * math.sin(lon) + dy * math.cos(lon),
        -horiz * math.sin(lat) + dz * math.cos(lat),
        horiz * math.cos(lat) + dz * math.sin(lat),
    ]


def project_file(path):
    path = Path(path).expanduser()
    if path.is_dir():
        path = path / "project.json"
    if not path.is_file():
        raise Problem(f"未找到项目 {path}")
    return path.resolve()


def asset(root, name, suffixes=None):
    """Project references are data. Resolve only a relative file in the project root."""
    name = string(name, "相对素材路径", 480)
    q = Path(name)
    if q.is_absolute() or q.drive or ".." in q.parts or ":" in name:
        raise Problem(f"素材须在项目目录内 {name}")
    path = (root / q).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise Problem(f"素材缺失或越界 {name}")
    if suffixes and path.suffix.lower() not in suffixes:
        raise Problem(f"不支持这种素材 {name}")
    return path


def calibration(spec):
    if not isinstance(spec, dict):
        raise Problem("使用像素描图前请设置 calibration 中的起点、参考点、米数和方位角。")
    o = vector(spec.get("origin"), "origin", (2,), 1000000)
    p = vector(spec.get("reference"), "reference", (2,), 1000000)
    length = math.dist(p, o)
    if length < 1:
        raise Problem("标尺两点距离须至少 1 像素")
    factor = number(spec.get("meters"), "实测米数", 0.1, 100000) / length
    bearing = number(spec.get("bearing", 90), "从正北顺时针的方位角", -360, 360)
    turn = 90 - bearing - math.degrees(math.atan2(o[1] - p[1], p[0] - o[0]))

    def world(pt):
        xy = vector(pt, "像素点", (2,), 1_000_000)
        return list(rotate([(xy[0] - o[0]) * factor, (o[1] - xy[1]) * factor], turn))

    check = []
    for item in items(spec, "checks"):
        a, b = world(item["a"]), world(item["b"])
        known = number(item["meters"], "复核距离", 0.01, 200_000)
        estimate = math.dist(a, b)
        check.append(
            {
                "known": known,
                "estimate": round(estimate, 4),
                "error_percent": round((estimate / known - 1) * 100, 3),
            }
        )
    return world, {"meters_per_pixel": factor, "bearing": bearing, "checks": check}


def rectangle(pts):
    if len(pts) != 3:
        raise Problem("矩形楼栋需要左前角、右前角和后侧任一点。")
    a, b, c = pts
    width = math.dist(a, b)
    if width < 0.1:
        raise Problem("楼栋正面两个点重合")
    angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    rear = rotate([c[0] - a[0], c[1] - a[1]], -angle)[1]
    if abs(rear) < 0.1:
        raise Problem("楼栋进深太小。第三点应在后墙。")
    center = place([width / 2, rear / 2], a, angle)
    return {"center": center, "size": [width, abs(rear)], "angle": angle + (180 if rear < 0 else 0)}


def layout_spec(b):
    w, d = b["size"]
    use = b["use"]
    if not b["inside"]:
        return None
    story = b["storey"]
    corridor = min(3.4, max(2.56, d * 0.162))
    core = 3.68
    stair_steps = math.ceil(story / 0.352)
    going = min(0.304, (d / 2 - corridor * 0.5 - 1.53) / stair_steps)
    compact = w < 11.8 or d < 9.3
    if b["levels"] > 1 and (compact or going < 0.256):
        need = round(corridor + 2 * (1.53 + stair_steps * 0.256) + 0.05, 2)
        raise Problem(
            f"{b['id']} 当前尺寸容不下可用的折返楼梯。建议复核真实外轮廓、调换正面、分栋建模或选外观模式。此层高的标准模块至少宽 11.8 米，深约 {need} 米。"
        )
    wing = (w - core - 0.48) * 0.5
    preferred = 5 if use == "dorm" else (10.1 if use in ("hall", "sports", "canteen") else 7.2)
    rooms = b.get("rooms_per_wing", max(1, round(wing / preferred)))
    if compact:
        rooms = 0
    elif wing / rooms < 3.45:
        raise Problem(f"{b['id']} 房间过窄，请减小 rooms_per_wing。")
    return {
        "compact": compact,
        "core": core,
        "corridor": corridor,
        "wing": wing,
        "rooms": rooms,
        "steps": stair_steps,
        "going": going,
        "rise": story / (2 * stair_steps),
    }


def look_settings(raw):
    block = raw.get("look", {})
    if not isinstance(block, dict):
        raise Problem("look 需要 JSON 对象")
    result = {}
    fields = {
        "dusk": (0, 0, 1),
        "exposure": (0, -4, 4),
        "wind": (3.6, 0, 60),
        "haze": (1, 0, 3),
        "wetness": (-1, -1, 1),
        "azimuth": (0, -360, 360),
        "cloud": (1, 0, 1.6),
        "sun": (1, 0, 4),
    }
    for key, (default, lo, hi) in fields.items():
        result[key] = number(block.get(key, default), "look." + key, lo, hi)
    result["garden"] = integer(block.get("garden", 1), "look.garden", 0, 2)
    for key in ("flight", "materials", "library_lights"):
        result[key] = block.get(key, True)
        if not isinstance(result[key], bool):
            raise Problem("look." + key + " 须为布尔值")
    result["profile"] = block.get("profile", "flight")
    if result["profile"] not in ("flight", "classic"):
        raise Problem("look.profile 请选择 flight 或 classic")
    if set(block) - set(result):
        raise Problem("未知 look 选项 " + ", ".join(sorted(set(block) - set(result))))
    return result


def compile_plan(raw, root=None):
    if not isinstance(raw, dict) or raw.get("schema") != 1:
        raise Problem("请使用 schema 1 的 project.json")
    name = slug(raw.get("name"), "学校名")
    version = raw.get("version", "v1.0")
    if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
        raise Problem("版本格式为 v1.0、v1.1 等。")
    version = "v" + version.removeprefix("v")
    weather = raw.get("weather", "clear")
    if weather not in WEATHERS:
        raise Problem("未知天气。可用值 " + ", ".join(WEATHERS))
    plans = items(raw, "campuses")
    if not 1 <= len(plans) <= 16:
        raise Problem("campuses 需要 1 至 16 个校区")
    sites = []
    registry = set()
    sitenames = set()
    alerts = []
    sources = []
    origin = raw.get("origin") or next((c.get("location") for c in plans if "location" in c), None)
    result = {
        "name": name,
        "version": version,
        "edition": slug(raw.get("edition", "校园建模"), "版本说明"),
        "author": string(raw.get("author", "未指定"), "作品作者"),
        "weather": weather,
        "look": look_settings(raw),
        "sites": sites,
        "mark": BRAND,
        "origin": origin,
        "alerts": alerts,
        "sources": sources,
        "video": raw.get("video", {}),
        "links": [],
    }
    result["context_ground"] = raw.get("context_ground", False)
    if not isinstance(result["context_ground"], bool):
        raise Problem("context_ground 应为布尔值")
    if not isinstance(result["video"], dict):
        raise Problem("video 应为对象")

    def unique(id):
        if id.lower() in registry:
            raise Problem(f"校区及楼栋编号须全局唯一，重复编号 {id}")
        registry.add(id.lower())
        return id

    for j, c in enumerate(plans):
        tag = unique(code(c.get("id"), "校区编号"))
        title = slug(c.get("name"), "校区名")
        if title.casefold() in sitenames:
            raise Problem(f"校区名重复 {title}")
        sitenames.add(title.casefold())
        if "location" in c and "offset" in c:
            raise Problem(tag + " 请只选 location 或 offset")
        if "location" in c:
            pos = enu(c["location"], origin)
            # A flat campus uses surveyed height above the project datum. Retain the geodetic value
            # separately so curvature across a long link is not mistaken for a local terrain slope.
            if "elevation" in c:
                pos[2] = number(c["elevation"], "elevation", -2000, 9000)
        elif "offset" in c:
            pos = triple(c["offset"], "offset")
        elif len(plans) == 1:
            pos = [0.0, 0.0, 0.0]
        else:
            raise Problem(tag + " 多校区需要明确 location 或米制 offset，无法猜测校区间距。")
        if math.hypot(*pos[:2]) > 100000:
            raise Problem("校区距离过远。请检查经纬度顺序或拆分到独立的区域项目。")
        site = {
            "name": title,
            "id": tag,
            "offset": pos,
            "buildings": [],
            "roads": [],
            "trees": [],
            "water": [],
        }
        if c.get("location"):
            site["location"] = c["location"]
        sites.append(site)
        buildings = list(items(c, "buildings"))
        roads = list(items(c, "roads"))
        trees = list(c.get("trees", []))
        water = list(c.get("water", []))
        if c.get("annotations") or c.get("calibration"):
            world, meta = calibration(c.get("calibration"))
            site["calibration"] = meta
            if not meta["checks"]:
                alerts.append(tag + " 采用单一标尺，尚未交叉检查另一段已知距离。")
            if any(abs(p["error_percent"]) > 3 for p in meta["checks"]):
                alerts.append(tag + " 标尺复核偏差超过 3%，请检查底图变形。")
            for v in items(c, "annotations"):
                kind = v.get("kind", "building")
                pts = list(map(world, v.get("points", [])))
                if kind == "building":
                    attrs = {k: value for k, value in v.items() if k not in ("points", "kind")}
                    attrs.update(rectangle(pts))
                    buildings.append(attrs)
                elif kind in ("walk", "street", "road"):
                    roads.append(
                        {"points": pts, "kind": kind, "width": v.get("width", 3 if kind == "walk" else 8)}
                    )
                elif kind == "tree":
                    trees += pts
                elif kind == "water":
                    water.append(pts)
                else:
                    raise Problem(f"没有此种描图对象 {kind}")
        if not buildings:
            raise Problem(f"{tag} 尚未描出建筑。请先在描图工作台标注地图或填写 buildings。")
        if len(buildings) > 4000:
            raise Problem(f"{tag} 单次处理的建筑过多，请按片区拆分。")
        for obj in buildings:
            id = unique(code(obj.get("id"), "楼栋编号"))
            use = obj.get("use", "teaching")
            if use not in USES:
                raise Problem(f"{id} 的 use 不在支持列表中 " + ", ".join(USES))
            if obj.get("style", "stone") not in STYLES:
                raise Problem(f"{id} 的 style 不受支持")
            dims = vector(obj.get("size"), id + ".size", (2,))
            if min(dims) < 2.5 or max(dims) > 1200:
                raise Problem(id + " 楼栋应使用米，边长应在 2.5 至 1200 米内。")
            pt = triple(obj.get("center"), id + ".center")
            if "z" in obj:
                pt[2] = number(obj["z"], id + ".z", -500, 1e4)
            interior = obj.get("inside", True)
            if not isinstance(interior, bool):
                raise Problem(id + " 的 inside 必须是 JSON 布尔值")
            source = string(obj.get("source", "按用途推定，未实测"), id + ".source", 800)
            if any(s in source.lower() for s in ["file:", "\\users\\", "/users/"]) or re.search(
                r"[A-Za-z]:[/\\]", source
            ):
                raise Problem(id + " 来源将写入报告，请去除私人绝对路径。")
            levels = integer(obj.get("levels", 1), id + ".levels", 1, 90)
            if use in ("gate", "park"):
                levels = 1
            obj2 = {
                "id": id,
                "campus": tag,
                "name": string(obj.get("name", id), id + ".name", 58),
                "center": place(pt, pos),
                "angle": number(obj.get("angle", 0), id + ".angle", -3600, 3600) % 360,
                "size": dims,
                "use": use,
                "levels": levels,
                "storey": number(obj.get("storey", 3.6), id + ".storey", 2.8, 6.2),
                "source": source,
                "inside": interior and use not in ("gate", "street", "park"),
                "style": obj.get("style", "stone"),
                "roof": obj.get("roof", "flat"),
            }
            if obj2["roof"] not in ("flat", "pitch"):
                raise Problem(id + " 只支持 flat 或 pitch 屋面")
            if use == "gate" and dims[0] < 5:
                raise Problem(id + " 校门正面宽度不足")
            if obj.get("rooms_per_wing") is not None:
                obj2["rooms_per_wing"] = integer(obj["rooms_per_wing"], "rooms_per_wing", 1, 60)
            obj2["accents"] = obj.get("accents", True)
            if not isinstance(obj2["accents"], bool):
                raise Problem(id + " 的 accents 必须是 JSON 布尔值")
            obj2["layout"] = layout_spec(obj2)
            labels = obj.get("room_names", {})
            if not isinstance(labels, dict):
                raise Problem(id + " 的 room_names 应为字典。")
            obj2["room_names"] = {
                string(q, "房间键", 50): string(v, "房间名", 44) for q, v in labels.items()
            }
            if "detail_asset" in obj:
                q = string(obj["detail_asset"], "detail_asset", 420)
                if root is not None:
                    asset(root, q, {".blend"})
                obj2["detail_asset"] = q
                obj2["detail_collection"] = string(
                    obj.get("detail_collection", "CAMPUS_DETAIL"), "detail_collection"
                )
                alerts.append(id + " 使用外部细节集合，额外网格需在 Blender 复核净空。")
            if "facade_color" in obj:
                color = obj["facade_color"]
                if not isinstance(color, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
                    raise Problem(id + " 色值应如 #ae6749")
                obj2["facade_color"] = color
            sources.append([tag, id, obj2["name"], USES[use], source])
            site["buildings"].append(obj2)

        def road(r):
            pts = [place(triple(v, tag + ".road"), pos) for v in r.get("points", [])]
            if len(pts) < 2 or any(math.dist(a[:2], b[:2]) < 0.05 for a, b in zip(pts, pts[1:])):
                raise Problem(tag + " 道路至少需要两个不重合点")
            kind = r.get("kind", "street")
            if kind not in ("street", "walk", "road"):
                raise Problem("道路类型应为 street 或 walk")
            return {
                "points": pts,
                "width": number(r.get("width", 3 if kind == "walk" else 9), "路宽", 1, 85),
                "kind": kind,
            }

        site["roads"] = [road(r) for r in roads]
        site["trees"] = [place(triple(v, tag + ".tree"), pos) for v in trees]
        for pond in water:
            path = [place(triple(v, tag + ".water"), pos) for v in pond]
            if len(path) < 3:
                raise Problem("水面轮廓需要至少三个点")
            site["water"].append(path)
        site["land"] = (
            [p for b in site["buildings"] for p in bounds(b)]
            + [v for r in site["roads"] for v in r["points"]]
            + site["trees"]
            + [v for r in site["water"] for v in r]
        )
        xs = [p[0] for p in site["land"]]
        ys = [p[1] for p in site["land"]]
        site["extent"] = [min(xs) - 12, min(ys) - 12, max(xs) + 12, max(ys) + 12]
        del site["land"]
    for r in items(raw, "links"):
        pts = [triple(v, "links.points") for v in r.get("points", [])]
        if len(pts) < 2 or any(math.dist(a[:2], b[:2]) < 0.1 for a, b in zip(pts, pts[1:])):
            raise Problem("校区连接线需要至少两个不同的项目总坐标。")
        result["links"].append(
            {"points": pts, "width": number(r.get("width", 12), "连接路宽", 2, 85), "kind": "street"}
        )
    all_b = [b for c in sites for b in c["buildings"]]
    byx = sorted(all_b, key=lambda b: b["center"][0])
    maxradius = max(math.hypot(*b["size"]) * 0.5 for b in byx)
    for i, a in enumerate(byx):
        for j in range(i + 1, len(byx)):
            b = byx[j]
            if b["center"][0] - a["center"][0] > maxradius * 2:
                break
            if (
                math.dist(a["center"][:2], b["center"][:2])
                > math.hypot(*a["size"]) * 0.5 + math.hypot(*b["size"]) * 0.5
            ):
                continue
            if overlaps(a, b):
                if a["inside"] or b["inside"]:
                    raise Problem(
                        f"{a['id']} 与 {b['id']} 的建筑轮廓相交。请检查校区位置、比例和楼栋旋转。"
                    )
                alerts.append(a["id"] + " 与 " + b["id"] + " 的外景边界相交。")
    result["project_id"] = hashlib.sha256(canonical(raw)).hexdigest()[:16]
    return result


def table(path, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow([*header, "工具署名"])

    def cell(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    w.writerows([[*(cell(v) for v in row), BRAND] for row in rows])
    save(path, buf.getvalue().encode("utf-8-sig"))


def output_path(path):
    root = Path(path).expanduser()
    if is_link(root) or root.exists():
        raise Problem(f"输出已存在，为保留先前版本，请换一个新目录 {root}")
    if root.resolve().is_relative_to(HOME):
        raise Problem("请把生成项目放在 Skill 目录外，避免将素材一起发布。")
    root.parent.mkdir(parents=True, exist_ok=True)
    return root.resolve()
