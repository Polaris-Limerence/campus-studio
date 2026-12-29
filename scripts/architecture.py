"""Parametric envelopes, room walls, stairwells, door hardware and roofs · Polaris_Limerence."""

from __future__ import annotations

import math
import accents
from geometry import Draft, check, furnish
from campus_core import USES, Problem, place
from provenance import BRAND


def front_window(g, wall, center, side, width, rise, base, balcony=False, turn=0):
    """Opening spans the wall itself. Glass is recessed between two real reveals."""
    o = center

    def piece(mat, x, y, z, w, d, h):
        p = place([x, side * y, z], o, turn)
        g.box(mat, *p, w, d, h, a=turn)

    panel = width - 0.042
    wx = min(width - 0.424, max(width * 0.71, 1.46))
    low = 0.839 if not balcony else 0.273
    crown = 0.542
    height = rise - low - crown
    pier = (width - wx) * 0.5
    piece(wall, 0, 0, 0, width, 0.221, low)
    piece(wall, 0, 0, low + height, width, 0.221, crown)
    for s in [-1, 1]:
        piece(wall, s * (width + wx) / 4, 0, low, pier, 0.221, height)
    piece("glass", 0, -0.017, low + 0.025, wx - 0.043, 0.024, height - 0.048)
    for z in [low, low + height * 0.736, low + height - 0.056]:
        piece("frame", 0, 0.012, z, wx + 0.014, 0.095, 0.058)
    for x in [-wx * 0.5 + 0.028, 0.0, wx * 0.5 - 0.028]:
        piece("frame", x, 0.018, low, 0.056, 0.091, height)
        piece("metal", x, 0.066, low + 0.02, 0.024, 0.011, height - 0.05)
    if wx > 3.1:
        for i in [-1, 1]:
            piece("frame", i * wx * 0.249, 0.029, low, 0.038, 0.066, height * 0.736)
    piece("trim", 0, 0.098, low - 0.069, wx + 0.188, 0.29, 0.072)
    piece("reveal", 0, 0.218, low - 0.087, wx + 0.132, 0.026, 0.019)
    piece("trim", 0, 0.047, rise - 0.202, panel, 0.286, 0.148)
    if balcony:
        piece("concrete", 0, 0.529, 0.011, width - 0.048, 0.92, 0.123)
        for x in [(-0.5 + i / 6) * (width - 0.12) for i in range(7)]:
            piece("metal", x, 0.938, 0.109, 0.024, 0.034, 1.04)
        for z in [0.326, 0.704, 1.12]:
            piece("graphite", 0, 0.938, z, width - 0.045, 0.046, 0.038)
        for s in (-1, 1):
            piece("graphite", s * (width - 0.131) / 2, 0.5, 1.12, 0.047, 0.896, 0.04)
            piece("metal", s * (width - 0.131) / 2, 0.16, 0.125, 0.036, 0.037, 1.012)
    if base:
        piece("skirt", 0, 0.048, 0.014, width, 0.176, 0.218)


def door(g, x, y, z, length, S, sign, room, main=False, wall="plaster"):
    """Keep the opening clear, with two pocket leaves parked on the outer faces."""
    opening = min(2.392, length - 0.774) if main else 1.376
    h = 2.459 if main else 2.235
    border = (length - opening) / 2
    if border < 0.09:
        raise Problem(f"{g.label} 门侧没有足够墙体")
    thickness = 0.226 if main else 0.157
    for s in (-1, 1):
        g.box(wall, x + s * (length + opening) / 4, y, z, border, thickness, S)
        g.box("frame" if main else "oak", x + s * (opening / 2 - 0.022), y, z, 0.053, thickness + 0.063, h)
        g.box("reveal", x + s * (opening / 2 + 0.038), y - sign * 0.115, z, 0.021, 0.027, h)
        if not main:
            g.box("skirt", x + s * (length + opening) / 4, y, z, border - 0.03, 0.189, 0.122)
    g.box(wall, x, y, z + h, opening, thickness, S - h)
    g.box("frame" if main else "oak", x, y, z + h - 0.028, opening + 0.083, thickness + 0.074, 0.069)
    if main:
        g.box("metal", x, y - sign * 0.043, z + h + 0.054, opening + 0.19, 0.182, 0.06)
        for s in [-1, 1]:
            g.box("metal", x + s * (opening / 2 + 0.055), y + sign * 0.12, z + 0.1, 0.062, 0.124, h - 0.223)
            g.box("warm", x + s * (length * 0.5 - 0.137), y + sign * 0.153, z + 1.68, 0.122, 0.068, 0.389)
    else:
        # Exposed end of the sliding leaf, face plate, track and arched grip outside the route.
        w = min(0.8, border - 0.038)
        xx = x + (opening / 2 + w * 0.5 + 0.021)
        g.box("oak", xx, y + sign * 0.123, z + 0.031, w, 0.064, h - 0.055)
        g.box("edge", xx, y + sign * 0.164, z + 0.212, w - 0.07, 0.023, 0.591)
        g.box("glass", xx, y + sign * 0.163, z + 1.152, w - 0.13, 0.025, 0.61)
        gx = x + opening / 2 + 0.089
        g.box("graphite", gx, y + sign * 0.164, z + 0.857, 0.044, 0.021, 0.225)
        g.tube("steel", (gx, y + sign * 0.196, z + 0.892), (gx, y + sign * 0.196, z + 1.046), 0.013, 8)
        for dh in [0.9, 1.039]:
            g.box("metal", gx, y + sign * 0.182, z + dh, 0.028, 0.042, 0.017)
        g.box("graphite", x, y - sign * 0.105, z + h + 0.093, 0.553, 0.052, 0.223)
        g.text(room, x, y - sign * 0.134, z + h + 0.202, 0.143, 0.469, 0 if sign == 1 else 180)
    g.network.doors.append([room, round(opening - 0.097, 3), round(h - 0.03, 3)])


def stair(g, b, level):
    S = b["storey"]
    z = level * S
    u = b["layout"]
    d = b["size"][1]
    c = u["corridor"] / 2
    steps = u["steps"]
    t = u["going"]
    h = u["rise"]
    w = u["core"] / 2
    end = c + steps * t
    depth = d * 0.5 - 0.23 - end
    n = g.network
    # Landing spans both flights but the slab at the next storey is left open.
    g.box("floor", 0, end + depth / 2, z + S / 2 - 0.185, 2 * w - 0.131, depth, 0.185, support=True)
    previous = f"L{level + 1}"

    def key(t):
        return f"flight-{level + 1}-{t}"

    def anchor(v, x, y, height):
        nonlocal previous
        now = n.point(key(v), x, y, height, level + 1 if height - z < S * 0.5 else level + 2)
        n.link(previous, now, "stair")
        previous = now

    x0 = w / 2
    anchor("approach", -x0, c - 0.543, z)
    for index in [0, 1]:
        forward = 1 if index == 0 else -1
        x = -x0 * forward
        y = c if index == 0 else end
        z0 = z + index * S * 0.5
        if index == 1:
            anchor("return", x, end + 0.56, z0)
        for j in range(steps):
            cy = y + forward * t * (j + 0.5)
            height = z0 + h * (1 + j)
            g.box("floor", x, cy, height - h - 0.044, w - 0.086, t + 0.001, h + 0.044, support=True)
            for strip in [0.033, 0.057]:
                g.box(
                    "reveal",
                    x,
                    cy - forward * (t * 0.5 - strip),
                    height + 0.0002,
                    w - 0.15,
                    0.011,
                    0.0025,
                    solid=False,
                )
            if j % 2 == 0 or j == steps - 1:
                for side in (-1, 1):
                    px = x + side * (w * 0.5 - 0.121)
                    g.tube("metal", (px, cy, height), (px, cy, height + 0.95), 0.021, 8)
                    g.tube("graphite", (px, cy, height), (px, cy, height + 0.06), 0.036, 8)
            anchor(str(index) + "-" + str(j), x, cy, height)
        for side in (-1, 1):
            px = x + side * (w * 0.5 - 0.121)
            for dz in [0.48, 0.948]:
                g.tube(
                    "metal",
                    (px, y + forward * t * 0.5, z0 + h + dz),
                    (px, y + forward * t * (steps - 0.5), z0 + S * 0.5 + dz),
                    0.031,
                    10,
                )
        if index == 0:
            anchor("landing", x, end + 0.56, z + S * 0.5)
    anchor("exit", x0, c - 0.543, z + S)
    n.link(previous, f"L{level + 2}", "stair")


def room_plan(g, b):
    w, d = b["size"]
    S = b["storey"]
    count = b["levels"]
    u = b["layout"]
    c = u["corridor"] * 0.5
    cw = u["core"]
    half = cw * 0.5
    n = g.network
    main = n.point("entrance", 0, -d * 0.5 - 1.47, 0.0)
    g.box("floor", 0, -d * 0.5 - 0.86, -0.16, min(w - 0.04, 3.5), 1.72, 0.16, support=True)
    g.box("skirt", 0, -d * 0.5 + 0.0595, -0.146, 2.456, 0.119, 0.146, support=True)
    for level in range(count):
        z = level * S
        n.point(f"L{level + 1}", 0, 0, z, level + 1)
    n.link(main, "L1")
    for level in range(count):
        z = level * S
        with g.part(f"{level + 1:02d}F · 楼板"):
            # Exactly one structural plate at each floor, with no filled stairwell.
            if level == 0 or u["compact"]:
                g.box("floor", 0, 0, z - 0.194, w - 0.238, d - 0.238, 0.194, support=True)
            else:
                span = d * 0.5 + c - 0.114
                g.box("floor", 0, c - span / 2, z - 0.194, w - 0.238, span, 0.194, support=True)
                for side in (-1, 1):
                    width = w * 0.5 - half - 0.119
                    g.box(
                        "floor",
                        side * (half + width / 2),
                        (d * 0.5 + c - 0.105) / 2,
                        z - 0.194,
                        width,
                        d * 0.5 - c - 0.105,
                        0.194,
                        support=True,
                    )
        with g.part(f"{level + 1:02d}F · 主入口和交通"):
            if level == 0:
                door(g, 0, -d * 0.5, z, w if u["compact"] else cw, S, -1, "入口", True, "facade")
            if level < count - 1:
                stair(g, b, level)
            if level == count - 1 and count > 1:
                # Railing just behind the upper return, with an open exit from the right flight.
                for x in [-half + 0.081, -half * 0.5, -0.05]:
                    g.tube("metal", (x, c - 0.044, z), (x, c - 0.044, z + 1.08), 0.027, 8)
                for h0 in [0.393, 0.747, 1.088]:
                    g.tube(
                        "graphite",
                        (-half + 0.045, c - 0.044, z + h0),
                        (-0.045, c - 0.044, z + h0),
                        0.031,
                        8,
                    )
        if u["compact"]:
            rid = "101"
            n.rooms[rid] = {
                "node": "L1",
                "label": b["room_names"].get(rid, b["name"]),
                "floor": 1,
                "extent": [-w / 2, -d / 2, w / 2, d / 2],
            }
            if w > 4.9 and d > 6.3:
                with g.part("01F · 陈设"):
                    furnish(g, b, 0, rid, 0, 1, 0.61, d / 2 - 0.16, w - 0.46)
            continue
        lo = half
        rw = u["wing"] / u["rooms"]
        wing = d * 0.5 - c - 0.22
        with g.part(f"{level + 1:02d}F · 走廊和分隔"):
            for s in [-1, 1]:
                for sign in (-1, 1):
                    for j in range(u["rooms"]):
                        x = s * (lo + rw * j)
                        g.box("plaster", x, sign * (c + wing / 2), z, 0.149, wing + 0.176, S - 0.01)
                        g.box("skirt", x, sign * (c + wing / 2), z, 0.186, wing, 0.126)
            for sign in [-1, 1]:
                for j in range(2 * u["rooms"] + 1):
                    if j == u["rooms"]:
                        xx = 0
                    else:
                        xx = (-1 if j < u["rooms"] else 1) * (half + rw * (abs(j - u["rooms"]) - 0.5))
                    if sign == 1:
                        g.box("light", xx, 0, z + S - 0.303, 0.963, 0.208, 0.072)
            if level == 0:
                # A lobby mat is deliberately flush with the entrance slab.
                g.box("rubber", 0, -d * 0.5 + 1.136, z + 0.0006, cw * 0.74, 1.282, 0.004, solid=False)
            g.text(f"{level + 1}F", -half + 0.078, -c - 1.068, z + 1.64, 0.227, 0.454, 90, "frame")
        index = 0
        for direction in (-1, 1):
            prior = f"L{level + 1}"
            for j in range(u["rooms"]):
                x = direction * (half + rw * (j + 0.5))
                junction = n.point(f"J{level}-{direction}-{j}", x, 0, z, level + 1)
                n.link(prior, junction)
                prior = junction
                for sign in (-1, 1):
                    index += 1
                    rid = f"{level + 1}{index:02d}" if u["rooms"] * 4 <= 99 else f"{level + 1}-{index:03d}"
                    center = sign * (c + min(1.12, wing * 0.5))
                    dst = n.point("room-" + rid, x, center, z, level + 1)
                    hallway = n.point("door-" + rid, x, sign * c, z, level + 1)
                    n.link(junction, hallway)
                    n.link(hallway, dst)
                    y0, y1 = sorted([sign * c, sign * (d * 0.5 - 0.214)])
                    label = b["room_names"].get(rid, USES[b["use"]] + " " + rid)
                    n.rooms[rid] = {
                        "node": dst,
                        "label": label,
                        "floor": level + 1,
                        "extent": [x - rw * 0.5, y0, x + rw * 0.5, y1],
                    }
                    with g.part(f"{level + 1:02d}F · 门套和门牌"):
                        door(g, x, sign * c, z, rw, S, sign, rid)
                        if rid in b["room_names"]:
                            pw = min(1.35, (rw - 1.71) / 2)
                            tx = x - (0.827 + pw * 0.5)
                            g.box("frame", tx, sign * (c - 0.108), z + 1.43, pw, 0.044, 0.259)
                            g.text(
                                label,
                                tx,
                                sign * (c - 0.143),
                                z + 1.558,
                                0.158,
                                pw - 0.073,
                                0 if sign > 0 else 180,
                                "sign",
                            )
                    with g.part(f"{level + 1:02d}F · 家具"):
                        furnish(g, b, level, rid, x, sign, c + 0.089, d * 0.5 - 0.194, rw - 0.208)
                        g.box(
                            "light",
                            x,
                            sign * (c + wing * 0.58),
                            z + S - 0.347,
                            min(rw * 0.59, 1.44),
                            0.354,
                            0.092,
                        )
        with g.part(f"{level + 1:02d}F · 侧墙收口"):
            for s in (-1, 1):
                g.box("trim", s * half, -c, z + S - 0.336, 0.208, 0.316, 0.145)


def envelope(g, b):
    w, d = b["size"]
    u = b["layout"]
    S = b["storey"]
    H = S * b["levels"]
    for k in range(b["levels"]):
        with g.part(f"{k + 1:02d}F · 围护和窗扇"):
            z = S * k
            for sign in (-1, 1):
                parts = []
                if u and u["compact"]:
                    if sign == 1:
                        parts.append((0, w))
                elif u:
                    if sign == 1 or k > 0:
                        parts.append((0, u["core"]))
                    parts.extend((s * (w + u["core"]) * 0.25, (w - u["core"]) * 0.5) for s in [-1, 1])
                else:
                    parts = [(0, w)]
                for cx, block in parts:
                    n = max(1, round(block / 3.61))
                    for j in range(n):
                        x = cx + ((j + 0.5) / n - 0.5) * block
                        front_window(
                            g,
                            "facade",
                            (x, sign * d * 0.5, z),
                            sign,
                            block / n,
                            S,
                            k == 0,
                            b["use"] == "dorm" and sign == 1 and k > 0 and abs(x) > 2.3,
                        )
                bays = max(1, round(d / 3.86))
                for j in range(bays):
                    y = ((j + 0.5) / bays - 0.5) * d
                    front_window(g, "facade", (sign * w * 0.5, y, z), -sign, d / bays, S, k == 0, False, 90)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    g.box("trim", sx * (w / 2 - 0.02), sy * (d / 2 - 0.02), z, 0.352, 0.358, S - 0.045)
    with g.part("屋面和设备"):
        g.box("roof", 0, 0, H - 0.208, w + 0.292, d + 0.328, 0.208)
        if b["roof"] == "pitch":
            g.poly(
                "roofred",
                [
                    (-w * 0.5 - 0.4, -d * 0.5 - 0.56, H),
                    (w * 0.5 + 0.4, -d * 0.5 - 0.56, H),
                    (w * 0.5 + 0.4, d * 0.5 + 0.56, H),
                    (-w * 0.5 - 0.4, d * 0.5 + 0.56, H),
                    (-w * 0.5 + 0.53, 0, H + 2.042),
                    (w * 0.5 - 0.53, 0, H + 2.042),
                ],
                [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4), (3, 2, 1, 0)],
            )
            g.beam("dark", (-w * 0.5 + 0.48, 0, H + 2.08), (w * 0.5 - 0.48, 0, H + 2.08), 0.152)
            for k in range(-int(w * 0.5) + 1, int(w * 0.5)):
                for sign in (-1, 1):
                    g.beam("tile", (k, 0, H + 2.054), (k, sign * (d * 0.5 + 0.56), H + 0.019), 0.034)
        else:
            for sign in [-1, 1]:
                g.box("trim", 0, sign * d * 0.5, H, w + 0.204, 0.212, 0.569)
                g.box("metal", 0, sign * d * 0.5, H + 0.563, w + 0.325, 0.289, 0.044)
                g.box("trim", sign * w * 0.5, 0, H, 0.203, d, 0.563)
                g.box("metal", sign * w * 0.5, 0, H + 0.563, 0.278, d, 0.044)
            if w > 6 and d > 5 and not (b["use"] == "sports" and b.get("accents", True)):
                g.box("plaster", 0, d * 0.19, H, 3.36, 2.15, 1.38)
                g.box("roof", 0, d * 0.19, H + 1.38, 3.64, 2.38, 0.145)
                for k in range(0, min(5, max(1, int(w / 9)))):
                    x = -w * 0.5 + 1.417 + 1.829 * k
                    y = -d * 0.26
                    g.box("metal", x, y, H + 0.048, 1.378, 1.053, 0.723)
                    g.tube("reveal", (x, y, H + 0.741), (x, y, H + 0.796), 0.438, 16)
                    for j in range(-3, 4):
                        g.box("steel", x, y + j * 0.1, H + 0.795, 0.82 - abs(j) * 0.06, 0.024, 0.032)
                    g.tube("graphite", (x, y, H + 0.799), (x, y, H + 0.844), 0.081, 10)
    if u:
        with g.part("入口雨棚与校名"):
            over = min(w - 0.18, 4.03)
            bottom = min(S - 0.3, 2.821)
            g.box("graphite", 0, -d / 2 - 0.628, bottom, over, 1.701, 0.134)
            g.box("trim", 0, -d / 2 - 0.652, bottom + 0.114, over + 0.053, 1.754, 0.112)
            for side in [-1, 1]:
                g.box("warm", side * (over / 2 - 0.226), -d / 2 - 0.916, bottom - 0.049, 0.154, 0.72, 0.058)
            z = max(bottom + 0.547, min(H - 0.39, bottom + 0.654))
            span = min(w - 0.39, max(3.682, len(b["name"]) * 0.725))
            g.box("frame", 0, -d / 2 - 0.224, z - 0.291, span, 0.193, 0.585, solid=False)
            g.text(b["name"], 0, -d / 2 - 0.331, z, 0.383, span - 0.293, 0, "sign")
    if b["use"] == "street":
        with g.part("校外 · 店铺雨篷"):
            bays = max(1, round(w / 5.2))
            step = w / bays
            for i in range(bays):
                x = (i - (bays - 1) * 0.5) * step
                m = ["shop", "canopy", "dark"][i % 3]
                g.box(m, x, -d * 0.5 - 0.569, 2.48, step - 0.084, 1.02, 0.137)
                g.box(m, x, -d * 0.5 - 1.057, 2.287, step - 0.074, 0.044, 0.224)
                for j in range(1, 6):
                    g.box(
                        "paper",
                        x + (j / 6 - 0.5) * step,
                        -d * 0.5 - 0.569,
                        2.619,
                        step * 0.065,
                        1.015,
                        0.013,
                    )
                g.box("graphite", x, -d * 0.5 - 0.307, 2.775, step - 0.16, 0.197, 0.585)
                g.text(
                    ["书房", "茶铺", "文具", "花屋", "咖啡"][i % 5],
                    x,
                    -d * 0.5 - 0.41,
                    3.061,
                    0.344,
                    step - 0.63,
                )
                g.box("metal", x, -d / 2 - 0.176, 0.04, 0.138, 0.169, 2.26)
                for s in (-1, 1):
                    g.box("steel", x + s * 0.165, -d * 0.5 - 0.26, 0.824, 0.038, 0.051, 0.476)
                for j in range(1, min(4, b["levels"])):
                    g.box("trim", x + step * 0.28, -d * 0.5 - 0.341, S * j + 0.151, 0.833, 0.553, 0.574)
                    for a in range(6):
                        g.box(
                            "metal",
                            x + step * 0.28,
                            -d * 0.5 - 0.622,
                            S * j + 0.227 + a * 0.064,
                            0.693,
                            0.036,
                            0.027,
                        )


def gateway(g, b):
    w, d = b["size"]
    h = max(b["storey"], 4.28)
    with g.part("门楼"):
        for sign in (-1, 1):
            for j in (0, 1):
                x = sign * (w / 2 - 0.563 - j * min(w * 0.12, 2.422))
                if abs(x) < 1.6:
                    continue
                g.box("facade", x, 0, 0, 0.716, d * 0.81, h)
                g.box("skirt", x, 0, 0, 1.02, d * 0.85, 0.578)
                g.box("trim", x, 0, h - 0.284, 1.061, d * 0.94, 0.288)
        g.box("dark", 0, 0, h, w + 0.642, d + 0.153, 0.937)
        g.box("trim", 0, 0, h + 0.925, w + 1.111, d + 0.576, 0.166)
        g.text(b["name"], 0, -d / 2 - 0.097, h + 0.448, 0.591, w * 0.687, 0, "gold")
        g.text(b["name"], 0, d / 2 + 0.097, h + 0.448, 0.591, w * 0.687, 180, "gold")
        accents.gate(g, b, h)


def field(g, b):
    if accents.track(g, b):
        return
    w, d = b["size"]
    with g.part("田径场"):
        g.box("track", 0, 0, -0.045, w, d, 0.085)
        g.box("lawn", 0, 0, 0.042, w * 0.77, d * 0.67, 0.018)
        g.box("line", 0, 0, 0.06, 0.125, d * 0.652, 0.007)
        for s in (-1, 1):
            g.box("line", s * w * 0.38, 0, 0.06, 0.115, d * 0.659, 0.007)
            g.box("line", 0, s * d * 0.327, 0.06, w * 0.762, 0.119, 0.007)
            for j in (-1, 1):
                g.tube(
                    "line",
                    (s * w * 0.375, j * d * 0.089, 0.064),
                    (s * w * 0.375, j * d * 0.089, 2.346),
                    0.053,
                )
                g.box("line", s * w * 0.292, j * d * 0.157, 0.06, w * 0.17, 0.106, 0.009)
            g.tube("line", (s * w * 0.375, -d * 0.089, 2.346), (s * w * 0.375, d * 0.089, 2.346), 0.053)
            g.box("line", s * w * 0.209, 0, 0.06, 0.105, d * 0.314, 0.009)
        for i in range(48):
            a, b0 = [j * 2 * math.pi / 48 for j in [i, i + 1]]
            r = min(w, d) * 0.107
            g.beam(
                "line",
                (math.cos(a) * r, math.sin(a) * r, 0.067),
                (math.cos(b0) * r, math.sin(b0) * r, 0.067),
                0.096,
                0.008,
            )


def build_geometry(b):
    g = Draft(b["id"])
    if b["use"] == "gate":
        gateway(g, b)
    elif b["use"] == "park":
        field(g, b)
    else:
        if b["layout"]:
            room_plan(g, b)
        envelope(g, b)
        accents.exterior(g, b)
    if b["use"] != "park":
        w, d = b["size"]
        with g.part("署名牌"):
            x = min(w * 0.425, w * 0.5 - 0.484)
            y = -d / 2 - 0.245
            z = 1.486
            if b["use"] == "gate":
                x = 0
                y = -d / 2 - 0.089
                z = max(b["storey"], 4.28) + 0.099
            g.box("graphite", x, y, z - 0.069, 0.955, 0.046, 0.141, solid=False)
            g.text(BRAND, x, y - 0.026, z, 0.076, 0.864, 0, "gold", credit=True)
    n = g.network
    if set(b["room_names"]) - n.rooms.keys():
        raise Problem(b["id"] + " 找不到指定房间号 " + ",".join(set(b["room_names"]) - n.rooms.keys()))
    report = check(g)
    return g, n.pack(report)
