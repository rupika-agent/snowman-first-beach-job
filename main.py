#!/usr/bin/env python3
"""Snowman on His First Beach Job: The Melting Ice Cream Seller.

make.fun program/v1 entry. Draws one original square picture
(1024x1024) of a snowman on his first day at a beach job, selling ice
cream in full summer sun while bravely pretending he is not melting,
and writes it to /output/entry.png.

Pure Python 3 standard library only (the grader runs
`python3 -P -s main.py` with no site-packages): the picture is rastered
scanline by scanline into a bytearray and encoded as PNG with zlib.
No network, no bundled image, deterministic output.
"""

import math
import os
import struct
import sys
import zlib

WIDTH = 1024
HEIGHT = 1024
MAX_BYTES = 1_048_576
OUTPUT_DIR = "/output"
OUTPUT_NAME = "entry.png"

# ---------------------------------------------------------------- palette
OUTLINE = (34, 48, 74)          # dark navy outline
SKY_TOP = (111, 195, 242)
SKY_BOT = (216, 241, 252)
SEA_TOP = (30, 143, 208)
SEA_BOT = (79, 182, 232)
SAND_TOP = (246, 220, 158)
SAND_BOT = (237, 198, 126)
SAND_DOT = (232, 192, 120)
SUN = (255, 217, 77)
SUN_RAY = (255, 201, 60)
CLOUD = (255, 255, 255)
CLOUD_SHADE = (214, 236, 248)
SNOW = (255, 255, 255)
SNOW_SHADE = (226, 240, 250)
PUDDLE = (191, 230, 247)
PUDDLE_EDGE = (143, 203, 232)
CARROT = (242, 140, 40)
COAL = (32, 32, 40)
BLUSH = (255, 159, 178)
SCARF = (232, 84, 74)
SCARF_STRIPE = (255, 255, 255)
HAT = (232, 196, 124)
HAT_BAND = (214, 58, 47)
STICK = (122, 74, 33)
CART_CREAM = (255, 246, 227)
CART_RED = (232, 84, 74)
CART_WOOD = (198, 139, 78)
CONE = (238, 186, 110)
SCOOP_PINK = (255, 158, 196)
SCOOP_MINT = (168, 230, 197)
SCOOP_CREAM = (255, 240, 200)
CHERRY = (214, 58, 47)
BALL_RED = (232, 84, 74)
BALL_YELLOW = (255, 217, 77)
BALL_BLUE = (79, 182, 232)
STARFISH = (242, 140, 74)
SHELL = (255, 205, 210)


class Canvas:
    """A tiny RGB raster canvas with filled-shape helpers.

    All fills are scanline based (horizontal spans written with slice
    assignment) so a 1024x1024 picture renders in a couple of seconds.
    """

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.px = bytearray(width * height * 3)

    def span(self, y, x0, x1, color):
        """Fill one horizontal run [x0, x1] on row y (clipped)."""
        if y < 0 or y >= self.height:
            return
        x0 = max(0, int(x0))
        x1 = min(self.width - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.width + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def blend_span(self, y, x0, x1, color, alpha):
        """Blend a horizontal run over what is already there."""
        if y < 0 or y >= self.height:
            return
        x0 = max(0, int(x0))
        x1 = min(self.width - 1, int(x1))
        for x in range(x0, x1 + 1):
            i = (y * self.width + x) * 3
            for k in range(3):
                old = self.px[i + k]
                self.px[i + k] = int(old + (color[k] - old) * alpha)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color)

    def vgrad(self, y0, y1, top, bottom):
        """Vertical linear gradient between two colours."""
        span = max(1, y1 - y0)
        for y in range(int(y0), int(y1) + 1):
            t = (y - y0) / span
            color = tuple(int(top[k] + (bottom[k] - top[k]) * t)
                          for k in range(3))
            self.span(y, 0, self.width - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, outline=None, ow=0):
        """Filled ellipse; outline drawn as a slightly larger ellipse."""
        if outline is not None and ow > 0:
            self._ellipse_fill(cx, cy, rx + ow, ry + ow, outline)
        self._ellipse_fill(cx, cy, rx, ry, color)

    def _ellipse_fill(self, cx, cy, rx, ry, color):
        if rx <= 0 or ry <= 0:
            return
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            half = int(rx * math.sqrt(1 - dy * dy))
            self.span(y, cx - half, cx + half, color)

    def circle(self, cx, cy, r, color, outline=None, ow=0):
        self.ellipse(cx, cy, r, r, color, outline, ow)

    def blend_circle(self, cx, cy, r, color, alpha):
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = (y - cy) / r
            if abs(dy) > 1:
                continue
            half = int(r * math.sqrt(1 - dy * dy))
            self.blend_span(y, cx - half, cx + half, color, alpha)

    def poly(self, points, color):
        """Scanline polygon fill (points: list of (x, y))."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, yy0 = points[i]
                x1, yy1 = points[(i + 1) % n]
                if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                    t = (y - yy0) / (yy1 - yy0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def line(self, x0, y0, x1, y1, color, w=1):
        """Thick line: stamp circles along the segment."""
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        steps = max(1, int(dist / max(1, w // 2)))
        r = max(1, w // 2)
        for i in range(steps + 1):
            t = i / steps
            self.circle(int(x0 + dx * t), int(y0 + dy * t), r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, color, w=1):
        """Arc stamped with circles; angles in degrees, 0 = east."""
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 90))
        r = max(1, w // 2)
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(int(cx + rx * math.cos(a)),
                        int(cy + ry * math.sin(a)), r, color)

    def rrect(self, x0, y0, x1, y1, r, color, outline=None, ow=0):
        """Rounded rectangle."""
        if outline is not None and ow > 0:
            self._rrect_fill(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow,
                             outline)
        self._rrect_fill(x0, y0, x1, y1, r, color)

    def _rrect_fill(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def teardrop(self, cx, cy, r, color):
        """A falling drip: circle with a little point on top."""
        self.poly([(cx - r * 0.55, cy - r * 0.2), (cx, cy - r * 1.7),
                   (cx + r * 0.55, cy - r * 0.2)], color)
        self.circle(cx, cy, r, color)


# ------------------------------------------------------------------- font
# Minimal 5x7 pixel font, only the glyphs the picture needs.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_text(canvas, x, y, text, scale, color):
    """Draw text with the 5x7 font; returns the width in pixels."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == "1":
                    canvas.rect(cx + col * scale, y + row * scale,
                                cx + (col + 1) * scale - 1,
                                y + (row + 1) * scale - 1, color)
        cx += 6 * scale
    return cx - x - scale


def text_width(text, scale):
    return len(text) * 6 * scale - scale


# ------------------------------------------------------------------- scene
def draw_sky(c):
    c.vgrad(0, 540, SKY_TOP, SKY_BOT)
    # Sun with rays and a cheerful face, top left.
    sx, sy = 140, 130
    for i in range(12):
        a = math.radians(i * 30)
        a2 = math.radians(i * 30 + 12)
        c.poly([(sx + 96 * math.cos(a), sy + 96 * math.sin(a)),
                (sx + 138 * math.cos(a + 0.10),
                 sy + 138 * math.sin(a + 0.10)),
                (sx + 96 * math.cos(a2), sy + 96 * math.sin(a2))],
               SUN_RAY)
    c.circle(sx, sy, 78, SUN, outline=(232, 169, 61), ow=4)
    # happy closed eyes and smile
    c.arc(sx - 30, sy - 8, 13, 10, 200, 340, OUTLINE, 5)
    c.arc(sx + 30, sy - 8, 13, 10, 200, 340, OUTLINE, 5)
    c.arc(sx, sy + 18, 30, 22, 15, 165, OUTLINE, 5)
    c.blend_circle(sx - 48, sy + 18, 11, BLUSH, 0.6)
    c.blend_circle(sx + 48, sy + 18, 11, BLUSH, 0.6)
    # Clouds.
    for cx, cy, rx in ((330, 105, 92), (395, 92, 62), (760, 78, 84),
                       (905, 178, 72)):
        c.ellipse(cx, cy + 8, rx, 24, CLOUD_SHADE)
        c.ellipse(cx, cy, rx, 24, CLOUD)
        c.ellipse(cx - rx // 2, cy - 12, rx // 2, 18, CLOUD)
        c.ellipse(cx + rx // 2, cy - 10, rx // 2, 16, CLOUD)
    # Seagulls.
    for gx, gy in ((505, 150), (565, 118), (455, 105)):
        c.line(gx - 16, gy, gx, gy - 8, OUTLINE, 4)
        c.line(gx, gy - 8, gx + 16, gy, OUTLINE, 4)


def draw_sea_and_sand(c):
    c.vgrad(540, 660, SEA_TOP, SEA_BOT)
    # Foam along the shoreline: dense overlapping dots read as surf.
    for x in range(0, 1025, 11):
        y = 548 + int(3 * math.sin(x / 55.0))
        c.circle(x, y, 7, (255, 255, 255))
    for x in range(6, 1025, 24):
        y = 600 + int(3 * math.sin(x / 70.0 + 1.3))
        c.circle(x, y, 4, (255, 255, 255))
    # A distant sailboat out on the water (clear of the waving arm).
    c.poly([(902, 606), (902, 566), (936, 606)], (255, 255, 255))
    c.poly([(908, 606), (908, 576), (882, 606)], (255, 240, 200))
    c.line(902, 560, 902, 612, (120, 90, 60), 4)
    c.poly([(876, 608), (948, 608), (938, 622), (886, 622)], (198, 139, 78))
    c.vgrad(660, 1024, SAND_TOP, SAND_BOT)
    # Sparse sand speckles (deterministic LCG, fixed seed).
    seed = 1234567
    for _ in range(420):
        seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
        x = 20 + seed % 984
        seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
        y = 680 + seed % 330
        c.circle(x, y, 2, SAND_DOT)


def draw_cart(c):
    # Soft shadow under the cart.
    c.ellipse(255, 905, 185, 20, (223, 178, 110))
    # Striped awning.
    for i in range(8):
        x0 = 80 + i * 42
        col = CART_RED if i % 2 == 0 else (255, 255, 255)
        c.poly([(x0, 592), (x0 + 42, 592), (x0 + 52, 668), (x0 - 10, 668)],
               col)
    # Scalloped valance.
    for i in range(8):
        x0 = 80 + i * 42
        col = CART_RED if i % 2 == 0 else (255, 255, 255)
        c.circle(x0 + 21, 668, 21, col)
    c.line(80, 592, 416, 592, OUTLINE, 4)
    # Support poles.
    c.line(108, 668, 108, 700, CART_WOOD, 7)
    c.line(388, 668, 388, 700, CART_WOOD, 7)
    # Counter and body.
    c.rrect(96, 690, 400, 712, 8, CART_WOOD, outline=OUTLINE, ow=3)
    c.rrect(104, 712, 392, 872, 14, CART_CREAM, outline=OUTLINE, ow=4)
    # Sign panel with the shop name.
    c.rrect(122, 736, 374, 792, 10, (255, 255, 255), outline=OUTLINE, ow=3)
    label = "ICE CREAM"
    tw = text_width(label, 4)
    draw_text(c, 248 - tw // 2, 752, label, 4, CART_RED)
    # Wheels.
    for wx in (158, 338):
        c.circle(wx, 884, 34, (60, 60, 70), outline=OUTLINE, ow=4)
        c.circle(wx, 884, 12, (220, 220, 228))
    # Handle.
    c.line(392, 800, 448, 836, CART_WOOD, 8)
    # Cones on display on the counter.
    for cx, scoop in ((160, SCOOP_PINK), (248, SCOOP_MINT),
                      (336, SCOOP_CREAM)):
        c.poly([(cx - 20, 690), (cx + 20, 690), (cx, 742)], CONE,
               )
        c.line(cx - 14, 706, cx + 14, 706, (214, 160, 84), 3)
        c.line(cx - 9, 722, cx + 9, 722, (214, 160, 84), 3)
        c.circle(cx, 668, 23, scoop, outline=OUTLINE, ow=3)
        c.circle(cx, 644, 7, CHERRY, outline=OUTLINE, ow=2)


def draw_snowman(c):
    bx, by = 660, 815  # bottom ball centre
    # Shadow and melt puddle first (behind the body).
    c.ellipse(bx, 940, 235, 24, (223, 178, 110))
    c.ellipse(bx, 938, 212, 32, PUDDLE, outline=PUDDLE_EDGE, ow=3)
    c.ellipse(bx - 60, 930, 90, 12, (255, 255, 255))
    # Melt skirt: slumped snow spilling into the puddle.
    for cx, cy, rx, ry in ((560, 918, 62, 20), (660, 926, 78, 20),
                           (762, 918, 58, 18)):
        c.ellipse(cx, cy, rx, ry, SNOW)
    # Stick arms (behind the body so the joints look attached).
    # Left arm reaches toward the cart, holding a melting cone.
    c.line(568, 652, 492, 676, STICK, 9)
    c.line(492, 676, 470, 668, STICK, 7)
    # Right arm waves hello, twig fingers.
    c.line(752, 648, 838, 566, STICK, 9)
    for dx, dy in ((-18, -22), (2, -26), (20, -14)):
        c.line(838, 566, 838 + dx, 566 + dy, STICK, 6)
    # Body: three snowballs, bottom one slightly squashed by the heat.
    c.ellipse(bx, by, 155, 118, SNOW, outline=OUTLINE, ow=5)
    c.ellipse(bx, 640, 112, 100, SNOW, outline=OUTLINE, ow=5)
    c.ellipse(bx, 495, 95, 88, SNOW, outline=OUTLINE, ow=5)
    # Snow shading on the sunny side (kept light so it reads as shade).
    c.ellipse(bx + 88, by + 52, 38, 44, (238, 246, 252))
    c.ellipse(bx + 62, 676, 28, 36, (238, 246, 252))
    # Straw beach hat, tilted on his head.
    c.ellipse(652, 424, 118, 24, HAT, outline=OUTLINE, ow=4)
    c.ellipse(648, 404, 76, 52, HAT, outline=OUTLINE, ow=4)
    c.arc(648, 428, 76, 50, 195, 345, HAT_BAND, 13)
    # Red scarf with a tail fluttering in the sea breeze.
    c.rrect(556, 576, 764, 606, 12, SCARF, outline=OUTLINE, ow=4)
    c.rect(578, 576, 606, 606, SCARF_STRIPE)
    c.rect(716, 576, 744, 606, SCARF_STRIPE)
    c.poly([(736, 600), (772, 600), (764, 686), (742, 664), (726, 686)],
           SCARF)
    c.line(736, 600, 772, 600, OUTLINE, 3)
    # Face: worried eyebrows, coal eyes, carrot nose, brave big smile.
    c.line(600, 452, 632, 462, OUTLINE, 6)
    c.line(720, 452, 688, 462, OUTLINE, 6)
    for ex in (622, 698):
        c.circle(ex, 482, 10, COAL)
        c.circle(ex - 3, 479, 3, (255, 255, 255))
    c.poly([(652, 500), (706, 512), (652, 524)], CARROT)
    c.line(652, 500, 706, 512, (214, 110, 20), 3)
    c.line(706, 512, 652, 524, (214, 110, 20), 3)
    c.arc(bx, 522, 46, 34, 15, 165, OUTLINE, 6)
    c.blend_circle(598, 522, 14, BLUSH, 0.55)
    c.blend_circle(722, 522, 14, BLUSH, 0.55)
    # "DAY 1" name tag on his chest: it really is his first day.
    c.rrect(600, 636, 720, 682, 9, (255, 255, 255), outline=OUTLINE, ow=3)
    tag = "DAY 1"
    tw = text_width(tag, 3)
    draw_text(c, 660 - tw // 2, 650, tag, 3, OUTLINE)
    # The cone he is holding: triple scoop, already dripping.
    hx, hy = 470, 668
    c.poly([(hx - 26, hy + 6), (hx + 26, hy + 6), (hx, hy + 84)], CONE)
    c.line(hx - 18, hy + 26, hx + 18, hy + 26, (214, 160, 84), 3)
    c.line(hx - 12, hy + 46, hx + 12, hy + 46, (214, 160, 84), 3)
    c.circle(hx - 16, hy - 14, 24, SCOOP_PINK, outline=OUTLINE, ow=3)
    c.circle(hx + 16, hy - 14, 24, SCOOP_MINT, outline=OUTLINE, ow=3)
    c.circle(hx, hy - 40, 24, SCOOP_CREAM, outline=OUTLINE, ow=3)
    c.circle(hx, hy - 66, 8, CHERRY, outline=OUTLINE, ow=2)
    # Melting drips: from the cone, from his head, from his base.
    c.teardrop(hx + 20, hy + 34, 7, SCOOP_PINK)
    c.teardrop(hx, hy + 96, 8, SCOOP_CREAM)
    c.teardrop(748, 566, 8, PUDDLE)
    c.teardrop(566, 906, 9, PUDDLE)
    c.teardrop(772, 910, 8, PUDDLE)


def draw_props(c):
    # Beach ball, bottom left.
    bx, by, r = 128, 938, 56
    c.circle(bx, by, r, (255, 255, 255), outline=OUTLINE, ow=4)
    c.poly([(bx, by), (bx - r, by - 6), (bx - 34, by - r + 8)], BALL_RED)
    c.poly([(bx, by), (bx + 30, by - r + 6), (bx + r - 4, by - 10)],
           BALL_YELLOW)
    c.poly([(bx, by), (bx + r - 2, by + 22), (bx + 6, by + r - 2)],
           BALL_BLUE)
    c.poly([(bx, by), (bx - 6, by + r - 2), (bx - r + 4, by + 18)],
           BALL_RED)
    c.circle(bx, by, 15, (255, 255, 255), outline=OUTLINE, ow=3)
    # Starfish, bottom right.
    sx, sy = 898, 932
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rr = 52 if i % 2 == 0 else 21
        pts.append((sx + rr * math.cos(ang), sy + rr * math.sin(ang)))
    c.poly(pts, STARFISH)
    c.poly([(sx - 26, sy - 6), (sx + 26, sy - 6), (sx, sy + 34)],
           (232, 120, 58))
    for dx, dy in ((-14, -14), (14, -14), (0, 14)):
        c.circle(sx + dx, sy + dy, 4, (214, 110, 40))
    # Shells on the sand.
    c.ellipse(520, 972, 26, 15, SHELL, outline=OUTLINE, ow=3)
    c.line(512, 962, 512, 978, OUTLINE, 2)
    c.line(520, 960, 520, 980, OUTLINE, 2)
    c.line(528, 962, 528, 978, OUTLINE, 2)
    c.ellipse(330, 992, 20, 12, (255, 236, 190), outline=OUTLINE, ow=3)


def draw_scene():
    c = Canvas(WIDTH, HEIGHT)
    draw_sky(c)
    draw_sea_and_sand(c)
    draw_cart(c)
    draw_snowman(c)
    draw_props(c)
    return c


# --------------------------------------------------------------------- png
def png_bytes(canvas):
    """Encode the canvas as PNG (filter 0 rows, zlib level 9)."""
    raw = bytearray()
    w = canvas.width
    for y in range(canvas.height):
        raw.append(0)
        raw += canvas.px[y * w * 3:(y + 1) * w * 3]

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", canvas.width, canvas.height,
                       8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    canvas = draw_scene()
    data = png_bytes(canvas)
    if len(data) > MAX_BYTES:
        sys.stderr.write(
            "entry.png is %d bytes, over the 1 MiB gate\n" % len(data))
        return 1
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, OUTPUT_NAME)
    with open(path, "wb") as fh:
        fh.write(data)
    print("Wrote %s (%dx%d, %d bytes)" % (path, WIDTH, HEIGHT, len(data)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
