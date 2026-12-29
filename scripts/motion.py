"""Camera paths shared by Blender filming and the CPU-only previsualiser · Polaris_Limerence."""

from __future__ import annotations

from bisect import bisect_right
import math

from provenance import Problem


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def delta(a, b):
    return tuple(x - y for x, y in zip(a, b))


def times(a, n):
    return tuple(x * n for x in a)


def lerp(a, b, t):
    if isinstance(a, (float, int)):
        return a + (b - a) * t
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def unit(a):
    n = math.hypot(*a)
    return times(a, 1.0 / n) if n > 0.000001 else (0.0, 1.0, 0.0)


def ease(t):
    return t * t * (3.0 - 2.0 * t)


def between(values, t):
    if len(values) == 1:
        return values[0]
    x = min(1.0, max(0.0, t)) * (len(values) - 1)
    i = min(len(values) - 2, int(x))
    return lerp(values[i], values[i + 1], x - i)


def polyline(points):
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))

    def lookup(fraction):
        if len(points) == 1 or lengths[-1] < 0.00001:
            return points[0]
        u = max(0.0, min(lengths[-1], fraction * lengths[-1]))
        i = min(len(points) - 2, bisect_right(lengths, u) - 1)
        p = (u - lengths[i]) / max(1e-7, lengths[i + 1] - lengths[i])
        return lerp(points[i], points[i + 1], p)

    return lookup, lengths[-1]


def soften(path, t, radius):
    out = (0.0, 0.0, 0.0)
    for q, w in [(-1.0, 0.1), (-0.5, 0.2), (0.0, 0.4), (0.5, 0.2), (1.0, 0.1)]:
        out = add(out, times(path(t + radius * q), w))
    return out


def path_motion(cut):
    keys = cut["poses"]
    eyes = [p["eye"] for p in keys]
    looks = [p["look"] for p in keys]
    lenses = [p["lens"] for p in keys]
    ortho = [p["ortho_scale"] for p in keys]

    def at(t):
        u = ease(t)
        eye = between(eyes, u)
        look = between(looks, u)
        if len(keys) == 1:
            eye = lerp(eye, look, cut["drift"] * (u - 0.5))
        return eye, look, between(lenses, u), between(ortho, u) if keys[0]["ortho"] else None

    return at


def walk_motion(cut):
    pts = cut["points"]
    path, length = polyline(pts)
    if length < 0.2:
        raise Problem("所选房间的行走路线太短")

    def at(t):
        u = 0.68 * t + 0.32 * ease(t)
        eye = path(u)
        # Smooth the gaze, keeping the eye exactly on the collision-checked polyline.
        a = soften(path, u - 0.44 / length, 0.407 / length)
        b = soften(path, u + 1.13 / length, 0.52 / length)
        v = unit(delta(b, a) if math.dist(a, b) > 0.001 else delta(pts[-1], pts[-2]))
        return eye, add(eye, (v[0], v[1], v[2] * 0.48 - 0.075)), cut["lens"], None

    return at


def flight_motion(cut, index):
    pts = [tuple(index.anchor(k, cut["model"])) for k in cut["anchors"]]
    path, length = polyline(pts)
    spread = min(0.131, 21.0 / max(1.0, length))

    def at(t):
        u = 0.715 * t + 0.285 * ease(t)
        p = soften(path, u, spread * 0.467)
        ahead = soften(path, u + spread, spread)
        behind = soften(path, u - spread, spread)
        v = unit((ahead[0] - behind[0], ahead[1] - behind[1], 0.0))
        height = between(cut["heights"], u)
        back = cut["distance"] or max(18.0, height * 0.94)
        eye = add(p, (-v[0] * back, -v[1] * back, height))
        return eye, add(p, (0.0, 0.0, min(9.0, height * 0.116))), cut["lens"], None

    return at


def tour_motion(cut, index, aspect, avoid=None):
    obj = cut.get("building")
    if "center" in cut:
        base = cut["center"]
        dims = cut["dimensions"]
        angle = 0.0
    elif obj:
        base = obj["center"]
        if cut["target"] in index.objects and math.dist(base, index.anchor(cut["target"])) > 0.11:
            raise Problem(cut["target"] + " 与项目坐标不符，请选相同版本的模型或修正机位。")
        h = obj["levels"] * obj["storey"]
        if obj["use"] == "park":
            h = 1.0
        if obj["use"] == "gate":
            h = max(5.32, h + 1.0)
        dims = (*obj["size"], h)
        angle = math.radians(obj["angle"])
    else:
        base, dims, angle = index.box(cut["target"])
    angle += math.radians(cut.get("angle", 0))
    w, d, h = dims
    role = cut["type"]
    lens = cut["lens"]
    span = max(w, d, h * 0.9)
    radius = cut.get(
        "distance",
        max(w * 1.19, h * max(1.0, aspect) * 1.26, d * 1.02) * lens / 28 * max(1.0, 1.0 / aspect) + d * 0.3,
    )
    aim_height = h * 0.48
    if obj and obj["use"] == "park":
        aim_height = 0.23
    if obj and obj["use"] == "gate":
        aim_height = h * 0.704
    look = add(base, (0.0, 0.0, aim_height))

    def position(t, scale, lift):
        u = ease(t)
        a = angle
        r = radius
        high = cut.get("height", h + span * 0.48)
        if role == "orbit":
            a += math.radians(cut.get("sweep", 66.0)) * (u - 0.5)
            r *= 1.02 + 0.119 * math.sin(math.pi * u)
            high += span * 0.17 * (0.5 - u)
        elif role == "push":
            r *= 1.06 - 0.57 * u
            high = cut.get("height", h * 0.84 + 1.1) + (1.0 - u) * span * 0.184
        elif role == "fly":
            a += math.radians(cut.get("sweep", 54.0)) * (u - 0.5)
            high += span * (0.214 + 0.091 * u)
            r *= 1.18 - 0.368 * u
        elif role == "reveal":
            high = h * 0.658 + (high - h * 0.658) * u
            a += math.radians(cut.get("sweep", 18.0)) * (u - 0.58)
            r *= 0.781 + 0.285 * u
        return add(base, (math.sin(a) * r * scale, -math.cos(a) * r * scale, high + lift * span))

    scale = 1.0
    lift = 0.0
    if avoid and not any(k in cut for k in ("height", "distance")):
        scale, lift = avoid(cut, index, position, look, angle, w, span)

    def at(t):
        return position(t, scale, lift), look, max(8.0, lens * scale), None

    return at


def motion(cut, index, aspect, avoid=None):
    if cut["type"] == "walk":
        return walk_motion(cut)
    if cut["type"] == "path":
        return path_motion(cut)
    if cut["type"] == "flight":
        return flight_motion(cut, index)
    return tour_motion(cut, index, aspect, avoid)
