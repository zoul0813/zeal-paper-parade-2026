#!/usr/bin/env python3
"""PAPER PARADE / HOLIDAY 2026 -- plate + sprite generator.

Cut-paper Mexican folk-art puppet theatre, rendered procedurally with Pillow.
Every output is an indexed GIF sharing ONE 32-colour palette, in the same order:

    index 0  ink (plates)  / transparent (sprites.gif)
    index 1  deep plum stage sky
    index 2  marigold

Run:  python3 tools/gen_art.py            -> writes *.gif in assets/
      python3 tools/gen_art.py --preview  -> also writes 3x PNG previews to assets/preview/
"""
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
W, H = 320, 192

# ---------------------------------------------------------------- palette
PAL = [
    (0x14, 0x0A, 0x1C),  # 0  INK  (transparent in sprites)
    (0x3A, 0x14, 0x4E),  # 1  SKY  deep plum stage sky
    (0xFF, 0xA8, 0x1C),  # 2  MARI marigold
    (0x58, 0x22, 0x6A),  # 3  PLUM
    (0x86, 0x3A, 0x96),  # 4  VIOL
    (0x24, 0x0C, 0x30),  # 5  SHAD cast shadow / sprite outline
    (0xE8, 0x1E, 0x7A),  # 6  ROSA rosa mexicano
    (0xFF, 0x7C, 0xBC),  # 7  PINK
    (0xD8, 0x24, 0x2C),  # 8  RED
    (0x8C, 0x12, 0x2A),  # 9  MARO
    (0xFF, 0x64, 0x1E),  # 10 ORNG
    (0xFF, 0xE2, 0x4A),  # 11 YELL
    (0xFF, 0xF3, 0xD6),  # 12 CREAM
    (0xFF, 0xFF, 0xFF),  # 13 WHITE
    (0x1C, 0xC4, 0xC0),  # 14 TURQ
    (0x0C, 0x76, 0x84),  # 15 TEAL
    (0x28, 0x4C, 0xD0),  # 16 COB  cobalt
    (0x74, 0xB0, 0xFF),  # 17 SKYB
    (0x1C, 0x24, 0x66),  # 18 NAVY
    (0x30, 0xB4, 0x4C),  # 19 GRN
    (0x14, 0x6A, 0x3A),  # 20 PINE
    (0xB0, 0xE4, 0x44),  # 21 LIME
    (0x7C, 0x40, 0x22),  # 22 BRWN
    (0xCC, 0x88, 0x4A),  # 23 TAN
    (0xB4, 0x6C, 0x10),  # 24 GOLD
    (0xC8, 0xB4, 0xE0),  # 25 LILAC
    (0xD4, 0xEC, 0xFA),  # 26 ICE
    (0xA8, 0x1E, 0xA8),  # 27 MAG
    (0xFF, 0xBC, 0x8C),  # 28 PEACH
    (0x0E, 0x42, 0x4A),  # 29 DTEAL
    (0x4A, 0x2A, 0x18),  # 30 DBRN
    (0x6C, 0x7C, 0xB0),  # 31 SLATE
]
(INK, SKY, MARI, PLUM, VIOL, SHAD, ROSA, PINK, RED, MARO, ORNG, YELL, CREAM,
 WHITE, TURQ, TEAL, COB, SKYB, NAVY, GRN, PINE, LIME, BRWN, TAN, GOLD, LILAC,
 ICE, MAG, PEACH, DTEAL, DBRN, SLATE) = range(32)
FLATPAL = [c for rgb in PAL for c in rgb]
assert len(PAL) == 32

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def dith(x, y, t):
    """True when ordered-dither threshold t (0..1) is reached at x,y."""
    return t * 16 > BAYER[y & 3][x & 3] + 0.5


# ---------------------------------------------------------------- masks
def grow(m, r=1):
    for _ in range(r):
        m = m.filter(ImageFilter.MaxFilter(3))
    return m


def shrink(m, r=1):
    for _ in range(r):
        m = m.filter(ImageFilter.MinFilter(3))
    return m


def shift(m, dx, dy):
    o = Image.new('L', m.size, 0)
    o.paste(m, (dx, dy))
    return o


def union(*ms):
    o = ms[0]
    for m in ms[1:]:
        o = ImageChops.lighter(o, m)
    return o


def minus(a, b):
    return ImageChops.subtract(a, b)


def star_pts(cx, cy, R, r, n=5, rot=-90.0):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180.0 / n)
        rad = R if i % 2 == 0 else r
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return pts


class Plate:
    def __init__(self, w=W, h=H, bg=SKY):
        self.w, self.h = w, h
        self.im = Image.new('P', (w, h), bg)
        self.im.putpalette(FLATPAL)

    def mask(self):
        m = Image.new('L', (self.w, self.h), 0)
        return m, ImageDraw.Draw(m)

    def fill(self, m, f):
        if isinstance(f, int):
            self.im.paste(f, (0, 0, self.w, self.h), m)
            return
        bb = m.getbbox()
        if not bb:
            return
        x0, y0, x1, y1 = bb
        tile = Image.new('P', (x1 - x0, y1 - y0), 0)
        px = tile.load()
        for y in range(y0, y1):
            for x in range(x0, x1):
                px[x - x0, y - y0] = f(x, y)
        self.im.paste(tile, (x0, y0), m.crop(bb))

    def cut(self, m, f, ink=INK, ow=1, sh=(2, 2), shc=SHAD):
        """Cut-paper layer: cast shadow, ink edge, then fill."""
        om = grow(m, ow) if (ink is not None and ow) else m
        if sh:
            self.fill(shift(om, *sh), shc)
        if ink is not None:
            self.fill(om, ink)
        self.fill(m, f)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.im.putpixel((int(x), int(y)), c)

    def vgrad(self, stops):
        def f(x, y):
            for (ya, ca), (yb, cb) in zip(stops, stops[1:]):
                if y < yb:
                    t = (y - ya) / max(1, yb - ya)
                    return cb if dith(x, y, t) else ca
            return stops[-1][1]
        m, d = self.mask()
        d.rectangle((0, 0, self.w, self.h), fill=255)
        self.fill(m, f)

    def save(self, name, transparent=False):
        path = os.path.join(OUT, name)
        kw = {'optimize': False}
        if transparent:
            kw['transparency'] = 0
        self.im.save(path, **kw)
        return path


# ---------------------------------------------------------------- fonts
# Chunky 80s bitmap type: 7 rows, double-width verticals, proportional.
FONT = {
    'A': [".#####.", "##...##", "##...##", "#######", "##...##", "##...##", "##...##"],
    'B': ["######.", "##...##", "##...##", "######.", "##...##", "##...##", "######."],
    'C': [".#####.", "##...##", "##.....", "##.....", "##.....", "##...##", ".#####."],
    'D': ["#####..", "##..##.", "##...##", "##...##", "##...##", "##..##.", "#####.."],
    'E': ["#######", "##.....", "##.....", "######.", "##.....", "##.....", "#######"],
    'F': ["#######", "##.....", "##.....", "######.", "##.....", "##.....", "##....."],
    'G': [".#####.", "##...##", "##.....", "##.####", "##...##", "##...##", ".######"],
    'H': ["##...##", "##...##", "##...##", "#######", "##...##", "##...##", "##...##"],
    'I': ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "######"],
    'K': ["##...##", "##..##.", "##.##..", "####...", "##.##..", "##..##.", "##...##"],
    'L': ["##.....", "##.....", "##.....", "##.....", "##.....", "##.....", "#######"],
    'M': ["##...##", "###.###", "#######", "##.#.##", "##...##", "##...##", "##...##"],
    'N': ["##...##", "###..##", "####.##", "##.####", "##..###", "##...##", "##...##"],
    'O': [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    'P': ["######.", "##...##", "##...##", "######.", "##.....", "##.....", "##....."],
    'R': ["######.", "##...##", "##...##", "######.", "##.##..", "##..##.", "##...##"],
    'S': [".#####.", "##...##", "##.....", ".#####.", ".....##", "##...##", ".#####."],
    'T': ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."],
    'U': ["##...##", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    'V': ["##...##", "##...##", "##...##", "##...##", ".##.##.", "..###..", "...#..."],
    'W': ["##...##", "##...##", "##...##", "##.#.##", "#######", "###.###", "##...##"],
    'Y': ["##..##", "##..##", "##..##", ".####.", "..##..", "..##..", "..##.."],
    'Z': ["#######", "....##.", "...##..", "..##...", ".##....", "##.....", "#######"],
    '!': ["##", "##", "##", "##", "##", "..", "##"],
    '¡': ["##", "..", "##", "##", "##", "##", "##"],
    '0': [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##", ".#####."],
    '2': [".#####.", "##...##", ".....##", "...###.", ".###...", "##.....", "#######"],
    '6': ["..####.", ".##....", "##.....", "######.", "##...##", "##...##", ".#####."],
    '8': [".#####.", "##...##", "##...##", ".#####.", "##...##", "##...##", ".#####."],
    '-': ["....", "....", "....", "####", "....", "....", "...."],
    '7': ["#######", "##...##", "....##.", "...##..", "..##...", "..##...", "..##..."],
}

# 16x16 hand-set Hanzi for 新年快乐
CJK = {
    '新': [
        "...#..........#.",
        "....#.......##..",
        "#######..###....",
        ".#...#...#......",
        "..#.#....#......",
        "#######..#......",
        "...#.....#######",
        "...#.....#....#.",
        "#######..#....#.",
        "...#.....#....#.",
        "..###....#....#.",
        ".#.#.#...#....#.",
        "#..#..#..#....#.",
        "...#....#.....#.",
        "...#...#......#.",
        "..##..........#.",
    ],
    '年': [
        "....#...........",
        "...#............",
        "..#############.",
        ".#......#.......",
        "#.......#.......",
        "...###########..",
        "...#....#.......",
        "...#....#.......",
        "...#....#.......",
        "################",
        "........#.......",
        "........#.......",
        "........#.......",
        "........#.......",
        "........#.......",
        "........#.......",
    ],
    '快': [
        "..#.......#.....",
        "..#.......#.....",
        "..#.......#.....",
        "..#.#..#######..",
        "#.#.#.....#..#..",
        "#.#.......#..#..",
        "..#.......#..#..",
        "..#...##########",
        "..#.......#.....",
        "..#......#.#....",
        "..#.....#...#...",
        "..#....#.....#..",
        "..#...#.......#.",
        "..#..#.........#",
        "..#.............",
        "..#.............",
    ],
    '乐': [
        "...........###..",
        "......#####.....",
        ".....#..........",
        ".....#..#.......",
        ".....#..#.......",
        ".....#..#.......",
        "################",
        "........#.......",
        "........#.......",
        "...#....#...#...",
        "..#.....#....#..",
        ".#......#.....#.",
        "#.......#......#",
        "........#.......",
        "......#.#.......",
        ".......##.......",
    ],
}


def glyph(ch):
    rows = FONT[ch]
    return rows


def text_cells(s, gap=1, space=4):
    """Return list of (col,row) on cells and total width in cells."""
    cells, x = [], 0
    for i, ch in enumerate(s):
        if ch == ' ':
            x += space
            continue
        rows = glyph(ch)
        for r, line in enumerate(rows):
            for c, v in enumerate(line):
                if v == '#':
                    cells.append((x + c, r))
        x += len(rows[0]) + gap
    return cells, x - gap


def text_width(s, scale, gap=1, space=4):
    return text_cells(s, gap, space)[1] * scale


def draw_text(pl, s, x, y, scale, top, bot, hi=None, border=CREAM, bw=2,
              sh=(3, 3), anchor='c', gap=1, space=4, mid=None):
    cells, wc = text_cells(s, gap, space)
    tw, th = wc * scale, 7 * scale
    if anchor == 'c':
        x -= tw // 2
    elif anchor == 'r':
        x -= tw
    m, d = pl.mask()
    on = set(cells)
    for c, r in cells:
        d.rectangle((x + c * scale, y + r * scale,
                     x + c * scale + scale - 1, y + r * scale + scale - 1), fill=255)
    m1 = grow(m, 1)
    if border is not None:
        pl.cut(grow(m1, bw), border, ink=INK, ow=1, sh=sh)
        pl.fill(m1, INK)
    else:
        pl.cut(m, INK, ink=INK, ow=1, sh=sh)
    mid = bot if mid is None else mid
    split = y + th * 0.5

    def f(px, py):
        if py < split - scale * 0.5:
            return top
        if py < split + scale * 0.5:
            return mid if (px + py) & 1 else top
        return bot
    pl.fill(m, f)
    if hi is not None:
        for c, r in cells:
            if (c, r - 1) not in on:
                for k in range(scale):
                    pl.px(x + c * scale + k, y + r * scale, hi)
            if (c - 1, r) not in on and scale >= 3:
                for k in range(scale):
                    pl.px(x + c * scale, y + r * scale + k, hi)
    return (x, y, x + tw, y + th)


# ---------------------------------------------------------------- motifs
def stars_bg(pl, seed, n, y0=0, y1=H, x0=0, x1=W):
    rnd = random.Random(seed)
    for i in range(n):
        x, y = rnd.randrange(x0, x1), rnd.randrange(y0, y1)
        c = rnd.choice([CREAM, LILAC, YELL, LILAC, PINK])
        pl.px(x, y, c)
        if i % 7 == 0:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                pl.px(x + dx, y + dy, LILAC if c != LILAC else VIOL)
            pl.px(x, y, WHITE)


def string_line(pl, x0, y0, x1, y1, col=LILAC):
    m, d = pl.mask()
    d.line((x0, y0, x1, y1), fill=255)
    pl.fill(shift(m, 1, 1), SHAD)
    pl.fill(m, col)


def star5(pl, cx, cy, R, col, hole=True, inner=None, sh=(2, 2), n=5):
    m, d = pl.mask()
    d.polygon(star_pts(cx, cy, R, R * 0.45, n), fill=255)
    if inner is not None:
        pl.cut(m, col, sh=sh)
        m2, d2 = pl.mask()
        d2.polygon(star_pts(cx, cy, R * 0.55, R * 0.25, n), fill=255)
        pl.fill(m2, inner)
    else:
        if hole and R >= 7:
            d.ellipse((cx - R * 0.22, cy - R * 0.22, cx + R * 0.22, cy + R * 0.22), fill=0)
        pl.cut(m, col, sh=sh)


def hanging_star(pl, x, y, R, col, inner=None, top=0):
    string_line(pl, x, top, x, y - R)
    star5(pl, x, y, R, col, inner=inner)


def flower(pl, cx, cy, r, cols=(ORNG, MARI, YELL), sh=(2, 2), n=10):
    """Cempasuchil: layered scalloped rosette."""
    for k, col in enumerate(cols):
        rr = r * (1.0, 0.68, 0.36)[k]
        m, d = pl.mask()
        d.ellipse((cx - rr * 0.8, cy - rr * 0.8, cx + rr * 0.8, cy + rr * 0.8), fill=255)
        br = max(1.2, rr * 0.32)
        nn = max(5, int(n * (1.0, 0.8, 0.6)[k]))
        for i in range(nn):
            a = 2 * math.pi * i / nn + k * 0.4
            bx, by = cx + math.cos(a) * rr * 0.75, cy + math.sin(a) * rr * 0.75
            d.ellipse((bx - br, by - br, bx + br, by + br), fill=255)
        pl.cut(m, col, sh=sh if k == 0 else (1, 1))


def nochebuena(pl, cx, cy, r):
    """Poinsettia: two rings of pointed bracts."""
    for ring, (col, rr, rot) in enumerate(((MARO, r, 0), (RED, r * 0.78, 30))):
        m, d = pl.mask()
        for i in range(6):
            a = math.radians(rot + i * 60)
            tip = (cx + math.cos(a) * rr, cy + math.sin(a) * rr)
            ln = (cx + math.cos(a + 0.5) * rr * 0.45, cy + math.sin(a + 0.5) * rr * 0.45)
            rn = (cx + math.cos(a - 0.5) * rr * 0.45, cy + math.sin(a - 0.5) * rr * 0.45)
            d.polygon([(cx, cy), ln, tip, rn], fill=255)
        pl.cut(m, col, sh=(2, 2) if ring == 0 else (1, 1))
        # leaf veins
        for i in range(6):
            a = math.radians(rot + i * 60)
            for t in range(3, int(rr * 0.8)):
                pl.px(cx + math.cos(a) * t, cy + math.sin(a) * t, MARO if ring else RED)
    for dx, dy in ((0, 0), (-2, -1), (2, -1), (-1, 2), (1, 2), (0, -2)):
        pl.px(cx + dx, cy + dy, YELL)
    pl.px(cx, cy, GRN)


def luminaria(pl, x, yb, w=12, h=16, glow=True):
    if glow:
        m, d = pl.mask()
        d.ellipse((x - w - 4, yb - 5, x + w + 4, yb + 4), fill=255)
        pl.fill(m, lambda px, py: ORNG if dith(px, py, 0.35) else pl.im.getpixel((px, py)))
    m, d = pl.mask()
    hw = w // 2
    top = yb - h
    pts = [(x - hw, yb), (x + hw, yb), (x + hw - 1, top + 2)]
    for i in range(hw * 2 - 1, -1, -2):
        pts.append((x - hw + i, top + (0 if (i // 2) % 2 else 2)))
    pts.append((x - hw + 1, top + 2))
    d.polygon(pts, fill=255)
    pl.cut(m, lambda px, py: TAN if px < x - hw + 3 else (PEACH if py < yb - h * 0.45 else (MARI if dith(px, py, 0.4) else PEACH)), sh=(2, 1))
    # folded lip
    for xx in range(x - hw + 1, x + hw):
        pl.px(xx, top + 3, CREAM)
    # cut-out glowing star
    m, d = pl.mask()
    cy = yb - h * 0.42
    d.polygon(star_pts(x, cy, 4.2, 1.8), fill=255)
    d.rectangle((x - 3, yb - 3, x - 3, yb - 3), fill=255)
    d.rectangle((x + 3, yb - 3, x + 3, yb - 3), fill=255)
    pl.fill(grow(m, 1), ORNG)
    pl.fill(m, YELL)
    pl.px(x, int(cy), WHITE)


PICADO_MOTIFS = 5


def picado(pl, p0, p1, sag, n, fw=16, fh=19, cols=(ROSA, TURQ, MARI, LIME, ORNG, VIOL, PINK),
           seed=0, string=CREAM, start=0, skip=()):
    (x0, y0), (x1, y1) = p0, p1

    def pt(t):
        return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)
    m, d = pl.mask()
    prev = pt(0)
    for i in range(1, 121):
        cur = pt(i / 120)
        d.line((prev, cur), fill=255)
        prev = cur
    pl.fill(shift(m, 0, 1), INK)
    pl.fill(m, string)
    for i in range(n):
        if i in skip:
            continue
        t = (i + 0.5) / n
        cx, cy = pt(t)
        L, T = int(round(cx - fw / 2)), int(round(cy))
        R, B = L + fw - 1, T + fh - 1
        m, d = pl.mask()
        d.rectangle((L, T, R, B), fill=255)
        for k in range(0, fw, 4):  # tooth fringe
            d.polygon([(L + k, B), (L + k + 2, B + 3), (L + k + 3, B)], fill=255)
        # perforated border
        for xx in range(L + 2, R - 1, 3):
            d.point((xx, T + 2), fill=0)
        for yy in range(T + 4, B - 1, 3):
            d.point((L + 2, yy), fill=0)
            d.point((R - 2, yy), fill=0)
        mcx, mcy = (L + R) / 2, T + fh * 0.52
        motif = (i + start) % PICADO_MOTIFS
        if motif == 0:  # flower
            d.ellipse((mcx - 1.5, mcy - 1.5, mcx + 1.5, mcy + 1.5), fill=0)
            for k in range(6):
                a = k * math.pi / 3
                px_, py_ = mcx + math.cos(a) * 4.6, mcy + math.sin(a) * 4.6
                d.ellipse((px_ - 1.2, py_ - 1.2, px_ + 1.2, py_ + 1.2), fill=0)
        elif motif == 1:  # star
            d.polygon(star_pts(mcx, mcy, 6, 2.6), fill=0)
        elif motif == 2:  # diamond lattice
            for gy in (-4, 0, 4):
                for gx in (-4, 0, 4):
                    if (gx + gy) % 8 == 0:
                        cxx, cyy = mcx + gx, mcy + gy
                        d.polygon([(cxx, cyy - 2), (cxx + 2, cyy), (cxx, cyy + 2), (cxx - 2, cyy)], fill=0)
        elif motif == 3:  # sun ring
            d.ellipse((mcx - 5, mcy - 5, mcx + 5, mcy + 5), outline=0, width=2)
            d.point((mcx, mcy), fill=0)
            d.point((mcx + 1, mcy), fill=0)
        else:  # dove-ish heart
            d.ellipse((mcx - 5, mcy - 4, mcx, mcy + 1), fill=0)
            d.ellipse((mcx, mcy - 4, mcx + 5, mcy + 1), fill=0)
            d.polygon([(mcx - 5, mcy - 1), (mcx + 5, mcy - 1), (mcx, mcy + 5)], fill=0)
        col = cols[(i + start) % len(cols)]
        pl.cut(m, col, ink=None, sh=(2, 3))
        for xx in range(L, R + 1):  # glue fold
            pl.px(xx, T, col if xx & 1 else string)


def valance(pl, y, col, shade, trim, r=8, holes=True):
    for layer, (c, rr, yy) in enumerate(((trim, r + 2, y + 2), (col, r, y))):
        m, d = pl.mask()
        d.rectangle((0, 0, pl.w, yy), fill=255)
        for x in range(0, pl.w + 2 * r, 2 * r):
            d.ellipse((x - rr, yy - rr, x + rr, yy + rr), fill=255)
            if layer == 1 and holes:
                d.polygon([(x, yy + 1), (x + 2, yy + 3), (x, yy + 5), (x - 2, yy + 3)], fill=0)
        if layer == 0:
            pl.cut(m, c, sh=(0, 3))
        else:
            pl.cut(m, lambda px, py: shade if ((px + r) % (2 * r)) in (0, 1, 2 * r - 1) else c,
                   ink=INK, sh=None)
    for x in range(r, pl.w, 2 * r):  # tassels between scallops
        string_line(pl, x, y + 2, x, y + 7, MARI)
        m, d = pl.mask()
        d.ellipse((x - 1, y + 7, x + 1, y + 10), fill=255)
        pl.cut(m, ROSA if (x // (2 * r)) & 1 else TURQ, sh=(1, 1))


def curtain(pl, side, col, shade, trim=MARI, tie=100, top_w=52, waist=16, bot_w=34, folds=4.0):
    def wid(yy):
        if yy < tie:
            t = yy / tie
            t = t * t * (3 - 2 * t)
            return top_w + (waist - top_w) * t
        return waist + (bot_w - waist) * ((yy - tie) / (pl.h - tie)) ** 0.7
    pts = [(-1, -1)] + [(wid(yy), yy) for yy in range(0, pl.h + 1, 2)] + [(-1, pl.h)]
    m, d = pl.mask()
    d.polygon(pts, fill=255)
    if side == 'r':
        m = m.transpose(Image.FLIP_LEFT_RIGHT)

    def f(px, py):
        x = px if side == 'l' else pl.w - 1 - px
        u = x / max(1.0, wid(py))
        v = (u * folds) % 1.0
        if v < 0.22:
            return shade
        if v < 0.32:
            return shade if dith(px, py, 0.5) else col
        return col
    pl.cut(grow(m, 2), trim, sh=(3, 0) if side == 'l' else (-3, 0))
    pl.fill(m, f)
    # tie-back cord + tassel
    tx = int(wid(tie))
    if side == 'r':
        tx = pl.w - 1 - tx
    m, d = pl.mask()
    d.ellipse((tx - 4, tie - 3, tx + 4, tie + 3), fill=255)
    d.rectangle((min(tx, pl.w - tx) if side == 'l' else tx, tie - 2, tx, tie + 2), fill=255)
    pl.cut(m, MARI, sh=(1, 2))
    m, d = pl.mask()
    d.polygon([(tx - 1, tie + 3), (tx + 1, tie + 3), (tx + 4, tie + 14), (tx - 4, tie + 14)], fill=255)
    pl.cut(m, lambda px, py: ORNG if px & 1 else MARI, sh=(1, 2))


def stage_floor(pl, y0, apron=MARO, trim=MARI, light=TAN, dark=BRWN):
    vy = y0 - 140

    def f(px, py):
        u = (px - 160) / (py - vy) * 9.0
        fr = u - math.floor(u)
        if fr < 0.06 or fr > 0.97:
            return DBRN
        board = int(math.floor(u))
        rowseg = int((py - y0) // 7 + (board & 1) * 3)
        if (py - y0) % 7 == 0 and rowseg % 3 == 0:
            return DBRN
        return light if board & 1 else (dark if dith(px, py, 0.25) else light)
    m, d = pl.mask()
    d.rectangle((0, y0, pl.w, pl.h), fill=255)
    pl.fill(m, f)
    for x in range(pl.w):
        pl.px(x, y0, DBRN)
        pl.px(x, y0 + 1, SHAD)
    # front apron with scalloped trim
    ay = pl.h - 11
    m, d = pl.mask()
    d.rectangle((0, ay, pl.w, pl.h), fill=255)
    pl.cut(m, lambda px, py: apron, sh=None)
    m, d = pl.mask()
    for x in range(0, pl.w + 8, 8):
        d.pieslice((x - 4, ay - 4, x + 4, ay + 4), 0, 180, fill=255)
    pl.cut(m, trim, sh=(0, 1))
    for x in range(4, pl.w, 8):
        m, d = pl.mask()
        d.polygon([(x, ay + 4), (x + 2, ay + 6), (x, ay + 8), (x - 2, ay + 6)], fill=255)
        pl.fill(m, YELL)


def ribbon(pl, x0, x1, y, h, col, back, tail=14):
    # back tails
    for side in (0, 1):
        m, d = pl.mask()
        if side == 0:
            xa = x0 - tail
            d.polygon([(xa, y + 5), (x0 + 6, y + 5), (x0 + 6, y + h + 5), (xa, y + h + 5), (xa + 6, y + 5 + h // 2)], fill=255)
        else:
            xa = x1 + tail
            d.polygon([(x1 - 6, y + 5), (xa, y + 5), (xa - 6, y + 5 + h // 2), (xa, y + h + 5), (x1 - 6, y + h + 5)], fill=255)
        pl.cut(m, back, sh=(2, 2))
    m, d = pl.mask()
    d.rectangle((x0, y, x1, y + h), fill=255)
    pl.cut(m, lambda px, py: col if (py - y) > 1 and (py - y) < h - 1 else MARI, sh=(2, 3))
    for x in range(x0 + 2, x1 - 1, 4):
        pl.px(x, y + 3, back)
        pl.px(x, y + h - 3, back)


# ---------------------------------------------------------------- TITLE
def scene_title():
    pl = Plate()
    pl.vgrad([(0, SKY), (60, SKY), (128, PLUM), (152, VIOL)])
    stars_bg(pl, 11, 90, 0, 150)
    # cut-paper sun medallion behind the marquee
    cx, cy = 160, 80
    m, d = pl.mask()
    for i in range(24):
        a0 = math.radians(i * 15 - 3.5)
        a1 = math.radians(i * 15 + 3.5)
        R = 84 if i % 2 == 0 else 70
        tip = math.radians(i * 15)
        d.polygon([(cx + math.cos(a0) * 40, cy + math.sin(a0) * 40),
                   (cx + math.cos(tip) * R, cy + math.sin(tip) * R),
                   (cx + math.cos(a1) * 40, cy + math.sin(a1) * 40)], fill=255)
    pl.cut(m, lambda px, py: ORNG if (int(math.degrees(math.atan2(py - cy, px - cx)) + 360 + 7.5) // 15) % 2 else MARI, sh=(3, 3))
    m, d = pl.mask()
    d.ellipse((cx - 50, cy - 50, cx + 50, cy + 50), fill=255)
    for i in range(20):
        a = 2 * math.pi * i / 20
        d.ellipse((cx + math.cos(a) * 49 - 5, cy + math.sin(a) * 49 - 5,
                   cx + math.cos(a) * 49 + 5, cy + math.sin(a) * 49 + 5), fill=255)
        hx, hy = cx + math.cos(a) * 46, cy + math.sin(a) * 46
        d.ellipse((hx - 1.5, hy - 1.5, hx + 1.5, hy + 1.5), fill=0)
    pl.cut(m, ROSA, sh=(3, 3))
    m, d = pl.mask()
    d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=255)
    pl.cut(m, lambda px, py: MAG if dith(px, py, 0.35) else ROSA, ink=MARO, sh=None)

    # hanging puppet stars
    hanging_star(pl, 52, 62, 10, YELL, inner=MARI)
    hanging_star(pl, 270, 50, 11, TURQ, inner=WHITE)
    hanging_star(pl, 82, 104, 6, PINK)
    hanging_star(pl, 240, 108, 7, LIME)

    stage_floor(pl, 148)
    # flowers + poinsettias on stage
    for x, y in ((66, 150), (254, 150)):
        m, d = pl.mask()
        d.polygon([(x - 9, y + 2), (x + 9, y + 2), (x + 6, y + 18), (x - 6, y + 18)], fill=255)
        d.rectangle((x - 11, y, x + 11, y + 4), fill=255)
        pl.cut(m, lambda px, py, x=x, y=y: ORNG if py < y + 5 else (TAN if (px - x) % 6 < 3 else ORNG), sh=(3, 2))
        for k in range(-8, 9, 4):
            pl.px(x + k, y + 9, CREAM)
            pl.px(x + k + 1, y + 11, TURQ)
        nochebuena(pl, x - 6, y - 8, 13)
        nochebuena(pl, x + 8, y - 4, 11)
        nochebuena(pl, x + 1, y - 18, 11)
    for x in (108, 132, 188, 212):
        luminaria(pl, x, 172, 12, 16)
    flower(pl, 160, 170, 9)
    flower(pl, 146, 176, 6, cols=(ROSA, PINK, YELL))
    flower(pl, 174, 176, 6, cols=(ROSA, PINK, YELL))

    draw_text(pl, "PAPER", 160, 44, 4, YELL, MARI, hi=WHITE, mid=ORNG)
    draw_text(pl, "PARADE", 160, 81, 4, PINK, ROSA, hi=WHITE, mid=MAG)
    # pull anchors to centre
    ribbon(pl, 58, 262, 117, 22, TURQ, TEAL, tail=18)
    draw_text(pl, "HOLIDAY 2026", 160, 121, 2, WHITE, YELL, border=None, sh=(1, 1))
    ribbon(pl, 47, 273, 146, 32, PINE, DTEAL, tail=12)
    draw_text(pl, "HAPPY HOLIDAYS", 160, 149, 2, WHITE, CREAM, border=None, sh=(1, 1))
    draw_text(pl, "TO THE ZEAL 8-BIT COMMUNITY!", 160, 167, 1, YELL, YELL, border=None, sh=(1, 1))
    picado(pl, (-4, 15), (324, 15), 5, 17, fw=14, fh=13, start=1)
    curtain(pl, 'l', RED, MARO, trim=MARI, tie=104, top_w=44, waist=12, bot_w=24)
    curtain(pl, 'r', RED, MARO, trim=MARI, tie=104, top_w=44, waist=12, bot_w=24)
    valance(pl, 6, TURQ, TEAL, MARI, r=8)
    return pl


def _center_text_fix():
    pass


# ---------------------------------------------------------------- CANDLES
CANDLE_X = [96, 112, 128, 144, 160, 176, 192, 208, 224]


def star_of_david(pl, cx, cy, R, col, inner=None):
    m, d = pl.mask()
    for rot in (-90, 90):
        pts = [(cx + math.cos(math.radians(rot + k * 120)) * R,
                cy + math.sin(math.radians(rot + k * 120)) * R) for k in range(3)]
        d.polygon(pts, fill=255)
    hx = [(cx + math.cos(math.radians(30 + k * 60)) * R * 0.38,
           cy + math.sin(math.radians(30 + k * 60)) * R * 0.38) for k in range(6)]
    d.polygon(hx, fill=0)
    pl.cut(m, col, sh=(2, 2))
    if inner is not None:
        pl.px(cx, cy, inner)


def dreidel(pl, x, yb, col, side):
    m, d = pl.mask()
    d.rectangle((x - 1, yb - 30, x + 1, yb - 24), fill=255)
    d.polygon([(x - 9, yb - 24), (x + 9, yb - 24), (x + 9, yb - 10), (x, yb), (x - 9, yb - 10)], fill=255)
    pl.cut(m, lambda px, py: side if px > x + 3 else col, sh=(3, 2))
    star_of_david(pl, x - 2, yb - 17, 4, ICE)
    for xx in range(x - 8, x + 3):
        pl.px(xx, yb - 23, SKYB)


def scene_candles():
    pl = Plate()
    pl.vgrad([(0, SKY), (110, SKY), (170, PLUM)])
    # wallpaper: faint lattice of plum diamonds
    m, d = pl.mask()
    for yy in range(4, 170, 16):
        for xx in range(0 if (yy // 16) % 2 else 8, W, 16):
            d.polygon([(xx, yy - 2), (xx + 2, yy), (xx, yy + 2), (xx - 2, yy)], fill=255)
    pl.fill(m, PLUM)
    # arched window
    cx = 160
    m, d = pl.mask()
    d.ellipse((66, 66, 254, 254), fill=255)
    d.rectangle((66, 160, 254, 172), fill=255)
    m.paste(0, (0, 173, W, H))
    frame = grow(m, 5)
    pl.cut(frame, lambda px, py: LILAC if (px // 6 + py // 6) % 2 else ICE, sh=(3, 3))
    pl.fill(grow(m, 1), INK)
    pl.fill(m, lambda px, py: (COB if dith(px, py, (py - 66) / 120.0) else NAVY))
    stars_bg(pl, 4, 60, 70, 165, 80, 240)
    # window muntins: cut-paper star lattice
    for (sx, sy, r) in ((112, 120, 5), (208, 120, 5), (136, 84, 4), (184, 84, 4), (160, 140, 3), (124, 150, 3), (196, 150, 3)):
        star_of_david(pl, sx, sy, r, ICE)
    # crescent moon in window
    m, d = pl.mask()
    d.ellipse((206, 80, 222, 96), fill=255)
    d.ellipse((211, 76, 227, 92), fill=0)
    pl.cut(m, CREAM, sh=(1, 1))

    # side hanging stars of David (puppet strings)
    for x, y, r, c in ((20, 92, 11, ICE), (300, 92, 11, ICE), (44, 126, 8, SKYB), (276, 126, 8, SKYB),
                       (20, 140, 6, MARI), (300, 140, 6, MARI)):
        string_line(pl, x, 0, x, y - r)
        star_of_david(pl, x, y, r, c)

    # table with lace cloth
    m, d = pl.mask()
    d.rectangle((0, 170, W, H), fill=255)
    pl.cut(m, lambda px, py: COB if (px // 4) % 2 or py > 186 else (COB if dith(px, py, 0.6) else NAVY), sh=None)
    m, d = pl.mask()
    d.rectangle((0, 168, W, 172), fill=255)
    for x in range(0, W + 10, 10):
        d.ellipse((x - 5, 168, x + 5, 180), fill=255)
        d.ellipse((x - 1.5, 173, x + 1.5, 176), fill=0)
    pl.cut(m, WHITE, sh=(0, 2))
    for x in range(5, W, 10):
        pl.px(x, 171, SKYB)

    # ---- menorah
    gold = lambda px, py: GOLD if dith(px, py, 0.35) and px > 160 else MARI
    m, d = pl.mask()
    cup_y = 121
    for k in range(1, 5):
        rx = 16 * k
        ry = int(rx * 0.62)
        d.arc((cx - rx, cup_y + 3 - ry, cx + rx, cup_y + 3 + ry), 0, 180, fill=255, width=4)
    d.rectangle((cx - 3, 108, cx + 3, 170), fill=255)       # stem
    for by in (130, 146, 158):                                  # knops
        d.ellipse((cx - 6, by - 3, cx + 6, by + 3), fill=255)
    d.polygon([(cx - 10, 162), (cx + 10, 162), (cx + 22, 172), (cx - 22, 172)], fill=255)
    d.rectangle((cx - 30, 172, cx + 30, 176), fill=255)
    for x in CANDLE_X:                                         # cups
        cy = cup_y if x != cx else 105
        d.ellipse((x - 5, cy - 1, x + 5, cy + 5), fill=255)
    pl.cut(m, gold, sh=(3, 3))
    # highlights
    for k in range(1, 5):
        rx = 16 * k
        ry = int(rx * 0.62)
        mm, dd = pl.mask()
        dd.arc((cx - rx + 3, cup_y + 6 - ry, cx + rx - 3, cup_y + ry), 10, 170, fill=255, width=1)
        pl.fill(mm, YELL)
    for x in CANDLE_X:
        cy = cup_y if x != cx else 105
        for xx in range(x - 3, x + 3):
            pl.px(xx, cy, YELL)
            pl.px(xx, cy + 1, GOLD)
    for xx in range(cx - 28, cx + 29, 4):
        pl.px(xx, 174, YELL)
    for by in (130, 146, 158):
        for xx in range(cx - 4, cx + 1):
            pl.px(xx, by - 2, YELL)
    # candles (unlit)
    for i, x in enumerate(CANDLE_X):
        top = 106 if x != cx else 91
        bot = cup_y if x != cx else 105
        m, d = pl.mask()
        d.rectangle((x - 2, top, x + 2, bot), fill=255)
        if x == cx:
            pl.cut(m, lambda px, py: CREAM if (px + py) % 4 < 2 else MARI, sh=(2, 1))
        else:
            c2 = SKYB if i % 2 else TURQ
            pl.cut(m, lambda px, py, c2=c2: WHITE if (px + py) % 4 < 2 else c2, sh=(2, 1))
        pl.px(x, top - 1, INK)        # wick
        pl.px(x, top - 2, INK)
    dreidel(pl, 40, 167, COB, NAVY)
    dreidel(pl, 284, 167, TURQ, TEAL)
    for x, y in ((62, 166), (68, 167), (258, 166), (252, 167), (64, 163)):
        m, d = pl.mask()
        d.ellipse((x - 3, y - 2, x + 3, y + 2), fill=255)
        pl.cut(m, MARI, sh=(1, 1))
        pl.px(x - 1, y - 1, YELL)

    draw_text(pl, "HAPPY", 160, 6, 3, YELL, MARI, hi=WHITE, mid=ORNG)
    draw_text(pl, "HANUKKAH", 160, 32, 4, WHITE, SKYB, hi=None, mid=ICE, border=COB)
    return pl


# ---------------------------------------------------------------- WINTER
def house(pl, x, yb, w, h, wall, trim, roof_h=10, chimney=False, door=True, wins=2):
    m, d = pl.mask()
    d.rectangle((x, yb - h, x + w, yb), fill=255)
    pl.cut(m, lambda px, py: wall if px < x + w - 3 else trim, sh=(2, 1))
    if chimney:
        m, d = pl.mask()
        d.rectangle((x + w - 8, yb - h - roof_h - 4, x + w - 4, yb - h - 2), fill=255)
        pl.cut(m, BRWN, sh=(1, 1))
        for xx in range(x + w - 9, x + w - 2):
            pl.px(xx, yb - h - roof_h - 5, WHITE)
    # snow roof (scalloped drip edge)
    m, d = pl.mask()
    d.polygon([(x - 4, yb - h + 1), (x + w // 2, yb - h - roof_h), (x + w + 4, yb - h + 1)], fill=255)
    for xx in range(x - 3, x + w + 4, 4):
        d.ellipse((xx - 2, yb - h - 1, xx + 2, yb - h + 3), fill=255)
    pl.cut(m, lambda px, py: ICE if px > x + w // 2 else WHITE, sh=(1, 2))
    # windows
    ww = 5
    n = wins
    for i in range(n):
        wx = x + 3 + i * ((w - 6 - ww) // max(1, n - 1)) if n > 1 else x + w // 2 - 2
        wy = yb - h + 4
        m, d = pl.mask()
        d.rectangle((wx, wy, wx + ww - 1, wy + 6), fill=255)
        pl.cut(m, lambda px, py, wx=wx, wy=wy: ORNG if py > wy + 4 else YELL, sh=None)
        pl.px(wx + 2, wy + 1, MARI)
        for yy in range(wy, wy + 7):
            pl.px(wx + 2, yy, BRWN)
        for xx in range(wx, wx + ww):
            pl.px(xx, wy + 3, BRWN)
    if door and h > 14:
        m, d = pl.mask()
        dx = x + w // 2 - 3
        d.rectangle((dx, yb - 9, dx + 5, yb), fill=255)
        d.ellipse((dx, yb - 12, dx + 5, yb - 6), fill=255)
        pl.cut(m, BRWN, sh=None)
        pl.px(dx + 4, yb - 4, MARI)


def fir_tier(pl, cx, top, bot, half, fill, shade):
    m, d = pl.mask()
    d.polygon([(cx, top), (cx + half, bot), (cx - half, bot)], fill=255)
    n = max(3, int(half * 2 / 7))
    step = half * 2 / n
    for i in range(n):
        x0 = cx - half + i * step
        d.ellipse((x0, bot - step / 2, x0 + step, bot + step / 2), fill=255)
    pl.cut(m, lambda px, py: shade if px > cx + (py - top) * 0.15 else fill, sh=(3, 3))
    # snowy scalloped hem
    for i in range(n):
        x0 = cx - half + i * step
        for xx in range(int(x0) + 1, int(x0 + step)):
            t = (xx - x0) / step
            yy = int(bot + math.sin(t * math.pi) * step / 2 - 1)
            pl.px(xx, yy, WHITE if xx < cx else ICE)
            pl.px(xx, yy - 1, WHITE if (xx + i) % 3 else ICE)


def scene_winter():
    pl = Plate()
    pl.vgrad([(0, SKY), (60, SKY), (112, PLUM), (140, VIOL)])
    stars_bg(pl, 7, 110, 0, 130)
    # hanging crescent moon puppet
    m, d = pl.mask()
    d.ellipse((252, 22, 286, 56), fill=255)
    d.ellipse((262, 16, 296, 50), fill=0)
    string_line(pl, 262, 0, 262, 26)
    string_line(pl, 279, 0, 278, 52)
    pl.cut(m, lambda px, py: CREAM if px < 262 else YELL, sh=(3, 3))
    pl.px(259, 36, MARI)
    pl.px(258, 39, INK)
    # distant hills
    m, d = pl.mask()
    d.polygon([(0, 128)] + [(x, 118 - 10 * math.sin(x / 40.0) - 4 * math.sin(x / 13.0)) for x in range(0, W + 1, 4)] + [(W, 160), (0, 160)], fill=255)
    pl.cut(m, lambda px, py: LILAC if dith(px, py, 0.7) else SLATE, ink=INK, sh=None)
    m, d = pl.mask()
    d.polygon([(0, 140)] + [(x, 136 - 6 * math.sin(x / 30.0 + 2)) for x in range(0, W + 1, 4)] + [(W, 160), (0, 160)], fill=255)
    pl.cut(m, ICE, sh=(0, 2))
    # church (left) + village houses
    m, d = pl.mask()
    d.rectangle((22, 80, 38, 136), fill=255)
    d.polygon([(20, 80), (30, 64), (40, 80)], fill=255)
    pl.cut(m, lambda px, py: MARI if px < 34 else GOLD, sh=(2, 2))
    m, d = pl.mask()
    d.ellipse((26, 86, 34, 96), fill=255)
    d.rectangle((26, 91, 34, 98), fill=255)
    pl.cut(m, INK, sh=None)
    m, d = pl.mask()
    d.ellipse((28, 89, 32, 95), fill=255)
    pl.fill(m, YELL)
    m, d = pl.mask()
    d.rectangle((29, 56, 30, 64), fill=255)
    d.rectangle((27, 58, 32, 59), fill=255)
    pl.cut(m, YELL, sh=(1, 1))
    house(pl, 36, 140, 32, 26, ROSA, MARO, roof_h=12, chimney=True)
    house(pl, 4, 146, 26, 20, TURQ, TEAL, roof_h=9)
    house(pl, 70, 150, 28, 18, MARI, GOLD, roof_h=10, wins=2)
    house(pl, 222, 142, 30, 24, COB, NAVY, roof_h=11, chimney=True)
    house(pl, 256, 136, 26, 28, RED, MARO, roof_h=12, wins=1)
    house(pl, 286, 146, 32, 20, LIME, GRN, roof_h=10)
    house(pl, 196, 152, 22, 16, PINK, ROSA, roof_h=8, wins=1)
    # snowy ground
    m, d = pl.mask()
    d.polygon([(0, 150)] + [(x, 150 + 3 * math.sin(x / 17.0)) for x in range(0, W + 1, 4)] + [(W, H), (0, H)], fill=255)
    pl.cut(m, lambda px, py: (ICE if dith(px, py, 0.3 + 0.03 * math.sin(px / 9.0)) and py < 162 else WHITE), sh=(0, -2), shc=SLATE)
    # big central tree
    cx = 160
    m, d = pl.mask()
    d.rectangle((cx - 6, 146, cx + 6, 164), fill=255)
    pl.cut(m, lambda px, py: BRWN if px < cx + 2 else DBRN, sh=(3, 2))
    tiers = [(66, 92, 22), (78, 108, 32), (92, 126, 44), (106, 148, 58)]
    for (t, b, hw) in tiers[::-1]:
        pass
    for (t, b, hw) in tiers:
        fir_tier(pl, cx, t, b, hw, GRN, PINE)
    # garland swags + ornaments
    for (t, b, hw), col in zip(tiers, (MARI, ROSA, MARI, ROSA)):
        y = b - 8
        for xx in range(cx - hw + 10, cx + hw - 9):
            u = (xx - (cx - hw + 10)) / max(1, (2 * hw - 19))
            yy = int(y - 6 + 8 * math.sin(u * math.pi) - (b - t) * 0.12 * (u - 0.5))
            if (xx // 2) % 2 == 0:
                pl.px(xx, yy, col)
                pl.px(xx, yy + 1, GOLD if col == MARI else MARO)
    for (x, y, c) in ((146, 104, RED), (176, 98, TURQ), (134, 122, YELL), (186, 120, PINK),
                      (160, 116, COB), (122, 142, TURQ), (148, 138, MARI), (174, 140, RED), (200, 142, YELL),
                      (152, 86, PINK), (168, 88, YELL)):
        m, d = pl.mask()
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=255)
        pl.cut(m, c, sh=(1, 1))
        pl.px(x - 1, y - 1, WHITE)
    # star topper (static backing; sprite can overlay at 160,62)
    star5(pl, 160, 62, 11, MARI, inner=YELL, sh=(3, 3))
    pl.px(160, 62, WHITE)
    # gifts
    for (x, w_, h_, c, r) in ((122, 14, 10, ROSA, YELL), (136, 10, 8, TURQ, PINK), (186, 14, 11, MARI, RED), (200, 9, 7, LIME, ROSA)):
        m, d = pl.mask()
        d.rectangle((x, 164 - h_, x + w_, 164), fill=255)
        pl.cut(m, c, sh=(2, 1))
        m, d = pl.mask()
        d.rectangle((x + w_ // 2 - 1, 164 - h_, x + w_ // 2, 164), fill=255)
        d.rectangle((x, 164 - h_ // 2 - 1, x + w_, 164 - h_ // 2), fill=255)
        pl.fill(m, r)
        pl.px(x + w_ // 2 - 2, 164 - h_ - 1, r)
        pl.px(x + w_ // 2 + 1, 164 - h_ - 1, r)

    valance(pl, 5, TEAL, DTEAL, ICE, r=7)
    # hanging MERRY sign
    string_line(pl, 26, 8, 26, 26)
    string_line(pl, 116, 8, 116, 26)
    draw_text(pl, "MERRY", 14, 28, 3, YELL, MARI, hi=WHITE, mid=ORNG, anchor='l')
    # ribbon + CHRISTMAS
    ribbon(pl, 40, 280, 162, 26, RED, MARO, tail=20)
    draw_text(pl, "CHRISTMAS", 160, 165, 3, WHITE, ICE, hi=None, border=None, sh=(2, 2))
    return pl


# ---------------------------------------------------------------- PLAZA
def facade(pl, x0, x1, top, base, wall, shade, trim, arches=True, windows=2, parapet=True, rnd=None):
    m, d = pl.mask()
    d.rectangle((x0, top, x1, base), fill=255)
    if parapet:
        mid = (x0 + x1) // 2
        d.polygon([(mid - 12, top), (mid - 8, top - 6), (mid + 8, top - 6), (mid + 12, top)], fill=255)
        d.ellipse((mid - 5, top - 11, mid + 5, top - 1), fill=255)
    pl.cut(m, lambda px, py: shade if px > x1 - 4 else (wall if (py - top) % 22 else trim), sh=(3, 2))
    # cornice
    for xx in range(x0, x1 + 1):
        pl.px(xx, top + 2, trim)
        pl.px(xx, top + 3, INK if xx % 4 == 0 else trim)
    width = x1 - x0
    # upper windows with shutters & balconies
    wy = top + 10
    for i in range(windows):
        wx = x0 + (i + 1) * width // (windows + 1)
        m, d = pl.mask()
        d.rectangle((wx - 4, wy, wx + 4, wy + 14), fill=255)
        d.ellipse((wx - 4, wy - 4, wx + 4, wy + 4), fill=255)
        pl.cut(m, lambda px, py: YELL if py > wy + 8 else ORNG, sh=None)
        for yy in range(wy - 2, wy + 15):
            pl.px(wx, yy, BRWN)
        for side in (-1, 1):
            m, d = pl.mask()
            xs = wx + side * 7
            d.rectangle((xs - 2, wy - 1, xs + 2, wy + 14), fill=255)
            pl.cut(m, TEAL if wall != TURQ else ROSA, sh=(1, 1))
            for yy in range(wy, wy + 14, 2):
                pl.px(xs - 1, yy, DTEAL if wall != TURQ else MARO)
        # balcony railing
        for xx in range(wx - 8, wx + 9):
            pl.px(xx, wy + 15, INK)
            pl.px(xx, wy + 19, INK)
            if xx % 2 == 0:
                pl.px(xx, wy + 16, INK)
                pl.px(xx, wy + 17, INK)
                pl.px(xx, wy + 18, INK)
        # flower pot on balcony
        flower(pl, wx + 5, wy + 13, 3, cols=(ROSA, PINK), sh=(1, 1))
    if arches:
        ay = base - 22
        n = max(2, width // 22)
        for i in range(n):
            ax = x0 + 4 + i * (width - 8) / n
            aw = (width - 8) / n - 4
            m, d = pl.mask()
            d.rectangle((ax, ay + aw / 2, ax + aw, base), fill=255)
            d.ellipse((ax, ay, ax + aw, ay + aw), fill=255)
            pl.cut(m, lambda px, py: (SHAD if py < ay + 10 else (MARO if dith(px, py, 0.3) else SHAD)), ink=trim, sh=None)
            # doorway glow
            mm, dd = pl.mask()
            dd.rectangle((ax + aw / 2 - 2, base - 10, ax + aw / 2 + 2, base), fill=255)
            pl.fill(mm, ORNG if i % 2 else MARI)


def scene_plaza():
    pl = Plate()
    pl.vgrad([(0, SKY), (40, SKY), (90, PLUM), (118, VIOL), (132, MAG)])
    stars_bg(pl, 21, 60, 30, 110, 120, 206)
    # distant church: twin towers + dome (sits low, below pinata space)
    m, d = pl.mask()
    d.rectangle((132, 108, 192, 132), fill=255)
    d.rectangle((126, 96, 140, 132), fill=255)
    d.rectangle((184, 96, 198, 132), fill=255)
    d.ellipse((127, 90, 139, 102), fill=255)
    d.ellipse((185, 90, 197, 102), fill=255)
    d.ellipse((146, 96, 178, 128), fill=255)
    pl.cut(m, lambda px, py: PLUM if dith(px, py, 0.4) else VIOL, ink=SHAD, sh=None)
    for bx in (133, 191):
        m, d = pl.mask()
        d.rectangle((bx - 2, 104, bx + 1, 110), fill=255)
        pl.fill(m, MARI)
    m, d = pl.mask()
    d.ellipse((158, 112, 166, 122), fill=255)
    pl.fill(m, YELL)

    rnd = random.Random(5)
    facade(pl, -4, 58, 66, 136, ROSA, MAG, PINK, windows=1)
    facade(pl, 58, 116, 82, 136, MARI, GOLD, YELL, windows=1)
    facade(pl, 208, 262, 78, 136, TURQ, TEAL, ICE, windows=1)
    facade(pl, 262, 324, 62, 136, ORNG, RED, MARI, windows=1)
    # luminarias on parapets
    for x in (8, 50):
        luminaria(pl, x, 66, 8, 10, glow=False)
    for x in (68, 106):
        luminaria(pl, x, 82, 8, 10, glow=False)
    for x in (216, 254):
        luminaria(pl, x, 78, 8, 10, glow=False)
    for x in (272, 314):
        luminaria(pl, x, 62, 8, 10, glow=False)

    # plaza floor: tiled diamonds
    def floor(px, py):
        u = (px + (py - 132) * 1.0) // 8
        v = (px - (py - 132) * 1.0) // 8
        if (px + py) % 8 == 0 or (px - py) % 8 == 0:
            return TAN
        return PEACH if (int(u) + int(v)) % 2 else (CREAM if dith(px, py, 0.5) else PEACH)
    m, d = pl.mask()
    d.rectangle((0, 136, W, H), fill=255)
    pl.fill(m, floor)
    for x in range(W):
        pl.px(x, 136, INK)
        pl.px(x, 137, SHAD if x % 2 else TAN)
    # ground luminarias flanking
    for x in (164, 186, 208, 230, 252, 274, 296):
        luminaria(pl, x, 150, 12, 15)

    # papel picado
    picado(pl, (-4, 2), (324, 2), 16, 19, fw=15, fh=18, start=0)
    # second garland crosses the sky but leaves the pinata bay bare
    picado(pl, (-4, 30), (324, 30), 10, 20, fw=13, fh=15, start=2,
           cols=(TURQ, YELL, PINK, LIME, ORNG), skip=tuple(range(7, 13)))

    draw_text(pl, "¡FELIZ", 10, 131, 3, YELL, MARI, hi=WHITE, mid=ORNG, anchor='l')
    draw_text(pl, "NAVIDAD!", 312, 159, 4, PINK, ROSA, hi=WHITE, mid=MAG, anchor='r', border=CREAM)
    return pl


# ---------------------------------------------------------------- CLOCK
def red_lantern(pl, x, y, r=9):
    m, d = pl.mask()
    d.ellipse((x - r - 2, y - r + 2, x + r + 2, y + r - 2), fill=255)
    pl.cut(m, lambda px, py: (RED if abs(px - x) % 6 > 1 else MARO) if abs(px - x) < r - 2 else MARO, sh=(2, 2))
    for dy, w_ in ((-r + 1, r - 3), (r - 3, r - 3)):
        m, d = pl.mask()
        d.rectangle((x - w_ // 2 - 1, y + dy - 1, x + w_ // 2 + 1, y + dy + 1), fill=255)
        pl.cut(m, MARI, sh=None)
    m, d = pl.mask()
    d.polygon([(x - 1, y + r - 1), (x + 1, y + r - 1), (x + 3, y + r + 8), (x - 3, y + r + 8)], fill=255)
    pl.cut(m, lambda px, py: MARI if px & 1 else ORNG, sh=(1, 1))
    pl.px(x - 3, y - 2, ORNG)
    pl.px(x - 3, y - 1, YELL)


def scene_clock():
    pl = Plate()
    pl.vgrad([(0, SKY), (70, SKY), (124, PLUM)])
    stars_bg(pl, 31, 110, 0, 110)
    # back skyline: pagoda roofs & houses
    m, d = pl.mask()
    for (x, w_, h_) in ((0, 30, 28), (26, 22, 40), (46, 34, 22), (78, 26, 44), (102, 40, 26), (140, 24, 36), (162, 40, 20), (280, 40, 30)):
        y = 130 - h_
        d.rectangle((x, y, x + w_, 132), fill=255)
        d.polygon([(x - 6, y + 2), (x + w_ // 2, y - 8), (x + w_ + 6, y + 2), (x + w_ + 2, y + 4), (x - 2, y + 4)], fill=255)
    pl.cut(m, lambda px, py: PLUM if dith(px, py, 0.55) else VIOL, ink=SHAD, sh=None)
    rnd = random.Random(3)
    for i in range(36):
        x, y = rnd.randrange(2, 200), rnd.randrange(100, 128)
        if pl.im.getpixel((x, y)) in (PLUM, VIOL) and pl.im.getpixel((x + 1, y)) in (PLUM, VIOL):
            pl.px(x, y, YELL)
            pl.px(x + 1, y, MARI)

    # tower
    cx, cy = 242, 86
    m, d = pl.mask()
    d.rectangle((212, 58, 272, H), fill=255)
    pl.cut(m, lambda px, py: (TEAL if px > 264 else (TURQ if (py // 8 + (px // 12)) % 2 else (TURQ if dith(px, py, 0.8) else TEAL))), sh=(4, 2))
    for yy in range(120, H, 8):
        for xx in range(213, 272):
            pl.px(xx, yy, DTEAL)
    # roofs (two tiers, upturned eaves)
    for (yb, hw, hh) in ((58, 42, 14), (36, 30, 12)):
        m, d = pl.mask()
        d.polygon([(cx - hw, yb - 2), (cx - hw + 4, yb - 7), (cx - hw * 0.5, yb - hh), (cx + hw * 0.5, yb - hh),
                   (cx + hw - 4, yb - 7), (cx + hw, yb - 2), (cx + hw - 6, yb + 1), (cx - hw + 6, yb + 1)], fill=255)
        pl.cut(m, lambda px, py, yb=yb: MARO if py > yb - 3 else (RED if (px // 3) % 2 else MARO if dith(px, py, 0.3) else RED), sh=(3, 3))
        for xx in range(int(cx - hw + 6), int(cx + hw - 5)):
            pl.px(xx, yb - 2, MARI)
        if yb == 58:
            m, d = pl.mask()
            d.rectangle((cx - 22, 36, cx + 22, 46), fill=255)
            pl.cut(m, TURQ, sh=None)
            for xx in range(cx - 20, cx + 21, 5):
                pl.px(xx, 41, MARI)
    m, d = pl.mask()
    d.rectangle((cx - 1, 12, cx + 1, 24), fill=255)
    d.ellipse((cx - 3, 18, cx + 3, 24), fill=255)
    d.ellipse((cx - 2, 9, cx + 2, 13), fill=255)
    pl.cut(m, MARI, sh=(1, 1))
    # clock face (no hands)
    m, d = pl.mask()
    d.ellipse((cx - 31, cy - 31, cx + 31, cy + 31), fill=255)
    for i in range(12):
        a = math.radians(i * 30)
        bx, by = cx + math.cos(a) * 31, cy + math.sin(a) * 31
        d.ellipse((bx - 3, by - 3, bx + 3, by + 3), fill=255)
    pl.cut(m, MARI, sh=(3, 3))
    m, d = pl.mask()
    d.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=255)
    pl.cut(m, RED, ink=GOLD, sh=None)
    m, d = pl.mask()
    d.ellipse((cx - 25, cy - 25, cx + 25, cy + 25), fill=255)
    pl.cut(m, lambda px, py: CREAM if (px - cx) ** 2 + (py - cy) ** 2 < 19 ** 2 or dith(px, py, 0.6) else PEACH, ink=INK, sh=None)
    for i in range(60):
        a = math.radians(i * 6)
        if i % 5 == 0:
            for t in range(18, 24):
                for w_ in (-0.06, 0.0, 0.06):
                    pl.px(round(cx + math.cos(a + w_) * t), round(cy + math.sin(a + w_) * t), RED if i % 15 == 0 else INK)
        else:
            pl.px(round(cx + math.cos(a) * 22), round(cy + math.sin(a) * 22), TAN)

    # lanterns on a sagging rope
    def rope(t):
        return 0 + 200 * t, 14 + 30 * t + 22 * 4 * t * (1 - t)
    m, d = pl.mask()
    prev = rope(0)
    for i in range(1, 101):
        cur = rope(i / 100)
        d.line((prev, cur), fill=255)
        prev = cur
    pl.fill(shift(m, 0, 1), SHAD)
    pl.fill(m, LILAC)
    for t, drop in ((0.12, 14), (0.32, 24), (0.52, 12), (0.72, 22), (0.9, 10)):
        x, y = rope(t)
        x, y = int(x), int(y)
        string_line(pl, x, y, x, y + drop)
        red_lantern(pl, x, y + drop + 9, 9 if drop > 12 else 7)

    # scroll rod and hanging paper-cut cards
    m, d = pl.mask()
    d.rectangle((2, 126, 262, 129), fill=255)
    pl.cut(m, lambda px, py: TAN if py == 126 else BRWN, sh=(2, 2))
    for ex in (2, 262):
        m, d = pl.mask()
        d.ellipse((ex - 4, 123, ex + 4, 132), fill=255)
        pl.cut(m, MARI, sh=(1, 1))
    chars = '新年快乐'
    for i, ch in enumerate(chars):
        x = 10 + i * 62
        y = 136 + (3 if i % 2 else 0)
        string_line(pl, x + 10, 129, x + 10, y)
        string_line(pl, x + 44, 129, x + 44, y)
        m, d = pl.mask()
        d.rectangle((x, y, x + 54, y + 52), fill=255)
        for k in range(0, 55, 6):   # scalloped edges
            d.ellipse((x + k - 2, y - 2, x + k + 2, y + 2), fill=255)
            d.ellipse((x + k - 2, y + 50, x + k + 2, y + 54), fill=255)
        for corner in ((x, y), (x + 54, y), (x, y + 52), (x + 54, y + 52)):
            d.ellipse((corner[0] - 4, corner[1] - 4, corner[0] + 4, corner[1] + 4), fill=0)
        pl.cut(m, RED, sh=(3, 3))
        m, d = pl.mask()
        d.rectangle((x + 3, y + 3, x + 51, y + 49), outline=255)
        pl.fill(m, MARI)
        # glyph
        rows = CJK[ch]
        gx, gy, s = x + 3, y + 2, 3
        gm, gd = pl.mask()
        for r, line in enumerate(rows):
            for c, v in enumerate(line):
                if v == '#':
                    gd.rectangle((gx + c * s, gy + r * s, gx + c * s + s - 1, gy + r * s + s - 1), fill=255)
        pl.fill(shift(gm, 1, 1), MARO)
        pl.fill(gm, lambda px, py, gy=gy: YELL if py < gy + 26 else MARI)
    return pl


# ---------------------------------------------------------------- FINALE
def folded_numerals(pl, s, cx, y, scale, schemes, gap=2):
    cells_all = []
    widths = [len(FONT[ch][0]) for ch in s]
    total = sum(widths) * scale + gap * scale * (len(s) - 1)
    x = cx - total // 2
    for ch, (light, mid, dark) in zip(s, schemes):
        rows = FONT[ch]
        w_ = len(rows[0])
        m, d = pl.mask()
        for r, line in enumerate(rows):
            for c, v in enumerate(line):
                if v == '#':
                    d.rectangle((x + c * scale, y + r * scale, x + c * scale + scale - 1, y + r * scale + scale - 1), fill=255)
        depth = 6
        ext = union(*[shift(m, i, i) for i in range(1, depth + 1)])
        full = union(m, ext)
        pl.fill(shift(grow(full, 1), 5, 6), SHAD)
        pl.fill(grow(full, 1), INK)
        pl.fill(ext, lambda px, py, dark=dark, mid=mid: dark if dith(px, py, 0.75) else mid)
        x0 = x

        def face(px, py, x0=x0, light=light, mid=mid, dark=dark):
            col = (px - x0) // scale
            fy = (py - y) / (7.0 * scale)
            local = (px - x0) % scale
            if col % 2 == 0:            # panel facing the light
                c = light
                if local == 0:
                    return WHITE
                if fy > 0.55 and dith(px, py, (fy - 0.55) * 1.6):
                    c = mid
                return c
            c = mid                     # panel folded away
            if local >= scale - 2 and dith(px, py, 0.5):
                return dark
            if fy > 0.6 and dith(px, py, (fy - 0.6) * 1.2):
                return dark
            return c
        pl.fill(m, face)
        edge = minus(grow(m, 1), m)
        pl.fill(ImageChops.multiply(edge, ext), INK)
        # crease marks top/bottom
        x += w_ * scale + gap * scale


def scene_finale():
    pl = Plate()
    cx, cy = 160, 92

    def rays(px, py):
        a = math.degrees(math.atan2(py - cy, px - cx)) + 360
        r = math.hypot(px - cx, py - cy)
        band = int((a + 3.75) // 15) % 2
        base = PLUM if band else SKY
        if r > 150 and dith(px, py, min(1, (r - 150) / 40)):
            return SKY
        if band and r < 70 and dith(px, py, 0.5 * (1 - r / 70)):
            return VIOL
        return base
    m, d = pl.mask()
    d.rectangle((0, 0, W, H), fill=255)
    pl.fill(m, rays)
    stars_bg(pl, 41, 70, 0, 170)
    # confetti
    rnd = random.Random(8)
    for i in range(140):
        x, y = rnd.randrange(30, 290), rnd.randrange(14, 170)
        c = rnd.choice([ROSA, TURQ, MARI, LIME, PINK, YELL, SKYB, ORNG])
        if rnd.random() < 0.5:
            pl.px(x, y, c)
            pl.px(x + 1, y, c)
            pl.px(x + 1, y + 1, SHAD)
        else:
            pl.px(x, y, c)
            pl.px(x, y + 1, c)
            pl.px(x + 1, y + 1, SHAD)
    # hanging stars
    stage_floor(pl, 170, apron=PLUM, trim=MARI, light=TAN, dark=BRWN)
    # footlights
    for x in range(24, 300, 24):
        m, d = pl.mask()
        d.pieslice((x - 5, 176, x + 5, 186), 180, 360, fill=255)
        pl.cut(m, YELL, sh=(1, 1))
        pl.px(x - 1, 178, WHITE)

    folded_numerals(pl, "2027", 157, 56, 8, [(YELL, MARI, GOLD), (PINK, ROSA, MARO),
                                              (ICE, TURQ, TEAL), (LIME, GRN, PINE)])
    draw_text(pl, "HAPPY NEW", 160, 22, 3, YELL, MARI, hi=WHITE, mid=ORNG)
    draw_text(pl, "YEAR!", 160, 134, 4, PINK, ROSA, hi=WHITE, mid=MAG)
    star5(pl, 74, 148, 9, MARI, inner=YELL)
    star5(pl, 246, 148, 9, TURQ, inner=WHITE)
    curtain(pl, 'l', MAG, PLUM, trim=MARI, tie=112, top_w=40, waist=12, bot_w=26)
    curtain(pl, 'r', MAG, PLUM, trim=MARI, tie=112, top_w=40, waist=12, bot_w=26)
    valance(pl, 6, ROSA, MARO, MARI, r=9)
    return pl


# ---------------------------------------------------------------- SPRITES
def pinata(pl, cx=32, cy=32):
    """Seven-point star pinata, outline SHAD, transparent background."""
    cols = [ROSA, TURQ, MARI, LIME, ORNG, PINK, SKYB]
    stripe = [MARI, YELL, PINK, WHITE, YELL, ROSA, WHITE]
    tips = []
    for i in range(7):
        a = math.radians(-90 + i * 360 / 7)
        tips.append(a)
    # cones
    for i, a in enumerate(tips):
        L = 22 if i else 20
        b = 0.30
        p0 = (cx + math.cos(a - b) * 10, cy + math.sin(a - b) * 10)
        p1 = (cx + math.cos(a + b) * 10, cy + math.sin(a + b) * 10)
        tip = (cx + math.cos(a) * (10 + L), cy + math.sin(a) * (10 + L))
        m, d = pl.mask()
        d.polygon([p0, tip, p1], fill=255)
        col, st = cols[i], stripe[i]

        def f(px, py, a=a, col=col, st=st):
            dist = (px - cx) * math.cos(a) + (py - cy) * math.sin(a)
            return st if int(dist) % 5 == 0 else col
        pl.cut(m, f, ink=SHAD, ow=1, sh=None)
        # tassels
        if i:
            for k, tc in enumerate((ROSA, YELL, TURQ)):
                off = (k - 1) * 0.5
                for t in range(1, 5):
                    px_ = tip[0] + math.cos(a + off) * t
                    py_ = tip[1] + math.sin(a + off) * t + t * 0.4
                    pl.px(round(px_), round(py_), tc)
    # body
    m, d = pl.mask()
    d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=255)
    bands = [ROSA, YELL, TURQ, ORNG, PINK, LIME, MAG]

    def body(px, py):
        k = (py - (cy - 12)) // 3
        c = bands[k % len(bands)]
        if (py - (cy - 12)) % 3 == 2:   # fringe teeth
            return c if px % 2 else bands[(k + 1) % len(bands)]
        return c
    pl.cut(m, body, ink=SHAD, ow=1, sh=None)
    # highlight + face of a sun
    for (dx, dy) in ((-7, -7), (-6, -8), (-8, -6)):
        pl.px(cx + dx, cy + dy, WHITE)
    # hanging ring at top tip
    m, d = pl.mask()
    d.ellipse((cx - 3, 0, cx + 2, 5), outline=255)
    pl.fill(m, GOLD)


def sprite_tiles():
    sheet = Plate(128, 64, bg=0)

    def tile(n):
        return (n % 8) * 16, (n // 8) * 16

    def draw_in(n, fn):
        t = Plate(16, 16, bg=0)
        fn(t)
        sheet.im.paste(t.im, tile(n))

    # 0 spark
    def spark(t):
        for i in range(-6, 7):
            c = WHITE if abs(i) < 2 else (YELL if abs(i) < 4 else MARI)
            t.px(8 + i, 8, c)
            t.px(8, 8 + i, c)
        for d_ in (2, 3):
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                t.px(8 + sx * d_, 8 + sy * d_, YELL if d_ == 2 else ORNG)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)):
            t.px(8 + dx, 8 + dy, WHITE)
    draw_in(0, spark)

    # 1 flame (base anchor x=8, y=15)
    def flame(t):
        m, d = t.mask()
        d.polygon([(8, 0), (12, 8), (12, 12), (10, 15), (6, 15), (4, 12), (4, 8)], fill=255)
        t.cut(m, MARI, ink=ORNG, sh=None)
        m, d = t.mask()
        d.polygon([(8, 4), (10, 9), (10, 12), (9, 14), (7, 14), (6, 12), (6, 9)], fill=255)
        t.fill(m, YELL)
        m, d = t.mask()
        d.rectangle((7, 10, 9, 13), fill=255)
        t.fill(m, WHITE)
        t.px(8, 9, WHITE)
        t.px(8, 15, COB)
    draw_in(1, flame)

    # 2 snowflake
    def snow(t):
        for k in range(6):
            a = math.radians(k * 60 + 90)
            for r in range(0, 7):
                t.px(round(8 + math.cos(a) * r), round(8 + math.sin(a) * r), WHITE if r < 5 else ICE)
            for sgn in (-1, 1):
                bx = 8 + math.cos(a) * 4 + math.cos(a + sgn * 1.0) * 2
                by = 8 + math.sin(a) * 4 + math.sin(a + sgn * 1.0) * 2
                t.px(round(bx), round(by), ICE)
        t.px(8, 8, SKYB)
    draw_in(2, snow)

    # 3 paper lantern
    def lantern(t):
        m, d = t.mask()
        d.ellipse((2, 3, 13, 13), fill=255)
        t.cut(m, lambda px, py: RED if (px - 2) % 4 else MARO, ink=SHAD, sh=None)
        m, d = t.mask()
        d.rectangle((5, 2, 10, 3), fill=255)
        d.rectangle((5, 13, 10, 13), fill=255)
        t.cut(m, MARI, ink=SHAD, sh=None)
        t.px(7, 1, GOLD)
        t.px(8, 1, GOLD)
        t.px(7, 0, GOLD)
        for y in (14, 15):
            t.px(7, y, MARI)
            t.px(8, y, ORNG)
        t.px(4, 6, YELL)
        t.px(4, 7, ORNG)
    draw_in(3, lantern)

    # 4 fireworks fleck
    def fleck(t):
        for dx, dy, c in ((0, 0, WHITE), (1, 0, YELL), (-1, 0, YELL), (0, 1, YELL), (0, -1, YELL),
                          (2, 0, MARI), (-2, 0, MARI), (0, 2, MARI), (0, -2, MARI),
                          (1, 1, ORNG), (-1, -1, ORNG), (1, -1, ORNG), (-1, 1, ORNG)):
            t.px(8 + dx, 8 + dy, c)
    draw_in(4, fleck)

    # 5 fir branch
    def branch(t):
        for i in range(14):
            t.px(1 + i, 13 - i * 0.7, BRWN)
        for i in range(2, 14, 2):
            x, y = 1 + i, 13 - i * 0.7
            for k in range(1, 4):
                t.px(x - k + 1, y - k, GRN)
                t.px(x + k - 1, y + k, PINE)
                t.px(x - k + 2, y - k, LIME if k == 1 else GRN)
        for (x, y) in ((6, 6), (7, 6), (11, 3), (12, 3), (3, 10)):
            t.px(x, y, WHITE)
        t.px(9, 9, RED)
    draw_in(5, branch)

    # 6 tree light (+ colour variants in 24..26)
    def bulb(col, hi, lo):
        def b(t):
            m, d = t.mask()
            d.rectangle((6, 2, 9, 4), fill=255)
            t.cut(m, GOLD, ink=SHAD, sh=None)
            m, d = t.mask()
            d.ellipse((4, 4, 11, 13), fill=255)
            t.cut(m, lambda px, py: lo if px > 9 or py > 11 else col, ink=SHAD, sh=None)
            t.px(6, 6, WHITE)
            t.px(6, 7, hi)
            t.px(7, 6, hi)
        return b
    draw_in(6, bulb(ROSA, PINK, MARO))

    # 7 small star
    def sstar(t):
        m, d = t.mask()
        d.polygon(star_pts(8, 8.5, 7, 3.0), fill=255)
        t.cut(m, MARI, ink=SHAD, sh=None)
        m, d = t.mask()
        d.polygon(star_pts(8, 8.5, 3.5, 1.6), fill=255)
        t.fill(m, YELL)
        t.px(8, 8, WHITE)
    draw_in(7, sstar)

    # 8..23 pinata (64x64 composite, row-major 4x4)
    pt = Plate(64, 64, bg=0)
    pinata(pt)
    for r in range(4):
        for c in range(4):
            n = 8 + r * 4 + c
            sheet.im.paste(pt.im.crop((c * 16, r * 16, c * 16 + 16, r * 16 + 16)), tile(n))

    # 24 opaque burgundy curtain fold -- tiles seamlessly in x and y
    # (depends on x only, plus a 4x4 Bayer dither that repeats inside 16px)
    def curtain_fold(t):
        for y in range(16):
            for x in range(16):
                v = 0.5 + 0.5 * math.cos((x + 0.5) / 16.0 * 2 * math.pi)  # 1 = crest, 0 = valley
                if v > 0.93:
                    c = RED if dith(x, y, 0.5) else MARO
                elif v > 0.80:
                    c = RED if dith(x, y, (v - 0.80) / 0.13 * 0.5) else MARO
                elif v > 0.30:
                    c = MARO
                elif v > 0.12:
                    c = SHAD if dith(x, y, (0.30 - v) / 0.18) else MARO
                else:
                    c = SHAD
                t.px(x, y, c)
        for y in range(16):          # crest highlight thread
            t.px(0, y, PINK if y % 4 == 0 else RED)
            t.px(15, y, RED)
    draw_in(24, curtain_fold)
    # 25 intentionally left fully transparent
    draw_in(26, bulb(TURQ, ICE, TEAL))

    def cempa(t):
        flower(t, 8, 8, 7, sh=None)
    draw_in(27, cempa)

    def confetti(t):
        rnd = random.Random(2)
        for i in range(10):
            x, y = rnd.randrange(1, 14), rnd.randrange(1, 14)
            c = rnd.choice([ROSA, TURQ, MARI, LIME, PINK, YELL])
            t.px(x, y, c)
            t.px(x + 1, y + (i & 1), c)
    draw_in(28, confetti)

    def burst(t):
        for k in range(8):
            a = math.radians(k * 45)
            for r in range(3, 8):
                c = [WHITE, YELL, MARI, ORNG, ROSA][r - 3]
                t.px(round(8 + math.cos(a) * r), round(8 + math.sin(a) * r), c)
        t.px(8, 8, WHITE)
    draw_in(29, burst)

    def david(t):
        m, d = t.mask()
        for rot in (-90, 90):
            pts = [(8 + math.cos(math.radians(rot + k * 120)) * 7,
                    8 + math.sin(math.radians(rot + k * 120)) * 7) for k in range(3)]
            d.polygon(pts, fill=255)
        t.cut(m, ICE, ink=COB, sh=None)
        t.px(8, 8, SKYB)
    draw_in(30, david)

    def poinsettia(t):
        nochebuena(t, 8, 8, 7)
    draw_in(31, poinsettia)
    # pins on sprites must never use index 0 except holes; flower/nochebuena
    # used INK outlines -> swap to SHAD on those tiles.
    x0, y0 = tile(31)
    t = Plate(16, 16, bg=0)
    poinsettia(_InkSwap(t))
    sheet.im.paste(t.im, (x0, y0))

    # 26..29 midnight clock 32x32, quarters TL TR BL BR (replaces spare art)
    ck = midnight_clock()
    for q, n in enumerate((26, 27, 28, 29)):
        qx, qy = (q % 2) * 16, (q // 2) * 16
        sheet.im.paste(ck.im.crop((qx, qy, qx + 16, qy + 16)), tile(n))
    return sheet


def midnight_clock():
    """32x32 cut-out of the clock-tower face at 12:00; corners stay index 0."""
    t = Plate(32, 32, bg=0)
    c = 15.5
    # scalloped gold rim
    m, d = t.mask()
    d.ellipse((c - 13.5, c - 13.5, c + 13.5, c + 13.5), fill=255)
    for i in range(12):
        a = math.radians(i * 30)
        bx, by = c + math.cos(a) * 13, c + math.sin(a) * 13
        d.ellipse((bx - 2, by - 2, bx + 2, by + 2), fill=255)
    t.cut(m, MARI, ink=SHAD, sh=None)
    # red ring
    m, d = t.mask()
    d.ellipse((c - 12, c - 12, c + 12, c + 12), fill=255)
    t.cut(m, RED, ink=GOLD, sh=None)
    # cream face
    m, d = t.mask()
    d.ellipse((c - 10, c - 10, c + 10, c + 10), fill=255)
    t.cut(m, lambda px, py: CREAM if (px - c) ** 2 + (py - c) ** 2 < 64 or dith(px, py, 0.6) else PEACH,
          ink=SHAD, sh=None)
    # hour ticks
    for i in range(12):
        a = math.radians(i * 30 - 90)
        col = RED if i % 3 == 0 else SHAD
        for r in (8, 9):
            t.px(round(c + math.cos(a) * r), round(c + math.sin(a) * r), col)
    # hands both at 12: long minute hand, broad hour hand with arrow tip
    for y in range(5, 17):
        t.px(15, y, SHAD)
        t.px(16, y, SHAD)
    for y in range(10, 17):
        for x in (14, 17):
            t.px(x, y, SHAD)
    t.px(15, 9, SHAD)
    t.px(16, 9, SHAD)
    t.px(14, 10, SHAD)
    t.px(17, 10, SHAD)
    for y in range(11, 15):       # brass inlay down the hour hand
        t.px(15, y, GOLD)
    # centre pin
    for x, y in ((15, 15), (16, 15), (15, 16), (16, 16)):
        t.px(x, y, MARI)
    t.px(15, 15, YELL)
    return t


class _InkSwap:
    """Proxy that redirects INK outlines to SHAD so index 0 stays transparent."""

    def __init__(self, pl):
        self._pl = pl

    def __getattr__(self, k):
        return getattr(self._pl, k)

    def cut(self, m, f, ink=INK, ow=1, sh=(2, 2), shc=SHAD):
        return self._pl.cut(m, f, ink=SHAD if ink == INK else ink, ow=ow, sh=None, shc=shc)

    def px(self, x, y, c):
        return self._pl.px(x, y, c)


# ---------------------------------------------------------------- main
def verify(paths):
    ref = None
    for p in paths:
        im = Image.open(p)
        pal = im.getpalette()[:96]
        if ref is None:
            ref = pal
        used = sorted(set(im.tobytes()))
        ok_pal = pal == ref == FLATPAL
        print(f"{os.path.basename(p):12s} {im.size[0]}x{im.size[1]} mode={im.mode} "
              f"colors_used={len(used):2d} palette_ok={ok_pal} transp={im.info.get('transparency')}")
        assert ok_pal, p
        assert max(used) < 32


def main():
    plates = {
        'title.gif': scene_title,
        'candles.gif': scene_candles,
        'winter.gif': scene_winter,
        'plaza.gif': scene_plaza,
        'clock.gif': scene_clock,
        'finale.gif': scene_finale,
    }
    paths = []
    for name, fn in plates.items():
        pl = fn()
        assert pl.im.size == (W, H)
        paths.append(pl.save(name))
    sh = sprite_tiles()
    assert sh.im.size == (128, 64)
    paths.append(sh.save('sprites.gif', transparent=True))
    verify(paths)
    if '--preview' in sys.argv:
        pdir = os.path.join(OUT, 'preview') if '--preview-dir' not in sys.argv else sys.argv[sys.argv.index('--preview-dir') + 1]
        os.makedirs(pdir, exist_ok=True)
        for p in paths:
            im = Image.open(p).convert('RGB')
            im.resize((im.size[0] * 3, im.size[1] * 3), Image.NEAREST).save(
                os.path.join(pdir, os.path.basename(p).replace('.gif', '.png')))


if __name__ == '__main__':
    main()
