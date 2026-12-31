"""Native Blender PBR palette, procedural overcast sky and weather controls · Polaris_Limerence."""

from __future__ import annotations

import bpy
from provenance import BRAND
from campus_core import WEATHERS

PALETTE = {
    "brick": "aa5a43",
    "stone": "ddcdb6",
    "white": "e9eae5",
    "slate": "466075",
    "sand": "c4a781",
    "plaster": "e2ded0",
    "concrete": "b4b4a8",
    "skirt": "847d76",
    "trim": "e8e4d9",
    "frame": "2c4553",
    "reveal": "28373c",
    "metal": "8e9b9f",
    "graphite": "303b41",
    "steel": "aebcc2",
    "glass": "527d8e",
    "floor": "d6d1c3",
    "roof": "8b938d",
    "tile": "b3674c",
    "roofred": "903e32",
    "oak": "bd895f",
    "edge": "8b593d",
    "seat": "327577",
    "hall": "9d4741",
    "rubber": "354642",
    "bed": "8cbbc0",
    "paper": "efeadd",
    "signal": "97714b",
    "gold": "ecb468",
    "light": "fff3d6",
    "dark": "1a3b45",
    "sign": "fff9ec",
    "ink": "19363e",
    "screen": "609db8",
    "black": "1b2427",
    "worktop": "ece8da",
    "board": "194439",
    "aqua": "629eab",
    "stage": "90633f",
    "line": "fff1cc",
    "warm": "ffe4a1",
    "canopy": "945444",
    "shop": "2a6362",
    "meadow": "799773",
    "lawn": "749b65",
    "track": "ae5a46",
    "tree0": "4e7959",
    "tree1": "628953",
    "tree2": "7d9c54",
    "tree3": "466e55",
    "tree4": "83a465",
    "trunk": "705443",
    "leaf": "598443",
    "blade": "709745",
    "petal": "ed9e97",
    "asphalt": "49545a",
    "curb": "bec2ba",
    "paving": "cec7b4",
    "water": "477f88",
    "shore": "968f78",
    "paint": "d8ad55",
    "car0": "b9c3c5",
    "car1": "385763",
    "car2": "974940",
    "car3": "dfdfd8",
    "book0": "af6752",
    "book1": "3e647a",
    "book2": "657e57",
    "book3": "66566c",
    "book4": "c4ab6f",
    "book5": "e1d8bc",
}
WEATHER = "CS · 天气"


def linear(text):
    text = text.lstrip("#")

    def f(j):
        x = int(text[j : j + 2], 16) / 255.0
        return x / 12.92 if x < 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    return tuple(f(i) for i in [0, 2, 4]) + (1.0,)


def driven(data, path, values, index=None):
    driver = (data.driver_add(path, index) if index is not None else data.driver_add(path)).driver
    driver.type = "SCRIPTED"
    a = driver.variables.new()
    a.name = "w"
    a.type = "CONTEXT_PROP"
    t = a.targets[0]
    t.context_property = "ACTIVE_SCENE"
    t.data_path = '["' + WEATHER + '"]'
    t.use_fallback_value = True
    t.fallback_value = 1.0
    expr = str(values[-1])
    for i in range(len(values) - 2, -1, -1):
        if str(values[i]) != expr:
            expr = f"{values[i]} if w=={i + 1} else " + expr
    driver.expression = expr


def node(tree, kind, x, y, caption=""):
    q = tree.nodes.new("ShaderNode" + kind)
    q.location = (x, y)
    if caption:
        q.label = caption
    return q


def weather(scene, which):
    scene[WEATHER] = WEATHERS.index(which) + 1
    scene.id_properties_ui(WEATHER).update(
        min=1, max=7, description="1 晴天　2 多云　3 阴天　4 薄雾　5 日落　6 雨后　7 夜间"
    )
    scene["CS · 署名"] = BRAND
    scene["CS · 天气说明"] = "场景自定义属性切换。材质及天空使用活动场景。实体视图仅显示预设底色。"
    world = bpy.data.worlds.new("天空 · " + BRAND)
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    tex = node(tree, "TexCoord", -1040, 300, "世界方向")
    xyz = node(tree, "SeparateXYZ", -810, 380)
    tree.links.new(tex.outputs["Normal"], xyz.inputs[0])
    xy = node(tree, "VectorMath", -640, 80, "沿地平线拉长")
    xy.operation = "MULTIPLY"
    xy.inputs[1].default_value = (1.7, 1.0, 4.8)
    tree.links.new(tex.outputs["Normal"], xy.inputs[0])
    noise = node(tree, "TexNoise", -410, 0, "积云形态")
    noise.inputs["Scale"].default_value = 3.5
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.548
    noise.inputs["Distortion"].default_value = 0.18
    tree.links.new(xy.outputs[0], noise.inputs["Vector"])
    mask = node(tree, "MapRange", -134, 42, "云量")
    mask.clamp = True
    tree.links.new(noise.outputs[0], mask.inputs[0])
    driven(mask.inputs["From Min"], "default_value", [0.559, 0.465, 0.26, 0.364, 0.52, 0.32, 0.569])
    driven(mask.inputs["From Max"], "default_value", [0.685, 0.59, 0.475, 0.498, 0.65, 0.51, 0.743])
    ramp = node(tree, "MapRange", -392, 490, "天际过渡")
    ramp.inputs[1].default_value = -0.73
    ramp.inputs[2].default_value = 0.115
    tree.links.new(xyz.outputs["Z"], ramp.inputs[0])
    horizon = node(tree, "MixRGB", -116, 514, "天顶和地平线")
    tree.links.new(ramp.outputs[0], horizon.inputs[0])
    zenith = ["548aca", "5c83af", "748292", "97aab4", "696d9a", "536577", "09162d"]
    low = ["dceaf0", "d5e4ed", "ced5d9", "ebe8dc", "ffbf83", "a4b7c1", "253751"]
    cloud = ["faf9ef", "f4f4ef", "cdd1d7", "edf0f0", "f8ba88", "9aa6b4", "374b68"]
    mix = node(tree, "MixRGB", 141, 371, "天光与云")
    for socket, colors in [(horizon.inputs[1], zenith), (horizon.inputs[2], low), (mix.inputs[2], cloud)]:
        for ch in range(3):
            driven(socket, "default_value", [round(linear(a)[ch], 5) for a in colors], ch)
    tree.links.new(mask.outputs[0], mix.inputs[0])
    tree.links.new(horizon.outputs[0], mix.inputs[1])
    bg = node(tree, "Background", 399, 353)
    tree.links.new(mix.outputs[0], bg.inputs["Color"])
    driven(bg.inputs[1], "default_value", [0.94, 0.91, 0.97, 0.97, 0.7, 0.72, 0.32])
    out = node(tree, "OutputWorld", 651, 355)
    tree.links.new(bg.outputs[0], out.inputs["Surface"])
    lamp = bpy.data.lights.new("校园日照", "SUN")
    sun = bpy.data.objects.new("太阳 · 天气联动", lamp)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (0.617, -0.345, -0.72)
    driven(sun, "rotation_euler", [0.628, 0.618, 0.72, 0.88, 1.247, 0.87, 0.91], 0)
    driven(lamp, "energy", [3.56, 2.09, 0.42, 0.79, 1.97, 0.47, 0.078])
    driven(lamp, "angle", [0.055, 0.132, 0.32, 0.358, 0.13, 0.43, 0.4])
    colors = ["fff3de", "fff5e9", "fffdfa", "ffeed3", "ffb983", "e7edf3", "b0d7ff"]
    for ch in range(3):
        driven(lamp, "color", [round(linear(v)[ch], 4) for v in colors], ch)
    sky = ["aec9d9", "b8ccda", "c3cccf", "d2d9d6", "ecb389", "8ca8ba", "1a3050"]
    for ch in range(3):
        driven(world, "color", [round(linear(v)[ch], 4) for v in sky], ch)
    return sun


class Finishes:
    def __init__(self, tag):
        self.tag = tag
        self.cache = {}

    def material(self, key, family=None):
        identity = (key, family)
        if identity in self.cache:
            return self.cache[identity]
        color = linear(PALETTE.get(key, key))
        mat = bpy.data.materials.new(self.tag + " · " + key)
        self.cache[identity] = mat
        mat["工具署名"] = BRAND
        mat.use_nodes = True
        mat.diffuse_color = color
        tree = mat.node_tree
        bs = next(k for k in tree.nodes if k.type == "BSDF_PRINCIPLED")
        bs.inputs["Base Color"].default_value = color
        metallic = key in ("steel", "frame", "metal", "gold", "graphite")
        wet = key in (
            "asphalt",
            "curb",
            "paving",
            "roof",
            "track",
            "concrete",
            "stone",
            "skirt",
        ) or key.startswith("car")
        fabric = key in ("seat", "bed", "hall")
        wood = key in ("edge", "oak", "trunk", "stage")
        glass = key in ("glass", "water", "screen")
        rough = 0.282 if metallic else 0.134 if glass else 0.53 if wood else 0.716
        mat.metallic = 0.789 if metallic else 0.1 if glass else 0
        mat.roughness = rough
        bs.inputs["Metallic"].default_value = mat.metallic
        bs.inputs["Roughness"].default_value = rough
        if metallic:
            for label in ("Anisotropic IOR Level", "Anisotropic"):
                if label in bs.inputs:
                    bs.inputs[label].default_value = 0.202
                    break
        if wet:
            driven(
                bs.inputs["Coat Weight"], "default_value", [0.015, 0.064, 0.09, 0.143, 0.149, 0.61, 0.188]
            )
        if key.startswith("car"):
            bs.inputs["Metallic"].default_value = 0.32
        if glass:
            bs.inputs["Coat Weight"].default_value = 0.445
            bs.inputs["IOR"].default_value = 1.34 if key == "water" else 1.49
            if key == "glass":
                bs.inputs["Transmission Weight"].default_value = 0.466
                bs.inputs["Emission Color"].default_value = linear("ffcc87")
                driven(
                    bs.inputs["Emission Strength"],
                    "default_value",
                    [0.014, 0.018, 0.042, 0.074, 0.215, 0.056, 0.523],
                )
        if key in ("sign", "warm", "light", "screen", "gold"):
            bs.inputs["Emission Color"].default_value = color
            scale = 6.11 if key == "light" else 1.441 if key == "warm" else 0.19
            driven(
                bs.inputs["Emission Strength"],
                "default_value",
                [round(scale * k, 3) for k in [0.57, 0.76, 1.0, 1.29, 1.61, 1.18, 3.16]],
            )
        if fabric:
            bs.inputs["Sheen Weight"].default_value = 0.297
        if not glass or key == "water":
            coord = node(tree, "TexCoord", -1290, 87, "构件坐标，单位米")
            anis = node(tree, "VectorMath", -1058, 76, "纹理方向")
            anis.operation = "MULTIPLY"
            anis.inputs[1].default_value = (
                (0.091, 1, 0.74)
                if wood
                else (0.38, 0.061, 1)
                if metallic
                else (0.324, 1, 0.87)
                if key == "water"
                else (1.0, 1.0, 1.0)
            )
            tree.links.new(coord.outputs["Object"], anis.inputs[0])
            grain = node(tree, "TexNoise", -810, 83, "细部尺度")
            grain.inputs["Scale"].default_value = (
                0.97
                if key == "lawn"
                else 4.31
                if key == "water"
                else 1011
                if metallic
                else 23.0
                if wood
                else 523
                if fabric
                else 34.8
            )
            grain.inputs["Detail"].default_value = 3.85
            grain.inputs["Roughness"].default_value = 0.562
            grain.inputs["Distortion"].default_value = 0.678 if wood else 0.095
            tree.links.new(anis.outputs[0], grain.inputs[0])
            bump = node(tree, "Bump", -289, -211, "粗糙表面")
            bump.inputs["Distance"].default_value = (
                0.00004 if metallic else 0.000237 if fabric else 0.037 if key == "water" else 0.0019
            )
            bump.inputs["Strength"].default_value = 0.186 if metallic else 0.339
            tree.links.new(grain.outputs[0], bump.inputs["Height"])
            tree.links.new(bump.outputs[0], bs.inputs["Normal"])
            tone = node(tree, "MixRGB", -371, 428, "细微色差")
            variance = 0.289 if wood or key in ("lawn", "asphalt") else 0.122
            for socket, t in [(tone.inputs[1], 1 - variance), (tone.inputs[2], 1 + variance)]:
                socket.default_value = tuple(min(1, c * t) for c in color[:3]) + (1.0,)
            tree.links.new(grain.outputs[0], tone.inputs[0])
            tree.links.new(tone.outputs[0], bs.inputs["Base Color"])
            if key in ("brick", "stone"):
                # Local x+y runs horizontally on both perpendicular wall directions, local z is up.
                split = node(tree, "SeparateXYZ", -1091, -445, "竖向墙面坐标")
                tree.links.new(coord.outputs["Object"], split.inputs[0])
                across = node(tree, "Math", -889, -480)
                across.operation = "ADD"
                tree.links.new(split.outputs[0], across.inputs[0])
                tree.links.new(split.outputs[1], across.inputs[1])
                combine = node(tree, "CombineXYZ", -688, -497)
                tree.links.new(across.outputs[0], combine.inputs[0])
                tree.links.new(split.outputs[2], combine.inputs[1])
                brick = node(tree, "TexBrick", -464, -572, "砖缝" if key == "brick" else "干挂石材缝")
                brick.offset = 0.5 if key == "brick" else 0.0
                brick.offset_frequency = 2
                tree.links.new(combine.outputs[0], brick.inputs["Vector"])
                brick.inputs["Scale"].default_value = 1.0
                brick.inputs["Brick Width"].default_value = 0.25 if key == "brick" else 0.946
                brick.inputs["Row Height"].default_value = 0.083 if key == "brick" else 0.462
                brick.inputs["Mortar Size"].default_value = 0.0041 if key == "brick" else 0.004
                if "Mortar Smooth" in brick.inputs:
                    brick.inputs["Mortar Smooth"].default_value = 0.365
                brick.inputs["Color1"].default_value = color
                brick.inputs["Color2"].default_value = linear("933f31" if key == "brick" else "c6b59f")
                brick.inputs["Mortar"].default_value = linear("b29a89" if key == "brick" else "706659")
                combine_color = node(tree, "MixRGB", -183, -478, "材料底色与纹理")
                combine_color.inputs[0].default_value = 0.844
                tree.links.new(tone.outputs[0], combine_color.inputs[1])
                tree.links.new(brick.outputs["Color"], combine_color.inputs[2])
                tree.links.new(combine_color.outputs[0], bs.inputs["Base Color"])
                joints = node(tree, "Bump", 39, -449, "浅缝")
                joints.inputs["Distance"].default_value = 0.0041
                joints.inputs["Strength"].default_value = 0.383
                tree.links.new(brick.outputs["Fac"], joints.inputs["Height"])
                tree.links.new(bump.outputs[0], joints.inputs["Normal"])
                tree.links.new(joints.outputs[0], bs.inputs["Normal"])
            sheen = node(tree, "MapRange", -409, 151, "干湿光泽")
            tree.links.new(grain.outputs[0], sheen.inputs[0])
            if wet:
                driven(
                    sheen.inputs["To Min"], "default_value", [0.555, 0.51, 0.49, 0.372, 0.45, 0.16, 0.423]
                )
                driven(
                    sheen.inputs["To Max"],
                    "default_value",
                    [0.815, 0.78, 0.727, 0.632, 0.761, 0.363, 0.691],
                )
            else:
                sheen.inputs["To Min"].default_value = max(0.08, rough - 0.103)
                sheen.inputs["To Max"].default_value = min(0.963, rough + 0.099)
            tree.links.new(sheen.outputs[0], bs.inputs["Roughness"])
        if family:
            from flight_materials import overlay

            overlay(mat, family, color)
        return mat
