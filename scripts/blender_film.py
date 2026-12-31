"""Render actual camera views in Blender, never overwrite the source · Polaris_Limerence."""

from __future__ import annotations

import math
from pathlib import Path
import re

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from campus_core import Problem
from provenance import BRAND, COPY, canonical, save

UP = Vector((0.0, 0.0, 1.0))
ZERO = Vector((0.0, 0.0, 0.0))


from motion import motion


def aim(cam, eye, look, lens, ortho=None):
    delta = look - eye
    if delta.length < 0.0001:
        raise Problem("相机与目标重合，请检查镜头机位。")
    cam.location = eye
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = delta.to_track_quat("-Z", "Y")
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens


def options(sc, job):
    render = sc.render
    engine = job["engine"]
    render.engine = {
        "studio": "BLENDER_WORKBENCH",
        "eevee": "BLENDER_EEVEE_NEXT" if bpy.app.version < (5, 0, 0) else "BLENDER_EEVEE",
        "cycles": "CYCLES",
    }[engine]
    render.resolution_x = job["width"]
    render.resolution_y = job["height"]
    render.resolution_percentage = 100
    render.pixel_aspect_x = render.pixel_aspect_y = 1
    render.film_transparent = engine == "studio"
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA" if engine == "studio" else "RGB"
    render.image_settings.color_depth = "8"
    render.image_settings.compression = 14
    render.use_file_extension = True
    render.use_stamp = False
    render.use_border = False
    render.use_sequencer = False
    native = "10 飞行光影" in sc and "11 写实面材" in sc
    render.use_compositing = bool(native and engine == "cycles")
    if native and engine == "cycles":
        # Avoid rendering to file-output paths encoded in a supplied project.
        for tree in bpy.data.node_groups:
            if tree.bl_idname == "CompositorNodeTree" and any(n.type == "OUTPUT_FILE" for n in tree.nodes):
                raise Problem("请先在摄影副本移除额外的文件输出节点，再使用合成。")
        render.image_settings.color_depth = "16"
        if "CS · 帧频" in sc:
            sc["CS · 帧频"] = float(job["fps"])
    render.use_multiview = False
    render.use_simplify = False
    if hasattr(render, "use_motion_blur"):
        render.use_motion_blur = False
    if engine == "studio":
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.05
        sc.view_settings.gamma = 1
        shade = sc.display.shading
        shade.light = "STUDIO"
        for name in ["paint.sl", "outdoor.sl", "studio.sl"]:
            try:
                shade.studio_light = name
                break
            except TypeError:
                continue
        shade.color_type = "MATERIAL"
        shade.show_cavity = True
        shade.cavity_type = "BOTH"
        shade.curvature_ridge_factor = 0.512
        shade.curvature_valley_factor = 0.896
        shade.cavity_ridge_factor = 0.48
        shade.cavity_valley_factor = 1.19
        shade.show_specular_highlight = True
        shade.show_shadows = True
        shade.show_xray = False
        shade.show_object_outline = False
        sc.display.shadow_shift = 0.043
        sc.display.shadow_focus = 0.353
        sc.display.light_direction = (-0.37, 0.44, 0.806)
        sc.display.render_aa = "5" if job["samples"] >= 5 else "FXAA"
    elif engine == "cycles":
        render.use_persistent_data = True
        sc.cycles.samples = job["samples"]
        sc.cycles.use_denoising = True
        sc.cycles.use_adaptive_sampling = True
        if native:
            sc.cycles.adaptive_min_samples = min(8, job["samples"])
        else:
            sc.cycles.max_bounces = 6
        sc.cycles.device = "CPU"
        if job.get("device", "cpu") != "cpu":
            pref = bpy.context.preferences.addons["cycles"].preferences
            backend = job["device"].upper()
            try:
                pref.compute_device_type = backend
                pref.refresh_devices()
                active = False
                for d in pref.devices:
                    d.use = d.type == backend
                    active |= bool(d.use)
                if not active:
                    raise Problem("没有可用的 " + backend + " 渲染设备。可改用 --device cpu。")
                sc.cycles.device = "GPU"
            except (RuntimeError, TypeError) as exc:
                raise Problem("未找到指定的渲染后端 " + backend + "，请换用 --device cpu。") from exc
    elif hasattr(sc, "eevee") and hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = job["samples"]
    if sc.unit_settings.system != "NONE" and abs(sc.unit_settings.scale_length - 1.0) > 0.00001:
        raise Problem("机位为米制。现有文件每单位并非一米，请先在副本中统一尺度。")


class SceneIndex:
    def __init__(self, scene, job):
        self.positions = {k: Vector(p) for k, p in job.get("anchor_positions", {}).items()}
        self.objects = {}
        self.scene = scene
        self.shapes = {}
        for ob in scene.objects:
            label = str(ob.get("编号", ob.get("id", "")))
            keys = [ob.name]
            if label:
                keys.append(label)
            elif ob.type == "EMPTY":
                tag = re.match(r"^([a-zA-Z]+[0-9]+)\b", ob.name)
                if tag:
                    keys.append(tag[1])
            for key in keys:
                if not key:
                    continue
                if key not in self.objects or label and ob.type == "EMPTY":
                    self.objects[key] = ob
        self.offsets = job.get("offsets", {})

    def anchor(self, key, model="main"):
        if isinstance(key, list):
            return Vector(key) + Vector(self.offsets.get(model, ZERO))
        if key in self.positions:
            return self.positions[key].copy()
        if key in self.objects:
            return self.objects[key].matrix_world.translation.copy()
        raise Problem(
            "模型无法定位 " + str(key) + "。请用 inspect 核对楼号，或填写 video.anchor_positions。"
        )

    def box(self, tag):
        if tag in self.shapes:
            return self.shapes[tag]
        p = self.anchor(tag)
        root = self.objects.get(tag)
        if not root or tag in self.positions:
            return p, Vector((28, 16, 13)), 0.0
        angle = root.matrix_world.to_euler().z
        inv = root.matrix_world.inverted_safe()
        pts = [
            inv @ (ob.matrix_world @ Vector(corner))
            for ob in [root, *root.children_recursive]
            if ob.type == "MESH" and not ob.hide_render
            for corner in ob.bound_box
        ]
        if not pts:
            return p, Vector((28, 16, 13)), angle
        low = Vector([min(v[k] for v in pts) for k in range(3)])
        high = Vector([max(v[k] for v in pts) for k in range(3)])
        base = (low + high) * 0.5
        base.z = low.z
        size = Vector(
            [max(0.1, (high[k] - low[k]) * abs(root.matrix_world.to_scale()[k])) for k in range(3)]
        )
        self.shapes[tag] = (root.matrix_world @ base, size, angle)
        return self.shapes[tag]


def clearance(cut, index, position, look, angle, w, span):
    """Score complete alternative trajectories to avoid obstacles without per-frame jumps."""
    look = Vector(look)
    scale = 1.0
    lift = 0.0
    deps = bpy.context.evaluated_depsgraph_get()
    focus = index.objects.get(cut["target"])

    def penalty(scale, lift):
        score = 0
        for i in range(13):
            eye = Vector(position(i / 12, scale, lift))
            for dx in (0.0, -0.178, 0.178):
                target = look + Vector((math.cos(angle), math.sin(angle), 0.0)) * w * dx
                vector = target - eye
                hit = index.scene.ray_cast(deps, eye, vector.normalized(), distance=vector.length - 0.016)
                if hit[0]:
                    blocker = hit[4]
                    while blocker and blocker != focus:
                        blocker = blocker.parent
                    if not blocker:
                        score += 1 if dx else 3
                        if (hit[1] - eye).length < max(2.0, span * 0.15):
                            score += 12
        return score

    best = penalty(1.0, 0.0)
    if best:
        for factor, up in (
            (0.93, 0.0),
            (0.855, 0.0),
            (1.0, 0.166),
            (0.94, 0.243),
            (0.814, 0.287),
            (0.75, 0.346),
            (1.0, 0.768),
        ):
            p = penalty(factor, up)
            if p < best:
                best = p
                scale = factor
                lift = up
            if not best:
                break
    if (scale, lift) != (1.0, 0.0):
        print("SHOT", cut["n"], "auto-clearance", scale, lift, "remaining probe score", best, flush=True)
    return scale, lift


def action(cam, cut, index, aspect, scene):
    if cut["type"] == "walk":
        target = cut["target"]
        source = index.objects.get(target)
        b = cut["building"]
        if (
            source is None
            or math.dist(source.matrix_world.translation, b["center"]) > 0.04
            or (math.cos(source.matrix_world.to_euler().z - math.radians(b["angle"])) < 0.99999)
        ):
            raise Problem("走访镜头的楼栋、坐标或朝向与路线不符 " + target)
        if source.get("CS · 层数", b["levels"]) != b["levels"]:
            raise Problem("楼层数量和走访路线不符 " + target)
    if cut["type"] == "camera":
        orig = scene.objects.get(cut["camera"])
        if not orig or orig.type != "CAMERA":
            raise Problem("找不到指定相机 " + cut["camera"])
        start = cut.get("start_frame", scene.frame_current)
        end = cut.get("end_frame", start)

        def draw(t):
            frame = start + (end - start) * t
            scene.frame_set(math.floor(frame), subframe=frame - math.floor(frame))
            evaluated = orig.evaluated_get(bpy.context.evaluated_depsgraph_get())
            cam.matrix_world = evaluated.matrix_world.copy()
            for k in (
                "type",
                "lens",
                "sensor_fit",
                "sensor_width",
                "sensor_height",
                "shift_x",
                "shift_y",
                "ortho_scale",
            ):
                setattr(cam.data, k, getattr(evaluated.data, k))
            scene.camera = cam
    else:
        sample = motion(cut, index, aspect, clearance)

        def draw(t):
            eye, look, lens, ortho = sample(t)
            aim(cam, Vector(eye), Vector(look), lens, ortho)

    return draw


def label_position(scene, cam, index, record):
    """Projection is a screen cue. Report occlusion separately from mere field-of-view membership."""
    key = record.get("anchor")
    if not key or key not in index.objects and key not in index.positions:
        return {"status": "no-anchor"}
    pt = index.anchor(key)
    root = index.objects.get(key)
    if root:
        base, dim, turn = index.box(key)
        pt = base + UP * max(1.0, dim.z * 0.785)
    v = world_to_camera_view(scene, cam, pt)
    if v.z <= 0 or not (0.018 < v.x < 0.982 and 0.044 < v.y < 0.958):
        return {"status": "off-screen"}
    eye = cam.matrix_world.translation.copy()
    near = pt - eye
    if near.length < 0.02:
        return {"status": "too-close"}
    deps = bpy.context.evaluated_depsgraph_get()
    hit = scene.ray_cast(deps, eye, near.normalized(), distance=max(0.01, near.length - 0.18))
    if hit[0]:
        owner = hit[4]
        while owner and owner != root:
            owner = owner.parent
        if not owner:
            return {"status": "occluded"}
    return {"status": "projected", "xy": [round(v.x, 5), round(1.0 - v.y, 5)]}


def render_sequence(job, sc):
    if any(lib.is_missing for lib in bpy.data.libraries):
        raise Problem("打开影片源模型时缺少外部库。请将联动版和单校区文件放在一起。")
    index = SceneIndex(sc, job)
    options(sc, job)
    meta = {}
    sc["CS · 视频署名"] = BRAND
    from flight_film import FilmLook, animate_shutter

    look = FilmLook(sc)
    camera = bpy.data.cameras.new("制作镜头 · " + BRAND)
    camera.clip_start = 0.043
    camera.clip_end = 100000.0
    camera.sensor_width = 36.0
    cam = bpy.data.objects.new("摄影机 · " + BRAND, camera)
    cam.rotation_mode = "QUATERNION"
    sc.collection.objects.link(cam)
    sc.camera = cam
    directory = Path(job["frames_dir"])
    directory.mkdir(parents=True, exist_ok=True)
    total = sum(len(c["frames"]) for c in job["cuts"])
    count = 0
    for cut in job["cuts"]:
        print("SHOT", cut["n"], cut["type"], cut["model"], len(cut["frames"]), "frames", flush=True)
        look.reset(cut)
        if job.get("adaptive_flight") and "10 飞行光影" in sc:
            use = cut.get("building", {}).get("use")
            sc.cycles.samples = {"library": 60, "gate": 37}.get(
                use, 40 if cut["type"] in ("fly", "flight", "orbit") else 34
            )
        cam.animation_data_clear()
        camera.animation_data_clear()
        sc.render.use_motion_blur = False
        camera.shift_x = 0.0
        camera.shift_y = 0.0
        camera.sensor_fit = "AUTO"
        camera.sensor_width = 36.0
        draw = action(cam, cut, index, job["width"] / job["height"], sc)
        shutter = animate_shutter(sc, cam, cut, draw) if job.get("motion_blur") else {}
        for frame in cut["frames"]:
            span = cut["limit"] - cut["first"] - 1
            t = (frame - cut["first"]) / span if span > 0 else 0.5
            if cut["type"] != "camera" and (look.managed or shutter):
                sc.frame_set(frame + 1)
            if not shutter:
                draw(t)
            sc.camera = cam
            look.frame(cut, t)
            if shutter:
                sc.render.use_motion_blur = True
                sc.render.motion_blur_shutter = shutter[frame]
            bpy.context.view_layer.update()
            active = next((r for r in job["labels"] if r["start"] <= frame < r["end"]), None)
            record = label_position(sc, cam, index, active) if active else {}
            record.update(
                frame=frame,
                model=cut["model"],
                anchor=active["anchor"] if active else "",
                shot=cut["n"],
                eye=[round(float(v), 5) for v in cam.matrix_world.translation],
                rotation=[round(float(v), 7) for v in cam.matrix_world.to_quaternion()],
                lens=round(camera.lens, 3),
                projection=camera.type,
                orthographic_scale=round(camera.ortho_scale, 5) if camera.type == "ORTHO" else None,
                weather=look.current_weather(),
                dusk=sc.get("12 日暮过渡"),
                exposure=sc.get("14 摄影补偿"),
                shutter=shutter.get(frame),
                samples=sc.cycles.samples if job["engine"] == "cycles" else job["samples"],
                compositing=sc.render.use_compositing,
            )
            meta[str(frame)] = record
            path = directory / f"{frame:08d}.png"
            sc.render.filepath = str(path)
            result = bpy.ops.render.render(write_still=True, scene=sc.name)
            if "FINISHED" not in result or not path.is_file():
                raise Problem(f"第 {frame + 1} 帧渲染失败")
            count += 1
            if count % 36 == 0 or count == total:
                print("FRAMES", count, "/", total, flush=True)
    save(job["report"], canonical({"tool": COPY, "frames": meta}))
