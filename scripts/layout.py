"""Offline camera rehearsal using only a scene index and Pillow · Polaris_Limerence.
Approximate volumes represent measured mesh bounds. Unmeasured anchors are shown as pins.
"""

from __future__ import annotations

import math

from campus_core import Problem, place, triple
from motion import add, delta, motion, unit
from provenance import read_json
from titles import face, gradient, pillow


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


class Project:
    def __init__(self, pose, w, h):
        eye, look, lens, ortho = pose
        self.eye = eye
        self.forward = unit(delta(look, eye))
        side = cross(self.forward, (0.0, 0.0, 1.0))
        self.right = unit(side) if math.hypot(*side) > 1e-6 else (1.0, 0.0, 0.0)
        self.up = unit(cross(self.right, self.forward))
        self.ortho = ortho
        self.w = w
        self.h = h
        self.focal = max(w, h) / (ortho if ortho else 36.0 / lens)

    def project(self, point):
        ray = delta(point, self.eye)
        z = dot(ray, self.forward)
        ratio = self.focal if self.ortho else self.focal / max(0.025, z)
        return self.w * 0.5 + dot(ray, self.right) * ratio, self.h * 0.5 - dot(ray, self.up) * ratio, z


class Stage:
    def __init__(self, job):
        index = read_json(job["blend"], limit=512_000_000)
        if (
            not str(index.get("tool", "")).startswith("Campus Studio")
            or float(index.get("scale", 0)) != 1.0
        ):
            raise Problem("预演需要由 inspect 导出的米制场景索引。")
        self.positions = {k: tuple(v) for k, v in job["anchor_positions"].items()}
        self.objects = {}
        self.offsets = job["offsets"]
        self.cameras = {row["name"]: row for row in index["cameras"]}
        self.items = []
        for row in index["anchors"]:
            tag = row.get("id")
            if not tag or tag in self.objects:
                continue
            self.objects[tag] = row
            p = triple(row["center"], "锚点")
            self.positions.setdefault(tag, p)
            box = row.get("proxy")
            if box:
                base = triple(box["base"], "楼栋范围")
                w, d, h = triple(box["size"], "楼栋大小")
                a = math.degrees(box["angle"])
                points = [
                    place((x * w, y * d, z * h), base, a)
                    for z in (0.0, 1.0)
                    for x, y in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
                ]
            else:
                points = []
            self.items.append((tag, p, points))
        if not self.positions:
            raise Problem("场景索引不含编号，无法进行机位预演。")
        self.ground = min(p[2] for p in self.positions.values()) - 0.5

    def anchor(self, key, model="main"):
        if isinstance(key, list):
            return add(key, self.offsets.get(model, (0.0, 0.0, 0.0)))
        if key not in self.positions:
            raise Problem("找不到锚点 " + str(key) + "。请检查模型版本，或填入 video.anchor_positions。")
        return self.positions[key]

    def box(self, tag):
        shape = self.objects.get(tag, {}).get("proxy")
        if shape:
            return shape["base"], shape["size"], shape["angle"]
        return self.anchor(tag), [28.0, 16.0, 13.0], 0.0

    def plan(self, cut, aspect):
        if cut["type"] == "camera":
            if cut["camera"] not in self.cameras:
                raise Problem("索引中找不到相机 " + cut["camera"])
            c = self.cameras[cut["camera"]]
            return lambda t: (
                c["eye"],
                add(c["eye"], c["direction"]),
                c["lens"],
                c.get("ortho_scale", 50.0) if c["kind"] == "ORTHO" else None,
            )
        return motion(cut, self, aspect)


def preview(job, font):
    Image, Draw, *_ = pillow()
    stage = Stage(job)
    w = job["width"]
    h = job["height"]
    scale = 2
    W = w * scale
    H = h * scale
    records = {}
    folder = job["frames_dir"]
    tick = face(font, round(min(W, H) * 0.028))
    for cut in job["cuts"]:
        sample = stage.plan(cut, w / h)
        for frame in cut["frames"]:
            t = (frame - cut["first"]) / max(1, cut["limit"] - cut["first"] - 1)
            pose = sample(t)
            cam = Project(pose, W, H)
            img = gradient(W, H, "3e717a", "9dc3bb").copy()
            pen = Draw.Draw(img, "RGBA")
            horizon = 0.5 * H + cam.forward[2] * cam.focal / max(0.00001, cam.up[2])
            if cam.ortho:
                horizon = -1 if cam.forward[2] < 0 else H + 1
            if horizon < H:
                pen.rectangle((0, max(0, horizon), W, H), fill="#355f5d")
            active = next((r for r in job["labels"] if r["start"] <= frame < r["end"]), None)
            target = active["anchor"] if active else cut.get("target", "")
            picked = set(v for v in cut.get("anchors", []) if isinstance(v, str))
            visible = []
            for tag, center, bounds in stage.items:
                x, y, z = cam.project(center)
                if z <= 0.05 or x < -0.45 * W or x > 1.45 * W or y < -0.45 * H or y > 1.45 * H:
                    continue
                visible.append((z, x, y, tag, center, bounds))
            for z, x, y, tag, center, bounds in sorted(visible, reverse=True):
                accent = tag == target or tag in picked
                ink = "#ffd288" if accent else "#bad5c3"
                if bounds:
                    pp = [cam.project(c) for c in bounds]
                    if all(a[2] > 0.6 and abs(a[0]) < 15 * W and abs(a[1]) < 15 * H for a in pp):
                        # Painter ordering is deliberately approximate. Never use this as a visibility test.
                        for ids in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)):
                            poly = [pp[j][:2] for j in ids]
                            color = ("#b17956" if accent else "#628680") if ids[0] != 4 else ink
                            pen.polygon(poly, fill=color, outline=(27, 61, 57, 156), width=1)
                head = cam.project(add(center, (0.0, 0.0, 7.0)))
                if head[2] < 0.02:
                    continue
                r = min(W, H) * (0.009 if accent else 0.0045)
                a, b = head[:2]
                if not (-10 < a < W + 10 and -10 < b < H + 10):
                    continue
                pen.line([(x, y), (a, b)], fill=ink, width=2)
                pen.ellipse((a - r, b - r, a + r, b + r), fill=ink, outline="#15363b", width=1)
                if accent:
                    pen.text(
                        (a + r * 2, b),
                        tag,
                        font=tick,
                        fill=ink,
                        anchor="lm",
                        stroke_width=2,
                        stroke_fill="#173c40",
                    )
            cx, cy = W * 0.5, H * 0.5
            pen.line((cx - 14, cy, cx + 14, cy), fill=(255, 255, 250, 182), width=2)
            pen.line((cx, cy - 14, cx, cy + 14), fill=(255, 255, 250, 182), width=2)
            image = img.resize((w, h), Image.Resampling.LANCZOS)
            image.save(folder / f"{frame:08d}.png", compress_level=2)
            info = {
                "frame": frame,
                "model": cut["model"],
                "anchor": target,
                "shot": cut["n"],
                "layout_only": True,
                "eye": pose[0],
                "look": pose[1],
                "lens": pose[2],
                "orthographic_scale": pose[3],
                "projection": "ORTHO" if pose[3] else "PERSP",
                "status": "index-only",
            }
            records[str(frame)] = info
    return records
