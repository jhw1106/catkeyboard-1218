#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Pure-standard-library rasterizer (no PIL assumed in the grading
sandbox) drawing one 1024x1024 close-up cartoon: a grey tabby caught
sitting on a computer keyboard, one paw still planted on the keys,
the other raised in a "who, me?" gesture, wearing its most innocent
expression while the glowing screen behind it fills with the
gibberish it just typed. Rendered at 2x and box-downsampled; PNG
written by hand.
"""

import math
import os
import random
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS
buf = bytearray(W * H * 3)

INK = (46, 40, 54)
CREAM = (255, 244, 214)
WHITE = (255, 252, 244)


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0 or alpha <= 0:
        return
    r, g, b = color
    base = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[base:base + 3 * n] = bytes((r, g, b)) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        for ch, c in enumerate((r, g, b)):
            table = bytes(int(c * a + v * ia) for v in range(256))
            seg = bytes(buf[base + ch:base + 3 * n:3]).translate(table)
            buf[base + ch:base + 3 * n:3] = seg


def S(v):
    return v * SS


def rect(x, y, w, h, color, alpha=255):
    for yy in range(int(S(y)), int(S(y + h))):
        _span(yy, S(x), S(x + w) - 1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    y0, y1 = int(S(cy - ry)), int(S(cy + ry))
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, S(cx - dx), S(cx + dx), color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def oellipse(cx, cy, rx, ry, color, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, color)


def ocircle(cx, cy, r, color, ow=7):
    oellipse(cx, cy, r, r, color, ow)


def rrect(x, y, w, h, rad, color, alpha=255):
    for yy in range(int(S(y)), int(S(y + h)) + 1):
        py = yy / SS
        inset = 0.0
        if py < y + rad:
            d = (y + rad) - py
            inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
        elif py > y + h - rad:
            d = py - (y + h - rad)
            inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
        _span(yy, S(x + inset), S(x + w - inset), color, alpha)


def orrect(x, y, w, h, rad, color, ow=7):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, rad + ow, INK)
    rrect(x, y, w, h, rad, color)


def polygon(pts, color, alpha=255):
    ys = [p[1] for p in pts]
    y0, y1 = int(S(min(ys))), int(S(max(ys)))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        py = yy / SS
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= py < y2p) or (y2p <= py < y1p):
                xs.append(x1 + (py - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, S(xs[i]), S(xs[i + 1]), color, alpha)


def opolygon(pts, color, ow=7):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) or 1.0
        big.append((x + dx / d * ow, y + dy / d * ow))
    polygon(big, INK)
    polygon(pts, color)


def line(x1, y1, x2, y2, wdt, color, alpha=255):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, color, alpha)


def arc(cx, cy, r, a0, a1, wdt, color, alpha=255, ry=None):
    ry = r if ry is None else ry
    steps = max(4, int(abs(a1 - a0) * r * SS / 3))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + ry * math.sin(a), wdt / 2, color, alpha)


def save_png(path):
    out_w, out_h = 1024, 1024
    raw = bytearray()
    for oy in range(out_h):
        raw.append(0)
        for ox in range(out_w):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((oy * SS + dy) * W + ox * SS) * 3
                for dx in range(SS):
                    p = base + dx * 3
                    acc[0] += buf[p]
                    acc[1] += buf[p + 1]
                    acc[2] += buf[p + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", out_w, out_h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


# ---------------------------------------------------------------- scene

def background_and_screen():
    # warm dim room
    for i in range(16):
        t = i / 15
        col = (int(84 + 40 * t), int(66 + 30 * t), int(96 + 26 * t))
        rect(0, i * 64, 1024, 65, col)
    # desk
    rect(0, 880, 1024, 144, (110, 76, 56))
    rect(0, 880, 1024, 9, (88, 58, 42))
    # monitor glow halo
    ellipse(512, 300, 470, 290, (150, 200, 240), 60)
    # monitor frame + screen
    orrect(96, 52, 832, 500, 26, (34, 36, 52), 8)
    rrect(124, 80, 776, 444, 14, (196, 230, 248))
    rrect(124, 80, 776, 444, 14, (220, 242, 252))
    # window bar with three dots (no text)
    rrect(124, 80, 776, 52, 14, (150, 190, 220))
    rect(124, 112, 776, 20, (150, 190, 220))
    for i, col in enumerate([(232, 102, 102), (246, 196, 92), (120, 206, 140)]):
        circle(166 + i * 44, 106, 13, col)
    # gibberish the cat typed: ragged rows of glyph-like bars,
    # one line highlighted, a block cursor at the end
    rng = random.Random(1218)
    y = 168
    for row in range(7):
        x = 164
        end = 860 - rng.choice([0, 60, 180, 320]) if row == 6 else 860
        if row == 4:
            rrect(150, y - 8, 724, 40, 8, (255, 236, 160))
        while x < end - 20:
            wlen = rng.choice([14, 22, 30, 38, 52, 66])
            if rng.random() < 0.82:
                rrect(x, y, min(wlen, end - x), 20, 6, (52, 74, 104))
            x += wlen + rng.choice([12, 16, 24])
        y += 50
    # cursor block after last line
    rrect(560, y - 50, 22, 30, 4, (52, 74, 104))
    # stand
    polygon([(472, 552), (552, 552), (576, 640), (448, 640)], (34, 36, 52))
    orrect(398, 632, 228, 26, 12, (34, 36, 52), 6)


def keyboard():
    # board, slight perspective via stacked rows
    orrect(56, 742, 912, 196, 30, (58, 60, 84), 8)
    rrect(76, 758, 872, 164, 22, (76, 80, 108))
    key = (232, 234, 244)
    key_d = (196, 200, 220)
    rng = random.Random(7)
    rows = [(776, 40, 62), (826, 44, 66), (880, 48, 70)]
    for ri, (ry, kh, kw) in enumerate(rows):
        x = 96 + ri * 14
        while x + kw < 940:
            sunk = (ri == 1 and 430 < x < 560)
            col = (255, 214, 120) if sunk else (key if rng.random() < 0.85 else key_d)
            orrect(x, ry + (7 if sunk else 0), kw - 10, kh - 8, 9, col, 4)
            x += kw
    # spacebar row
    orrect(96, 934 - 44, 120, 36, 9, key_d, 4)
    orrect(228, 890, 470, 36, 9, key, 4)
    orrect(710, 890, 110, 36, 9, key_d, 4)
    orrect(832, 890, 100, 36, 9, key, 4)


def cat():
    grey = (150, 156, 172)
    grey_d = (112, 118, 138)
    # tail curling around the right side of the keyboard
    arc(848, 700, 120, -1.2, 1.5, 52, INK)
    arc(848, 700, 120, -1.2, 1.5, 38, grey)
    for a in (-0.6, 0.1, 0.8):
        circle(848 + 120 * math.cos(a), 700 + 120 * math.sin(a), 17, grey_d)
    ocircle(880, 586, 34, grey, 6)
    circle(880, 586, 34, grey)
    arc(880, 586, 30, 0.4, 2.4, 14, grey_d)
    # body loaf behind keyboard
    oellipse(500, 700, 252, 168, grey, 8)
    ellipse(500, 742, 150, 104, (226, 228, 238))
    for dx in (-196, -150, 150, 196):
        arc(500 + dx, 620, 40, 0.3, 2.5, 14, grey_d)
    # raised paw: "who, me?" (left of face)
    line(330, 640, 238, 486, 64, INK)
    line(330, 640, 238, 486, 48, grey)
    ocircle(232, 462, 52, grey, 7)
    ellipse(232, 470, 30, 26, (226, 228, 238))
    for tx, ty in [(-30, -34), (0, -44), (30, -34)]:
        circle(232 + tx, 462 + ty, 11, (240, 140, 150))
    ellipse(232, 478, 16, 12, (240, 140, 150))
    # head, big and close
    ocircle(512, 452, 196, grey, 9)
    # ears: left upright, right folded in guilt
    opolygon([(372, 356), (330, 196), (486, 292)], grey, 8)
    polygon([(384, 330), (360, 240), (452, 300)], (250, 176, 182))
    opolygon([(652, 356), (742, 252), (560, 292)], grey, 8)
    polygon([(640, 332), (700, 282), (584, 306)], (250, 176, 182))
    # forehead tabby stripes
    for dx in (-58, 0, 58):
        line(512 + dx, 272, 512 + dx, 322, 15, grey_d)
    for sx, sy, ex, ey in [(348, 452, 396, 462), (676, 452, 628, 462)]:
        line(sx, sy, ex, ey, 13, grey_d)
    # innocent wide eyes looking up and away
    oellipse(432, 452, 44, 52, WHITE, 6)
    oellipse(592, 452, 44, 52, WHITE, 6)
    circle(418, 428, 21, (52, 120, 110))
    circle(578, 428, 21, (52, 120, 110))
    circle(418, 428, 11, INK)
    circle(578, 428, 11, INK)
    circle(410, 418, 7, WHITE)
    circle(570, 418, 7, WHITE)
    # raised worried brows
    arc(432, 398, 40, math.pi * 1.12, math.pi * 1.72, 9, grey_d)
    arc(592, 398, 40, math.pi * 1.28, math.pi * 1.88, 9, grey_d)
    # muzzle, tiny "o" mouth of denial
    ellipse(512, 548, 76, 50, (226, 228, 238))
    polygon([(494, 520), (530, 520), (512, 540)], (226, 110, 128))
    ocircle(512, 572, 15, (120, 52, 64), 5)
    # whiskers
    for dy, bend in [(-12, -30), (10, 18)]:
        line(448, 538 + dy, 330, 528 + dy + bend, 6, WHITE, 230)
        line(576, 538 + dy, 694, 528 + dy + bend, 6, WHITE, 230)
    # blush of the caught
    ellipse(392, 540, 34, 19, (250, 160, 150), 150)
    ellipse(632, 540, 34, 19, (250, 160, 150), 150)
    # planted paw on the keys, front and centre
    line(612, 686, 540, 800, 70, INK)
    line(612, 686, 540, 800, 54, grey)
    oellipse(532, 824, 68, 44, grey, 7)
    for tx in (-40, -14, 14, 40):
        line(532 + tx, 798, 532 + tx, 828, 7, grey_d)
    ellipse(532, 846, 34, 16, (226, 228, 238))
    # press motion marks around the planted paw
    for mx, my in [(438, 790), (628, 790), (532, 738)]:
        line(mx, my - 16, mx, my + 16, 8, (255, 220, 150))


def main():
    background_and_screen()
    keyboard()
    cat()
    os.makedirs("/output", exist_ok=True)
    save_png("/output/entry.png")


if __name__ == "__main__":
    main()
