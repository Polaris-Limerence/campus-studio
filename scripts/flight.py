"""Reusable v1.9 daylight, atmosphere, lens and Cycles setup · Polaris_Limerence."""

from __future__ import annotations
import re
import math
import bpy

from flight_nodes import ASSETS, arrange, bind, packed_image
from provenance import Problem
from surfaces import WEATHER

PROFILE = "CS · 光影版本"
ACTIVE = "(q and (m==1 or m==5))"
DUSK = "(1 if m==5 else u)"
WET = "(p if p>=0 else (.97 if m==6 else .205 if m==4 else .065 if m==3 else 0))"
CONTROLS = {
    "m": (WEATHER, None, 1, 7, ""),
    "c": ("02 云量", "cloud", 0, 1.6, "1 使用全景云天，向两侧过渡到程序天空"),
    "r": ("03 天空转向", "azimuth", -360, 360, "天空、日照和镜面同步转动，单位度"),
    "w": ("04 风速", "wind", 0, 60, "米每秒，控制高云和水面。0 停止推进"),
    "h": ("05 空气透视", "haze", 0, 3, "距离雾浓度，0 关闭"),
    "p": ("06 地面积水", "wetness", -1, 1, "负值跟随天气，0 干，1 湿"),
    "g": ("07 日光", "sun", 0, 4, "飞行日照倍率"),
    "q": ("10 飞行光影", "flight", None, None, "晴天与日落使用双全景环境和航拍摄影参数"),
    "b": ("11 写实面材", "materials", None, None, "保留原饰面，切换米制材质与玻璃水面"),
    "u": ("12 日暮过渡", "dusk", 0, 1, "晴天可从 0 连续过渡至 1，日落直接使用 1"),
    "j": ("13 园林细节", "garden", 0, 2, "0 基础，1 渲染时显示近景，2 视口也显示"),
    "l": ("14 摄影补偿", "exposure", -4, 4, "合成补偿 EV，不覆盖原始相机曝光"),
    "i": ("CS · 室内镜头", False, None, None, "室内保留基础曝光并关闭图书馆外景补光"),
    "a": ("CS · 分层照明", "library_lights", None, None, "图书馆外景分层照明"),
    "s": ("CS · 帧频", 30.0, 1, 240, "云水运动的时间基准，帧/秒"),
    "x": ("camera.location[0]", None, None, None, ""),
    "y": ("camera.location[1]", None, None, None, ""),
    "z": ("camera.location[2]", None, None, None, ""),
}


def controls(sc, look):
    sc[PROFILE] = "1.9"
    for key, (label, source, lo, hi, desc) in CONTROLS.items():
        if source is None:
            continue
        value = look[source] if isinstance(source, str) else source
        sc[label] = value
        settings = dict(default=value, description=desc)
        if lo is not None:
            settings.update(min=lo, max=hi, soft_min=lo, soft_max=hi)
        sc.id_properties_ui(label).update(**settings)


def driver(obj, path, expr, index=None):
    # Only internal expressions and bounded numeric data. Active-scene context follows linked libraries.
    if len(expr) >= 255:
        raise Problem("光影驱动过长")
    f = obj.driver_add(path) if index is None else obj.driver_add(path, index)
    d = f.driver
    d.type = "SCRIPTED"
    for v in list(d.variables):
        d.variables.remove(v)
    for key in sorted(set(re.findall(r"\b([a-z])\b", expr))):
        name = CONTROLS[key][0]
        v = d.variables.new()
        v.name = key
        v.type = "CONTEXT_PROP"
        t = v.targets[0]
        t.context_property = "ACTIVE_SCENE"
        t.data_path = name if key in ("x", "y", "z") else '["' + name + '"]'
        t.use_fallback_value = True
        t.fallback_value = 0.0 if key != "s" else 30.0
    d.expression = expr
    if not d.is_simple_expression:
        raise Problem("光影驱动需支持关闭自动脚本的 Blender " + expr)
    return f


def drv(sock, expr, index=None):
    return driver(sock, "default_value", expr, index)


def override(obj, path, active, value, index=None):
    act = obj.id_data.animation_data
    f = act.drivers.find(obj.path_from_id(path), index=index or 0) if act else None
    if f:
        prior = f.driver.expression.replace("w==", "m==")
    else:
        old = getattr(obj, path)
        prior = str(round(old if index is None else old[index], 7))
    driver(obj, path, f"({value}) if {active} else ({prior})", index)


def sun(ob):
    override(ob, "rotation_euler", ACTIVE, f"(59+15*{DUSK})*.01745329252", 0)
    override(ob, "rotation_euler", ACTIVE, "0", 1)
    override(ob, "rotation_euler", ACTIVE, "(71+r)*.01745329252", 2)
    lamp = ob.data
    override(lamp, "angle", ACTIVE, str(math.radians(0.545)))
    override(lamp, "energy", ACTIVE, f"g*(4.3-3.653*{DUSK})")
    for idx, expr in enumerate(["1", f".853-.242*{DUSK}", f".689-.374*{DUSK}"]):
        override(lamp, "color", ACTIVE, expr, idx)


def node(g, id, name):
    n = g.nodes.new(id)
    n.label = n.name = name
    return n


def mathop(g, op, label, *inputs):
    n = node(g, "ShaderNodeMath", label)
    n.operation = op
    for a, d in zip(inputs, n.inputs):
        bind(g, a, d)
    return n.outputs[0]


def vop(g, op, label, a, b):
    n = node(g, "ShaderNodeVectorMath", label)
    n.operation = op
    bind(g, a, n.inputs[0])
    bind(g, b, n.inputs[3 if op == "SCALE" else 1])
    return n.outputs[1 if op == "DOT_PRODUCT" else 0]


def mix(g, name, t, a, b):
    n = node(g, "ShaderNodeMixRGB", name)
    if isinstance(t, str):
        drv(n.inputs[0], t)
    else:
        bind(g, t, n.inputs[0])
    bind(g, a, n.inputs[1])
    bind(g, b, n.inputs[2])
    return n.outputs[0]


def sky(sc):
    w = sc.world
    g = w.node_tree
    lk = g.links.new
    bg = next(n for n in g.nodes if n.type == "BACKGROUND")
    old = bg.inputs["Color"].links[0].from_socket
    # Blend toward blue or grey skies when manually moving the cloud control.
    clear = mix(g, "晴空云量", "min(c,1) if m==1 else 1", (0.14, 0.32, 0.65, 1.0), old)
    old = mix(g, "云层增厚", "max(0,(c-1)/.6) if m==1 else 0", clear, (0.43, 0.48, 0.51, 1.0))
    ray = node(g, "ShaderNodeTexCoord", "方向 · 云层与倒影").outputs["Generated"]
    rot = node(g, "ShaderNodeVectorRotate", "全景转向 · 与太阳同步")
    rot.rotation_type = "Z_AXIS"
    lk(ray, rot.inputs["Vector"])
    drv(rot.inputs["Angle"], "-r*.01745329252")
    crd = rot.outputs[0]
    # Small drift limited to high clouds. Sun, horizon and reflected skyline remain anchored.
    vec = node(g, "ShaderNodeCombineXYZ", "高云随风 · 米每秒")
    drv(vec.inputs[0], ".030*sin((frame-1)*w/(s*378))")
    drv(vec.inputs[1], ".014*sin((frame-1)*w/(s*378))")
    sunpos = tuple(float(x) for x in (0.81047, -0.27906, 0.51504))
    dot = vop(g, "DOT_PRODUCT", "日轮周围锁定", crd, sunpos)
    lock = mathop(g, "POWER", "太阳边缘", mathop(g, "MAXIMUM", "背光", dot, 0.0), 7.0)
    high = mathop(g, "MAXIMUM", "地平线锁定", vop(g, "DOT_PRODUCT", "高度", crd, (0, 0, 1)), 0.0)
    amt = mathop(g, "MULTIPLY", "只移动高云", high, mathop(g, "SUBTRACT", "天光遮罩", 1.0, lock))
    coord = vop(g, "ADD", "流云方位", crd, vop(g, "SCALE", "云端平流", vec.outputs[0], amt))
    norm = node(g, "ShaderNodeVectorMath", "天空单位方向")
    norm.operation = "NORMALIZE"
    lk(coord, norm.inputs[0])
    sky = []
    for stem, tag in [("east8", "午后"), ("evening8", "蓝调时刻")]:
        n = node(g, "ShaderNodeTexEnvironment", "CS · " + tag + " 8K")
        n.image = packed_image(ASSETS / (stem + ".hdr"))
        n.projection = "EQUIRECTANGULAR"
        n.interpolation = "Linear"
        lk(norm.outputs[0], n.inputs["Vector"])
        sky.append(n.outputs[0])
    cin = mix(g, "午后至蓝调时刻", DUSK, *sky)
    light = node(g, "ShaderNodeVectorMath", "天空辐照 · 0.885 至 0.580")
    light.operation = "SCALE"
    lk(cin, light.inputs[0])
    drv(light.inputs["Scale"], f".885-.305*{DUSK}")
    weight = f"(1 if m==5 else min(c,max(0,1-(c-1)/.6))) if {ACTIVE} else 0"
    res = mix(g, "保留云量与七种天气", weight, old, light.outputs[0])
    lk(res, bg.inputs["Color"])
    override(bg.inputs[1], "default_value", ACTIVE, "1")
    arrange(g)
    w["天气"] = "CS · 天气和场景自定义属性。午后与暮色两张 8K HDR 环境贴图和原有天空均内嵌在模型内。"
    w.name = "CS · 全景云天与日暮"


def rgbmix(g, name, t, a, b):
    n = node(g, "ShaderNodeMix", name)
    n.data_type = "RGBA"
    if isinstance(t, str):
        drv(n.inputs[0], t)
    else:
        bind(g, t, n.inputs[0])
    bind(g, a, n.inputs[6])
    bind(g, b, n.inputs[7])
    return n.outputs[2]


def render(sc):
    r = sc.render
    c = sc.cycles
    assert r.engine == "CYCLES"
    for key, value in dict(
        use_light_tree=True,
        use_denoising=True,
        denoiser="OPENIMAGEDENOISE",
        denoising_prefilter="ACCURATE",
        denoising_input_passes="RGB_ALBEDO_NORMAL",
        denoising_quality="HIGH",
        max_bounces=16,
        diffuse_bounces=8,
        glossy_bounces=8,
        transmission_bounces=12,
        volume_bounces=4,
        transparent_max_bounces=32,
        sample_clamp_indirect=12.0,
        adaptive_threshold=0.008,
        use_adaptive_sampling=True,
        adaptive_min_samples=8,
        use_animated_seed=False,
    ).items():
        if hasattr(c, key):
            setattr(c, key, value)
    c.samples = 24
    r.fps = 30
    r.fps_base = 1.0
    r.resolution_x = 1920
    r.resolution_y = 1080
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "16"
    r.image_settings.compression = 15
    r.use_compositing = True
    r.use_motion_blur = False
    r.motion_blur_shutter = 0.5
    r.filter_size = 1.35
    r.use_persistent_data = False
    if hasattr(r, "compositor_precision"):
        r.compositor_precision = "FULL"
    if hasattr(r, "use_compositor_frames_cache"):
        r.use_compositor_frames_cache = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc["预览分辨率"] = "1920 × 1080，24 采样，OIDN 高质量降噪，16 位 PNG"


def atmosphere(sc):
    """v1.9 depth-limited scatter, selective glass filtering, bloom and exposure on Blender 5."""
    m = sc.world.mist_settings
    m.falloff = "LINEAR"
    start = "max(32,z*.91-205)"
    depth = "4800+max(0,z-440)*1.32"
    driver(m, "start", start)
    driver(m, "depth", depth)
    layer = sc.view_layers[0]
    layer.use_pass_z = True
    layer.use_pass_mist = True
    layer.pass_alpha_threshold = 0.015
    aov = layer.aovs.add()
    aov.name = "CSGlass"
    aov.type = "VALUE"
    layer.update_render_passes()
    sc.update_tag()
    bpy.context.view_layer.update()
    if bpy.app.version < (5, 0, 0):
        sc["CS · 合成"] = "Blender 4 使用场景曝光，完整的深度和玻璃合成需 Blender 5"
        driver(sc.view_settings, "exposure", f"(l+(.48-.14*{DUSK} if not i else 0)) if {ACTIVE} else 0")
        return
    g = bpy.data.node_groups.new("CS · 空气透视与摄影补偿", "CompositorNodeTree")
    sc.compositing_node_group = g
    g.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    lk = g.links.new
    layers = node(g, "CompositorNodeRLayers", "景深与玻璃")
    layers.layer = layer.name
    sc.update_tag()
    bpy.context.view_layer.update()
    image = layers.outputs["Image"]

    def parameter(name, expr):
        val = node(g, "ShaderNodeValue", name).outputs[0]
        drv(val, expr)
        return val

    def op(*args):
        return mathop(g, *args)

    # This AOV comes only from the library, sheet and railing glazing.
    if "CSGlass" in layers.outputs:
        denoise = node(g, "CompositorNodeDenoise", "玻璃反射 · 局部去噪")
        for key, value in (("HDR", True), ("Quality", "High"), ("Prefilter", "Accurate")):
            if key in denoise.inputs:
                denoise.inputs[key].default_value = value
        lk(image, denoise.inputs[0])
        edge = node(g, "CompositorNodeDilateErode", "一像素遮罩余量")
        if "Size" in edge.inputs:
            edge.inputs["Size"].default_value = 1
        elif hasattr(edge, "distance"):
            edge.distance = 1
        lk(layers.outputs["CSGlass"], edge.inputs[0])
        mask = op("MULTIPLY", "玻璃遮罩", edge.outputs[0], parameter("面材联动", "3.2*b"))
        mask.node.use_clamp = True
        image = rgbmix(g, "保留非玻璃的微纹理", mask, image, denoise.outputs[0])
    mist = layers.outputs["Mist"]
    real = op("SUBTRACT", "最近可见表面", layers.outputs["Depth"], parameter("雾层起点", start))
    real = op("DIVIDE", "相机深度", op("MAXIMUM", "近景清晰", real, 0.0), parameter("参考深度", depth))
    cutoff = op("MINIMUM", "保护玻璃与叶缘", mist, op("ADD", "窗后可见进深", real, 0.00155))
    z = op("MAXIMUM", "天空轮廓", cutoff, op("GREATER_THAN", "识别远景", real, 0.999))
    density = op("MINIMUM", "散射上限", op("MULTIPLY", "空气消光", z, 1.29), 0.245)
    edge = op(
        "MINIMUM",
        "天空衰减",
        1.0,
        op("MAXIMUM", "保留云层", 0.055, op("MULTIPLY_ADD", "天际过渡", z, -9.0, 9.0)),
    )
    mask = op(
        "MULTIPLY",
        "手动空气浓度",
        op("MULTIPLY", "地面空气厚度", density, edge),
        parameter("空气透视", "h"),
    )
    haze = rgbmix(g, "薄雾与远景色调", mask, image, (0.305, 0.38, 0.485, 1.0))
    for idx, expr in enumerate((".305+.037*", ".38-.119*", ".485-.098*")):
        drv(haze.node.inputs[7], expr + DUSK, idx)
    glow = node(g, "CompositorNodeGlare", "温和泛光 · 保留白墙纹理")
    for k, x in (
        ("Type", "Bloom"),
        ("Quality", "High"),
        ("Size", 0.27),
        ("Threshold", 1.43),
        ("Strength", 0.022),
        ("Smoothness", 0.25),
        ("Saturation", 0.93),
    ):
        if k in glow.inputs:
            glow.inputs[k].default_value = x
    lk(haze, glow.inputs[0])
    ev = node(g, "CompositorNodeExposure", "保留室内曝光")
    lk(glow.outputs[0], ev.inputs[0])
    drv(ev.inputs[1], f"l+(0 if i else .48-.14*{DUSK})")
    out = node(g, "NodeGroupOutput", "输出")
    lk(rgbmix(g, "天气合成切换", ACTIVE, image, ev.outputs[0]), out.inputs[0])
    arrange(g)
    if not all(a.is_valid for a in g.links):
        raise Problem("合成器连线异常")
    sc["CS · 合成"] = "深度限雾 · 玻璃局部降噪 · 高光 · EV"


def setup(sc, look, light):
    if look["profile"] == "classic":
        return
    controls(sc, look)
    render(sc)
    sun(light)
    sky(sc)
    atmosphere(sc)
    sc.frame_set(sc.frame_current)
    bpy.context.view_layer.update()


def library_lights(b, group, parent):
    """Raked ceiling panels along occupied perimeter bays. Parent coordinates, no imported room layout."""
    if b["use"] != "library" or not b["inside"] or PROFILE not in bpy.context.scene:
        return
    width, depth = b["size"]
    for floor in range(b["levels"]):
        for side in (-1, 1):
            data = bpy.data.lights.new(f"{b['id']} · {floor + 1}F 阅览区", "AREA")
            data.shape = "RECTANGLE"
            data.size = width * 0.72
            data.size_y = min(2.0, depth * 0.12)
            data.specular_factor = 0.0
            power = min(440.0, width * 5.2) * (1 - 0.06 * (floor % 3))
            driver(data, "energy", f"{power:.3f}*(.18+.82*{DUSK}) if a and not i and {ACTIVE} else 0")
            data.color = (1.0, 0.82, 0.65)
            driver(data, "color", f".82-.12*{DUSK}", 1)
            driver(data, "color", f".65-.24*{DUSK}", 2)
            ob = bpy.data.objects.new(data.name, data)
            ob["CS · 分层照明"] = True
            group.objects.link(ob)
            ob.parent = parent
            ob.location = (0, side * depth * 0.31, (floor + 1) * b["storey"] - 0.39)


def garden(land, group, finish, mark):
    """Share foliage meshes per campus. Near details are additive around existing planting points."""
    if PROFILE not in bpy.context.scene:
        return
    from landscape import seeded
    from mathutils import Vector
    from blender_mesh import attach, note

    cache = {}
    for index, ((x, y, z), radius, variant) in enumerate(land.foliage):
        crown = radius is not None
        limit = 118 if crown else 98
        key = (variant, crown)
        if key not in cache:
            rnd = seeded(f"cs19/{land.label}/{variant}/{crown}")
            verts, faces, coords, ids = [], [], [], []
            # Centre line, paired shoulders and upturned tip. The organ attribute drives venation.
            for k in range(410 if crown else 154):
                az = rnd.uniform(0.0, math.tau)
                if crown:
                    lat = rnd.uniform(-0.94, 1.0)
                    r = math.sqrt(1 - lat**2) * rnd.uniform(0.84, 1.06)
                    base = Vector((r * math.cos(az), r * math.sin(az), lat))
                    slope = rnd.uniform(-0.54, 0.61)
                    length = rnd.uniform(0.107, 0.27)
                    half = length * rnd.uniform(0.16, 0.34)
                else:
                    r = rnd.uniform(0.22, 0.79)
                    base = Vector((r * math.cos(az), r * math.sin(az), -0.079))
                    slope = rnd.uniform(1.02, 1.48)
                    length = rnd.uniform(0.105, 0.27)
                    half = rnd.uniform(0.006, 0.016)
                a = az + rnd.uniform(-0.9, 0.9)
                v = (
                    Vector((math.cos(a) * math.cos(slope), math.sin(a) * math.cos(slope), math.sin(slope)))
                    * length
                )
                side = Vector((-math.sin(a), math.cos(a), 0)) * half
                at = len(verts)
                mid = base + v * 0.47
                verts.extend((base, mid - side, mid + Vector((0, 0, half * 0.31)), mid + side, base + v))
                coords.extend(
                    (
                        (0, 0, length),
                        (0.47, -1, length),
                        (0.47, 0, length),
                        (0.47, 1, length),
                        (1, 0, length),
                    )
                )
                faces.extend(
                    tuple(at + p for p in tri) for tri in ((0, 1, 2), (0, 2, 3), (2, 1, 4), (2, 4, 3))
                )
                ids.extend([int(not crown and variant == 2 and k % 13 == 0)] * 4)
            mesh = note(bpy.data.meshes.new("飞行 · 叶脉" if crown else "飞行 · 地被"), mark)
            mesh.from_pydata(verts, [], faces)
            organ = mesh.attributes.new("organ", "FLOAT_VECTOR", "POINT")
            organ.data.foreach_set("vector", [x for row in coords for x in row])
            mesh.materials.append(
                finish.material(f"tree{variant}", "broadleaf")
                if crown
                else finish.material("blade", "blade")
            )
            if 1 in ids:
                mesh.materials.append(finish.material("petal", "floret"))
            mesh.polygons.foreach_set("material_index", ids)
            mesh.update()
            cache[key] = mesh
        ob = attach(f"{land.label} · 近景植被 {index + 1}", cache[key], group, mark)
        ob.location = (x, y, z)
        if crown:
            ob.scale = radius
        ob["CS · 园林半径"] = limit
        distance = f"(x-({x:.3f}))*(x-({x:.3f}))+(y-({y:.3f}))*(y-({y:.3f}))+(z-({z:.3f}))*(z-({z:.3f}))>{limit**2}"
        driver(ob, "hide_render", "j==0 or " + distance)
        driver(ob, "hide_viewport", "j<2 or " + distance)


def inspect_look(sc):
    """Exercise the active scene, including shaders owned by the linked single-campus files."""
    if PROFILE not in sc:
        return {"profile": "classic"}
    from collections import Counter

    mats = [mat for mat in bpy.data.materials if mat.users and mat.get("CS · 飞行面材")]
    families = Counter(mat["CS · 飞行面材"] for mat in mats)
    skies = [n.image for n in sc.world.node_tree.nodes if n.type == "TEX_ENVIRONMENT"]
    if len(skies) != 2 or not all(im and im.packed_file for im in skies):
        raise Problem("缺少内嵌的两张飞行天空")
    if not all(
        k in sc for k in ("10 飞行光影", "11 写实面材", "12 日暮过渡", "13 园林细节", "14 摄影补偿")
    ):
        raise Problem("缺少飞行版场景控制")
    if not families:
        raise Problem("没有加载写实面材")
    lamp = next(o for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN")
    props = [
        WEATHER,
        "10 飞行光影",
        "11 写实面材",
        "12 日暮过渡",
        "07 日光",
        "06 地面积水",
        "04 风速",
        "CS · 室内镜头",
        "CS · 分层照明",
    ]
    saved = {name: sc[name] for name in props}
    groups = {
        n.node_tree
        for m in mats
        for n in m.node_tree.nodes
        if n.type == "GROUP" and n.node_tree and n.node_tree.get("CS family")
    }
    levels = [o for o in sc.objects if o.get("CS · 分层照明")]
    values = []
    try:
        for key, val in zip(props, [1, True, True, 0.0, 1.0, -1.0, 3.6, False, True]):
            sc[key] = val
        for preset, dusk, materials in [
            (1, 0.0, True),
            (1, 0.5, True),
            (5, 0.0, True),
            (6, 0.0, True),
            (7, 0.0, False),
        ]:
            sc[WEATHER] = preset
            sc["12 日暮过渡"] = dusk
            sc["11 写实面材"] = materials
            sc.update_tag()
            sc.frame_set(sc.frame_current)
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            energy = round(lamp.evaluated_get(deps).data.energy, 4)
            if preset in (1, 5) and abs(energy - (0.647 if preset == 5 else 4.3 - 3.653 * dusk)) > 0.001:
                raise Problem("飞行日照或日暮过渡驱动异常")
            for g in groups:
                if not all(link.is_valid for link in g.links):
                    raise Problem("面材连线异常 " + g.name)
                nodes = g.evaluated_get(deps).nodes
                n = nodes.get("11 写实面材 · 保留原着色")
                if n is None or abs(n.inputs[0].default_value - float(materials)) > 0.001:
                    raise Problem("跨场景面材切换异常 " + g.name)
            levels_power = sum(o.evaluated_get(deps).data.energy for o in levels)
            values.append([preset, dusk, materials, energy, round(levels_power, 3)])
    finally:
        for key, val in saved.items():
            sc[key] = val
        sc.update_tag()
        sc.frame_set(sc.frame_current)
        bpy.context.view_layer.update()
    g = getattr(sc, "compositing_node_group", None)
    if bpy.app.version >= (5, 0, 0) and (
        not g or not all(link.is_valid for link in g.links) or not g.nodes.get("玻璃反射 · 局部去噪")
    ):
        raise Problem("缺少深度或玻璃合成节点")
    return dict(
        profile="flight",
        version=sc[PROFILE],
        material_families=dict(families),
        rig_tests=values,
        packed_skies=[im["CS texture"] for im in skies],
        garden_objects=sum(bool(o.get("CS · 园林半径")) for o in sc.objects),
        library_lights=len(levels),
        compositor=sc["CS · 合成"],
        samples=sc.cycles.samples,
    )
