"""Metric building kit and circulation checks · Polaris_Limerence.
All coordinates here are building-local. Box positions use the centre in x/y and bottom in z.
The same geometry drives Blender and the accessibility report.
"""

from __future__ import annotations

from collections import defaultdict, deque
from contextlib import contextmanager
import math
from campus_core import Problem, rotate

RADIUS = 0.28
HEAD = 1.90
MAX_STEP = 0.182
MIN_DOOR = 1.20


class Draft:
    def __init__(self, label):
        self.label = label
        self.parts = defaultdict(list)
        self.layer = "外观"
        self.index = defaultdict(list)
        self.solid = []
        self.vertices = 0
        self.labels = []
        self.furniture = defaultdict(int)
        self.foliage = []
        self.network = Network()

    @contextmanager
    def part(self, name):
        before = self.layer
        self.layer = name
        try:
            yield self
        finally:
            self.layer = before

    def obstacle(self, x, y, z, w, d, h, a, name, support):
        if w < 0.0001 or d < 0.0001 or h < 0.0001:
            raise Problem(f"{self.label} 的 {name} 有无效尺寸 {(w, d, h)}")
        q = (x, y, z, w * 0.5, d * 0.5, z + h, a, name, support)
        i = len(self.solid)
        self.solid.append(q)
        cs = abs(math.cos(math.radians(a)))
        sn = abs(math.sin(math.radians(a)))
        dx = (cs * w + sn * d) / 2 + RADIUS + 0.01
        dy = (cs * d + sn * w) / 2 + RADIUS + 0.01
        for ix in range(math.floor((x - dx) / 3), math.floor((x + dx) / 3) + 1):
            for iy in range(math.floor((y - dy) / 3), math.floor((y + dy) / 3) + 1):
                self.index[ix, iy].append(i)

    def box(self, m, x, y, z, w, d, h, a=0, *, solid=True, support=False):
        if not all(math.isfinite(v) for v in (x, y, z, w, d, h, a)) or min(w, d, h) <= 0.00001:
            raise Problem(f"{self.label} 的 {self.layer}/{m} 有无效构件尺寸 {(w, d, h)}")
        self.parts[self.layer].append(("box", m, (x, y, z, w, d, h, a)))
        if solid:
            self.obstacle(x, y, z, w, d, h, a, self.layer + "/" + m, support)

    def beam(self, m, a, b, width, height=None, solid=True):
        x, y, z = a
        u, v, r = b
        half = width / 2
        if math.dist(a, b) < 0.001:
            return
        self.parts[self.layer].append(("beam", m, (a, b, width, height or width)))
        if solid:
            self.obstacle(
                (x + u) / 2,
                (y + v) / 2,
                min(z, r) - half,
                math.hypot(u - x, v - y) + width,
                width,
                abs(z - r) + width,
                math.degrees(math.atan2(v - y, u - x)),
                self.layer + "/杆件",
                False,
            )

    def tube(self, m, a, b, r, sides=10, end=None, solid=True):
        if math.dist(a, b) < 0.0001 or r <= 0:
            return
        self.parts[self.layer].append(("tube", m, (a, b, r, sides, end if end is not None else r)))
        if solid:
            x, y, z = a
            u, v, w = b
            t = max(r, end or r)
            self.obstacle(
                (x + u) / 2,
                (y + v) / 2,
                min(z, w) - t,
                math.hypot(x - u, y - v) + 2 * t,
                2 * t,
                abs(w - z) + 2 * t,
                math.degrees(math.atan2(v - y, u - x)),
                self.layer + "/圆管",
                False,
            )

    def poly(self, m, points, faces):
        self.parts[self.layer].append(("poly", m, (points, faces)))

    def text(self, title, x, y, z, height, width, angle=0, mat="sign", *, credit=False):
        self.labels.append((self.layer, title, x, y, z, height, width, angle, mat, credit))

    def __len__(self):
        return sum(len(v) for v in self.parts.values())


class Network:
    def __init__(self):
        self.nodes = {}
        self.edges = []
        self.neighbors = defaultdict(list)
        self.rooms = {}
        self.anchors = []
        self.doors = []

    def point(self, key, x, y, z, level=1):
        if key in self.nodes and math.dist(self.nodes[key][:3], [x, y, z]) > 0.001:
            raise Problem("路径节点冲突 " + key)
        self.nodes[key] = [x, y, z, level]
        return key

    def link(self, i, j, kind="level"):
        if i == j:
            return
        if j in self.neighbors[i]:
            return
        self.edges.append((i, j, kind))
        self.neighbors[i].append(j)
        self.neighbors[j].append(i)

    def paths(self):
        visited = {"entrance": None}
        todo = deque(["entrance"])
        while todo:
            here = todo.popleft()
            for q in self.neighbors[here]:
                if q not in visited:
                    visited[q] = here
                    todo.append(q)
        return visited

    def pack(self, metrics):
        return {
            "rooms": self.rooms,
            "nodes": self.nodes,
            "edges": self.edges,
            "checks": metrics,
            "doors": self.doors,
        }


def passage(net, room):
    key = net["rooms"][room]["node"]
    edges = defaultdict(list)
    for a, b, _ in net["edges"]:
        edges[a].append(b)
        edges[b].append(a)
    todo = deque(["entrance"])
    prior = {"entrance": None}
    while todo:
        current = todo.popleft()
        if current == key:
            break
        for neighbor in edges[current]:
            if neighbor in prior:
                continue
            prior[neighbor] = current
            todo.append(neighbor)
    if key not in prior:
        raise Problem(f"缺少可达路线 {room}")
    path = []
    while key is not None:
        path.append(net["nodes"][key][:3])
        key = prior[key]
    return path[::-1]


def check(draft):
    """Sample each centreline and validate support, head clearance and nearby solid boxes.
    Model dimensions, not room names, determine accessibility. This is not a game physics engine.
    """
    n = draft.network
    if not n.rooms:
        return {}
    visited = n.paths()
    if len(visited) != len(n.nodes):
        raise Problem(f"{draft.label} 未连通节点 {list(set(n.nodes) - visited.keys())[:6]}")
    if not n.doors or min(q[1] for q in n.doors) < MIN_DOOR - 0.00001:
        raise Problem(f"{draft.label} 门宽不足")
    count = 0
    lowest = 1000
    largest = 0
    worst = None
    for i, j, role in n.edges:
        p, q = n.nodes[i], n.nodes[j]
        spacing = math.dist(p[:3], q[:3])
        length = max(1, math.ceil(spacing / 0.07))
        prev = None
        for step in range(length + 1):
            t = step / length
            x, y, z = [a + (b - a) * t for a, b in zip(p[:3], q[:3])]
            options = []
            overhead = []
            for index in draft.index[math.floor(x / 3), math.floor(y / 3)]:
                cx, cy, base, hw, hd, top, angle, name, support = draft.solid[index]
                if top < z - 0.205 or base > z + 4.8:
                    continue
                dx, dy = rotate([x - cx, y - cy], -angle) if angle else (x - cx, y - cy)
                gapx, gapy = abs(dx) - hw, abs(dy) - hd
                if support and gapx < 0.0001 and gapy < 0.0001 and abs(top - z) <= MAX_STEP + 0.006:
                    options.append(top)
                if top <= z + 0.018:
                    continue
                if max(gapx, 0) ** 2 + max(gapy, 0) ** 2 > RADIUS**2:
                    continue
                if support and abs(top - z) < 0.37 and role == "stair":
                    continue
                overhead.append((base, name))
            if not options:
                raise Problem(f"{draft.label} {i} 到 {j} 在 {x:.2f}, {y:.2f}, {z:.2f} 缺少落脚面")
            top = min(options, key=lambda h: abs(h - z))
            if abs(top - z) > (MAX_STEP + 0.001 if role == "stair" else 0.012):
                raise Problem(f"{draft.label} {i} 到 {j} 的落脚高度异常")
            if prev is not None:
                largest = max(largest, abs(prev - top))
            prev = top
            if overhead:
                height, name = min(overhead)
                if height - top < lowest:
                    lowest = height - top
                    worst = (i, j, round(x, 2), round(y, 2), name)
            count += 1
    if largest > MAX_STEP + 0.0005:
        raise Problem(f"{draft.label} 踏步突变 {largest:.3f} 米")
    if lowest < HEAD - 0.0001:
        raise Problem(f"{draft.label} 通行净空不足 {lowest:.3f} 米，检查 {worst}")
    return {
        "rooms": len(n.rooms),
        "route_nodes": len(n.nodes),
        "route_edges": len(n.edges),
        "samples": count,
        "body_radius": RADIUS,
        "body_height": HEAD,
        "sampling_step": 0.07,
        "min_headroom": round(lowest, 3) if lowest < 100 else None,
        "max_step": round(largest, 4),
        "min_door": min(q[1] for q in n.doors),
    }


def chair(g, x, y, z, flip=1, mat="seat"):
    g.box(mat, x, y, z + 0.412, 0.43, 0.425, 0.05)
    for dx in [-0.174, 0.174]:
        for dy in [-0.165, 0.165]:
            g.box("metal", x + dx, y + dy, z, 0.029, 0.029, 0.435)
        g.box("metal", x + dx, y + flip * 0.176, z + 0.41, 0.024, 0.03, 0.416)
    g.box(mat, x, y + flip * 0.196, z + 0.682, 0.44, 0.038, 0.187)


def desk(g, x, y, z, width=0.94, d=0.46, lab=False):
    g.box("worktop" if lab else "oak", x, y, z + 0.72, width, d, 0.052)
    g.box("edge", x, y, z + 0.706, width - 0.004, d - 0.009, 0.018)
    for u in (-1, 1):
        for v in (-1, 1):
            g.box("metal", x + u * (width * 0.5 - 0.062), y + v * (d * 0.5 - 0.055), z, 0.042, 0.042, 0.72)
        g.box("graphite", x + u * (width * 0.5 - 0.062), y, z + 0.085, 0.041, d - 0.04, 0.045)
    if not lab:
        g.box("metal", x, y, z + 0.547, width - 0.12, d - 0.082, 0.022)
        g.box("oak", x, y - d * 0.5 + 0.043, z + 0.57, width - 0.117, 0.026, 0.138)


def books(g, x, y, z, w, direction, seed=0):
    g.box("oak", x, y, z, w, 0.37, 2.02)
    for col in (-1, 1):
        g.box("edge", x + col * (w * 0.5 - 0.016), y, z, 0.032, 0.403, 2.05)
    for line in range(5):
        h = z + 0.072 + line * 0.382
        g.box("oak", x, y + direction * 0.204, h, w - 0.051, 0.112, 0.027)
        n = max(1, round((w - 0.15) / 0.097))
        dx = (w - 0.115) / n
        for j in range(n):
            if (j + 2 * line + seed) % 17 in (0, 1):
                continue
            cx = x + 0.0575 - w / 2 + dx * (j + 0.5)
            c = (j * 5 + line * 7 + seed) % 6
            h2 = 0.212 + ((j + line * 3 + seed) % 6) * 0.021
            g.box("book" + str(c), cx, y + direction * 0.216, h + 0.028, dx * 0.92, 0.082, h2)
            g.box("paper", cx, y + direction * 0.259, h + 0.07, dx * 0.76, 0.005, 0.029, solid=False)


def bed(g, x, y, z, sign, flip):
    g.box("oak", x, y, z + 0.052, 1.03, 2.01, 0.327)
    for k in [0, 0.99]:
        g.box("metal", x, y, z + 0.326 + k, 1.05, 2.027, 0.06)
        g.box("bed", x, y, z + 0.385 + k, 0.984, 1.955, 0.114)
        g.box("paper", x, y + flip * 0.675, z + 0.488 + k, 0.704, 0.396, 0.115)
        g.box("seat", x, y - flip * 0.404, z + 0.483 + k, 0.971, 0.811, 0.163)
        g.box("paper", x, y - flip * 0.23, z + 0.629 + k, 0.964, 0.276, 0.024)
    for a in [-1, 1]:
        for d in [-1, 1]:
            g.box("metal", x + a * 0.497, y + d * 0.966, z, 0.048, 0.044, 1.93)
        g.box("metal", x, y + a * 0.967, z + 1.82, 1.032, 0.042, 0.042)
    for dy in [-0.8, -0.472]:
        g.box("metal", x - sign * 0.516, y + flip * dy, z, 0.034, 0.036, 1.81)
    for i in range(6):
        g.box("edge", x - sign * 0.535, y - 0.635 * flip, z + 0.182 + i * 0.243, 0.061, 0.38, 0.037)
    g.box("metal", x - sign * 0.495, y + 0.29 * flip, z + 1.82, 0.036, 1.268, 0.045)


def furnish(g, b, floor, room, x, sign, near, far, width):
    z = floor * b["storey"]
    length = far - near
    if length < 2.61:
        return
    use = b["use"]
    g.furniture[use] += 1
    offset = width * 0.5 - 0.785
    if use == "dorm":
        for side in (-1, 1):
            px = x + side * offset
            bed(g, px, sign * (far - 1.23), z, side, sign)
            if length > 4.4:
                desk(g, px, sign * (near + 0.59), z, 1.01)
                chair(g, px, sign * (near + 1.14), z, sign)
        if width > 4.6:
            g.box("oak", x, sign * (far - 0.395), z, 1.12, 0.59, 2.13)
        return
    if use == "sports":
        g.box("rubber", x, sign * (far - 0.91), z, 0.73, 1.464, 0.052)
        for i in (-1, 1):
            for j in range(2):
                g.tube(
                    "metal",
                    (x + i * offset, sign * (near + 0.8 + j * 0.65), z),
                    (x + i * offset, sign * (near + 0.8 + j * 0.65), z + 1.24),
                    0.042,
                )
            g.box("seat", x + i * offset, sign * (near + 1.14), z + 0.518, 0.46, 1.28, 0.089)
        return
    if use == "library":
        for j in range(max(1, math.floor(width / 2.65))):
            sections = max(1, math.floor(width / 2.65))
            w = (width - 0.52) / sections
            books(g, x + (j - (sections - 1) / 2) * w, sign * (far - 0.33), z, w - 0.06, -sign, floor + j)
        start = near + 1.48
        if start < far - 1.5:
            for i in (-1, 1):
                desk(g, x + offset * i, sign * start, z, 1.08, 0.525)
                chair(g, x + i * offset, sign * (start + 0.525), z, sign)
                g.box("paper", x + i * offset, sign * start, z + 0.773, 0.24, 0.29, 0.031)
        return
    if use == "office":
        books(g, x - offset * 0.54, sign * (far - 0.38), z, min(width * 0.48, 2.28), -sign, floor)
        desk(g, x + offset * 0.44, sign * (far - 1.79), z, 1.32, 0.55)
        chair(g, x + offset * 0.44, sign * (far - 1.215), z, sign)
        g.box("graphite", x + offset * 0.44, sign * (far - 1.79), z + 0.786, 0.083, 0.088, 0.217)
        g.box("black", x + offset * 0.44, sign * (far - 1.79), z + 0.891, 0.546, 0.047, 0.336)
        g.box("screen", x + offset * 0.44, sign * (far - 1.758), z + 0.918, 0.495, 0.012, 0.279)
        return
    if use == "canteen":
        g.box("steel", x, sign * (far - 0.508), z, min(width - 0.45, 3.7), 0.78, 0.941)
        g.box("worktop", x, sign * (far - 0.515), z + 0.929, min(width - 0.38, 3.8), 0.82, 0.066)
        for i in (-1, 1):
            desk(g, x + i * offset, sign * (near + 1.358), z, 1.014, 0.61)
            for j in (-1, 1):
                chair(g, x + i * offset, sign * (near + 1.358 + j * 0.578), z, j * sign)
        return
    g.box("edge", x, sign * (far - 0.115), z + 0.836, min(width - 0.64, 3.747), 0.067, 1.333)
    g.box("board", x, sign * (far - 0.162), z + 0.889, min(width - 0.744, 3.64), 0.044, 1.236)
    g.box("metal", x, sign * (far - 0.18), z + 0.802, min(width - 0.52, 3.84), 0.154, 0.043)
    for r in range(max(1, int((length - 1.3) / 1.19))):
        y = near + 0.684 + r * 1.19
        if y + 1.01 > far - 0.22:
            break
        for side in (-1, 1):
            for col in range(max(1, int((width * 0.5 - 0.485) / 1.25))):
                xx = x + side * (offset - col * 1.18)
                if abs(xx - x) < 0.981:
                    continue
                if use == "hall":
                    chair(g, xx, sign * y, z + r * 0.096, -sign, "hall")
                    if r:
                        g.box("stage", xx, sign * y, z, 0.819, 0.931, r * 0.096)
                    continue
                desk(g, xx, sign * (y + 0.372), z, 0.984, 0.498, use == "lab")
                chair(g, xx, sign * (y - 0.171), z, -sign)
                if use == "lab":
                    g.box("metal", xx + 0.241, sign * (y + 0.37), z + 0.841, 0.078, 0.078, 0.53)
                    g.tube(
                        "steel",
                        (xx + 0.24, sign * (y + 0.37), z + 1.31),
                        (xx - 0.22, sign * (y + 0.37), z + 1.31),
                        0.019,
                    )
                    for u in (-0.28, -0.17, -0.06):
                        g.tube(
                            "aqua",
                            (xx + u, sign * (y + 0.32), z + 0.773),
                            (xx + u, sign * (y + 0.32), z + 0.949),
                            0.041,
                            10,
                            0.032,
                        )
                else:
                    g.box("paper", xx, sign * (y + 0.37), z + 0.773, 0.28, 0.204, 0.014, a=9)
    if length > 4.21:
        desk(g, x, sign * (far - 0.973), z, 1.225, 0.61)
