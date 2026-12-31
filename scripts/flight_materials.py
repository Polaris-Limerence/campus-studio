"""v1.9 shared shader groups. Each has the original shader as its first input · Polaris_Limerence."""

import bpy
import math
from flight import PROFILE, WET, drv, node
from flight_nodes import Graph, Tissue, arrange, bind

GLASS = {"glass", "clear", "curtain", "pane", "balustrade"}
NAMES = {
    "plaza": "花岗岩广场",
    "walk": "步行铺砖",
    "mosaic": "池底砖",
    "granite": "花岗岩",
    "limestone": "石灰岩",
    "cast": "清水混凝土",
    "column": "柱面",
    "curb": "路缘与压顶",
    "soffit": "檐底",
    "wall": "墙身",
    "drywall": "干挂石材",
    "library": "图书馆石板分格",
    "stucco": "外墙涂层",
    "clad": "金属包板",
    "terra": "陶砖",
    "clay": "陶瓦",
    "bitumen": "沥青车道",
    "tarmac": "沥青",
    "mark": "路面热熔标线",
    "metalroof": "金属屋顶",
    "membrane": "防水卷材",
    "slate": "屋面瓦",
    "epdm": "运动场塑胶",
    "grass": "草坪",
    "soil": "土壤",
    "rock": "岩石",
    "bark": "树皮",
    "chips": "木屑",
    "sward": "草甸",
    "broadleaf": "阔叶",
    "floret": "花瓣",
    "hedge": "绿篱",
    "blade": "草叶",
    "duff": "种植土",
    "litter": "落叶",
    "blossom": "花丛",
    "ceramic": "池壁釉面砖",
    "shingle": "碎石",
    "glass": "薄板窗玻璃",
    "clear": "透明幕墙",
    "pane": "方窗玻璃",
    "curtain": "蓝灰幕墙",
    "balustrade": "玻璃栏板与雨篷",
    "pond": "水面与风纹",
    "louvre": "百叶",
    "urban": "街区地坪",
    "cityskin": "沿街反射幕墙",
    "pebble": "卵石",
}
WET_FAMILIES = {
    "bitumen",
    "walk",
    "plaza",
    "tarmac",
    "mark",
    "granite",
    "curb",
    "limestone",
    "epdm",
    "urban",
    "pebble",
}

MIX = dict(
    broadleaf=0.364,
    floret=0.394,
    sward=0.262,
    blade=0.343,
    hedge=0.307,
    iris=0.346,
    blossom=0.385,
    litter=0.272,
)


def groupwrap(key):
    g = bpy.data.node_groups.new("CS19 · " + key, "ShaderNodeTree")
    for nm, typ in [("原面材", "Shader"), ("基色", "Color"), ("分格相位", "Float")]:
        g.interface.new_socket(name=nm, in_out="INPUT", socket_type="NodeSocket" + typ)
    g.interface.new_socket(name="Surface", in_out="OUTPUT", socket_type="NodeSocketShader")
    src = node(g, "NodeGroupInput", "保留原有着色").outputs
    out = node(g, "NodeGroupOutput", "Material Output")
    out.label = "表面"
    return g, src, out


def bsdf(g):
    return node(g, "ShaderNodeBsdfPrincipled", "表面反射")


def finish(g, src, kind, key):
    # Copy the authored microrelief and AO networks as native groups, with their physical response.
    plant = kind.startswith("horticulture:")
    inner = Tissue(key).make() if plant else Graph(key).build()
    if not inner.name.startswith("纹理 · "):
        inner.name = "纹理 · " + NAMES[key]
    ng = node(g, "ShaderNodeGroup", NAMES[key])
    ng.node_tree = inner
    bind(g, src[1], ng.inputs[0])
    if not plant:
        bind(g, src[2], ng.inputs[1])
    body = bsdf(g)
    current = body.outputs[0]
    for name in ("Base Color", "Normal", "Roughness"):
        bind(g, ng.outputs[name], body.inputs[name])
    if plant:
        body.inputs["Specular IOR Level"].default_value = dict(
            duff=0.214, ceramic=0.414, sward=0.211, blade=0.248, broadleaf=0.301, floret=0.28, hedge=0.242
        ).get(key, 0.296)
        if key in MIX:
            tr = node(g, "ShaderNodeBsdfTranslucent", "叶背透光")
            mx = node(g, "ShaderNodeMixShader", "薄叶组织")
            mx.inputs[0].default_value = MIX[key]
            tint = node(g, "ShaderNodeVectorMath", "透射色")
            tint.operation = "MULTIPLY"
            bind(g, ng.outputs["Base Color"], tint.inputs[0])
            tint.inputs[1].default_value = (
                (1.17, 1.084, 1.037)
                if key in ("floret", "blossom")
                else (1.694, 1.231, 0.748)
                if key != "sward"
                else (1.19, 1.035, 0.924)
            )
            bind(g, tint.outputs[0], tr.inputs["Color"])
            bind(g, ng.outputs["Normal"], tr.inputs["Normal"])
            bind(g, current, mx.inputs[1])
            bind(g, tr.outputs[0], mx.inputs[2])
            current = mx.outputs[0]
        if key == "sward":
            body.inputs["Sheen Weight"].default_value = 0.082
            body.inputs["Sheen Tint"].default_value = (0.308, 0.362, 0.138, 1)
        if key == "ceramic":
            body.inputs["Coat Weight"].default_value = 0.127
            body.inputs["Coat Roughness"].default_value = 0.243
    else:
        body.inputs["Specular IOR Level"].default_value = {
            "grass": 0.225,
            "plaza": 0.421,
            "bitumen": 0.343,
            "concrete": 0.394,
            "epdm": 0.253,
            "walk": 0.387,
            "mark": 0.343,
            "soil": 0.211,
        }.get(key, 0.397)
        if key == "metalroof":
            body.inputs["Metallic"].default_value = 0.072
        if key == "clad":
            body.inputs["Metallic"].default_value = 0.238
        if key == "grass":
            body.inputs["Sheen Weight"].default_value = 0.158
            body.inputs["Sheen Roughness"].default_value = 0.755
            body.inputs["Sheen Tint"].default_value = (0.313, 0.39, 0.153, 1.0)
    return current


def water(nt, bs):
    nd = nt.nodes
    lk = nt.links.new
    bs.inputs["Base Color"].default_value = (0.009, 0.026, 0.0225, 1)
    bs.inputs["IOR"].default_value = 1.333
    bs.inputs["Specular IOR Level"].default_value = 0.5
    bs.inputs["Roughness"].default_value = 0.024
    coord = nd.new("ShaderNodeNewGeometry")
    # Position on the native horizontal top. Wind axis points across the lake. Slightly longer crests across the wind.
    rot = nd.new("ShaderNodeVectorRotate")
    rot.rotation_type = "Z_AXIS"
    rot.inputs["Angle"].default_value = -math.radians(33.0)
    lk(coord.outputs["Position"], rot.inputs[0])
    tr = nd.new("ShaderNodeVectorMath")
    tr.operation = "ADD"
    lk(rot.outputs[0], tr.inputs[0])
    stretch = nd.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (1.0, 0.52, 1.0)
    lk(tr.outputs[0], stretch.inputs[0])
    tex = nd.new("ShaderNodeTexNoise")
    tex.noise_dimensions = "4D"
    lk(stretch.outputs[0], tex.inputs["Vector"])
    tex.inputs["Scale"].default_value = 6.5
    tex.normalize = False
    tex.inputs["Detail"].default_value = 2.35
    tex.inputs["Roughness"].default_value = 0.555
    tex.inputs["Distortion"].default_value = 0.055

    b = nd.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.039
    b.inputs["Distance"].default_value = 0.01
    if "Filter Width" in b.inputs:
        b.inputs["Filter Width"].default_value = 0.05
    lk(tex.outputs["Fac"], b.inputs["Height"])
    lk(coord.outputs["True Normal"], b.inputs["Normal"])
    lk(b.outputs["Normal"], bs.inputs["Normal"])

    tr.label = "风纹沿湖面推进"
    tex.label = "4D 水纹 · 米制"
    drv(tr.inputs[1], "-.115*(frame-1)*w/(s*3.6)", 0)
    drv(tr.inputs[1], ".019*(frame-1)*w/(s*3.6)", 1)
    drv(tex.inputs["W"], "17.31+.38*(frame-1)*w/(s*3.6)")
    return bs.outputs[0]


def glass(nt, bs, kind):
    nd = nt.nodes
    lk = nt.links.new
    tr = nd.new("ShaderNodeBsdfTransparent")
    glossy = nd.new("ShaderNodeBsdfAnisotropic")
    glossy.label = "Glossy BSDF · architectural glass"
    fr = nd.new("ShaderNodeFresnel")
    fr.inputs[0].default_value = 1.50
    mix = nd.new("ShaderNodeMixShader")
    # One pass through each sheet, no volumes and no thick-slab total internal reflection.
    tr.inputs[0].default_value = (
        *dict(
            pane=(0.76, 0.80, 0.813),
            curtain=(0.68, 0.75, 0.777),
            clear=(0.86, 0.89, 0.904),
            balustrade=(0.88, 0.915, 0.93),
        ).get(kind, (0.534, 0.628, 0.684)),
        1,
    )
    glossy.inputs[0].default_value = (0.934, 0.966, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = 0.049 if kind in ("pane", "curtain", "clear") else 0.074
    refl = fr.outputs[0]
    if kind == "glass":
        # Front and rear Fresnel terms of a thin, incoherent transparent sheet.
        a = nd.new("ShaderNodeMath")
        a.operation = "MULTIPLY_ADD"
        lk(refl, a.inputs[0])
        a.inputs[1].default_value = 0.5
        a.inputs[2].default_value = 0.5
        b = nd.new("ShaderNodeMath")
        b.operation = "DIVIDE"
        lk(refl, b.inputs[0])
        lk(a.outputs[0], b.inputs[1])
        refl = b.outputs[0]
    lk(refl, mix.inputs[0])
    lk(tr.outputs[0], mix.inputs[1])
    lk(glossy.outputs[0], mix.inputs[2])

    nd.remove(bs)
    return mix.outputs[0]


PROFILES = {
    "brick": "clay",
    "stone": "drywall",
    "slate": "clad",
    "sand": "wall",
    "white": "stucco",
    "plaster": "stucco",
    "concrete": "cast",
    "skirt": "granite",
    "trim": "limestone",
    "reveal": "soffit",
    "glass": "glass",
    "roof": "membrane",
    "tile": "terra",
    "roofred": "slate",
    "canopy": "metalroof",
    "track": "epdm",
    "trunk": "bark",
    "lawn": "grass",
    "meadow": "sward",
    "asphalt": "tarmac",
    "curb": "curb",
    "paving": "walk",
    "water": "pond",
    "shore": "rock",
    "line": "mark",
    "paint": "mark",
    "blade": "blade",
    "petal": "floret",
    "leaf": "broadleaf",
}
PLANTS = {
    "sward",
    "bark",
    "blade",
    "floret",
    "hedge",
    "broadleaf",
    "blossom",
    "litter",
    "chips",
    "duff",
    "shingle",
    "ceramic",
}


def family(key, material, part, use):
    if key.startswith("tree"):
        return "broadleaf"
    if key == "glass":
        if use == "street":
            return "cityskin"
        if use == "library":
            return "curtain"
        if "栏" in part or "阳台" in part:
            return "balustrade"
        if use in {"gate", "hall", "canteen"}:
            return "clear"
        return "pane" if use in {"office", "lab"} else "glass"
    if material == "facade":
        if use == "library" and key == "stone":
            return "library"
        return PROFILES.get(key, "stucco")
    if key in {"line", "paint"} and not any(t in part for t in ("行车道", "步道")):
        return None
    if any(t in part for t in ("门牌", "陈设", "家具", "走廊和分隔", "署名", "书架", "床", "洁具")):
        return None
    if key == "paving" and "步道" not in part:
        return "plaza"
    if key == "concrete" and "楼板" in part:
        return None
    return PROFILES.get(key)


def group(key):
    name = "CS19 · " + key
    existing = bpy.data.node_groups.get((name, None))
    if existing and existing.get("CS family") == key:
        return existing
    g, src, out = groupwrap(key)
    g["CS family"] = key
    if key in GLASS or key in {"pond", "cityskin"}:
        body = bsdf(g)
        if key in GLASS:
            current = glass(g, body, key)
        elif key == "pond":
            current = water(g, body)
        else:
            bind(g, src[1], body.inputs["Base Color"])
            body.inputs["Roughness"].default_value = 0.234
            body.inputs["Metallic"].default_value = 0.24
            current = body.outputs[0]
    else:
        kind = ("horticulture:" if key in PLANTS else "finish:") + key
        current = finish(g, src, kind, key)
    # Wet road surfaces use a reflective top coat with adjustable local puddles.
    if key in WET_FAMILIES:
        body = current.node
        noise = node(g, "ShaderNodeTexNoise", "局部雨水与风干")
        pos = node(g, "ShaderNodeNewGeometry", "地表位置")
        bind(g, pos.outputs["Position"], noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = 0.49
        noise.inputs["Detail"].default_value = 4.0
        weight = node(g, "ShaderNodeMapRange", "06 地面积水")
        bind(g, noise.outputs[0], weight.inputs[0])
        weight.inputs[1].default_value = 0.32
        weight.inputs[2].default_value = 0.58
        drv(weight.inputs[3], ".17*" + WET)
        drv(weight.inputs[4], WET)
        bind(g, weight.outputs[0], body.inputs["Coat Weight"])
        body.inputs["Coat Roughness"].default_value = 0.075
    f = node(g, "ShaderNodeMixShader", "11 写实面材 · 保留原着色")
    drv(f.inputs[0], "b")
    bind(g, src[0], f.inputs[1])
    bind(g, current, f.inputs[2])
    bind(g, f.outputs[0], out.inputs[0])
    arrange(g)
    if not all(link.is_valid for link in g.links):
        raise ValueError(key)
    return g


def overlay(material, key, color):
    if not key or PROFILE not in bpy.context.scene:
        return
    nt = material.node_tree
    dest = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    socket = dest.inputs["Surface"]
    old = socket.links[0].from_socket
    layer = node(nt, "ShaderNodeGroup", "v1.9 · " + NAMES[key])
    layer.node_tree = group(key)
    layer.inputs[1].default_value = color
    layer.location = dest.location.copy()
    layer.width = 232
    layer.use_custom_color = True
    layer.color = (0.088, 0.29, 0.205)
    dest.location.x += 300
    nt.links.new(old, layer.inputs[0])
    nt.links.new(layer.outputs[0], socket)
    if key in GLASS:
        aov = node(nt, "ShaderNodeOutputAOV", "玻璃反射遮罩")
        aov.aov_name = "CSGlass"
        aov.inputs["Value"].default_value = 1.0
        aov.location = (dest.location.x, dest.location.y - 230)
    material["CS · 飞行面材"] = key
