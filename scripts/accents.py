"""Optional use-specific exterior details in metres · Polaris_Limerence.
These typological elements are inferences. Set accents=false for a surveyed replacement.
"""

from __future__ import annotations

import math


def portal(g, b):
    """Alternate pilasters and sheltered pedestrian bays, keeping the central door clear."""
    w, d = b["size"]
    s = b["storey"]
    h = s * b["levels"]
    face = -d * 0.5
    bays = max(1, round((w - 3.68) / 7.22))
    for side in (-1, 1):
        for j in range(bays + 1):
            x = side * (1.84 + ((w - 3.68) * 0.5 - 0.15) * j / bays)
            g.box("stone", x, face - 0.218, 0.0, 0.385, 0.398, h)
            g.box("trim", x, face - 0.422, 0.32, 0.183, 0.027, h - 0.425)
            g.box("skirt", x, face - 0.241, -0.027, 0.523, 0.468, 0.395)
            g.box("trim", x, face - 0.242, h - 0.481, 0.487, 0.464, 0.218)
            if j and j < bays:
                for i in range(1, b["levels"]):
                    g.box("metal", x, face - 0.448, i * s + 0.07, 0.126, 0.062, 0.261)
        g.box("frame", side * 1.929, face - 0.472, 0, 0.585, 0.222, h)
        g.box("gold", side * 1.933, face - 0.598, 0.05, 0.063, 0.031, h - 0.05)
    g.box("trim", 0, face - 0.347, h - 0.231, w + 0.609, 0.893, 0.196)
    g.box("dark", 0, face - 0.365, h - 0.269, w + 0.356, 0.783, 0.052)
    g.box("trim", 0, face - 0.472, h - 0.07, 5.47, 0.666, 0.831)
    g.box("frame", 0, face - 0.813, h + 0.038, 5.02, 0.045, 0.511)
    g.text(b["name"], 0, face - 0.851, h + 0.282, 0.347, 4.69, mat="gold")
    for i in (-1, 1):
        for j in (-1, 1):
            g.box("light", i * 2.334 + j * 0.052, face - 0.818, h + 0.124, 0.033, 0.059, 0.31)


def screens(g, b):
    w, d = b["size"]
    story = b["storey"]
    height = b["levels"] * story
    for s in (-1, 1):
        g.box("frame", s * (w / 2 - 0.27), -d / 2 - 0.249, 0.07, 0.396, 0.315, height - 0.045)
        for j in (-1, 1):
            g.box(
                "steel", s * (w / 2 - 0.27) + j * 0.13, -d / 2 - 0.425, 0.184, 0.046, 0.052, height - 0.24
            )
    for level in range(b["levels"]):
        z = story * (level + 1)
        for side in (-1, 1):
            width = (w - 4.37) * 0.5
            x = side * (w + 4.18) * 0.25
            for k in range(3):
                g.box("steel", x, -d / 2 - 0.299 - k * 0.162, z - 0.476 + k * 0.063, width, 0.142, 0.049)
            n = max(2, round(width / 2.39))
            for j in range(n):
                g.box(
                    "frame",
                    x + width * ((j + 0.5) / n - 0.5),
                    -d / 2 - 0.438,
                    z - 0.496,
                    0.058,
                    0.724,
                    0.075,
                )
    if b["use"] == "lab" and b["roof"] == "flat":
        for j in range(min(4, max(1, int(w / 9.6)))):
            x = 2.772 + j * 1.204
            y = d * 0.264
            g.box("frame", x, y, height, 0.869, 0.843, 0.273)
            g.tube("steel", (x, y, height + 0.218), (x, y, height + 1.62), 0.244, 16, 0.191)
            g.tube("metal", (x, y, height + 1.611), (x, y, height + 1.833), 0.284, 16, 0.207)
            g.tube("graphite", (x, y, height + 1.833), (x, y, height + 1.868), 0.168, 16)
            for z in [0.48, 0.84, 1.54]:
                g.tube("graphite", (x, y, height + z), (x, y, height + z + 0.028), 0.246, 16)
    if b["use"] == "teaching":
        # A fixed, unbranded clock and a flag-free entrance mast.
        z = height + 0.53
        g.box("facade", 0, -d / 2 - 0.062, height - 0.369, 3.22, 0.397, 1.931)
        g.box("trim", 0, -d / 2 - 0.053, height + 1.509, 3.62, 0.798, 0.142)

        def pt(x, a, bias=-0.336):
            return (x, -d / 2 + bias, z + a)

        g.tube("frame", pt(0, 0, -0.25), pt(0, 0), 0.837, 48)
        g.tube("paper", pt(0, 0), pt(0, 0, -0.358), 0.748, 48)
        for i in range(12):
            a = i * math.pi / 6
            g.beam(
                "ink",
                pt(0.581 * math.sin(a), 0.581 * math.cos(a), -0.374),
                pt(0.697 * math.sin(a), 0.697 * math.cos(a), -0.374),
                0.041,
                0.026,
            )
        g.beam("ink", pt(0, 0, -0.396), pt(-0.32, 0.21, -0.396), 0.065)
        g.beam("ink", pt(0, 0, -0.427), pt(0.484, 0.294, -0.427), 0.037)
        g.tube("canopy", pt(0, 0, -0.419), pt(0, 0, -0.47), 0.067, 12)


def dormitory(g, b):
    w, d = b["size"]
    s = b["storey"]
    h = s * b["levels"]
    for side in [-1, 1]:
        x = side * (w / 2 - 0.496)
        for y in (-d / 2 - 0.297, d / 2 + 0.959):
            g.tube("metal", (x, y, 0.108), (x, y, h + 0.073), 0.077, 10)
            for j in range(b["levels"]):
                g.tube("frame", (x, y, j * s + 0.28), (x, y, j * s + 0.342), 0.089, 10)
        for j in range(1, b["levels"]):
            z = s * j
            for x in [side * (w * 0.5 - 1.44), side * 3.12]:
                g.box("trim", x, -d / 2 - 0.367, z + 0.103, 0.842, 0.471, 0.536)
                g.tube("frame", (x, -d / 2 - 0.61, z + 0.384), (x, -d / 2 - 0.638, z + 0.384), 0.197, 18)
                for r in range(-2, 3):
                    g.box("steel", x + r * 0.069, -d / 2 - 0.646, z + 0.198, 0.012, 0.018, 0.364)
    for side in (-1, 1):
        g.box("slate", side * (w / 2 + 0.173), 0, 0.227, 0.179, 2.11, 2.474)
        for z in [0.292, 1.107, 1.901]:
            for j in range(-2, 3):
                g.box("frame", side * (w / 2 + 0.266), j * 0.411, z, 0.105, 0.044, 0.721)


def gathering(g, b):
    w, d = b["size"]
    s = b["storey"]
    h = s * b["levels"]
    front = -d * 0.5
    for side in (-1, 1):
        x = side * (w * 0.25 + 1.06)
        span = w * 0.5 - 2.24
        if b["use"] == "canteen":
            z = min(2.69, s - 0.27)
            g.box("canopy", x, front - 0.715, z, span, 1.31, 0.117)
            g.box("canopy", x, front - 1.34, z - 0.202, span, 0.086, 0.273)
            n = max(4, int(span / 0.59))
            for i in range(n):
                px = x + span * ((i + 0.5) / n - 0.5)
                g.box("paper", px, front - 0.715, z + 0.114, span / n * 0.37, 1.32, 0.022)
                g.box("paper", px, front - 1.389, z - 0.183, span / n * 0.37, 0.019, 0.213)
            for offset in (-1, 1):
                g.box(
                    "frame", x + offset * (span * 0.5 - 0.23), front - 1.119, -0.04, 0.088, 0.087, z + 0.05
                )
        else:
            count = max(4, round(span / 1.44))
            for i in range(count):
                px = x + span * ((i + 0.5) / count - 0.5)
                g.box("trim", px, front - 0.467, 0.173, 0.197, 0.527, h - 0.108)
                g.box("metal", px - 0.032, front - 0.742, 0.317, 0.08, 0.033, h - 0.344)
                g.box("dark", px, front - 0.47, -0.055, 0.253, 0.59, 0.268)
            g.box("slate", x, front - 0.516, h - 0.563, span + 0.273, 0.952, 0.653)
            g.box("metal", x, front - 0.976, h - 0.597, span + 0.318, 0.122, 0.082)
    if b["use"] == "sports" and b["roof"] == "flat":
        for j in range(3):
            y = (j - 1) * d * 0.211
            g.box("frame", 0, y, h, w * 0.69, 0.93, 0.287)
            g.box("glass", 0, y, h + 0.284, w * 0.688, 0.9, 0.041)
            for i in range(-int(w * 0.15), int(w * 0.15) + 1):
                g.box("metal", i * 2.0, y, h + 0.301, 0.09, 0.961, 0.086)


def exterior(g, b):
    w, d = b["size"]
    if min(w, d) < 6.6 or w < 11.8 or not b.get("accents", True):
        return
    use = b["use"]
    with g.part("外观 · 特色细节"):
        if use == "library":
            portal(g, b)
        if use in ("teaching", "office", "lab"):
            screens(g, b)
        if use == "dorm":
            dormitory(g, b)
        if use in ("canteen", "hall", "sports"):
            gathering(g, b)


def gate(g, b, h):
    if not b.get("accents", True):
        return
    w, d = b["size"]
    for i in (-1, 1):
        g.box("metal", 0, i * (d * 0.5 + 0.074), h + 0.863, w + 0.484, 0.075, 0.048)
    for side in (-1, 1):
        for y in (-1, 1):
            for j in (0, 1):
                x = side * (w / 2 - 0.563 - j * min(w * 0.12, 2.422))
                if abs(x) < 1.6:
                    continue
                g.box("skirt", x, y * (d * 0.405 + 0.045), 0.493, 0.59, 0.121, h - 0.788)
                for dx in [-1, 1]:
                    g.box("gold", x + dx * 0.224, y * (d * 0.405 + 0.114), 0.67, 0.027, 0.032, h - 1.14)
                g.box("dark", x, y * (d * 0.405 + 0.12), h - 1.329, 0.21, 0.112, 0.74)
                g.box("warm", x, y * (d * 0.405 + 0.181), h - 1.257, 0.153, 0.033, 0.592)
        for j in range(1, 9):
            x = side * (w * 0.5 - 0.161 - j * min(0.188, w * 0.017))
            g.box("metal", x, 0, h - 0.094, 0.088, d + 0.175, 0.091)
            g.box("gold", x, -d * 0.5 - 0.097, h + 0.169, 0.052, 0.062, 0.588)
    if w >= 10:
        for side in [-1, 1]:
            for j in range(max(1, round(w / 9))):
                x = side * (1.86 + j * 1.42)
                y = d * 0.278
                g.tube("frame", (x, y, -0.09), (x, y, 0.818), 0.107, 12)
                g.tube("warm", (x, y, 0.569), (x, y, 0.672), 0.114, 12)
                g.tube("metal", (x, y, 0.802), (x, y, 0.869), 0.113, 12, 0.083)


def track(g, b):
    """Stadium-shaped lane markings, a clear infield and two functional goal frames."""
    w, d = b["size"]
    if w < d * 0.99 or min(w, d) < 9.0 or not b.get("accents", True):
        return False
    radius = d * 0.476
    half = max(0.035, w * 0.484 - radius)
    count = 6 if d >= 32 else 4
    width = min(1.22, d * 0.137 / count)
    inner = radius - count * width

    def ring(r, z):
        pts = []
        for sign in [1, -1]:
            for j in range(33):
                a = (j / 32 - 0.5) * math.pi
                pts.append((sign * (half + r * math.cos(a)), sign * r * math.sin(a), z))
        return pts

    def ribbon(outer, inner, z, mat):
        pts = ring(outer, z) + ring(inner, z)
        n = len(pts) // 2
        g.poly(mat, pts, [(j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n)])

    with g.part("田径场 · 跑道"):
        g.box("lawn", 0, 0, -0.12, w, d, 0.151)
        ribbon(radius, inner, 0.058, "track")
        for i in range(count + 1):
            r = radius - width * i
            ribbon(r + 0.033, r - 0.033, 0.073, "line")
            if i < count:
                x = half - 0.226 - i * 0.416
                g.box("line", x, -r + width / 2, 0.086, 0.097, width, 0.009)
        fw = (half + inner * 0.678) * 2
        fd = inner * 1.332
        for s in (-1, 1):
            g.box("line", s * fw * 0.5, 0, 0.049, 0.103, fd + 0.094, 0.033)
            g.box("line", 0, s * fd * 0.5, 0.049, fw, 0.095, 0.03)
            g.box("line", s * fw * 0.315, 0, 0.049, 0.08, fd * 0.563, 0.029)
            post = fw * 0.494 * s
            height = min(2.44, fd * 0.198)
            for side in [-1, 1]:
                g.box("line", s * fw * 0.409, side * fd * 0.281, 0.049, fw * 0.187, 0.083, 0.031)
                g.tube(
                    "line", (post, side * fd * 0.148, 0.037), (post, side * fd * 0.148, height), 0.051, 10
                )
                g.beam(
                    "metal",
                    (post, side * fd * 0.148, height),
                    (post + s * fw * 0.042, side * fd * 0.148, 0.048),
                    0.033,
                )
            g.tube("line", (post, -fd * 0.148, height), (post, fd * 0.148, height), 0.052, 10)
        g.box("line", 0, 0, 0.05, 0.087, fd, 0.031)
        r = fd * 0.172
        for i in range(52):
            a, b0 = [j * math.tau / 52 for j in [i, i + 1]]
            g.beam(
                "line",
                (math.cos(a) * r, math.sin(a) * r, 0.088),
                (math.cos(b0) * r, math.sin(b0) * r, 0.088),
                0.093,
                0.013,
            )
    return True
