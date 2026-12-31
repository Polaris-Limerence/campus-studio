"""Batched Blender mesh output. Only import inside Blender. · Polaris_Limerence"""

from __future__ import annotations

from array import array
import math
from pathlib import Path
import os
import re
import bpy
from mathutils import Vector
from architecture import build_geometry
from campus_core import Problem, asset
from landscape import site_mesh, link_mesh
from provenance import BRAND
from surfaces import Finishes

CUBE = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def note(block, mark):
    block["CS · 工具"] = BRAND
    block["CS · 项目标识"] = mark
    return block


def container(name, parent, mark):
    c = note(bpy.data.collections.new(name), mark)
    parent.children.link(c)
    return c


def attach(name, data, c, mark, parent=None):
    ob = note(bpy.data.objects.new(name, data), mark)
    c.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def axes(a, b):
    u = (b - a).normalized()
    v = Vector((-u.y, u.x, 0)).normalized() if abs(u.z) < 0.99999 else u.orthogonal().normalized()
    return v, u.cross(v).normalized()


def primitive(kind, params):
    if kind == "poly":
        return params
    if kind == "box":
        x, y, z, w, d, h, angle = params
        cs = math.cos(math.radians(angle)) * 0.5
        sn = math.sin(math.radians(angle)) * 0.5
        x1 = cs * w
        y1 = sn * w
        x2 = -sn * d
        y2 = cs * d
        ring = [
            (x - x1 - x2, y - y1 - y2),
            (x + x1 - x2, y + y1 - y2),
            (x + x1 + x2, y + y1 + y2),
            (x - x1 + x2, y - y1 + y2),
        ]
        return [(i, j, k) for k in (z, z + h) for i, j in ring], CUBE
    a, b = map(Vector, params[:2])
    u, v = axes(a, b)
    if kind == "beam":
        w, h = params[2:]
        u *= w * 0.5
        v *= h * 0.5
        return [tuple(p + offset) for p in (a, b) for offset in (-u - v, u - v, u + v, -u + v)], CUBE
    if kind == "tube":
        ra, n, rb = params[2:]
        arc = [u * math.cos(i * math.tau / n) + v * math.sin(i * math.tau / n) for i in range(n)]
        points = [tuple(p + offset * r) for p, r in ((a, ra), (b, rb)) for offset in arc]
        faces = [tuple(reversed(range(n))), tuple(range(n, n * 2))]
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, n + j, n + i))
        return points, faces
    raise Problem("未知构件 " + kind)


def write_mesh(name, commands, finish, skin, group, mark, parent):
    vertices = []
    polygons = []
    slots = {}
    ids = array("i")
    from flight_materials import family

    use = parent.get("CS · 用途", "") if parent is not None else ""
    enhanced = "CS · 光影版本" in bpy.context.scene
    part = name.split(" · ", 1)[-1]
    for kind, material, params in commands:
        points, faces = primitive(kind, params)
        mat = skin if material == "facade" else material
        profile = family(mat, material, part, use) if enhanced else None
        m = slots.setdefault((mat, profile), len(slots))
        k = len(vertices)
        vertices.extend(points)
        polygons.extend(tuple(v + k for v in row) for row in faces)
        ids.extend([m] * len(faces))
    mesh = note(bpy.data.meshes.new(name), mark)
    mesh.from_pydata(vertices, [], polygons)
    for key in slots:
        mesh.materials.append(finish.material(*key))
    mesh.polygons.foreach_set("material_index", ids)
    mesh.update()
    ob = attach(name, mesh, group, mark, parent)
    ob["CS · 构件数"] = len(commands)
    return ob


def find_font(path):
    candidates = [
        path,
        os.environ.get("CAMPUS_FONT"),
        str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "msyh.ttc"),
        "C:/Windows/Fonts/simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    for filename in candidates:
        if filename and Path(filename).is_file():
            try:
                return bpy.data.fonts.load(filename, check_existing=True)
            except RuntimeError:
                pass
    return None


class Labels:
    """Bake visible letters into meshes. Do not bundle the system font file."""

    def __init__(self, path, mark):
        self.font = find_font(path)
        self.mark = mark
        self.pending = []
        self.cache = {}

    def queue(self, label, tag, group, parent, finish):
        layer, title, x, y, z, h, w, a, key, credit = label
        unique = (title, key, h, w)
        name = f"{tag} · {title}"
        if unique not in self.cache:
            curve = bpy.data.curves.new(name, "FONT")
            if self.font:
                curve.font = self.font
            elif any(ord(q) > 127 for q in title):
                raise Problem("缺少中文字体，请用 --font 指定支持中文的 .ttf 或 .ttc 字体文件。")
            curve.body = title
            curve.align_x = "CENTER"
            curve.align_y = "CENTER"
            curve.size = h
            curve.extrude = min(0.007, h * 0.031)
            curve.resolution_u = 5
            curve.materials.append(finish.material(key))
            self.cache[unique] = curve
        ob = attach(name, self.cache[unique], group, self.mark, parent)
        ob.rotation_euler = (math.pi * 0.5, 0, math.radians(a))
        ob.location = (x, y, z)
        ob["CS · 字样"] = title
        ob["CS · 署名牌"] = bool(credit)
        self.pending.append((ob, unique, group, parent))

    def bake(self):
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        shapes = {}
        for ob, key, group, parent in self.pending:
            if key in shapes:
                continue
            mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(deps), depsgraph=deps)
            if not mesh or not len(mesh.vertices):
                raise Problem("字体没有生成有效轮廓，请检查字体是否包含字形 " + key[0])
            mesh.name = ob.name
            note(mesh, self.mark)
            pts = [v.co for v in mesh.vertices]
            xl, xr = min(v.x for v in pts), max(v.x for v in pts)
            yl, yr = min(v.y for v in pts), max(v.y for v in pts)
            scale = min(key[2] / max(0.0001, yr - yl), key[3] / max(0.0001, xr - xl))
            for v in mesh.vertices:
                v.co.x = (v.co.x - (xr + xl) * 0.5) * scale
                v.co.y = (v.co.y - (yr + yl) * 0.5) * scale
            mesh.update()
            shapes[key] = mesh
        for ob, key, c, parent in self.pending:
            old_name = ob.name
            ob.name = "CS_TEMP_FONT"
            baked = attach(old_name, shapes[key], c, self.mark, parent)
            baked.location = ob.location
            baked.rotation_euler = ob.rotation_euler
            baked["CS · 字样"] = key[0]
            baked["CS · 署名牌"] = ob["CS · 署名牌"]
            bpy.data.objects.remove(ob, do_unlink=True)
        for curve in self.cache.values():
            if not curve.users:
                bpy.data.curves.remove(curve)
        if self.font is not None and not self.font.users:
            bpy.data.fonts.remove(self.font)
        return len(self.pending)


def write_draft(draft, tag, skin, parent, root, finish, mark, labels):
    groups = {}

    def group(key):
        match = re.match(r"^[0-9]+F", key)
        if not match:
            return root
        level = match.group()
        if level not in groups:
            groups[level] = container(tag + " · " + level, root, mark)
        return groups[level]

    for part, commands in draft.parts.items():
        for start in range(0, len(commands), 34000):
            write_mesh(
                tag + " · " + part, commands[start : start + 34000], finish, skin, group(part), mark, parent
            )
    for label in draft.labels:
        labels.queue(label, tag, group(label[0]), parent, finish)


def add_detail(b, root, parent, group, mark):
    source = asset(Path(root), b["detail_asset"], {".blend"})
    wanted = b["detail_collection"]
    with bpy.data.libraries.load(str(source), link=False) as (data, target):
        if wanted not in data.collections:
            raise Problem(f"{b['id']} 缺少细节集合 {wanted}")
        target.collections = [wanted]
    detail = target.collections[0]
    members = set(detail.all_objects)
    if not members:
        raise Problem(f"{b['id']} 细节集合为空")
    for obj in members:
        if (
            obj.type not in {"MESH", "EMPTY", "CURVE", "SURFACE"}
            or obj.parent
            and obj.parent not in members
        ):
            raise Problem(f"{b['id']} 请仅传入自包含的静态模型细节集合，移除外部父级和相机等。")
        if obj.library or obj.instance_collection or obj.constraints or obj.animation_data:
            raise Problem(f"{b['id']} 的细节包含外链、集合实例、动画或约束，请先将细节转成静态网格。")
    group.children.link(detail)
    for obj in members:
        if not obj.parent:
            obj.parent = parent
        obj["CS · 细节来源"] = b["id"]
        note(obj, mark)


def build_site(plan, site, settings):
    tag = site["id"]
    mark = plan["project_id"]
    scene = bpy.context.scene
    root = container("CS." + tag, scene.collection, mark)
    finish = Finishes(tag)
    labels = Labels(settings.get("font"), mark)
    outside = container(tag + " · 景观与街道", root, mark)
    land = site_mesh(site)
    write_draft(land, tag, "concrete", None, outside, finish, mark, labels)
    from flight import garden

    garden(land, outside, finish, mark)
    for b in site["buildings"]:
        prefix = b["id"] + " · " + b["name"]
        group = container(prefix, root, mark)
        pivot = attach(prefix, None, group, mark)
        pivot.empty_display_type = "PLAIN_AXES"
        pivot.empty_display_size = 0.31
        pivot.location = b["center"]
        pivot.rotation_euler.z = math.radians(b["angle"])
        pivot["编号"] = b["id"]
        pivot["楼名"] = b["name"]
        pivot["CS · 用途"] = b["use"]
        from flight import library_lights

        library_lights(b, group, pivot)
        pivot["校区"] = tag
        pivot["依据"] = b["source"]
        pivot["CS · 层数"] = b["levels"]
        g, net = build_geometry(b)
        pivot["CS · 通过采样房间"] = len(net["rooms"])
        if len(net["rooms"]) != settings["room_counts"][b["id"]]:
            raise Problem(b["id"] + " 前后两次生成结果不一致")
        skin = b.get("facade_color", b["style"])
        write_draft(g, b["id"], skin, pivot, group, finish, mark, labels)
        if "detail_asset" in b:
            add_detail(b, settings["root"], pivot, group, mark)
        print("BUILD", b["id"], "parts", len(g), "rooms", len(net["rooms"]), flush=True)
    labels.bake()
    return root


def load_group(path, tag, linked):
    name = "CS." + tag
    with bpy.data.libraries.load(str(path), link=linked, relative=False) as (data, target):
        if name not in data.collections:
            raise Problem("没有找到校区集合 " + name)
        target.collections = [name]
    c = target.collections[0]
    bpy.context.scene.collection.children.link(c)
    return c


def build_union(plan, settings, directory, linked):
    groups = []
    for row in settings["singles"]:
        groups.append((load_group(directory / row["file"], row["site"], linked), row["file"]))
    # Loading another library into an as-yet unsaved file can rewrite earlier // paths.
    if linked:
        for group, name in groups:
            group.library.filepath = "//" + name
    if plan["links"]:
        mark = plan["project_id"]
        group = container("CS · 校区连接", bpy.context.scene.collection, mark)
        from flight import garden

        road = link_mesh(plan)
        finish = Finishes("LINK")
        write_draft(road, "LINK", "stone", None, group, finish, mark, None)
        garden(road, group, finish, mark)
