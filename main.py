#!/usr/bin/env python3
"""Draws one wordless picture: Santa's reindeer napping on Christmas Eve,
harness half on, sleigh waiting. Pure stdlib; renders at 2x and downsamples
into a palette PNG at /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png)."""
import math
import os
import random
import struct
import zlib

SS = 2
S = 1024
W = H = S * SS

PALETTE = [
    (0x14, 0x25, 0x5a), (0x16, 0x29, 0x61), (0x19, 0x2e, 0x69), (0x1b, 0x30, 0x6e),
    (0x1e, 0x35, 0x79), (0x20, 0x39, 0x7e), (0x22, 0x3c, 0x82), (0x25, 0x41, 0x8c),
    (0x28, 0x46, 0x91), (0x2e, 0x4f, 0x96),
    (0x24, 0x39, 0x6e), (0x2b, 0x47, 0x84), (0x14, 0x38, 0x3f), (0x1d, 0x4a, 0x52),
    (0xed, 0xf2, 0xfb), (0xd9, 0xe4, 0xf6), (0xc3, 0xd2, 0xee), (0xf4, 0xf8, 0xff),
    (0xf7, 0xe9, 0xbd), (0xec, 0xd9, 0xa4), (0xff, 0xff, 0xff), (0xff, 0xd8, 0x73),
    (0x9a, 0x6a, 0x3f), (0x8a, 0x5a, 0x33), (0x7c, 0x4f, 0x2b), (0xc9, 0x9a, 0x63),
    (0xd9, 0xae, 0x77), (0xd9, 0xb3, 0x80), (0xc4, 0x9a, 0x5e), (0x45, 0x30, 0x1d),
    (0x3a, 0x27, 0x16), (0xc2, 0x27, 0x30), (0x9c, 0x1f, 0x2a), (0xd9, 0x2b, 0x2b),
    (0xff, 0x8a, 0x7a), (0xe7, 0xb8, 0x4c), (0xb9, 0x82, 0x2e), (0x8a, 0x5a, 0x2b),
    (0x1f, 0x7a, 0x7a), (0xef, 0x7d, 0x1a), (0x3f, 0x9e, 0x4d), (0xf6, 0xf9, 0xff),
    (0xbc, 0xd2, 0xf2), (0x7a, 0x4a, 0x21), (0x5a, 0x3a, 0x1e), (0xf9, 0xe2, 0xae),
]
(SKY1, SKY1B, SKY1C, SKY2, SKY2B, SKY2C, SKY3, SKY3B, SKY3C, SKY4,
 HILL1, HILL2, PINE, PINEL, SNOW, SNOWSH, SNOWD, SNOWL,
 MOON, MOONSH, WHITE, GLOW, BROWN, BROWND, BROWNX, TAN, TANL, ANTLER, ANTLERD,
 HOOF, DARK, RED, REDD, NOSE, NOSEH, GOLD, GOLDD, SACK, TEAL, ORANGE, GREEN,
 BUBBLE, BUBLINE, TRACE, MOUTH, WARMLIGHT) = PALETTE


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, c):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = (x1 - x0 + 1) * 3
        self.px[i:i + n] = bytes(c) * (x1 - x0 + 1)

    def blend_span(self, y, x0, x1, c, a):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        px = self.px
        base = y * W * 3
        ia = 1.0 - a
        for x in range(x0, x1 + 1):
            i = base + x * 3
            px[i] = int(px[i] * ia + c[0] * a)
            px[i + 1] = int(px[i + 1] * ia + c[1] * a)
            px[i + 2] = int(px[i + 2] * ia + c[2] * a)

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0, alpha=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
        exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
        y0, y1 = int(cy - exty), int(cy + exty)
        for y in range(y0, y1 + 1):
            dy = y - cy
            # solve (x')^2/rx^2 + (y')^2/ry^2 = 1 with rotation
            a = (cr / rx) ** 2 + (sr / ry) ** 2
            b = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
            cc = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
            disc = b * b - 4 * a * cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            xa = int(cx + (-b - sq) / (2 * a))
            xb = int(cx + (-b + sq) / (2 * a))
            if alpha is None:
                self.span(y, xa, xb, c)
            else:
                self.blend_span(y, xa, xb, c, alpha)

    def circle(self, cx, cy, r, c, alpha=None):
        self.ellipse(cx, cy, r, r, c, 0.0, alpha)

    def polygon(self, pts, c):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(p)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, yy1 = p[i]
                x2, yy2 = p[(i + 1) % n]
                if yy1 == yy2:
                    continue
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i]), int(xs[i + 1]), c)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, int(x0 * SS), int(x1 * SS), c)

    def capsule(self, x0, y0, x1, y1, r, c):
        d = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(d / max(1.0, r * 0.45)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, c)

    def polyline(self, pts, r, c):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, c)

    def curve(self, pts, r, c):
        # Catmull-Rom through pts
        p = [pts[0]] + list(pts) + [pts[-1]]
        out = []
        for i in range(len(p) - 3):
            p0, p1, p2, p3 = p[i], p[i + 1], p[i + 2], p[i + 3]
            for j in range(14):
                t = j / 14
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                out.append((x, y))
        out.append(pts[-1])
        self.polyline(out, r, c)

    def arc(self, cx, cy, rx, ry, a0, a1, r, c):
        steps = max(6, int(abs(a1 - a0) * max(rx, ry) / 3))
        prev = None
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            pt = (cx + rx * math.cos(t), cy + ry * math.sin(t))
            if prev is not None:
                self.capsule(prev[0], prev[1], pt[0], pt[1], r, c)
            prev = pt

    def ring(self, cx, cy, r, wdt, c):
        self.arc(cx, cy, r, r, 0, math.tau, wdt, c)


def pine(cv, x, base, h):
    cv.rect(x - 5, base - 14, x + 5, base, TRACE)
    for i, (wfrac, ytop) in enumerate([(0.42, 0.55), (0.32, 0.30), (0.20, 0.05)]):
        w = h * wfrac
        yb = base - h * (0.10 + 0.24 * i)
        yt = base - h * (1 - ytop) - h * 0.12
        cv.polygon([(x - w, yb), (x + w, yb), (x, yt)], PINE)
        cv.polygon([(x - w * 0.45, yb - (yb - yt) * 0.45), (x + w * 0.45, yb - (yb - yt) * 0.45),
                    (x, yt + 4)], SNOWSH)


def draw():
    cv = Canvas()
    rng = random.Random(20261220)
    # sky bands
    bands = [SKY1, SKY1B, SKY1C, SKY2, SKY2B, SKY2C, SKY3, SKY3B, SKY3C, SKY4, SKY4, SKY4]
    bh = 672 / len(bands)
    for i, c in enumerate(bands):
        cv.rect(0, i * bh, S, (i + 1) * bh + 2, c)
    # stars
    for _ in range(80):
        x, y = rng.uniform(8, 1016), rng.uniform(8, 520)
        r = rng.uniform(1.2, 2.6)
        cv.circle(x, y, r, WHITE)
    for _ in range(10):
        x, y = rng.uniform(30, 990), rng.uniform(30, 420)
        cv.capsule(x - 6, y, x + 6, y, 1.4, WHITE)
        cv.capsule(x, y - 6, x, y + 6, 1.4, WHITE)
    # moon + halo
    cv.circle(822, 168, 162, WARMLIGHT, alpha=0.10)
    cv.circle(822, 168, 124, WARMLIGHT, alpha=0.14)
    cv.circle(822, 168, 92, MOON)
    cv.circle(792, 140, 15, MOONSH)
    cv.circle(848, 198, 11, MOONSH)
    cv.circle(802, 204, 8, MOONSH)
    cv.circle(858, 132, 7, MOONSH)
    # hills
    cv.ellipse(220, 780, 540, 200, HILL1)
    cv.ellipse(830, 800, 540, 215, HILL2)
    # pines behind ground line
    pine(cv, 66, 712, 265)
    pine(cv, 148, 728, 200)
    pine(cv, 24, 736, 165)
    pine(cv, 968, 720, 245)
    pine(cv, 1012, 745, 180)
    # ground
    cv.polygon([(0, 672), (240, 656), (520, 668), (800, 656), (1024, 670),
                (1024, 1024), (0, 1024)], SNOW)
    cv.ellipse(400, 838, 330, 58, SNOWSH)
    cv.ellipse(790, 858, 265, 50, SNOWSH)
    # warm lantern light pool
    cv.ellipse(775, 812, 300, 92, WARMLIGHT, alpha=0.35)
    cv.ellipse(775, 812, 195, 62, WARMLIGHT, alpha=0.35)

    # ---- sleigh ----
    cv.curve([(678, 742), (683, 792), (728, 812), (878, 816), (958, 810), (976, 788)], 6, GOLDD)
    cv.curve([(668, 730), (676, 782), (723, 800), (873, 804), (953, 798), (968, 776)], 6, GOLD)
    cv.capsule(728, 800, 733, 752, 6, GOLDD)
    cv.capsule(908, 798, 913, 752, 6, GOLDD)
    # sack + toys behind body top
    cv.ellipse(830, 592, 98, 88, SACK)
    cv.polygon([(790, 530), (870, 530), (856, 562), (804, 562)], SACK)
    cv.circle(830, 524, 13, TRACE)
    cv.rect(770, 502, 820, 546, TEAL)
    cv.rect(790, 502, 800, 546, GOLD)
    cv.rect(770, 520, 820, 528, GOLD)
    cv.rect(850, 510, 892, 548, GOLD)
    cv.rect(867, 510, 875, 548, RED)
    cv.curve([(823, 535), (820, 495), (828, 472), (848, 468), (856, 484)], 7, WHITE)
    for (x, y) in [(821, 515), (825, 490), (840, 472)]:
        cv.capsule(x - 6, y + 3, x + 6, y - 3, 3.2, NOSE)
    # seat back
    cv.polygon([(904, 628), (966, 644), (966, 562), (936, 544), (908, 574)], REDD)
    cv.curve([(908, 574), (936, 544), (966, 562)], 5, GOLD)
    cv.ellipse(940, 548, 34, 9, SNOWL)
    # body
    cv.polygon([(690, 668), (728, 748), (933, 748), (963, 692), (963, 642),
                (928, 624), (730, 624), (696, 642)], RED)
    cv.curve([(696, 642), (730, 624), (928, 624), (963, 642)], 5, GOLD)
    cv.capsule(716, 696, 946, 696, 4, GOLD)
    for bx in (740, 790, 840, 890):
        cv.circle(bx, 726, 8, GOLD)
        cv.circle(bx, 726, 2.6, GOLDD)
    # lantern at the front corner
    cv.capsule(692, 662, 692, 624, 4, GOLDD)
    cv.circle(692, 600, 64, GLOW, alpha=0.26)
    cv.rect(674, 580, 710, 630, GOLDD)
    cv.rect(680, 587, 704, 623, GLOW)
    cv.rect(672, 573, 712, 582, GOLDD)
    cv.circle(692, 567, 5, GOLDD)

    # ---- traces (slack, sagging to the sleigh front) ----
    cv.curve([(552, 724), (610, 786), (664, 792), (688, 756)], 5.5, TRACE)
    cv.curve([(560, 740), (624, 806), (700, 812), (730, 784)], 5.5, TRACE)

    # ---- reindeer ----
    cv.ellipse(360, 838, 300, 42, SNOWD)
    # hind leg stretched back
    cv.capsule(218, 792, 112, 826, 26, BROWND)
    cv.ellipse(100, 830, 27, 16, HOOF, rot=0.35)
    # tail
    cv.ellipse(150, 700, 18, 12, TAN, rot=-0.5)
    # body + belly
    cv.ellipse(345, 745, 215, 105, BROWN, rot=-0.10)
    cv.ellipse(365, 792, 160, 58, TAN, rot=-0.10)
    # front legs folded
    cv.capsule(465, 818, 540, 840, 22, BROWNX)
    cv.ellipse(552, 844, 24, 14, HOOF, rot=0.15)
    cv.capsule(482, 798, 562, 824, 24, BROWND)
    cv.ellipse(574, 828, 24, 14, HOOF, rot=0.15)
    # neck
    cv.capsule(495, 702, 572, 668, 52, BROWN)
    # far antler
    cv.polyline([(608, 602), (574, 508), (582, 442)], 8, ANTLERD)
    cv.polyline([(586, 522), (550, 498)], 6, ANTLERD)
    cv.polyline([(580, 468), (612, 432)], 6, ANTLERD)
    # ear
    cv.ellipse(560, 618, 31, 15, BROWND, rot=-0.6)
    cv.ellipse(562, 619, 18, 8, TANL, rot=-0.6)
    # skull + muzzle
    cv.ellipse(600, 650, 66, 55, (0xa4, 0x71, 0x3f), rot=-0.30)
    cv.capsule(628, 666, 682, 690, 29, TAN)
    cv.ellipse(682, 688, 34, 26, TANL, rot=0.35)
    cv.ellipse(690, 682, 5, 3.4, DARK, rot=0.4)
    # glowing red nose
    cv.circle(710, 697, 36, NOSE, alpha=0.22)
    cv.circle(710, 697, 17, NOSE)
    cv.circle(703, 690, 5.5, NOSEH)
    # closed eye + brow + smile
    cv.arc(612, 640, 17, 11, 0.15, math.pi - 0.15, 4.2, DARK)
    cv.arc(612, 626, 15, 8, 0.3, math.pi - 0.3, 3.4, DARK)
    cv.arc(658, 708, 14, 8, 0.25, math.pi - 0.25, 3.6, MOUTH)
    cv.circle(636, 678, 10, NOSEH, alpha=0.35)
    # near antler + bauble
    cv.polyline([(578, 610), (522, 522), (507, 452)], 10, ANTLER)
    cv.polyline([(538, 546), (492, 506)], 7, ANTLER)
    cv.polyline([(520, 492), (482, 472)], 7, ANTLER)
    cv.polyline([(509, 458), (538, 416)], 7, ANTLER)
    cv.capsule(507, 452, 507, 490, 2.2, GOLD)
    cv.circle(507, 506, 14, NOSE)
    cv.rect(501, 490, 513, 497, GOLD)
    cv.circle(502, 501, 4, NOSEH)
    # santa hat flopped between antlers
    cv.polygon([(558, 602), (628, 586), (602, 528), (578, 560)], RED)
    cv.curve([(602, 528), (632, 532), (650, 548)], 11, RED)
    cv.circle(654, 550, 13, SNOWL)
    cv.capsule(556, 604, 630, 588, 12, SNOWL)
    # gift-box pillow under chin
    cv.rect(550, 722, 648, 792, TEAL)
    cv.rect(592, 722, 606, 792, GOLD)
    cv.rect(550, 750, 648, 762, GOLD)
    cv.circle(586, 716, 10, GOLD)
    cv.circle(612, 716, 10, GOLD)
    # harness: collar on, one chest strap on, other strap dangling
    cv.curve([(520, 636), (545, 680), (552, 722)], 11, RED)
    for (bx, by) in [(532, 664), (544, 694), (551, 716)]:
        cv.circle(bx, by, 8, GOLD)
        cv.circle(bx, by, 2.6, GOLDD)
    cv.capsule(478, 702, 504, 776, 9, RED)
    cv.circle(494, 740, 7, GOLD)
    cv.curve([(548, 718), (522, 780), (528, 826), (556, 846)], 8, RED)
    cv.rect(548, 838, 568, 858, GOLD)
    cv.rect(554, 844, 562, 852, REDD)
    cv.circle(538, 812, 7, GOLD)
    # snow settled on the back
    cv.ellipse(330, 672, 82, 13, SNOWSH)
    cv.ellipse(330, 666, 82, 13, SNOWL)
    cv.ellipse(298, 658, 48, 10, SNOWL)
    cv.ellipse(378, 670, 40, 8, SNOWL)
    cv.circle(252, 664, 9, SNOWL)
    # breath puffs rising into the lantern glow
    cv.circle(714, 646, 7, WHITE, alpha=0.55)
    cv.circle(722, 620, 10, WHITE, alpha=0.45)
    # dream bubbles with a carrot
    cv.ring(672, 540, 10, 3.5, BUBLINE)
    cv.ring(700, 498, 17, 4, BUBLINE)
    cv.circle(738, 428, 76, BUBBLE, alpha=0.94)
    cv.ring(738, 428, 76, 4.5, BUBLINE)
    cv.polygon([(708, 400), (768, 410), (726, 470)], ORANGE)
    cv.arc(722, 422, 16, 8, 0.3, 2.6, 3.4, (0xc9, 0x5f, 0x10))
    cv.arc(728, 440, 11, 6, 0.3, 2.6, 3.2, (0xc9, 0x5f, 0x10))
    cv.capsule(714, 402, 694, 376, 5, GREEN)
    cv.capsule(720, 402, 714, 372, 5, GREEN)
    cv.capsule(726, 403, 734, 374, 5, GREEN)
    # hoofprints trailing in
    for i in range(6):
        x = 170 + i * 72
        cv.ellipse(x, 884, 11, 6, SNOWD)
        cv.ellipse(x + 26, 896, 11, 6, SNOWD)
    # falling snow + sparkles
    for _ in range(46):
        x, y = rng.uniform(6, 1018), rng.uniform(6, 1000)
        cv.circle(x, y, rng.uniform(1.8, 3.2), WHITE, alpha=0.75)
    for (x, y) in [(300, 900), (520, 930), (860, 920), (140, 780), (700, 960)]:
        cv.capsule(x - 7, y, x + 7, y, 1.8, WHITE)
        cv.capsule(x, y - 7, x, y + 7, 1.8, WHITE)
    return cv


def downsample(cv):
    src = cv.px
    out = bytearray(S * S * 3)
    for y in range(S):
        r0 = (2 * y) * W * 3
        r1 = r0 + W * 3
        o = y * S * 3
        for x in range(S):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4] + 2) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5] + 2) >> 2
            o += 3
    return out


def quantize(rgb):
    cache = {}
    idx = bytearray(S * S)
    pal = PALETTE
    for i in range(S * S):
        r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
        key = (r << 16) | (g << 8) | b
        v = cache.get(key)
        if v is None:
            best, bd = 0, 1 << 30
            for j, (pr, pg, pb) in enumerate(pal):
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if d < bd:
                    bd, best = d, j
            v = best
            cache[key] = v
        idx[i] = v
    return idx


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def encode_png(idx):
    raw = bytearray()
    prev = bytes(S)
    for y in range(S):
        row = bytes(idx[y * S:(y + 1) * S])
        sub = bytes((row[i] - (row[i - 1] if i else 0)) & 0xFF for i in range(S))
        up = bytes((row[i] - prev[i]) & 0xFF for i in range(S))

        def cost(bs):
            return sum(b if b < 128 else 256 - b for b in bs)

        cands = [(0, row), (1, sub), (2, up)]
        f, data = min(cands, key=lambda t: cost(t[1]))
        raw.append(f)
        raw += data
        prev = row
    plte = b"".join(bytes(c) for c in PALETTE)
    ihdr = struct.pack(">IIBBBBB", S, S, 8, 3, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"PLTE", plte) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    png = encode_png(quantize(downsample(draw())))
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
