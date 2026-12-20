#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Deterministic, standard-library-only entry for the make.fun competition
u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.
Writes one 1024x1024 PNG to /output/entry.png.

The gag, told in one frame: an orange tabby sits in a spotlight beside a
freshly toppled mug, one paw still resting on the mug, coffee paw-prints
leading straight back to its own foot and a coffee paw-print stamped on
its belly -- while its pupils flee to the far corner of its eyes, its
ears lie flat, sweat flies, and it insists, in a speech bubble, that it
was framed. Yellow evidence markers numbered 1 and 2 and a strip of
crime-scene tape complete the scene. Everything is drawn from fixed coordinates with
a tiny span rasteriser at 2x supersampling; no randomness, no clock, no
model calls, no key.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor; the canvas is drawn at 2048 and averaged down

# Palette
INK = (43, 32, 38)
WALL = (31, 74, 84)
WALL_D = (24, 58, 68)
WALL_L = (42, 92, 102)
FLOOR = (122, 79, 52)
FLOOR_D = (102, 64, 41)
RUG = (150, 52, 62)
RUG_D = (124, 41, 51)
CREAM = (255, 243, 219)
PAPER = (255, 250, 238)
ORANGE = (244, 141, 52)
ORANGE_D = (214, 105, 33)
ORANGE_L = (252, 176, 96)
PINK = (244, 150, 160)
RED = (205, 48, 55)
RED_D = (166, 34, 43)
COFFEE = (74, 42, 24)
COFFEE_L = (116, 72, 38)
YELLOW = (250, 201, 44)
BLUE = (140, 205, 240)
WHITE = (255, 255, 255)
GREY = (120, 128, 134)


class Canvas:
    """A span rasteriser in 1024-space, stored at SS resolution."""

    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.px = bytearray(self.w * self.h * 3)

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        r, g, b = color
        if alpha >= 255:
            row = bytes((r, g, b)) * (x1 - x0 + 1)
            base = (y * self.w + x0) * 3
            self.px[base:base + len(row)] = row
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            px = self.px
            base = (y * self.w + x0) * 3
            for i in range(base, base + (x1 - x0 + 1) * 3, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, color, alpha)

    def rrect(self, x0, y0, x1, y1, rad, color, alpha=255):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            if y < y0 + rad:
                dy = y0 + rad - y
                inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
            elif y > y1 - rad:
                dy = y - (y1 - rad)
                inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
            else:
                inset = 0.0
            self.span(yy, (x0 + inset) * SS, (x1 - inset) * SS, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, rot=0.0):
        if rot == 0.0:
            for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
                t = (yy / SS - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self.span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)
        else:
            pts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(72):
                t = i / 72 * 2 * math.pi
                ex, ey = rx * math.cos(t), ry * math.sin(t)
                pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
            self.polygon(pts, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % n]
                if (ya <= y < yb) or (yb <= y < ya):
                    xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * SS, xs[i + 1] * SS, color, alpha)

    def capsule(self, x0, y0, x1, y1, width, color, alpha=255):
        r = width / 2
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)

    def polyline(self, pts, width, color, alpha=255, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for i in range(len(seq) - 1):
            self.capsule(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1],
                         width, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=255):
        pts = []
        for i in range(41):
            t = i / 40
            mt = 1 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.polyline(pts, width, color, alpha)

    def blob(self, pts, color, alpha=255):
        """Closed Catmull-Rom spline through pts, filled."""
        out = []
        n = len(pts)
        for i in range(n):
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
            for j in range(14):
                t = j / 14
                t2, t3 = t * t, t * t * t
                out.append(tuple(
                    0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                           + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                           + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                    for k in (0, 1)))
        self.polygon(out, color, alpha)
        return out

    def outlined_blob(self, pts, color, width=9):
        outline = self.blob(pts, INK)
        # shrink toward centroid for the fill so the ink rim shows evenly
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        inner = []
        for x, y in pts:
            d = math.hypot(x - cx, y - cy) or 1
            inner.append((x - (x - cx) / d * width, y - (y - cy) / d * width))
        self.blob(inner, color)
        return outline

    def outlined_ellipse(self, cx, cy, rx, ry, color, width=8, rot=0.0):
        self.ellipse(cx, cy, rx + width, ry + width, INK, rot=rot)
        self.ellipse(cx, cy, rx, ry, color, rot=rot)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        pts = []
        steps = max(8, int(abs(a1 - a0) * 40))
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, width, color, alpha)

    def downsample(self):
        """Average each SSxSS block down to one 1024x1024 RGB image."""
        src, sw = self.px, self.w
        out = bytearray(W * H * 3)
        for y in range(H):
            r0 = (2 * y) * sw * 3
            r1 = (2 * y + 1) * sw * 3
            o = y * W * 3
            for x in range(W):
                i0 = r0 + 6 * x
                i1 = r1 + 6 * x
                out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
                out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
                out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
                o += 3
        return bytes(out)


# --- A tiny stroke font (unit box, y down) for the speech bubble -----------
GLYPHS = {
    "A": [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    "B": [[(0, 0), (0, 1)], [(0, 0), (.62, 0), (.85, .22), (.62, .48), (0, .48)],
          [(0, .48), (.7, .48), (.92, .72), (.68, 1), (0, 1)]],
    "C": [[(.95, .2), (.6, 0), (.2, .12), (0, .5), (.2, .88), (.6, 1), (.95, .8)]],
    "D": [[(0, 0), (0, 1)], [(0, 0), (.55, 0), (.95, .3), (.95, .7), (.55, 1), (0, 1)]],
    "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.75, .5)]],
    "F": [[(1, 0), (0, 0), (0, 1)], [(0, .5), (.75, .5)]],
    "G": [[(.95, .2), (.6, 0), (.2, .12), (0, .5), (.2, .88), (.6, 1), (.95, .85),
           (.95, .55), (.6, .55)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    "I": [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    "K": [[(0, 0), (0, 1)], [(1, 0), (0, .55)], [(.25, .38), (1, 1)]],
    "L": [[(0, 0), (0, 1), (1, 1)]],
    "M": [[(0, 1), (0, 0), (.5, .55), (1, 0), (1, 1)]],
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "O": [[(.5, 0), (.9, .12), (1, .5), (.9, .88), (.5, 1), (.1, .88), (0, .5),
           (.1, .12), (.5, 0)]],
    "R": [[(0, 0), (0, 1)], [(0, 0), (.65, 0), (.9, .25), (.65, .5), (0, .5)],
          [(.45, .5), (1, 1)]],
    "S": [[(.92, .18), (.55, 0), (.15, .15), (.1, .42), (.5, .55), (.88, .65),
           (.85, .88), (.45, 1), (.08, .85)]],
    "T": [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    "U": [[(0, 0), (0, .75), (.25, 1), (.75, 1), (1, .75), (1, 0)]],
    "V": [[(0, 0), (.5, 1), (1, 0)]],
    "W": [[(0, 0), (.22, 1), (.5, .35), (.78, 1), (1, 0)]],
    "Y": [[(0, 0), (.5, .45), (1, 0)], [(.5, .45), (.5, 1)]],
    "1": [[(.25, .25), (.6, 0), (.6, 1)], [(.25, 1), (.9, 1)]],
    "2": [[(.12, .22), (.45, 0), (.85, .15), (.85, .45), (0, 1), (.95, 1)]],
    ".": [[(.5, .95), (.52, .97)]],
    "!": [[(.5, 0), (.5, .72)], [(.5, .93), (.52, .95)]],
    "'": [[(.5, 0), (.42, .25)]],
    "-": [[(.1, .5), (.9, .5)]],
}


def text(c, s, cx, y, size, color=INK, weight=None, align="center", rot=0.0):
    """Draw one line of stroke text; size is cap height in px."""
    weight = weight or max(4.0, size * 0.14)
    adv = size * 0.64
    width = adv * len(s) - size * 0.14
    x = cx - width / 2 if align == "center" else cx
    ca, sa = math.cos(rot), math.sin(rot)
    for ch in s:
        if ch != " ":
            for stroke in GLYPHS[ch]:
                pts = []
                for gx, gy in stroke:
                    lx, ly = x + gx * size * 0.5 - cx, y + gy * size - (y + size / 2)
                    pts.append((cx + lx * ca - ly * sa,
                                y + size / 2 + lx * sa + ly * ca))
                c.polyline(pts, weight, color)
        x += adv
    return width


def pawprint(c, cx, cy, scale, color, rot=0.0):
    ca, sa = math.cos(rot), math.sin(rot)

    def place(dx, dy, rx, ry):
        c.ellipse(cx + (dx * ca - dy * sa) * scale,
                  cy + (dx * sa + dy * ca) * scale,
                  rx * scale, ry * scale, color, rot=rot)

    place(0, 14, 26, 20)
    for dx, dy in ((-30, -8), (-11, -20), (11, -20), (30, -8)):
        place(dx, dy, 10, 14)


def sweat(c, cx, cy, s, flip=1):
    pts = [(cx, cy - 30 * s), (cx + 16 * s * flip, cy + 8 * s),
           (cx + 8 * s * flip, cy + 24 * s), (cx - 12 * s * flip, cy + 22 * s),
           (cx - 15 * s * flip, cy + 2 * s)]
    c.blob(pts, INK)
    inner = [(x + (cx - x) * 0.22, y + (cy - y) * 0.18) for x, y in pts]
    c.blob(inner, BLUE)
    c.circle(cx - 4 * s * flip, cy + 8 * s, 4.5 * s, WHITE)


def draw():
    c = Canvas()

    # ---- room: teal wall, skirting, wooden floor -------------------------
    for i in range(16):
        c.rect(0, i * 46, W, i * 46 + 46, WALL if i % 2 == 0 else WALL_D)
    c.rect(0, 688, W, 716, WALL_L)
    c.rect(0, 688, W, 694, INK)
    c.rect(0, 716, W, H, FLOOR)
    for i, y in enumerate((762, 818, 882, 954)):
        c.rect(0, y, W, y + 5, FLOOR_D)
    for x in (120, 430, 760):
        c.rect(x, 716, x + 5, 762, FLOOR_D)
    for x in (270, 610, 920):
        c.rect(x, 818, x + 5, 882, FLOOR_D)
    for x in (90, 500, 840):
        c.rect(x, 882, x + 5, 954, FLOOR_D)

    # window with moonlight, far left
    c.rrect(56, 330, 196, 560, 10, INK)
    c.rrect(68, 342, 184, 548, 6, (22, 42, 66))
    c.circle(146, 392, 26, (250, 232, 170))
    c.circle(134, 384, 22, (22, 42, 66))
    for sx, sy in ((92, 380), (104, 452), (160, 492), (88, 516)):
        c.circle(sx, sy, 4, WHITE)
    c.rect(120, 342, 128, 548, INK)
    c.rect(68, 438, 184, 446, INK)

    # rug under the suspect
    c.ellipse(452, 898, 392, 104, RUG_D)
    c.ellipse(452, 892, 392, 104, RUG)
    c.ellipse(452, 892, 330, 82, RUG_D)
    c.ellipse(452, 892, 300, 72, RUG)

    # ---- the coffee: puddle first, it spreads under everything ----------
    c.blob([(612, 838), (700, 796), (826, 792), (934, 826), (976, 884),
            (930, 946), (806, 972), (676, 958), (596, 912)], COFFEE)
    c.blob([(648, 848), (740, 820), (856, 824), (922, 862), (896, 918),
            (780, 940), (676, 922), (630, 888)], COFFEE_L)
    c.blob([(700, 856), (800, 842), (880, 866), (850, 906), (748, 918),
            (688, 894)], COFFEE)
    c.arc(742, 884, 66, 20, 3.4, 5.6, 7, (196, 140, 92))
    c.arc(856, 902, 44, 14, 3.6, 5.4, 6, (196, 140, 92))
    for dx, dy, r in ((578, 872, 13), (566, 922, 9), (986, 842, 10),
                      (962, 962, 12), (640, 978, 8)):
        c.circle(dx, dy, r, COFFEE)
    # paw-print trail in the coffee, leading straight to the cat
    pawprint(c, 640, 906, 0.62, COFFEE, rot=-0.5)
    pawprint(c, 556, 946, 0.66, COFFEE, rot=-0.35)
    pawprint(c, 470, 972, 0.7, COFFEE, rot=-0.15)

    # ---- tail: curled round, tip dipped in the evidence ------------------
    c.bezier((596, 806), (724, 852), (742, 930), (618, 946), 62, INK)
    c.bezier((596, 806), (724, 852), (742, 930), (618, 946), 46, ORANGE)
    c.bezier((668, 872), (700, 902), (686, 934), (618, 946), 46, ORANGE_D)
    c.bezier((700, 862), (726, 892), (716, 922), (664, 940), 20, COFFEE)

    # ---- body: a sitting pear, haunches, feet ----------------------------
    c.outlined_blob([(408, 508), (520, 548), (590, 664), (596, 806),
                     (520, 884), (380, 896), (268, 852), (252, 700),
                     (300, 570)], ORANGE, width=9)
    # haunches
    c.outlined_ellipse(300, 806, 92, 78, ORANGE, rot=0.35)
    c.outlined_ellipse(566, 800, 88, 76, ORANGE, rot=-0.3)
    c.arc(268, 770, 58, 52, 2.6, 4.4, 13, ORANGE_D)
    c.arc(598, 762, 54, 50, -1.2, 0.6, 13, ORANGE_D)
    # belly
    c.ellipse(428, 726, 112, 138, CREAM)
    # the stamped coffee paw-print on the belly: Exhibit A
    pawprint(c, 428, 742, 0.95, COFFEE, rot=0.25)
    # feet, one of them coffee-soaked
    c.outlined_ellipse(322, 884, 78, 36, ORANGE_L)
    c.outlined_ellipse(548, 884, 78, 36, ORANGE_L)
    c.ellipse(566, 892, 58, 26, COFFEE)
    for fx in (292, 330):
        c.capsule(fx, 862, fx, 884, 6, INK)
    for fx in (520, 556):
        c.capsule(fx, 862, fx, 884, 6, INK)

    # ---- left arm raised in a "whoa, whoa" of pure innocence -------------
    c.capsule(322, 612, 196, 520, 74, INK)
    c.capsule(322, 612, 196, 520, 58, ORANGE)
    c.arc(252, 556, 40, 40, 2.2, 4.0, 14, ORANGE_D)
    c.outlined_ellipse(178, 492, 52, 58, ORANGE_L, rot=-0.3)
    # toe beans facing the viewer
    c.ellipse(178, 512, 19, 14, PINK, rot=-0.3)
    for bx, by in ((146, 466), (172, 452), (200, 458), (218, 480)):
        c.ellipse(bx, by, 8, 11, PINK, rot=-0.3)

    # ---- head -------------------------------------------------------------
    # airplane ears, flattened sideways with guilt
    c.polygon([(252, 300), (118, 352), (176, 430), (282, 408)], INK)
    c.polygon([(258, 314), (146, 356), (190, 414), (276, 396)], ORANGE)
    c.polygon([(240, 338), (178, 362), (202, 398), (254, 384)], PINK)
    c.polygon([(566, 292), (700, 338), (648, 424), (540, 404)], INK)
    c.polygon([(560, 306), (672, 346), (632, 408), (546, 392)], ORANGE)
    c.polygon([(576, 330), (640, 354), (618, 392), (566, 378)], PINK)
    # skull
    c.outlined_ellipse(410, 382, 218, 192, ORANGE, width=9)
    # forehead and cheek stripes
    for sx, sy, ex, ey in ((352, 206, 348, 258), (410, 196, 410, 252),
                           (468, 206, 472, 258), (222, 420, 272, 436),
                           (598, 420, 548, 436), (232, 472, 282, 478),
                           (588, 472, 538, 478)):
        c.capsule(sx, sy, ex, ey, 17, ORANGE_D)
    # muzzle
    c.ellipse(410, 486, 118, 74, CREAM)
    # huge eyes, pupils fleeing to the far left, away from the mug
    c.outlined_ellipse(322, 372, 58, 68, WHITE, width=7)
    c.outlined_ellipse(498, 372, 58, 68, WHITE, width=7)
    c.circle(282, 348, 19, INK)
    c.circle(458, 348, 19, INK)
    c.circle(276, 341, 6, WHITE)
    c.circle(452, 341, 6, WHITE)
    # raised, slanted guilty brows
    c.capsule(268, 282, 356, 262, 15, INK)
    c.capsule(552, 282, 464, 262, 15, INK)
    # nose and a small wobbly mouth
    c.polygon([(384, 456), (436, 456), (410, 486)], INK)
    c.polygon([(390, 460), (430, 460), (410, 481)], PINK)
    c.polyline([(410, 486), (410, 500), (388, 514), (366, 502), (346, 516)],
               8, INK)
    c.polyline([(410, 500), (432, 514), (454, 502), (474, 516)], 8, INK)
    # coffee smear on the muzzle: he has been licking the evidence
    c.ellipse(486, 528, 30, 13, COFFEE, alpha=190, rot=0.35)
    c.circle(512, 544, 7, COFFEE)
    # drooping whiskers
    for x0, y0, x1, y1 in ((300, 478, 168, 462), (302, 502, 176, 512),
                           (312, 526, 204, 560), (520, 478, 652, 462),
                           (518, 502, 644, 512), (508, 526, 616, 560)):
        c.capsule(x0, y0, x1, y1, 6, (90, 70, 60))
    # blush of shame
    c.ellipse(262, 478, 34, 18, PINK, alpha=120, rot=0.2)
    c.ellipse(558, 478, 34, 18, PINK, alpha=120, rot=-0.2)
    # flying sweat
    sweat(c, 150, 300, 1.15, flip=-1)
    sweat(c, 668, 268, 1.3, flip=1)
    sweat(c, 716, 392, 0.95, flip=1)
    sweat(c, 118, 452, 0.85, flip=-1)

    # ---- the mug, on its side, paw still on it ----------------------------
    # handle, up in the air
    c.arc(902, 706, 66, 62, -2.5, 0.9, 42, INK)
    c.arc(902, 706, 66, 62, -2.5, 0.9, 27, RED)
    # body: a tapered cylinder lying down, mouth toward the puddle
    c.polygon([(736, 648), (938, 686), (920, 852), (706, 838)], INK)
    c.polygon([(742, 662), (924, 698), (908, 838), (720, 824)], RED)
    c.polygon([(742, 662), (924, 698), (918, 754), (736, 726)], RED_D)
    # cream band with a paw emblem
    c.polygon([(762, 732), (914, 758), (910, 806), (756, 788)], CREAM)
    pawprint(c, 838, 770, 0.58, RED, rot=1.35)
    # open mouth of the mug, coffee still sloshing out
    c.ellipse(724, 744, 44, 92, INK, rot=0.1)
    c.ellipse(724, 744, 34, 80, CREAM, rot=0.1)
    c.ellipse(722, 760, 25, 62, COFFEE, rot=0.1)
    c.ellipse(716, 716, 11, 25, COFFEE_L, rot=0.1)
    # splash crown where the coffee lands
    for sx, sy, ex, ey in ((690, 812, 652, 762), (712, 826, 696, 764),
                           (742, 834, 756, 772), (664, 830, 618, 800)):
        c.capsule(sx, sy, ex, ey, 11, COFFEE)
        c.circle(ex, ey, 10, COFFEE)
    # right arm reaching over, paw resting on the mug: caught in the act
    c.capsule(540, 620, 792, 676, 74, INK)
    c.capsule(540, 620, 792, 676, 58, ORANGE)
    c.arc(648, 660, 44, 44, -0.6, 1.2, 14, ORANGE_D)
    c.outlined_ellipse(812, 682, 58, 40, ORANGE_L, rot=0.35)
    for tx, ty in ((780, 704), (812, 714), (844, 706)):
        c.capsule(tx, ty - 16, tx, ty + 4, 6, INK)
    c.ellipse(788, 702, 30, 15, COFFEE, alpha=170, rot=0.35)

    # ---- evidence markers --------------------------------------------------
    for mx, my, digit in ((650, 782, "1"), (498, 918, "2")):
        c.polygon([(mx - 40, my + 52), (mx, my - 34), (mx + 40, my + 52)], INK)
        c.polygon([(mx - 31, my + 46), (mx, my - 24), (mx + 31, my + 46)], YELLOW)
        text(c, digit, mx, my - 2, 40, INK, weight=8)

    # ---- spotlight cone from a hanging lamp -------------------------------
    c.polygon([(410, 0), (530, 0), (880, 760), (140, 760)], (255, 236, 180),
              alpha=42)
    c.rect(464, 0, 472, 54, INK)
    c.polygon([(412, 108), (524, 108), (488, 50), (448, 50)], INK)
    c.polygon([(424, 100), (512, 100), (484, 58), (452, 58)], YELLOW)
    c.circle(468, 112, 17, (255, 244, 196))

    # ---- speech bubble: the denial -----------------------------------------
    lines = ["I WAS", "FRAMED!"]
    size = 74
    bx0, by0, bx1, by1 = 592, 44, 992, 236
    c.polygon([(640, 210), (556, 478), (716, 224)], INK)
    c.polygon([(652, 206), (578, 452), (706, 216)], PAPER)
    c.rrect(bx0 - 7, by0 - 7, bx1 + 7, by1 + 7, 42, INK)
    c.rrect(bx0, by0, bx1, by1, 38, PAPER)
    step = size * 1.22
    top = (by0 + by1) / 2 - step * (len(lines) - 1) / 2 - size / 2
    for i, line in enumerate(lines):
        text(c, line, (bx0 + bx1) / 2, top + i * step, size, INK)

    # crime-scene tape across the top corner
    c.polygon([(-20, 138), (392, 26), (414, 88), (0, 204)], YELLOW)
    c.polyline([(-20, 138), (392, 26)], 7, INK)
    c.polyline([(0, 204), (414, 88)], 7, INK)
    text(c, "CRIME SCENE", 188, 96, 42, INK, weight=7, rot=-0.24)

    return c


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main() -> None:
    canvas = draw()
    rgb = canvas.downsample()
    out = "/output/entry.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    size = write_png(out, rgb)
    assert size <= 1024 * 1024, size


if __name__ == "__main__":
    main()
