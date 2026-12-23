#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug -- make.fun entry.

The brief: one square 1024x1024 picture of a house cat sitting
calmly beside a freshly knocked-over coffee mug, acting completely
innocent. A visual comedy art director weighs the on-subject scene
first, then instant storytelling, the cat's expression, composition
and craft. Gate: /output/entry.png is a whole PNG or JPEG, at most
1 MiB, exactly 1024x1024.

Scene design (drawn programmatically, Python standard library only --
a tiny rasteriser over an RGB buffer plus a zlib/struct PNG encoder;
no external assets):

- Left of frame, centre stage: a round grey tabby sitting bolt
  upright on the kitchen table, paws neatly together, wearing a
  slightly crooked golden halo -- innocence laid on far too thick.
  Its wide eyes stare pointedly up and away from the crime scene,
  mouth pursed in a tiny whistle. It has never seen that mug in
  its life.
- Right of frame: the evidence. A red coffee mug lies on its side,
  coffee still streaming from its mouth into a glossy brown puddle
  that spreads across the tabletop toward the cat.
- The storytelling detail that sells the gag: a trail of coffee
  paw prints leads from the puddle straight to the cat, and one
  of its neatly-folded front paws is stained coffee-brown at the
  toes. The halo says saint; the paw prints say otherwise.
- Warm peach kitchen wall, a pendant lamp, a framed fish picture
  and a shelf plant keep the setting domestic and readable without
  competing with the two subjects. Flat shapes, dark outlines, big
  silhouettes: the joke must read at thumbnail size.

The program validates the PNG it produced (signature, IHDR
dimensions 1024x1024, size within 1 MiB) before writing it to
``entry.png`` in the directory named by ``MAKEFUN_OUTPUT_DIR``
(default ``/output``), left world-readable (mode 0644).
"""

import math
import os
import stat
import struct
import sys
import zlib

W = H = 1024
MAX_BYTES = 1_048_576  # 1 MiB gate limit

# Palette (R, G, B).
INK = (43, 34, 38)
CREAM = (255, 244, 220)
WHITE = (255, 255, 255)
GREY = (126, 138, 156)       # tabby coat
GREY_D = (92, 103, 122)
GREY_L = (168, 178, 194)
PINK = (247, 150, 160)
RED = (216, 54, 62)          # the mug
RED_D = (168, 34, 44)
COFFEE = (104, 60, 30)
COFFEE_L = (146, 92, 48)
GOLD = (250, 198, 64)
WOOD = (198, 142, 88)
WOOD_D = (158, 106, 60)
TEAL = (64, 140, 136)
GREEN = (92, 168, 92)

buf = bytearray(W * H * 3)


# ---------------------------------------------------------------- raster
def _idx(x, y):
    return (y * W + x) * 3


def put(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = _idx(x, y)
        if alpha >= 1.0:
            buf[i:i + 3] = bytes(color)
        else:
            for c in range(3):
                buf[i + c] = int(buf[i + c] * (1 - alpha)
                                 + color[c] * alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0, outline=0):
    if outline:
        rect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
             INK, alpha)
    x0, x1 = max(0, int(x0)), min(W - 1, int(x1))
    y0, y1 = max(0, int(y0)), min(H - 1, int(y1))
    if x1 < x0 or y1 < y0:
        return
    if alpha >= 1.0:
        row = bytes(color) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = _idx(x0, y)
            buf[i:i + len(row)] = row
    else:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                put(x, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, outline=0):
    if outline:
        ellipse(cx, cy, rx + outline, ry + outline, INK, alpha)
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        half = rx * math.sqrt(1 - t * t)
        rect(cx - half, y, cx + half, y, color, alpha)


def circle(cx, cy, r, color, alpha=1.0, outline=0):
    ellipse(cx, cy, r, r, color, alpha, outline)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK, alpha)
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color, alpha)


def tri(p1, p2, p3, color, alpha=1.0):
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    ymin, ymax = int(min(y1, y2, y3)), int(max(y1, y2, y3))
    for y in range(ymin, ymax + 1):
        xs = []
        for (ax, ay), (bx, by) in ((p1, p2), (p2, p3), (p3, p1)):
            if ay == by:
                continue
            if min(ay, by) <= y <= max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if len(xs) >= 2:
            rect(min(xs), y, max(xs), y, color, alpha)


def quad(p1, p2, p3, p4, color, alpha=1.0):
    tri(p1, p2, p3, color, alpha)
    tri(p1, p3, p4, color, alpha)


def line(x0, y0, x1, y1, color, width=4, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
    r = width / 2
    for s in range(steps + 1):
        t = s / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r,
                color, alpha)


def arc(cx, cy, rx, ry, a0, a1, color, width=4, alpha=1.0):
    steps = 72
    prev = None
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], color, width, alpha)
        prev = p


def sparkle(cx, cy, r, color):
    line(cx - r, cy, cx + r, cy, color, 5)
    line(cx, cy - r, cx, cy + r, color, 5)
    circle(cx, cy, 4, color)


# ------------------------------------------------------------------ scene
def draw_room():
    # warm peach wall, gentle vertical gradient
    for y in range(0, 668):
        t = y / 668
        rect(0, y, W - 1, y,
             (int(255 - 14 * t), int(228 - 30 * t), int(192 - 34 * t)))
    # pendant lamp, top left
    line(150, 0, 150, 92, INK, 6)
    tri((92, 160), (208, 160), (150, 88), TEAL)
    ellipse(150, 162, 58, 12, (46, 104, 100))
    circle(150, 176, 17, (255, 224, 130))
    for dx, dy in ((-52, 34), (0, 48), (52, 34)):
        line(150 + dx // 2, 186, 150 + dx, 186 + dy, GOLD, 4, 0.55)
    # framed fish picture, top right
    rrect(742, 84, 946, 252, 10, CREAM, outline=7)
    ellipse(830, 168, 58, 30, TEAL)
    tri((882, 168), (922, 138), (922, 198), TEAL)
    circle(800, 160, 6, INK)
    arc(786, 168, 16, 20, -1.1, 1.1, INK, 4)
    for bx, by in ((770, 116), (800, 104), (902, 116)):
        circle(bx, by, 7, (150, 200, 220), outline=3)
    # shelf with plant, top centre-right
    rect(560, 262, 700, 276, WOOD_D)
    quad((602, 262), (658, 262), (650, 218), (610, 218), RED)
    rect(596, 206, 664, 222, RED_D)
    for a in (-0.9, -0.45, 0.0, 0.45, 0.9):
        ex = 630 + 62 * math.sin(a)
        ey = 206 - 58 * math.cos(a)
        line(630, 210, ex, ey, GREEN, 9)
        ellipse(ex, ey, 17, 10, GREEN)
    # tabletop the whole crime happens on
    rect(0, 668, W - 1, H - 1, WOOD)
    rect(0, 668, W - 1, 692, WOOD_D)
    rect(0, 660, W - 1, 668, INK)
    for py in (756, 848, 940):
        rect(0, py, W - 1, py + 4, WOOD_D, alpha=0.55)
    for px in (180, 520, 860):
        rect(px, 696, px + 4, 752, WOOD_D, alpha=0.4)
        rect(px + 170, 852, px + 174, 936, WOOD_D, alpha=0.4)


def draw_spill_and_mug():
    # glossy coffee puddle spreading from the mug toward the cat
    ellipse(724, 872, 268, 66, COFFEE)
    ellipse(700, 862, 210, 48, COFFEE_L, alpha=0.65)
    ellipse(500, 888, 96, 30, COFFEE)
    ellipse(452, 902, 52, 18, COFFEE)
    for dx, dy, r in ((560, 818, 13), (620, 922, 16), (880, 930, 18),
                      (950, 856, 12), (486, 846, 10), (796, 806, 11)):
        ellipse(dx, dy, r, r * 0.55, COFFEE)
    # shine streaks on the puddle
    arc(724, 872, 190, 42, 0.25, 1.15, (255, 226, 190), 7, 0.5)
    arc(724, 872, 120, 26, 2.2, 3.0, (255, 226, 190), 6, 0.4)
    # paw-print trail across the bare tabletop, puddle to suspect
    for px, py, s in ((648, 962, 1.0), (562, 982, 0.95),
                      (482, 958, 0.9)):
        ellipse(px, py, 17 * s, 13 * s, COFFEE)
        for tx, ty in ((-16, -16), (0, -21), (16, -16)):
            ellipse(px + tx * s, py + ty * s, 7 * s, 9 * s, COFFEE)
    # the mug, on its side, mouth toward the spill
    # handle peeking up behind the body
    arc(872, 700, 52, 44, -2.6, 0.7, RED_D, 20)
    arc(872, 700, 52, 44, -2.6, 0.7, INK, 4)
    # body: a lying trapezoid, rim at the left, base at the right
    quad((700, 688), (884, 716), (868, 838), (686, 806), RED)
    line(700, 688, 884, 716, INK, 7)
    line(884, 716, 868, 838, INK, 7)
    line(868, 838, 686, 806, INK, 7)
    # cream stripe and a smug little heart logo on the body
    quad((742, 697), (782, 703), (774, 822), (734, 816), CREAM)
    circle(822, 762, 15, CREAM)
    circle(848, 762, 15, CREAM)
    tri((810, 770), (860, 770), (835, 806), CREAM)
    # base ellipse at the right end
    ellipse(876, 777, 24, 60, RED_D)
    arc(876, 777, 24, 60, -1.57, 1.57, INK, 6)
    # open mouth at the left end, coffee still inside it
    ellipse(693, 747, 40, 60, CREAM)
    ellipse(693, 747, 40, 60, INK, alpha=0.0)
    arc(693, 747, 40, 60, 0, 2 * math.pi, INK, 7)
    ellipse(693, 752, 29, 47, COFFEE)
    ellipse(686, 730, 12, 18, COFFEE_L, alpha=0.8)
    # last stream of coffee escaping onto the table
    quad((668, 772), (700, 786), (724, 850), (676, 848), COFFEE)
    ellipse(700, 852, 34, 12, COFFEE)


def draw_cat():
    cx = 348
    # tail curled around the right side, tip twitching up
    arc(cx + 128, 806, 118, 92, -0.4, 2.5, INK, 46)
    arc(cx + 128, 806, 118, 92, -0.4, 2.5, GREY, 34)
    arc(cx + 128, 806, 118, 92, 1.9, 2.5, GREY_D, 34)
    # haunches and upright body
    ellipse(cx - 148, 812, 82, 96, GREY, outline=6)
    ellipse(cx + 148, 812, 82, 96, GREY, outline=6)
    ellipse(cx, 700, 178, 214, GREY, outline=6)
    ellipse(cx, 748, 108, 152, CREAM)
    # tabby stripes on the shoulders
    for sx, sy in ((-150, 620), (-158, 676), (150, 620), (158, 676)):
        line(cx + sx, sy, cx + sx * 0.78, sy + 26, GREY_D, 13)
    # front legs, paws folded neatly together like a choirboy
    rrect(cx - 74, 742, cx - 14, 884, 26, GREY_L, outline=5)
    rrect(cx + 14, 742, cx + 74, 884, 26, GREY_L, outline=5)
    ellipse(cx - 44, 892, 42, 24, CREAM, outline=5)
    ellipse(cx + 44, 892, 42, 24, CREAM, outline=5)
    for tx in (-58, -44, -30, 30, 44, 58):
        line(cx + tx, 880, cx + tx, 898, GREY_D, 4)
    # the guilty paw: coffee-brown toes on the right foot
    ellipse(cx + 58, 896, 26, 17, COFFEE, alpha=0.85)
    ellipse(cx + 44, 884, 10, 8, COFFEE, alpha=0.7)
    # ears
    tri((cx - 138, 372), (cx - 104, 238), (cx - 28, 318), GREY)
    tri((cx + 138, 372), (cx + 104, 238), (cx + 28, 318), GREY)
    line(cx - 138, 372, cx - 104, 238, INK, 6)
    line(cx - 104, 238, cx - 28, 318, INK, 6)
    line(cx + 138, 372, cx + 104, 238, INK, 6)
    line(cx + 104, 238, cx + 28, 318, INK, 6)
    tri((cx - 112, 344), (cx - 98, 276), (cx - 54, 322), PINK)
    tri((cx + 112, 344), (cx + 98, 276), (cx + 54, 322), PINK)
    # head
    circle(cx, 448, 168, GREY, outline=6)
    # forehead stripes
    for sx in (-52, 0, 52):
        line(cx + sx, 296, cx + sx, 344, GREY_D, 12)
    line(cx - 150, 448, cx - 112, 460, GREY_D, 11)
    line(cx + 150, 448, cx + 112, 460, GREY_D, 11)
    # muzzle
    ellipse(cx - 44, 528, 56, 42, CREAM)
    ellipse(cx + 44, 528, 56, 42, CREAM)
    tri((cx - 17, 500), (cx + 17, 500), (cx, 522), (226, 96, 112))
    # tiny whistling mouth: the sound of innocence
    circle(cx + 6, 548, 13, (120, 52, 60), outline=4)
    arc(cx - 44, 536, 26, 16, 0.3, 2.2, INK, 5)
    # wide eyes, staring pointedly up-left, away from the mug
    for ex in (cx - 68, cx + 68):
        ellipse(ex, 438, 40, 46, WHITE, outline=5)
        circle(ex - 19, 418, 15, INK)
        circle(ex - 24, 412, 5, WHITE)
    # raised brows: who, me?
    arc(cx - 68, 388, 42, 22, 3.5, 5.9, INK, 7)
    arc(cx + 68, 388, 42, 22, 3.5, 5.9, INK, 7)
    # blush and whiskers
    ellipse(cx - 118, 512, 30, 17, PINK, alpha=0.55)
    ellipse(cx + 118, 512, 30, 17, PINK, alpha=0.55)
    for wy, tilt in ((500, -16), (524, 0), (548, 16)):
        line(cx - 92, wy, cx - 196, wy + tilt, INK, 4, 0.75)
        line(cx + 92, wy, cx + 196, wy + tilt, INK, 4, 0.75)
    # the halo, worn at a slightly crooked angle of total innocence
    arc(cx, 232, 98, 27, 0, 2 * math.pi, (214, 152, 32), 15)
    arc(cx, 232, 98, 27, 0, 2 * math.pi, GOLD, 9)
    sparkle(cx - 132, 206, 16, GOLD)
    sparkle(cx + 138, 248, 13, GOLD)
    sparkle(cx + 104, 178, 11, GOLD)


def draw_scene():
    draw_room()
    draw_spill_and_mug()
    draw_cat()


# -------------------------------------------------------------------- PNG
def encode_png():
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def validate(png: bytes) -> None:
    """Mirror the gate: whole PNG, 1024x1024, at most 1 MiB."""
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", png[16:24])
    if (width, height) != (W, H):
        raise ValueError(f"dimensions {width}x{height}, gate is 1024x1024")
    if len(png) > MAX_BYTES:
        raise ValueError(f"{len(png)} bytes exceeds the 1 MiB gate")


def main() -> int:
    draw_scene()
    png = encode_png()
    validate(png)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    with open(out_path, "wb") as fh:
        fh.write(png)
    os.chmod(out_path, stat.S_IRUSR | stat.S_IWUSR |
             stat.S_IRGRP | stat.S_IROTH)
    with open(out_path, "rb") as fh:
        written = fh.read()
    assert written == png, "read-back mismatch"
    validate(written)
    print(f"wrote {W}x{H} PNG, {len(png)} bytes, to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
