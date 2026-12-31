"""Local survey geometry to streets, custom trees, water and physical credits · Polaris_Limerence."""

from __future__ import annotations

import hashlib
import math
import random
from campus_core import place
from geometry import Draft
from provenance import BRAND


def seeded(tag):
    return random.Random(int.from_bytes(hashlib.sha256(tag.encode()).digest()[:8], "little"))


def crown(g, center, scale, seed, mat):
    """An irregular solid canopy, with one shared top and base per lobe."""
    x, y, z = center
    rx, ry, rz = scale
    g.foliage.append((center, scale, int(mat[-1])))
    n = 9
    pts = [(x, y, z - rz)]
    faces = []
    for layer, (height, r) in enumerate([(-0.67, 0.69), (-0.12, 1.0), (0.49, 0.92), (0.82, 0.54)]):
        for j in range(n):
            a = (j + layer * 0.41) * math.tau / n
            extent = r * seed.uniform(0.876, 1.17)
            pts.append(
                (
                    x + math.cos(a) * extent * rx,
                    y + math.sin(a) * extent * ry,
                    z + rz * (height + seed.uniform(-0.093, 0.09)),
                )
            )
            u = 1 + n * layer + j
            v = 1 + n * layer + (j + 1) % n
            if layer:
                faces.extend([(u - n, v - n, u), (v - n, v, u)])
            else:
                faces.append((0, v, u))
    pts.append((x, y, z + rz))
    for j in range(n):
        faces.append((3 * n + j + 1, 3 * n + (j + 1) % n + 1, len(pts) - 1))
    g.poly(mat, pts, faces)


def tree(g, index, p, rnd):
    x, y, z = p
    h = rnd.uniform(4.3, 7.7)
    g.foliage.append((p, None, index % 5))
    g.tube("trunk", (x, y, z - 0.13), (x, y, z + h * 0.71), h * 0.036, 9, 0.075, solid=False)
    for j in range(6):
        a = math.tau * j / 6 + rnd.uniform(-0.16, 0.18)
        dx, dy = math.cos(a), math.sin(a)
        px, py = x + dx * h * 0.181, y + dy * h * 0.181
        pz = z + h * rnd.uniform(0.495, 0.706)
        g.tube("trunk", (x, y, z + h * 0.3), (px, py, pz), 0.075, 6, 0.033, solid=False)
        g.tube(
            "trunk",
            (x, y, z + 0.41),
            (x + dx * 0.42, y + dy * 0.42, z - 0.03),
            0.111,
            6,
            0.078,
            solid=False,
        )
        color = (index + rnd.choice([0, 0, 0, 1, 3])) % 5
        crown(g, (px, py, pz + 0.11 * h), (0.154 * h, 0.15 * h, 0.203 * h), rnd, f"tree{color}")
    crown(g, (x, y, z + 0.814 * h), (0.236 * h, 0.217 * h, 0.281 * h), rnd, f"tree{index % 5}")


def auto(g, pos, azimuth, rnd):
    def at(x, y, z):
        return place((x, y, z), pos, azimuth)

    def box(mat, x, y, z, w, d, h):
        p = at(x, y, z)
        g.box(mat, *p, w, d, h, azimuth, solid=False)

    paint = f"car{rnd.randrange(4)}"
    box("graphite", 0, 0, 0.164, 3.721, 1.654, 0.16)
    box(paint, 0, 0, 0.324, 4.186, 1.76, 0.482)
    box(paint, -0.18, 0, 0.795, 2.413, 1.59, 0.563)
    box("glass", -0.18, 0, 0.854, 2.445, 1.623, 0.465)
    box(paint, -0.18, 0, 1.321, 2.351, 1.582, 0.089)
    box(paint, -0.168, 0, 0.759, 0.095, 1.644, 0.6)
    for s in (-1, 1):
        box("light", 2.095, 0.63 * s, 0.59, 0.022, 0.39, 0.116)
        box("roofred", -2.095, 0.63 * s, 0.585, 0.022, 0.41, 0.128)
        box(paint, 0.843, 0.88 * s, 0.954, 0.25, 0.208, 0.108)
        for f in (-1, 1):
            g.tube(
                "rubber",
                at(f * 1.39, 0.64 * s, 0.282),
                at(f * 1.39, 0.921 * s, 0.282),
                0.297,
                14,
                solid=False,
            )
            g.tube(
                "metal",
                at(f * 1.39, 0.921 * s, 0.282),
                at(f * 1.39, 0.929 * s, 0.282),
                0.178,
                12,
                solid=False,
            )


def light(g, x, y, z, angle):
    def p(dx, dy, dz):
        return place([dx, dy, dz], [x, y, z], angle)

    g.tube("frame", p(0, 0, -0.13), p(0, 0, 0.321), 0.163, 10, 0.107, solid=False)
    g.tube("steel", p(0, 0, 0.29), p(0, 0, 5.0), 0.081, 9, 0.046, solid=False)
    g.tube("steel", p(0, 0, 4.92), p(0, -0.55, 5.39), 0.049, 8, solid=False)
    g.box("frame", *p(0, -0.75, 5.296), 0.299, 0.73, 0.108, angle, solid=False)
    g.box("warm", *p(0, -0.79, 5.265), 0.245, 0.61, 0.04, angle, solid=False)


def roads(g, lines, rnd, link=False):
    def crosses(point, own):
        x, y = point[:2]
        for index, other in enumerate(lines):
            if index == own:
                continue
            for a, b in zip(other["points"], other["points"][1:]):
                u = b[0] - a[0]
                v = b[1] - a[1]
                d = max(0.0, min(1.0, ((x - a[0]) * u + (y - a[1]) * v) / (u * u + v * v)))
                if math.hypot(x - a[0] - u * d, y - a[1] - v * d) < other["width"] * 0.5 + 1.23:
                    return True
        return False

    for i, line in enumerate(lines):
        path = line["points"]
        w = line["width"]
        walk = line["kind"] == "walk"
        mat = "paving" if walk else "asphalt"
        # Slight grade differences at crossings and round end caps avoid overlap flicker.
        top = (-0.013 if walk else -0.044) + (i % 13) * 0.00027
        with g.part("步道" if walk else "行车道"):
            for j, (p, q) in enumerate(zip(path, path[1:])):
                length = math.dist(p[:2], q[:2])
                angle = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))

                def at(u, v, z):
                    return place([u, v, z + (q[2] - p[2]) * u / length], p, angle)

                def strip(color, v, width, bottom, h, a=0, b=length):
                    if b - a < 0.01:
                        return
                    rim = [
                        (a, v - width * 0.5),
                        (b, v - width * 0.5),
                        (b, v + width * 0.5),
                        (a, v + width * 0.5),
                    ]
                    points = [at(u, d, z) for z in [bottom, bottom + h] for u, d in rim]
                    g.poly(
                        color,
                        points,
                        [
                            (3, 2, 1, 0),
                            (4, 5, 6, 7),
                            (0, 1, 5, 4),
                            (1, 2, 6, 5),
                            (2, 3, 7, 6),
                            (3, 0, 4, 7),
                        ],
                    )

                strip(mat, 0, w, top - 0.186, 0.186)
                if j:
                    g.tube(mat, at(0, 0, top - 0.174), at(0, 0, top - 0.0009), w * 0.5, 28, solid=False)
                if walk:
                    for s in [-1, 1]:
                        strip("curb", s * (w * 0.5 - 0.075), 0.15, top - 0.058, 0.059)
                    continue
                if w >= 5.25:
                    for u in range(3, int(length - 1), 6):
                        strip("paint", 0, 0.115, top + 0.005, 0.009, u, min(u + 2.83, length))
                    for s in [-1, 1]:
                        strip("line", s * (w * 0.5 - 0.26), 0.093, top + 0.006, 0.007, 1, length - 1)
                    for u in range(11, int(length - 3), 24):
                        s = (-1, 1)[(u // 24 + j) % 2]
                        pole = at(u, s * (w * 0.5 + 0.53), top)
                        if not crosses(pole, i):
                            light(g, *pole, angle + 180 * (s < 0))
                    if w >= 7.2:
                        for u in range(19, int(length - 7), 58):
                            s = rnd.choice([-1, 1])
                            if (not link and rnd.random() < 0.39) or abs(q[2] - p[2]) > 0.008:
                                continue
                            auto(g, at(u, s * w * 0.274, top + 0.004), angle + 180 * (s > 0), rnd)
                    if length > 38:
                        for u in (4.0, length - 4.0):
                            for d in range(-int(w * 0.58), int(w * 0.58) + 1):
                                strip("line", d * 0.737, 0.367, top + 0.016, 0.006, u, u + 2.18)
                if link:
                    strip("lawn", 0, w + 14, top - 0.61, 0.546)
                    for s in [-1, 1]:
                        strip("paving", s * (w * 0.5 + 1.365), 2.73, top - 0.239, 0.346)
                        strip("curb", s * (w * 0.5 + 0.097), 0.194, top - 0.044, 0.163)
                        for u in range(9, int(length - 3), 14):
                            tree(g, i + u, at(u, s * (w * 0.5 + 4.1), 0), rnd)


def site_mesh(site):
    g = Draft(site["id"])
    x0, y0, x1, y1 = site["extent"]
    z = site["offset"][2]
    rnd = seeded(site["id"])
    with g.part("场地基座"):
        g.box("lawn", (x0 + x1) / 2, (y0 + y1) / 2, z - 0.642, x1 - x0, y1 - y0, 0.566, solid=False)
        for b in site["buildings"]:
            # Raise a plinth when the footprint has a separately surveyed positive elevation.
            delta = b["center"][2] - z
            if delta > 0.01:
                g.box(
                    "skirt", *b["center"][:2], z - 0.084, *b["size"], delta + 0.072, b["angle"], solid=False
                )
    roads(g, site["roads"], rnd)
    with g.part("水域与驳岸"):
        for path in site["water"]:
            edge = [(x, y, v - 0.053) for x, y, v in path]
            if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(edge, edge[1:] + edge[:1])) < 0:
                edge.reverse()
            g.poly("water", edge, [tuple(range(len(edge)))])
            for p, q in zip(edge, edge[1:] + edge[:1]):
                g.beam("shore", p, q, 0.262, 0.162, solid=False)
    with g.part("乔木"):
        for k, p in enumerate(site["trees"]):
            tree(g, k, p, rnd)
    with g.part("总图署名"):
        x, y = x0 + 3.73, y0 + 1.89
        g.box("frame", x, y, z - 0.136, 4, 0.211, 0.77, solid=False)
        g.box("dark", x, y - 0.097, z + 0.044, 3.91, 0.058, 0.543, solid=False)
        g.text(BRAND, x, y - 0.134, z + 0.313, 0.305, 3.62, mat="gold", credit=True)
    return g


def link_mesh(plan):
    g = Draft("LINK")
    roads(g, plan["links"], seeded("campus-link"), True)
    return g
