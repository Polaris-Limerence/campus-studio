"""Non-interactive Blender worker for Campus Studio · Polaris_Limerence.
Launch via campus.py. Project data is read as JSON, never evaluated as Python.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import math
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from provenance import BRAND, COPY, Problem, canonical, read_json, save
from campus_core import place
from surfaces import WEATHER, weather
from blender_mesh import build_site, build_union, note


def load_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    bpy.context.view_layer.update()
    return bpy.context.scene


def frame_scene(scene, sites, mark):
    x0 = min(c["extent"][0] for c in sites)
    x1 = max(c["extent"][2] for c in sites)
    y0 = min(c["extent"][1] for c in sites)
    y1 = max(c["extent"][3] for c in sites)
    h = max(b["levels"] * b["storey"] for c in sites for b in c["buildings"])
    size = max(28, (x1 - x0) * 0.683, (y1 - y0) * 1.145, h * 1.108)
    center = Vector(
        ((x0 + x1) / 2, (y0 + y1) / 2, sum(c["offset"][2] for c in sites) / len(sites) + h * 0.26)
    )
    eye = center + Vector((0.236, -1.265, 1.131)) * size
    cam = note(bpy.data.cameras.new("总览"), mark)
    cam.lens = 32
    cam.clip_start = 0.12
    cam.clip_end = max(3000, size * 7.0)
    ob = note(bpy.data.objects.new("总览 · " + BRAND, cam), mark)
    ob.location = eye
    ob.rotation_euler = (center - eye).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ob)
    scene.camera = ob
    scene.cursor.location = center
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            sp = area.spaces.active
            sp.clip_end = cam.clip_end
            sp.clip_start = 0.055
            sp.overlay.show_overlays = False
            sp.shading.color_type = "MATERIAL"
            sp.shading.light = "STUDIO"
            sp.shading.show_cavity = True
            sp.shading.cavity_type = "WORLD"
            view = sp.region_3d
            view.view_perspective = "PERSP"
            view.view_distance = size * 1.6
            view.view_location = center
            view.view_rotation = ob.rotation_euler.to_quaternion()


def set_stamp(scene, mark):
    r = scene.render
    for p in r.bl_rna.properties:
        if p.identifier.startswith("use_stamp_") and p.type == "BOOLEAN" and not p.is_readonly:
            setattr(r, p.identifier, False)
    r.use_stamp = True
    r.use_stamp_note = True
    r.use_stamp_labels = False
    r.stamp_note_text = BRAND + "   /   " + mark[:8]
    r.stamp_font_size = 19
    r.stamp_background = (0.013, 0.021, 0.03, 0.41)
    r.stamp_foreground = (0.981, 0.961, 0.84, 0.977)


def begin(plan, sites, mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    prefs = bpy.context.preferences.filepaths
    prefs.save_version = 0
    if hasattr(prefs, "file_preview_type"):
        prefs.file_preview_type = "NONE"
    sc = bpy.context.scene
    sc.name = sites[0]["name"] if len(sites) == 1 else plan["name"] + " · " + mode
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1
    sc.unit_settings.length_unit = "METERS"
    mark = plan["project_id"]
    note(sc, mark)
    sc["CS · 项目"] = plan["name"]
    sc["CS · 作品作者"] = plan["author"]
    sc["CS · 版本"] = plan["version"] + "（" + plan["edition"] + "）"
    sc["CS · 模式"] = mode
    sc["CS · 坐标"] = "米，X 东 Y 北 Z 向上"
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = 1600
    sc.render.resolution_y = 900
    sc.render.fps = 24
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = "//preview-"
    sc.render.use_file_extension = True
    sc.render.use_simplify = False
    sc.render.film_transparent = False
    set_stamp(sc, mark)
    from flight import setup

    light = weather(sc, plan["weather"])
    frame_scene(sc, sites, mark)
    setup(sc, plan["look"], light)
    if plan.get("context_ground"):
        from geometry import Draft
        from blender_mesh import container, write_mesh
        from surfaces import Finishes

        terrain = container("CS · 远景地面（示意）", sc.collection, mark)
        g = Draft("背景")
        x0 = min(s["extent"][0] for s in sites)
        x1 = max(s["extent"][2] for s in sites)
        y0 = min(s["extent"][1] for s in sites)
        y1 = max(s["extent"][3] for s in sites)
        z = min(s["offset"][2] for s in sites)
        g.box(
            "meadow",
            (x0 + x1) * 0.5,
            (y0 + y1) * 0.5,
            z - 0.94,
            x1 - x0 + 1440,
            y1 - y0 + 1440,
            0.647,
            solid=False,
        )
        write_mesh("远景草地", g.parts["外观"], Finishes("远景"), "meadow", terrain, mark, None)
    txt = note(bpy.data.texts.new("使用说明 · " + BRAND), mark)
    txt.use_fake_user = True
    txt.write(
        "\n".join(
            [
                COPY,
                f"{plan['name']}　{sc['CS · 版本']}　{mode}",
                f"作品作者　{plan['author']}　　项目　{mark}",
                "模型以米为单位。X 东 Y 北 Z 上。按编号在大纲视图搜索楼栋。",
                "选中楼栋空物体，查看自定义属性中的来源。展开楼层可分别隐藏门窗、家具或楼板。",
                "在场景属性下方找到 CS · 天气。请在渲染模式查看材质变化。",
                "1 晴　2 云　3 阴　4 薄雾　5 日落　6 雨后　7 夜。",
                "飞行版 10/11 切换光影与面材。晴天调 12 日暮过渡 0 到 1。13 园林，14 补偿 EV。",
                "04 风速控制云影与水纹，06 地面积水为负值时跟随天气。",
                "联动版从同目录的单校区文件引用集合。保留整组文件名和相对位置。",
                "独立版中的校区与联动版同源，自生成时起可单独编辑和搬动。",
                "室内按给定尺寸与用途生成。实际房间及未测量细节需现场核实。",
                "验签需要完整的已发布目录、清单、签名和已确认的公钥。再次保存会改变文件摘要。",
            ]
        )
        + "\n"
    )
    return sc


def write_blend(path):
    bpy.context.view_layer.update()
    # Generated signage is already polygonal. Any user detail textures must be portable too.
    if any(img.source == "FILE" and img.users and not img.packed_file for img in bpy.data.images):
        bpy.ops.file.pack_all()
    status = bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, relative_remap=False)
    if "FINISHED" not in status or not path.is_file():
        raise Problem("保存模型失败 " + path.name)


def compile_all(job):
    plan = job["plan"]
    sites = {c["id"]: c for c in plan["sites"]}
    output = Path(job["output"])
    for row in job["singles"]:
        site = sites[row["site"]]
        begin(plan, [site], "单校区")
        build_site(plan, site, job)
        write_blend(output / row["file"])
    for row in job["unions"]:
        linked = row["linked"]
        begin(plan, plan["sites"], "联动版" if linked else "独立版")
        build_union(plan, job, output, linked)
        write_blend(output / row["file"])


def probe(sc, b, net, deps):
    """Reopened model, ray tests at nodes & along edges, complementary to body volume checks."""

    def transform(p):
        return Vector(place(p, b["center"], b["angle"]))

    up = Vector((0.0, 0.0, 1.0))
    count = 0

    def cast(p, direction, length):
        nonlocal count
        count += 1
        return sc.ray_cast(deps, p, direction, distance=length)

    def obstacle(result, name):
        if result[0]:
            message = f"{b['id']} · {name} 与 {result[4].name} 冲突"
            raise Problem("重开模型检测通道受阻 " + message)

    nodes = {key: transform(v[:3]) for key, v in net["nodes"].items()}
    for name, p in nodes.items():
        result = cast(p + 0.086 * up, -up, 0.155)
        if not result[0] or abs(result[1].z - p.z) > 0.054:
            raise Problem(f"{b['id']} · {name} 未找到连续支撑面")
        obstacle(cast(p + 0.179 * up, up, 1.713), name)
    for start, end, role in net["edges"]:
        a = nodes[start]
        v = nodes[end] - a
        if v.length < 0.0001:
            continue
        side = Vector((-v.y, v.x, 0)).normalized() * 0.231
        for dz, delta in [(0.319, 0.0), (1.344, -1.0), (1.344, 1.0), (1.844, 0.0)]:
            obstacle(cast(a + up * dz + side * delta, v.normalized(), v.length), start + "→" + end)
    return count


def status(sc, job, row, sites, models):
    sh = job["plan"]
    mark = sh["project_id"]
    checks = {}
    if sc.get("CS · 项目标识") != mark or sc.get("CS · 工具") != BRAND:
        raise Problem("场景标识与项目不匹配。请使用创建该批模型时的同一份项目 JSON。")
    if sc.unit_settings.system != "METRIC" or sc.unit_settings.scale_length != 1:
        raise Problem("模型单位有误")
    expected = set("//" + s["file"] for s in job["singles"]) if row.get("linked") else set()
    refs = set(lib.filepath for lib in bpy.data.libraries if lib.users or lib.filepath in expected)
    if refs != expected or any(lib.is_missing for lib in bpy.data.libraries):
        raise Problem("外部库异常 " + str(sorted(refs)))
    unplaced = [o.name for o in sc.objects if o.is_missing or o.data and o.data.is_missing]
    if unplaced:
        raise Problem("未加载的模型 " + str(unplaced[:8]))
    orphans = [im.name for im in bpy.data.images if im.users and im.source == "FILE" and not im.packed_file]
    if orphans:
        raise Problem("模型含有未打包的外部图片 " + str(orphans[:8]))
    objects = {o.get("编号"): o for o in sc.objects if o.type == "EMPTY" and o.get("编号")}
    meshes = [o for o in sc.objects if o.type == "MESH"]
    credits = [
        o
        for o in meshes
        if o.get("CS · 署名牌") and o.get("CS · 字样") == BRAND and len(o.data.polygons) > 5
    ]
    if len(credits) < len(sites) or not sc.render.use_stamp or BRAND not in sc.render.stamp_note_text:
        raise Problem("署名牌或渲染标记缺失")
    if not sc.camera:
        raise Problem("没有总览相机")
    if not sc.world or WEATHER not in sc:
        raise Problem("缺少联动天气")
    sun = next(o for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN")
    saved = sc[WEATHER]
    values = []
    for n in [1, 7, saved]:
        sc[WEATHER] = n
        sc.update_tag()
        sc.frame_set(sc.frame_current)
        bpy.context.view_layer.update()
        values.append(round(sun.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.energy, 3))
    if values[0] <= values[1] or values[0] < 1:
        raise Problem("昼夜驱动未生效 " + str(values))
    rows = []
    deps = bpy.context.evaluated_depsgraph_get()
    for site in sites:
        for b in site["buildings"]:
            tag = b["id"]
            ob = objects.get(tag)
            if ob is None or math.dist(ob.matrix_world.translation, b["center"]) > 0.014:
                raise Problem("楼栋坐标不一致 " + tag)
            if math.cos(ob.rotation_euler.z - math.radians(b["angle"])) < 0.99999:
                raise Problem("楼栋朝向不一致 " + tag)
            if ob.get("CS · 通过采样房间") != job["room_counts"][tag]:
                raise Problem("房间数量不一致 " + tag)
            if bool(ob.library) != bool(row.get("linked")):
                raise Problem("楼栋外链模式异常 " + tag)
            net = models[tag]
            rays = probe(sc, b, net, deps) if net["rooms"] else 0
            rows.append(
                {
                    "id": tag,
                    "origin": [round(float(t), 4) for t in ob.matrix_world.translation],
                    "rooms": len(net["rooms"]),
                    "rays": rays,
                }
            )
    from flight import inspect_look

    checks.update(
        look=inspect_look(sc),
        file=row["file"],
        mode=sc["CS · 模式"],
        metres_per_unit=1,
        dependencies=sorted(refs),
        signature_plaques=len(credits),
        mesh_objects=len(meshes),
        faces=sum(len(o.data.polygons) for o in meshes),
        sun_energy_clear_night_saved=values,
        buildings=rows,
        rooms=sum(q["rooms"] for q in rows),
        rays=sum(q["rays"] for q in rows),
    )
    return checks


def audit(job):
    out = Path(job["output"])
    reports = []
    plan = job["plan"]
    models = read_json(job["routes"], limit=1024 * 1024 * 1024)["models"]
    for row in job["singles"] + job["unions"]:
        sc = load_scene(Path(job.get("model_folder", out)) / row["file"])
        sites = [s for s in plan["sites"] if not row.get("site") or s["id"] == row["site"]]
        reports.append(status(sc, job, row, sites, models))
        print("AUDIT", row["file"], reports[-1]["rays"], "rays", flush=True)
    save(
        out / "模型复检.json",
        canonical(
            {
                "tool": COPY,
                "blender": bpy.app.version_string,
                "project": plan["project_id"],
                "files": reports,
            }
        ),
    )


def inspect(job):
    source = Path(job["blend"])
    scene = load_scene(source)
    items = []
    cameras = []
    # Measure child meshes once, without serialising external materials or texture paths.
    from blender_film import SceneIndex

    scene_index = SceneIndex(scene, {})
    for obj in scene.objects:
        if obj.type == "CAMERA":
            look = obj.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))
            cameras.append(
                {
                    "name": obj.name,
                    "eye": list(obj.matrix_world.translation),
                    "direction": list(look),
                    "lens": obj.data.lens,
                    "kind": obj.data.type,
                    "rotation": list(obj.matrix_world.to_quaternion()),
                    "ortho_scale": obj.data.ortho_scale,
                }
            )
        label = obj.get("编号", obj.get("id", ""))
        if label or obj.type == "EMPTY" or job.get("all_objects"):
            meta = {
                key: str(obj.get(key))[:170]
                for key in ("校区", "楼名", "编号", "名称", "ID", "id")
                if key in obj
            }
            bounds = {}
            if label and (obj.type == "MESH" or any(k.type == "MESH" for k in obj.children_recursive)):
                base, dims, heading = scene_index.box(obj.name)
                bounds = {"proxy": {"base": list(base), "size": list(dims), "angle": heading}}
            items.append(
                {
                    "id": str(label),
                    "name": obj.name,
                    "type": obj.type,
                    **bounds,
                    "center": list(obj.matrix_world.translation),
                    "dimensions": list(obj.dimensions),
                    "tags": meta,
                    "collection": [c.name for c in obj.users_collection][:8],
                }
            )
    save(
        job["report"],
        canonical(
            {
                "tool": COPY,
                "source": source.name,
                "scene": scene.name,
                "look": scene.get("CS · 光影版本", "1.9-native" if "10 飞行光影" in scene else "classic"),
                "weather_control": "CS · 天气"
                if WEATHER in scene
                else "01 天气预设"
                if "01 天气预设" in scene
                else None,
                "units": scene.unit_settings.system,
                "scale": scene.unit_settings.scale_length,
                "blender": bpy.app.version_string,
                "objects": len(scene.objects),
                "anchors": items,
                "libraries": [
                    {"file": Path(lib.filepath).name, "missing": lib.is_missing}
                    for lib in bpy.data.libraries
                ],
                "cameras": cameras,
                "timeline": [[m.frame, m.name] for m in scene.timeline_markers],
            }
        ),
    )


def main():
    job = read_json(sys.argv[sys.argv.index("--") + 1], limit=1024 * 1024 * 1024)
    mode = job["task"]
    if bpy.app.version < (4, 3, 0):
        raise Problem("请使用 Blender 4.3+，推荐 4.5 LTS 或 5.1")
    if mode == "build":
        compile_all(job)
    elif mode == "audit":
        audit(job)
    elif mode == "inspect":
        inspect(job)
    elif mode == "film":
        from blender_film import render_sequence

        render_sequence(job, load_scene(job["blend"]))
    else:
        raise Problem("未知 Blender 任务 " + str(mode))
    print("CAMPUS_OK", mode, flush=True)


if __name__ == "__main__":
    main()
