"""Local video graphics and cover typography · Polaris_Limerence."""

from __future__ import annotations

from functools import lru_cache
import math

from campus_core import asset, Problem
from provenance import BRAND, COPY
from story import PHOTO

CREAM = "#fff9ea"
GOLD = "#ffca72"
DARK = "#0c2e30"


def pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps, PngImagePlugin

        return Image, ImageDraw, ImageFont, ImageOps, PngImagePlugin
    except ImportError as e:
        raise Problem("视频合成需要 Pillow，请安装 requirements.txt。") from e


@lru_cache(maxsize=72)
def face(font, pixels):
    Image, Draw, Font, Ops, Png = pillow()
    return Font.truetype(font, size=max(8, int(pixels)))


def typography(font, size, content, max_width):
    """Fit Chinese or Latin text; a full transcript remains beside the movie."""
    size = max(10, round(size))
    content = str(content)
    if not content:
        return face(font, size), ""
    width = face(font, size).getlength(content)
    minimum = max(10, round(size * 0.65))
    if width > max_width:
        size = max(minimum, math.floor(size * max_width / max(1, width)))
    f = face(font, size)
    if f.getlength(content) <= max_width:
        return f, content
    lower = 0
    upper = len(content)
    while lower < upper:
        middle = (lower + upper + 1) // 2
        if f.getlength(content[:middle] + "…") > max_width:
            upper = middle - 1
        else:
            lower = middle
    return f, content[:lower] + "…"


def line(draw, xy, text, font, size, width, fill=CREAM, anchor="lm", bold=False):
    if not text:
        return 0
    f, chars = typography(font, size, text, width)
    draw.text(
        tuple(round(v) for v in xy),
        chars,
        font=f,
        fill=fill,
        anchor=anchor,
        stroke_width=1 if bold and size >= 21 else 0,
        stroke_fill=fill,
    )
    return f.getlength(chars)


@lru_cache(maxsize=4)
def gradient(w, h, top, bottom):
    Image, *_ = pillow()

    # Small lookup table expanded by Pillow. Tint transitions stay smooth at any render size.
    def rgb(hexcode):
        return tuple(int(hexcode[j : j + 2], 16) for j in (0, 2, 4))

    a, b = rgb(top), rgb(bottom)
    g = Image.new("RGB", (1, 256))
    g.putdata(
        [tuple(round(a[ch] + (b[ch] - a[ch]) * (i / 255) ** 0.78) for ch in range(3)) for i in range(256)]
    )
    return g.resize((w, h), Image.Resampling.BILINEAR)


@lru_cache(maxsize=4)
def vignette(w, h, strong=False):
    Image, *_ = pillow()
    g = Image.new("L", (1, 256))

    def at(y):
        return max(
            0,
            min(
                247,
                round(
                    108 * max(0, 1 - y / 0.21) ** 1.6
                    + (245 if strong else 210)
                    * max(0, (y - (0.44 if strong else 0.593)) / (0.56 if strong else 0.407)) ** 1.31
                ),
            ),
        )

    g.putdata([at(i / 255) for i in range(256)])
    return g.resize((w, h), Image.Resampling.BILINEAR)


def shade(img, strong=False):
    Image, *_ = pillow()
    w, h = img.size
    img.paste((6, 24, 28), (0, 0, w, h), vignette(w, h, strong))


def watermark(frame, font):
    _, Draw, *_ = pillow()
    w, h = frame.size
    unit = min(w, h)
    size = max(12, round(unit * 0.0314))
    pad = round(unit * 0.021)
    right = w - round(unit * 0.048)
    y = round(unit * 0.057)
    f = face(font, size)
    txt = BRAND
    extent = f.getlength(txt)
    draw = Draw.Draw(frame, "RGBA")
    draw.rounded_rectangle(
        (right - extent - pad * 2, y - size * 0.86, right, y + size * 0.97),
        radius=round(size * 0.48),
        fill=(7, 36, 37, 168),
        outline=(247, 251, 240, 64),
        width=1,
    )
    draw.text((right - pad, y), txt, font=f, anchor="rm", fill=(255, 251, 238, 237))


def write_png(path, img, story, mark):
    Image, Draw, Font, Ops, Png = pillow()
    meta = Png.PngInfo()
    for k, v in (
        ("Author", story["author"]),
        ("Title", story["title"]),
        ("Software", COPY),
        ("Description", BRAND + " · " + mark),
    ):
        meta.add_itxt(k, v)
    img.save(path, "PNG", pnginfo=meta, compress_level=5)


class Edit:
    def __init__(self, story, root, folder, meta, source_frames, font, mark):
        self.s = story
        self.root = root
        self.folder = folder
        self.meta = meta
        self.frames = source_frames
        self.font = font
        self.mark = mark
        self.w = story["width"]
        self.h = story["height"]
        self.u = min(self.w, self.h)
        self.Image, self.Draw, self.Font, self.Ops, self.Png = pillow()
        self.photo_cache = None
        self.last_frame = None
        self.cache = None
        self.transition = None

    def raw(self, index):
        Image = self.Image
        frame = self.frames[index]
        if self.last_frame != frame:
            source = self.folder / f"{frame:08d}.png"
            info = self.meta[str(frame)]
            with Image.open(source) as im:
                if im.size != (self.w, self.h):
                    raise Problem("渲染结果尺寸与分镜不匹配")
                if im.mode == "RGBA":
                    skies = [
                        ("77acd1", "fff0d5"),
                        ("94b7c9", "d7e7e7"),
                        ("b8c3cb", "edf0e6"),
                        ("b2bfc5", "e9ece7"),
                        ("866d93", "ffc081"),
                        ("899fb0", "d9e5e7"),
                        ("10283d", "364e6d"),
                    ]
                    top, bottom = skies[max(0, min(6, info.get("weather", 1) - 1))]
                    base = gradient(self.w, self.h, top, bottom).copy()
                    base.paste(im, (0, 0), im.getchannel("A"))
                    self.cache = base
                else:
                    self.cache = im.convert("RGB")
            self.last_frame = frame
        return self.cache.copy(), self.meta[str(frame)]

    def photo(self, reference):
        if not self.photo_cache or self.photo_cache[0] != reference:
            with self.Image.open(asset(self.root, reference, PHOTO)) as im:
                if im.width * im.height > 65_000_000:
                    raise Problem("实拍图过大，请使用适合影片尺寸的授权副本。")
                self.photo_cache = (reference, self.Ops.exif_transpose(im).convert("RGB"))
        return self.photo_cache[1]

    def compare(self, img, match, frame):
        photo = self.photo(match["photo"])
        w, h = self.w, self.h

        def fit(ob, size):
            return self.Ops.fit(ob, size, method=self.Image.Resampling.LANCZOS)

        kind = match["mode"]
        t = (frame - match["start"] + 0.5) / (match["end"] - match["start"])
        if kind == "wipe":
            q = min(1.0, t * 3.8, (1.0 - t) * 3.8)
            n = max(1, round(w * (0.058 + 0.482 * q * q * (3 - 2 * q))))
            img.paste(fit(photo, (w, h)).crop((0, 0, n, h)))
            line_seg = [(n, 0), (n, h)]
            labels = [("实拍", n * 0.5, h * 0.152), ("模型", (n + w) * 0.5, h * 0.152)]
        else:
            flat = kind == "side"
            a, b = (w // 2, h) if flat else (w, h // 2)
            loc = (a, 0) if flat else (0, b)
            scene = fit(img, (a, b))
            img.paste(fit(photo, (a, b)), (0, 0))
            img.paste(scene, loc)
            line_seg = [loc, (a, h) if flat else (w, b)]
            labels = [("实拍", a * 0.5, h * 0.152), ("模型", loc[0] + a * 0.5, loc[1] + h * 0.152)]
        draw = self.Draw.Draw(img, "RGBA")
        draw.line(line_seg, fill=GOLD, width=max(2, round(self.u * 0.005)))
        for text, x, y in labels:
            if x < self.u * 0.062:
                continue
            draw.rounded_rectangle(
                (x - 0.068 * self.u, y - 0.028 * self.u, x + 0.068 * self.u, y + 0.028 * self.u),
                radius=self.u * 0.016,
                fill=(5, 30, 32, 179),
            )
            line(draw, (x, y), text, self.font, self.u * 0.032, self.u * 0.119, CREAM, "mm")

    def dissolve(self, shot, frame):
        # This intentional edit between two rendered viewpoints creates a readable chapter break.
        if self.transition is None or self.transition[0] != shot["n"]:
            earlier = [i for i in self.frames if i < shot["first"]]
            later = [i for i in self.frames if i >= shot["limit"]]
            bg = self.Image.new("RGB", (self.w, self.h), DARK)
            a = self.raw(max(earlier))[0] if earlier else bg
            b = self.raw(min(later))[0] if later else bg
            self.transition = (shot["n"], a, b, bg)
        _, a, b, bg = self.transition
        q = (frame - shot["first"] + 0.5) / (shot["limit"] - shot["first"])
        return self.Image.blend(a if q < 0.5 else b, bg, min(0.925, math.sin(q * math.pi) * 1.39))

    def caption(self, img, shot, i, info, match):
        w, h, u = self.w, self.h, self.u
        s = self.s
        draw = self.Draw.Draw(img, "RGBA")
        x = round(u * 0.069)
        num = f"{shot['n']:02d} / {len(s['shots']):02d}"
        upper = s["project"] + "    ·    " + num
        if s["proof"]:
            upper += "   " + ("机位预演" if s.get("proxy") else "快检")
        line(draw, (x, u * 0.057), upper, self.font, u * 0.031, w * 0.54)
        label = next((r for r in s["labels"] if r["start"] <= i < r["end"]), {})
        headline = label.get("label") or shot["caption"]
        second = label.get("detail") or shot["text"]
        first = i < min(int(s["fps"] * 1.667), s["shots"][0]["limit"] * 0.52)
        if shot["type"] == "transition":
            headline = shot["caption"] or shot["title"]
            line(draw, (w * 0.5, h * 0.497), headline, self.font, u * 0.078, w - x * 2, CREAM, "mm", True)
            return
        if first and s["style"] != "montage":
            headline = s["title"]
            second = s["subtitle"] or shot["caption"]
        if (
            not first
            and label
            and label.get("anchor") == info.get("anchor")
            and not match
            and info.get("xy")
        ):
            # Point to a visible anchor only. Offscreen or hidden points retain the ordinary lower third.
            a, b = info["xy"][0] * w, info["xy"][1] * h
            if 0.155 * h < b < 0.727 * h and 0.075 * w < a < 0.925 * w:
                radius = u * 0.012
                j = 1 if a < w * 0.5 else -1
                end = (a + u * 0.071 * j, max(0.135 * h, b - u * 0.07))
                draw.line(
                    [(a, b), end, (end[0] + u * 0.049 * j, end[1])],
                    fill=CREAM,
                    width=max(2, round(u * 0.003)),
                )
                draw.ellipse(
                    (a - radius, b - radius, a + radius, b + radius), fill=GOLD, outline=DARK, width=1
                )
                line(
                    draw,
                    (end[0] + u * 0.062 * j, end[1]),
                    str(label["anchor"]),
                    self.font,
                    u * 0.03,
                    w * 0.221,
                    CREAM,
                    "lm" if j > 0 else "rm",
                    True,
                )
        if not headline and not second:
            return
        # Only one block moves, so text stays legible through a cut or a comparison.
        y = h - u * (0.192 if second else 0.135)
        px = u * (0.083 if first else 0.071)
        draw.rounded_rectangle(
            (x, y - px * 0.43, x + max(3, u * 0.009), y + px * 0.51), radius=round(u * 0.0038), fill=GOLD
        )
        line(draw, (x + u * 0.037, y), headline, self.font, px, w - 2 * x - u * 0.037, CREAM, "lm", True)
        line(
            draw,
            (x + u * 0.037, y + u * 0.084),
            second,
            self.font,
            u * 0.039,
            w - 2 * x - u * 0.037,
            "#f8f2dd",
        )
        if i >= s["total"] - min(s["fps"] * 1.45, (shot["limit"] - shot["first"]) * 0.42):
            line(
                draw,
                (w - x, h - u * 0.043),
                "Campus Studio　/　" + BRAND + "　·　" + self.mark[:8],
                self.font,
                u * 0.026,
                w - 2 * x,
                GOLD,
                "rm",
            )

    def compose(self, shot, i):
        if shot["type"] == "transition":
            img = self.dissolve(shot, i)
            info = {}
        else:
            img, info = self.raw(i)
        match = next((m for m in self.s["matches"] if m.get("photo") and m["start"] <= i < m["end"]), None)
        if match:
            self.compare(img, match, i)
        shade(img)
        self.caption(img, shot, i, info, match)
        watermark(img, self.font)
        return img

    def cover(self, source, size):
        w, h = size
        u = min(w, h)
        frame = self.Ops.fit(source, size, method=self.Image.Resampling.LANCZOS, centering=(0.5, 0.505))
        shade(frame, True)
        pen = self.Draw.Draw(frame, "RGBA")
        x = round(u * 0.073)
        y = h - u * 0.326
        pen.rectangle((x, y - u * 0.098, x + u * 0.101, y - u * 0.086), fill=GOLD)
        line(pen, (x, y), self.s["title"], self.font, u * 0.104, w - 2 * x, CREAM, "lm", True)
        lower = "机位预演 · 仅定位" if self.s.get("proxy") else self.s["subtitle"] or self.s["project"]
        line(pen, (x, y + u * 0.111), lower, self.font, u * 0.044, w - 2 * x, "#d8e8db")
        line(
            pen,
            (x, h - u * 0.072),
            self.s["project"] + "    /    " + self.mark[:8],
            self.font,
            u * 0.028,
            w - 2 * x,
            GOLD,
        )
        watermark(frame, self.font)
        return frame

    def extras(self, out):
        shots = [s for s in self.s["shots"] if s["type"] != "transition"]
        chosen = next((s for s in shots if s["type"] == "orbit"), shots[len(shots) // 3])
        source = self.raw((chosen["first"] + chosen["limit"]) // 2)[0]
        for label, size in [("横版", (1280, 720)), ("竖版", (720, 1280))]:
            write_png(out / (label + "封面.png"), self.cover(source, size), self.s, self.mark)
        # At most twelve cells. This avoids generating large contact sheets for long flights.
        count = min(12, len(shots))
        w, h = (400, 225) if self.w >= self.h else (225, 400)
        columns = min(3, count) if w > h else min(4, count)
        rows = math.ceil(count / columns)
        sheet = self.Image.new("RGB", (columns * (w + 10) + 10, rows * (h + 45) + 90), DARK)
        draw = self.Draw.Draw(sheet)
        line(draw, (18, 29), self.s["title"] + "　/　分镜", self.font, 22, sheet.width - 36, CREAM)
        for j in range(count):
            p = round(j * (len(shots) - 1) / max(1, count - 1))
            cut = shots[p]
            i = (cut["first"] + cut["limit"]) // 2
            tile = self.raw(i)[0]
            x = 10 + j % columns * (w + 10)
            y = 58 + j // columns * (h + 45)
            tile = self.Ops.fit(tile, (w, h), method=self.Image.Resampling.LANCZOS)
            sheet.paste(tile, (x, y))
            caption = cut["caption"] or cut["title"] or cut["target"] or cut["type"]
            line(
                draw, (x + 4, y + h + 17), f"{cut['n']:02d}    " + caption, self.font, 15, w - 12, "#deefdd"
            )
        line(draw, (16, sheet.height - 19), COPY, self.font, 14, sheet.width - 30, GOLD)
        write_png(out / "分镜索引.png", sheet, self.s, self.mark)
