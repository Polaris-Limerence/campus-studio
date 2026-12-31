"""Native v1.9 physical surfaces · Polaris_Limerence. Generated only in Blender."""

from collections import defaultdict
import math
import bpy
from provenance import HOME, digest

ASSETS = HOME / "assets/flight"


def packed_image(path):
    # Look up the already packed datablock, even after its unpack path has become relative.
    for im in bpy.data.images:
        if not im.library and im.get("CS texture") == path.name and im.packed_file:
            return im
    im = bpy.data.images.load(str(path), check_existing=False)
    if path.suffix == ".hdr":
        im.colorspace_settings.name = "Linear Rec.709"
    im["CS texture"] = path.name
    im["SHA256"] = digest(path)
    im.pack()
    im.filepath_raw = "//flight/" + path.name
    im.packed_files[0].filepath = im.filepath_raw
    im.buffers_free()
    return im


def bind(nt, src, dst):
    if hasattr(src, "node"):
        nt.links.new(src, dst)
    elif dst.type == "RGBA" and isinstance(src, (int, float)):
        dst.default_value = (src, src, src, 1.0)
    elif dst.type == "RGBA" and len(src) == 3:
        dst.default_value = (*src, 1.0)
    else:
        dst.default_value = src


def arrange(nt):
    levels = {}
    incoming = defaultdict(list)
    for link in nt.links:
        incoming[link.to_node].append(link.from_node)

    def dep(n):
        if n not in levels:
            levels[n] = 1 + max((dep(v) for v in incoming[n]), default=-1)
        return levels[n]

    rows = defaultdict(float)
    for node in reversed(list(nt.nodes)):
        d = dep(node)
        node.width = 196
        node.location = (246 * d, rows[d])
        rows[d] -= max(230.0, 160.0 + 24.0 * sum(1 for z in node.inputs if z.enabled))
    mx = max(levels.values()) * 246.0
    for n in nt.nodes:
        n.location.x -= mx


class Graph:
    def __init__(self, key):
        self.key = key
        self.g = g = bpy.data.node_groups.new("CS · " + key + " · m", "ShaderNodeTree")
        for io, name, typ in [
            ("INPUT", "Albedo", "NodeSocketColor"),
            ("INPUT", "Phase", "NodeSocketFloat"),
            ("OUTPUT", "Base Color", "NodeSocketColor"),
            ("OUTPUT", "Roughness", "NodeSocketFloat"),
            ("OUTPUT", "Normal", "NodeSocketVector"),
        ]:
            g.interface.new_socket(name=name, in_out=io, socket_type=typ)
        self.input = self.n("NodeGroupInput")
        self.base = self.input.outputs[0]
        self.phase = self.input.outputs[1]
        self.out = self.n("NodeGroupOutput")
        geo = self.n("ShaderNodeNewGeometry", "World position · 1 BU = 1 m")
        self.p = geo.outputs["Position"]
        self.N = geo.outputs["Normal"]
        self.ng = geo.outputs["True Normal"]
        self.macro = None

    def n(self, identifier, label=""):
        node = self.g.nodes.new(identifier)
        if label:
            node.label = label
        return node

    def b(self, node, *args):
        for k, arg in enumerate(args):
            if arg is not None:
                bind(self.g, arg, node.inputs[k])
        return node.outputs[0]

    def param(self, n, **kw):
        for name, a in kw.items():
            label = name.replace("_", " ")
            if label == "Filter Width" and label not in n.inputs:
                continue
            bind(self.g, a, n.inputs[label])
        return n

    def m(self, op, *args, clip=False):
        n = self.n("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clip
        return self.b(n, *args)

    def v(self, op, *args):
        n = self.n("ShaderNodeVectorMath")
        n.operation = op
        return self.b(n, *args)

    def scale(self, v, k):
        n = self.n("ShaderNodeVectorMath")
        n.operation = "SCALE"
        return self.b(n, v, None, None, k)

    def mul(self, a, b):
        return self.m("MULTIPLY", a, b)

    def add(self, a, b):
        return self.m("ADD", a, b)

    def sub(self, a, b):
        return self.m("SUBTRACT", a, b)

    def mad(self, a, b, c, cap=False):
        return self.m("MULTIPLY_ADD", a, b, c, clip=cap)

    def stretch(self, a, contrast):
        return self.mad(a, contrast, 0.5 - 0.5 * contrast, True)

    def lerp(self, a, b, u):
        return self.mad(u, b - a, a)

    def swatch(self, t, lo, hi, method="MIX"):
        n = self.n("ShaderNodeMixRGB")
        n.blend_type = method
        return self.b(n, t, lo, hi)

    def tint(self, a, b):
        return self.v("MULTIPLY", a, b)

    def split(self, p):
        n = self.n("ShaderNodeSeparateXYZ")
        self.b(n, p)
        return tuple(n.outputs)

    def join(self, x, y, z):
        return self.b(self.n("ShaderNodeCombineXYZ"), x, y, z)

    def obj(self):
        return self.n("ShaderNodeTexCoord", "Object · metric module").outputs["Object"]

    def axis(self):
        if self.macro is None:
            # Box projection on the dominant geometric axis. Vertical faces always have +Z as up.
            x, y, z = self.split(self.p)
            nx, ny, nz = self.split(self.v("ABSOLUTE", self.ng))
            vertical = self.m("LESS_THAN", nz, 0.674)
            yz = self.m("GREATER_THAN", nx, ny)
            u = self.mad(self.mul(vertical, yz), self.sub(y, x), x)
            v = self.mad(vertical, self.sub(z, y), y)
            self.macro = self.join(u, v, 0.0)
        return self.macro

    def noise(self, freq, detail=2.0, rough=0.55, p=None, dist=0.0, label=""):
        n = self.n("ShaderNodeTexNoise", label or (f"Noise · {1 / freq:.3f} m"))
        n.noise_dimensions = "3D"
        self.param(
            n,
            Vector=(self.p if p is None else p),
            Scale=freq,
            Detail=detail,
            Roughness=rough,
            Distortion=dist,
        )
        return n.outputs["Fac"]

    def grit(self, freq, p=None):
        n = self.n("ShaderNodeTexVoronoi", f"Mineral aggregate · {1000 / freq:.1f} mm")
        n.voronoi_dimensions = "3D"
        n.feature = "F1"
        self.param(n, Vector=(self.p if p is None else p), Scale=freq, Randomness=1.0)
        return n.outputs["Distance"]

    def color(self, f, colors, mode="EASE"):
        n = self.n("ShaderNodeValToRGB")
        r = n.color_ramp
        r.interpolation = mode
        for k, (t, c) in enumerate(colors):
            el = r.elements[k] if k < 2 else r.elements.new(t)
            el.position = t
            if isinstance(c, (int, float)):
                c = (c, c, c)
            el.color = (*c, 1.0)
        return self.b(n, f)

    def contact(self, d, power=1.0, samples=3):
        ao = self.n("ShaderNodeAmbientOcclusion", f"Contact moisture · {d:.2f} m")
        ao.samples = samples
        ao.only_local = False
        ao.inside = False
        self.param(ao, Distance=d, Normal=self.N)
        val = self.sub(1.0, ao.outputs["AO"])
        return val if power == 1.0 else self.m("POWER", val, power)

    def surface(self, grain, colour, r, limits, h1, h2, **options):
        # Two derivative layers only. No link to the Material Output displacement input.
        normal = self.N
        for name, args in [("1 · meso relief", h1), ("2 · fine texture", h2)]:
            value, strength, distance, width = args
            b = self.n("ShaderNodeBump", f"{name} · {distance * 1000:g} mm")
            self.param(
                b, Normal=normal, Height=value, Strength=strength, Distance=distance, Filter_Width=width
            )
            normal = b.outputs["Normal"]
        fac = self.mad(r, 1.0, 0.0, True)
        value = self.lerp(*limits, fac)
        value.node.label = f"Roughness {limits[0]} – {limits[1]}"
        col = self.scale(colour, grain) if grain is not None else colour
        for q, out in enumerate([col, value, normal]):
            bind(self.g, out, self.out.inputs[q])
        self.g["range"] = list(limits)
        self.g["coords"] = "world metres / object metres"
        arrange(self.g)
        return self.g

    def bricks(self, p, width, height, depth, offset, c1, c2, grout):
        brick = self.n(
            "ShaderNodeTexBrick",
            f"{int(width * 1000)} × {int(height * 1000)} mm · {depth * 1000:g} mm joints",
        )
        brick.offset = offset
        brick.offset_frequency = 2
        brick.squash = 1.0
        self.param(
            brick,
            Vector=p,
            Color1=c1,
            Color2=c2,
            Mortar=grout,
            Scale=1.0,
            Mortar_Size=depth * 0.5,
            Mortar_Smooth=0.27,
            Bias=0.0,
            Brick_Width=width,
            Row_Height=height,
        )
        return brick.outputs["Color"], brick.outputs["Fac"]

    def macrograin(self, kind, metres):
        # Triplanar blends in scene metres; used for optical-scale substrate variation.
        n = self.n("ShaderNodeTexImage", f"{kind} · {metres:.2f} m box")
        n.image = packed_image(next(ASSETS.glob(kind + "_diff*.jpg")))
        n.projection = "BOX"
        n.projection_blend = 0.195
        self.param(n, Vector=self.scale(self.p, 1.0 / metres))
        val = self.b(self.n("ShaderNodeRGBToBW"), n.outputs["Color"])
        avg = {
            "aerial_asphalt_01": 0.137,
            "brushed_concrete": 0.128,
            "concrete_wall_008": 0.242,
            "leafy_grass": 0.259,
        }[kind]
        return self.mad(val, 1.0 / (avg * 2.0), 0.0, True)

    def paving(self, kind):
        plaza = kind == "plaza"
        mosaic = kind == "mosaic"
        if mosaic:
            w, h, mm, shift = 0.076, 0.076, 0.0034, 0.0
        elif plaza:
            w, h, mm, shift = 0.60, 0.60, 0.0074, 0.0
        elif kind == "walk":
            w, h, mm, shift = 0.8, 0.4, 0.0076, 0.5
        elif kind == "limestone":
            w, h, mm, shift = 1.2, 0.60, 0.0068, 0.5
        else:
            w, h, mm, shift = 0.8, 0.4, 0.0068, 0.0
        joints, cuts = self.bricks(
            self.axis(),
            w,
            h,
            mm,
            shift,
            (0.834, 0.881, 0.928),
            (1.183, 1.142, 1.091),
            (0.248, 0.244, 0.237) if not mosaic else (0.52, 0.77, 0.9),
        )
        cloud = self.noise(0.24, 4.1, 0.625, dist=0.18, label="Wear from foot traffic · ca. 4 m")
        fleck = self.grit(102.0)
        a = self.noise(41.5, 3.0, 0.572)
        salt = self.stretch(self.add(self.mul(fleck, 0.38), self.mul(a, 0.62)), 2.6)
        marks = self.macrograin("brushed_concrete", 3.61)
        shade = self.contact(0.94, 1.0, 2)
        damp = self.mul(shade, self.mad(cloud, 0.28, 0.087))
        rough = self.add(
            self.mad(cloud, 2.41, -1.35),
            self.add(self.mul(salt, 0.57), self.add(self.mul(marks, 0.43), self.mul(cuts, 0.32))),
        )
        tint = self.tint(self.base, joints)
        level = self.sub(
            self.add(self.mad(salt, 0.204, 0.664), self.mad(marks, 0.294, self.mul(cloud, 0.174))), damp
        )
        pore = self.add(self.mul(salt, 0.74), self.mul(marks, 0.26))
        groove = self.mad(cuts, -0.884, self.mul(cloud, 0.116))
        return self.surface(
            level, tint, rough, (0.38, 0.72), (groove, 0.219, 0.014, 0.36), (pore, 0.187, 0.0028, 0.55)
        )

    def concrete(self, kind):
        # Cast stone varies in three bands: formwork, rain marks and open pores.
        smooth = kind in ("curb", "soffit")
        roundpost = kind == "column"
        spot = self.noise(0.176, 4.2, 0.58, dist=0.225, label="Subtle rain mottling · 5.7 m")
        sand = self.macrograin("concrete_wall_008", 2.5)
        meal = self.noise(23.0, 3.1, 0.645)
        mineral = self.grit(143.0)
        pits = self.mad(mineral, -6.0, 1.14, True)
        touch = self.contact(1.32, 1.0, 3)
        tide = self.mul(touch, self.mad(spot, 0.224, 0.145))
        if roundpost:
            z = self.split(self.p)[2]
            u = self.m("FRACT", self.mul(z, 0.84))
            seam = self.m("LESS_THAN", u, 0.0047)
            slab = self.mad(seam, -0.165, 1.0)
        else:
            span = (0.96, 0.56) if smooth else (1.82, 0.91) if kind == "soffit" else (2.4, 1.2)
            slab, seam = self.bricks(
                self.axis(), *span, 0.0065, 0.0, (0.951, 0.957, 0.962), (1.059, 1.05, 1.043), 0.476
            )
        texture = self.mad(sand, 0.432, self.mad(spot, 0.292, self.mad(meal, 0.285, 0.489)))
        texture = self.sub(self.sub(texture, tide), self.mul(pits, 0.26))
        chroma = self.swatch(tide, (1.0, 1.0, 1.0), (0.872, 0.811, 0.796))
        col = self.tint(self.tint(self.base, slab), chroma)
        r = self.mad(spot, 2.1, self.mad(sand, 1.22, self.mad(meal, 0.97, -1.637)))
        rough = self.add(r, self.mad(touch, 0.23, self.mul(pits, 0.33)))
        macro = self.mad(seam, -0.75, self.add(self.mul(spot, 0.17), self.mul(sand, 0.15)))
        high = self.sub(self.add(self.mul(meal, 0.61), self.mul(mineral, 0.39)), self.mul(pits, 0.38))
        return self.surface(
            texture, col, rough, (0.62, 0.88), (macro, 0.183, 0.013, 0.32), (high, 0.207, 0.0029, 0.52)
        )

    def facade(self, kind):
        wet = self.noise(0.219, 4.1, 0.56, dist=0.165)
        mineral = self.noise(33.6, 3.15, 0.584)
        fleck = self.grit(106.0)
        satin = self.macrograin("concrete_wall_008", 2.18)
        # Use a shared world grid so neighbouring facade segments stay aligned.
        paint = kind == "stucco"
        if kind == "library":
            u, v, _ = self.split(self.axis())
            u = self.add(u, self.phase)
            uv = self.join(u, self.sub(v, 0.409), 0.0)
            plate, seam = self.bricks(
                uv, 0.8546, 0.893, 0.0065, 0.0, (0.932, 0.949, 0.968), (1.088, 1.061, 1.025), 0.404
            )
        elif paint:
            plate = self.swatch(wet, (0.95, 0.966, 0.982), (1.061, 1.042, 1.02))
            seam = 0.0
        else:
            size = (1.2, 0.6) if kind == "wall" else (0.90, 0.60) if kind == "drywall" else (1.6, 0.8)
            plate, seam = self.bricks(
                self.axis(), *size, 0.007, 0.0, (0.91, 0.936, 0.964), (1.104, 1.085, 1.047), 0.393
            )
        ao = self.contact(1.14, 1.17, 3)
        trace = self.mul(ao, self.mad(wet, 0.114, 0.099))
        col = self.tint(self.base, plate)
        # Fine stone paint, softly mottled in the open. Local contact retains the warm clean finish.
        fine = self.mad(mineral, 0.672, self.mul(fleck, 0.328))
        level = self.mad(fine, 0.143, self.mad(satin, 0.295, self.mad(wet, 0.149, 0.718)))
        level = self.sub(level, trace)
        rough = self.mad(wet, 1.74, self.mad(satin, 1.1, self.mad(fine, 0.884, -1.358)))
        low = self.mad(seam, -0.742, self.mad(wet, 0.17, self.mul(satin, 0.139)))
        return self.surface(
            level,
            col,
            rough,
            (0.58, 0.82) if paint else (0.441, 0.706),
            (low, 0.144, 0.009, 0.32),
            (fine, 0.139, 0.00178, 0.58),
        )

    def fired(self, kind):
        tile = kind == "terra"
        if tile:
            w, h, mm = 0.255, 0.129, 0.007
        else:
            w, h, mm = 0.24, 0.068, 0.0086
        body, cuts = self.bricks(
            self.axis(),
            w,
            h,
            mm,
            0.5,
            (0.835, 0.792, 0.737),
            (1.166, 1.213, 1.196),
            (0.603, 0.802, 0.893) if tile else (0.857, 1.416, 1.572),
        )
        dirt = self.contact(1.04, 1.0, 3)
        sandy = self.noise(44.8, 3.1, 0.603)
        pores = self.grit(102.0)
        wear = self.noise(0.43, 4.2, 0.623, dist=0.22)
        coat = self.add(self.mul(sandy, 0.662), self.mul(pores, 0.338))
        mean = self.mad(wear, 0.283, self.mad(coat, 0.289, 0.715))
        grain = self.sub(mean, self.mul(dirt, 0.25))
        col = self.tint(self.base, body)
        low = self.mad(cuts, -0.8, self.mul(wear, 0.2))
        rough = self.mad(wear, 1.9, self.mad(coat, 1.15, self.mad(cuts, 0.16, -0.967)))
        return self.surface(
            grain, col, rough, (0.65, 0.85), (low, 0.218, 0.0185, 0.36), (coat, 0.212, 0.0024, 0.51)
        )

    def asphalt(self, key):
        paint = key == "mark"
        # Uploaded campuses have no survey-specific kerb masks. Vary wear in world metres.
        track = self.stretch(self.noise(0.318, 4.45, 0.56), 3.25)
        wear = self.mad(track, -0.53, 0.78)
        distance = 0.65
        near = self.mad(distance, -14.0, 1.0, True)
        blacktop = self.macrograin("aerial_asphalt_01", 9.12)
        ages = self.noise(0.211, 4.1, 0.587, dist=0.38)
        quartz = self.grit(52.0)
        grain = self.noise(83.5, 2.45, 0.6)
        sharp = self.mad(quartz, 0.474, self.mul(grain, 0.526))
        chips = self.stretch(sharp, 2.91)
        fill = self.mad(blacktop, 0.309, self.mad(ages, 0.272, self.mad(chips, 0.257, 0.583)))
        touch = self.contact(0.84, 1.15, 2)
        low = self.add(self.mul(blacktop, 0.58), self.mad(near, -0.22, self.mul(ages, 0.2)))
        if not paint:
            mix = self.mad(wear, 0.21, self.mad(track, -0.092, self.mad(near, -0.154, 0.934)))
            fill = self.sub(self.mul(fill, mix), self.mul(touch, 0.198))
            tint = self.swatch(wear, (0.93, 0.966, 1.035), (1.14, 1.04, 0.977))
            col = self.tint(self.base, tint)
            rough = self.mad(
                chips, 0.244, self.mad(ages, 0.39, self.add(self.mad(blacktop, 0.28, -0.394), wear))
            )
            limits = (0.48, 0.82)
        else:
            fleck = self.noise(20.4, 3.7, 0.62)
            lacuna = self.mad(self.add(self.mul(fleck, 0.71), self.mul(chips, 0.29)), -6.50, 2.31, True)
            col = self.swatch(lacuna, self.base, (0.075, 0.08, 0.073))
            fill = self.mul(fill, 0.814)
            low = self.mad(lacuna, -0.59, self.mul(blacktop, 0.29))
            rough = self.mad(fleck, 1.24, self.mad(ages, 1.742, self.mad(chips, 0.714, -1.33)))
            limits = (0.52, 0.756)
        return self.surface(
            fill, col, rough, limits, (low, 0.204, 0.0095, 0.41), (chips, 0.234, 0.00365, 0.43)
        )

    def roof(self, key):
        a, b, c = self.split(self.ng)
        x, y, z = self.split(self.p)
        # Profile ribs run down the roof fall, perpendicular to the ridge.
        ax = self.m("ABSOLUTE", a)
        ay = self.m("ABSOLUTE", b)
        proj = self.mad(self.m("GREATER_THAN", ax, ay), self.sub(y, x), x)
        phase = self.mul(proj, 2.0 * math.pi / 0.314)
        wave = self.mad(self.m("COSINE", phase), 0.5, 0.5)
        cap = self.mad(wave, 4.7, -3.74, True)
        film = self.macrograin("brushed_concrete", 6.14)
        dust = self.noise(0.193, 3.65, 0.574)
        fine = self.noise(39.0, 2.73, 0.55)
        upright = key == "metalroof"
        rubber = key == "membrane"
        if upright:
            tint = self.mad(cap, 0.125, 0.956)
            low = self.mad(wave, 0.27, self.mul(cap, 0.73))
        else:
            tiles, edges = self.bricks(
                self.axis(),
                1.07 if rubber else 0.328,
                4.8 if rubber else 0.365,
                0.011,
                0.0,
                0.886,
                1.096,
                0.473,
            )
            tint = tiles
            low = self.mad(edges, -0.71, self.mul(film, 0.283))
        col = self.tint(self.base, tint)
        grain = self.mad(dust, 0.264, self.mad(fine, 0.12, self.mad(film, 0.245, 0.68)))
        r = self.mad(film, 1.29, self.mad(dust, 1.96, self.mad(fine, 0.54, -1.413)))
        return self.surface(
            grain,
            col,
            r,
            (0.45, 0.65) if upright else (0.52, 0.68) if not rubber else (0.613, 0.841),
            (low, 0.176, 0.021, 0.48),
            (fine, 0.128, 0.00186, 0.5),
        )

    def sport(self):
        bits = self.grit(135.0)
        dust = self.noise(94.0, 3.0, 0.593)
        tracks = self.noise(0.162, 5.2, 0.678, dist=0.32)
        field = self.mad(bits, 0.58, self.mul(dust, 0.42))
        shade = self.mad(field, 0.39, self.mad(tracks, 0.33, 0.647))
        wet = self.mad(tracks, 2.52, self.mad(field, 1.21, -1.348))
        return self.surface(
            shade, self.base, wet, (0.72, 0.88), (tracks, 0.128, 0.008, 0.5), (field, 0.215, 0.00375, 0.5)
        )

    def plants(self, key):
        dry = self.noise(0.133, 4.9, 0.592, dist=0.243, label="Large sward patches · 7.5 m")
        patch = self.noise(0.771, 4.5, 0.556, dist=0.18, label="Mixed grass clumps · 1.3 m")
        flecks = self.macrograin("leafy_grass", 5.85)
        blades = self.v("MULTIPLY", self.p, (1.25, 0.71, 0.264))
        hair = self.noise(91.0, 2.7, 0.618, p=blades, dist=0.345, label="Blade direction")
        tufts = self.noise(13.9, 3.7, 0.627, dist=0.487)
        ao = self.contact(0.96, 1.16, 2)
        tf = self.mad(tufts, 0.42, self.mad(flecks, 0.37, self.mul(hair, 0.21)))
        warm = self.mad(dry, 0.569, self.mad(patch, 0.321, self.mul(tf, 0.11)))
        if key == "soil":
            col = self.swatch(warm, (0.76, 0.755, 0.753), (1.292, 1.213, 1.141))
        else:
            # From cool damp growth to older straw, with only isolated flecks of exposed soil.
            col = self.color(
                warm,
                [
                    (0.0, (0.55, 0.59, 0.53)),
                    (0.352, (0.639, 0.692, 0.64)),
                    (0.455, (0.839, 0.881, 0.85)),
                    (0.553, (1.134, 1.097, 1.021)),
                    (0.655, (1.605, 1.245, 0.898)),
                    (0.746, (1.817, 1.121, 0.82)),
                    (1.0, (1.158, 0.674, 0.498)),
                ],
            )
        albedo = self.tint(self.base, col)
        bits = self.mad(tf, 1.08, 0.469)
        damp = self.mad(ao, -0.365, 1.0)
        tone = self.mul(bits, damp)
        shade = self.mad(flecks, 0.763, self.mad(hair, 0.435, self.mad(warm, 1.596, -0.898)))
        low = self.add(self.mul(patch, 0.325), self.mad(flecks, 0.355, self.mul(tufts, 0.32)))
        fine = self.add(self.mul(hair, 0.715), self.mul(tufts, 0.285))
        return self.surface(
            tone, albedo, shade, (0.78, 0.95), (low, 0.213, 0.041, 0.31), (fine, 0.233, 0.009, 0.51)
        )

    def rock(self):
        dark = self.contact(1.27, 1.0, 2)
        stains = self.noise(0.9, 3.7, 0.614)
        grit = self.grit(71.0)
        grain = self.noise(13.05, 4.0, 0.578)
        high = self.mad(grain, 0.685, self.mul(grit, 0.315))
        tone = self.sub(self.mad(high, 0.53, self.mad(stains, 0.35, 0.553)), self.mul(dark, 0.335))
        rough = self.mad(high, 1.286, self.mad(stains, 1.63, self.mad(dark, -0.156, -0.906)))
        return self.surface(
            tone, self.base, rough, (0.46, 0.79), (grain, 0.205, 0.0172, 0.4), (high, 0.24, 0.005, 0.45)
        )

    def build(self):
        key = self.key
        if key in ("plaza", "walk", "mosaic", "granite", "limestone"):
            return self.paving(key)
        if key in ("cast", "column", "curb", "soffit"):
            return self.concrete(key)
        if key in ("wall", "drywall", "library", "stucco", "clad"):
            return self.facade(key)
        if key in ("terra", "clay"):
            return self.fired(key)
        if key in ("bitumen", "mark", "tarmac"):
            return self.asphalt(key)
        if key in ("metalroof", "membrane", "slate"):
            return self.roof(key)
        if key == "epdm":
            return self.sport()
        if key in ("grass", "soil"):
            return self.plants(key)
        if key == "rock":
            return self.rock()
        raise ValueError(key)


class Tissue(Graph):
    def __init__(self, k):
        super().__init__("生态 / " + k)
        self.key = k
        # Keep architecture node library separate for audit.
        self.g.name = "植物 / " + k
        self.objran = self.n("ShaderNodeObjectInfo", "Planting variation · specimen").outputs["Random"]
        self.island = self.p.node.outputs["Random Per Island"]

    def leaf(self, k):
        flower = k in ("floret", "blossom")
        blade = k == "blade"
        dry = k == "litter"
        node = self.n("ShaderNodeAttribute", "Blade coordinates · organ-local midrib")
        node.attribute_type = "GEOMETRY"
        node.attribute_name = "organ"
        x, y, length = self.split(node.outputs["Vector"])
        actual = self.m("GREATER_THAN", length, 0.001)
        offset = self.m("ABSOLUTE", y)
        mid = self.mad(offset, -21.43, 1.0, True)
        phase = self.mad(self.m("POWER", offset, 1.33), -9.3, self.mul(x, 41.84))
        lateral = self.mad(self.m("COSINE", phase), 6.7, -5.83, True)
        vein = self.mul(self.add(self.mul(lateral, 0.317), self.mul(mid, 0.88)), actual)
        micro = self.noise(346.4, 1.75, 0.586, dist=0.09, label="Cuticle · small veins")
        micro2 = self.noise(98.0, 2.3, 0.571, label="Waxy cuticle · scattered dust")
        across = self.noise(
            1.21 if not blade else 3.14, 2.3, 0.577, label="Canopy variation in natural daylight"
        )
        if flower:
            tint = self.swatch(self.island, (0.856, 0.681, 0.774), (1.16, 1.32, 1.25))
            pink = self.tint(self.base, tint)
            glow = self.mad(x, 0.242, self.mad(self.island, 0.165, -0.086), True)
            col = self.swatch(glow, pink, (0.923, 0.688, 0.651))
            if k == "blossom":
                # At distance the mat should show uneven groups of blossom among green foliage.
                bed = self.noise(0.918, 3.86, 0.62, dist=0.26, label="Phlox · openings between blooms")
                patches = self.mad(bed, 4.718, self.mad(micro2, 1.116, -2.079), True)
                col = self.swatch(self.m("MAXIMUM", patches, actual), (0.051, 0.096, 0.023), col)
            limit = (0.351, 0.51)
        elif dry:
            col = self.swatch(self.island, (0.072, 0.041, 0.014), (0.258, 0.116, 0.024))
            limit = (0.72, 0.91)
        else:
            factor = self.mad(
                self.objran, 0.473, self.mad(self.island, 0.318, self.mad(across, 1.11, -0.449)), True
            )
            warm = self.swatch(factor, (0.662, 0.831, 0.906), (1.293, 1.083, 0.803))
            level = self.mad(self.island, 0.42, self.mad(self.objran, 0.24, self.mad(across, 0.39, 0.525)))
            col = self.scale(self.tint(self.base, warm), level)
            limit = (0.32, 0.52)
            if blade:
                winter = self.mad(self.island, 8.0, -7.38, True)
                col = self.swatch(winter, col, (0.233, 0.214, 0.061))
                col = self.scale(col, self.mad(self.mul(actual, x), 0.673, self.mad(actual, -0.408, 1.0)))
        grain = self.mad(vein, 0.183, self.mad(micro2, 0.174, self.mad(micro, 0.098, 0.852)))
        rough = self.mad(micro2, 1.242, self.mad(self.island, 0.341, self.mad(micro, 1.04, -0.793)))
        relief = self.mad(vein, 0.696, self.mul(micro2, 0.217))
        return self.surface(
            grain, col, rough, limit, (relief, 0.165, 0.00093, 0.45), (micro, 0.095, 0.00045, 0.49)
        )

    def trunk(self):
        at = self.obj()
        wood = self.v("MULTIPLY", at, (1.32, 1.32, 0.145))
        split = self.noise(17.5, 3.66, 0.603, p=wood, dist=0.197, label="Long vertical fissures")
        raw = self.noise(78.0, 2.7, 0.652, p=wood, dist=0.12, label="Short longitudinal fibres")
        salt = self.grit(96.0, wood)
        dark = self.mad(split, 6.21, -2.12, True)
        stains = self.noise(1.54, 3.22, 0.61, p=at, dist=0.164)
        core = self.contact(0.81, 1.1, 2)
        level = self.mad(dark, 0.431, self.mad(stains, 0.583, self.mad(raw, 0.49, 0.141)))
        tone = self.mul(level, self.mad(core, -0.43, 1.0))
        palette = self.swatch(self.objran, (0.887, 0.856, 0.806), (1.066, 1.107, 1.146))
        r = self.mad(raw, 1.49, self.mad(split, -0.873, self.mad(salt, 0.603, -0.074)))
        return self.surface(
            tone,
            self.tint(self.base, palette),
            r,
            (0.68, 0.931),
            (split, 0.237, 0.029, 0.41),
            (raw, 0.221, 0.006, 0.45),
        )

    def earth(self):
        p = self.v("MULTIPLY", self.p, (1.84, 0.71, 1.07))
        loam = self.noise(4.91, 3.4, 0.572, dist=0.23)
        chunks = self.grit(38.4, p)
        grit = self.noise(143.0, 2.82, 0.62, dist=0.38)
        silt = self.grit(172.0)
        damp = self.contact(0.81, 1.0, 4)
        index = self.mad(chunks, 0.341, self.mad(grit, 0.431, self.mul(loam, 0.228)))
        pigment = self.color(
            index,
            [
                (0.0, (0.214, 0.228, 0.211)),
                (0.31, (0.404, 0.421, 0.401)),
                (0.47, (0.884, 0.931, 0.947)),
                (0.567, (1.233, 1.269, 1.178)),
                (0.71, (1.97, 2.1, 1.911)),
                (1.0, (2.46, 2.65, 2.71)),
            ],
        )
        tone = self.mul(self.mad(damp, -0.627, 1.0), self.mad(silt, 0.74, 0.643))
        broken = self.mad(chunks, -0.616, self.mul(loam, 0.39))
        high = self.mad(grit, 0.683, self.mul(silt, 0.317))
        r = self.mad(high, 1.23, self.mad(loam, 1.71, -0.952))
        return self.surface(
            tone,
            self.tint(self.base, pigment),
            r,
            (0.88, 0.98),
            (broken, 0.25, 0.032, 0.42),
            (high, 0.25, 0.0076, 0.47),
        )

    def ground(self, k):
        hedge = k == "hedge"
        scale = 2.37 if hedge else 0.162
        dry = self.noise(scale, 4.4, 0.651, dist=0.317, label="Irregular moss and sward patches")
        tufts = self.noise(1.437 if not hedge else 7.82, 3.66, 0.59, dist=0.27)
        lit = self.macrograin("leafy_grass", 3.89 if not hedge else 1.38)
        fine = self.noise(17.9 if hedge else 27.0, 3.3, 0.658, dist=0.267)
        blade = self.noise(93.0, 2.4, 0.623, p=self.v("MULTIPLY", self.p, (1.18, 0.868, 0.26)), dist=0.381)
        damp = self.contact(0.94, 1.027, 3)
        index = self.mad(dry, 0.471, self.mad(tufts, 0.284, self.mad(lit, 0.136, self.mul(fine, 0.109))))
        hue = self.color(
            index,
            [
                (0.0, (0.249, 0.316, 0.351)),
                (0.32, (0.453, 0.575, 0.606)),
                (0.42, (0.676, 0.789, 0.778)),
                (0.49, (0.962, 0.973, 0.853)),
                (0.565, (1.36, 1.197, 1.015)),
                (0.64, (1.952, 1.38, 1.22)),
                (0.704, (2.18, 1.225, 1.09)),
                (0.79, (1.748, 0.759, 0.746)),
                (1.0, (0.597, 0.263, 0.26)),
            ],
        )
        roots = self.mad(damp, 0.745, self.mad(index, 2.1, -1.518), True)
        col = self.swatch(roots, self.tint(self.base, hue), (0.052, 0.037, 0.012))
        value = self.mad(lit, 0.857, self.mad(fine, 0.92, self.mad(blade, 0.517, -0.131)))
        tone = self.mul(self.m("MAXIMUM", 0.216, value), self.mad(damp, -0.398, 1.0))
        coarse = self.mad(fine, 0.615, self.mad(lit, 0.32, self.mul(tufts, 0.17)))
        micro = self.mad(blade, 0.68, self.mul(fine, 0.32))
        r = self.mad(blade, 0.97, self.mad(fine, 1.431, self.mad(tufts, 0.907, -1.112)))
        return self.surface(
            tone,
            col,
            r,
            (0.324, 0.516) if hedge else (0.78, 0.95),
            (coarse, 0.241, 0.043, 0.34),
            (micro, 0.218, 0.0086, 0.43),
        )

    def make(self):
        k = self.key
        if k in ("sward", "hedge"):
            return self.ground(k)
        if k == "duff":
            return self.earth()
        if k == "bark" or k == "chips":
            return self.trunk()
        if k == "ceramic":
            return self.paving("mosaic")
        if k == "shingle":
            return self.rock()
        return self.leaf(k)
