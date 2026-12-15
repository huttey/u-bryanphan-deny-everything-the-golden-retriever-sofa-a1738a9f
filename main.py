#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded cushion, total innocence.

Stdlib-only editorial cartoon. Renders at 2x and box-downsamples to
1024x1024 for clean anti-aliased edges, then writes a hand-encoded PNG.
"""
import math
import os
import random
import struct
import zlib

SS = 2
W = H = 1024
CW = W * SS
buf = bytearray(CW * CW * 3)

# palette
INK = (43, 33, 24)
WALL = (246, 220, 170)
WALL_D = (232, 199, 143)
FLOOR = (176, 96, 62)
FLOOR_D = (150, 78, 50)
SOFA = (20, 112, 122)
SOFA_D = (13, 82, 92)
SOFA_L = (38, 138, 146)
GOLD = (232, 164, 62)
GOLD_D = (196, 122, 38)
GOLD_DD = (165, 95, 28)
CREAM = (252, 231, 188)
FLUFF = (255, 252, 244)
FLUFF_S = (226, 222, 208)
PINK = (232, 130, 130)
RED = (196, 64, 52)


def _set(x, y, c):
    if 0 <= x < CW and 0 <= y < CW:
        i = (y * CW + x) * 3
        buf[i:i + 3] = bytes(c)


def _row(y, x0, x1, c):
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, c):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _row(y, int(x0 * SS), int(x1 * SS), c)


def ellipse(cx, cy, rx, ry, c, rot=0.0):
    """Filled ellipse, optionally rotated (radians)."""
    r = max(rx, ry)
    cosr, sinr = math.cos(rot), math.sin(rot)
    for yy in range(int((cy - r) * SS), int((cy + r) * SS) + 1):
        y = yy / SS - cy
        # solve for x extent on this row in rotated frame
        # point (x,y); u = x*cosr + y*sinr ; v = -x*sinr + y*cosr
        # (u/rx)^2 + (v/ry)^2 = 1  -> quadratic in x
        a = (cosr / rx) ** 2 + (sinr / ry) ** 2
        b = 2 * y * (cosr * sinr / rx ** 2 - sinr * cosr / ry ** 2)
        cc = (y * sinr / rx) ** 2 + (y * cosr / ry) ** 2 - 1
        disc = b * b - 4 * a * cc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        xa = (-b - sq) / (2 * a) + cx
        xb = (-b + sq) / (2 * a) + cx
        _row(yy, int(xa * SS), int(xb * SS), c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    n = len(pts)
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _row(yy, int(xs[i] * SS), int(xs[i + 1] * SS), c)


def line(p0, p1, width, c):
    """Thick segment: quad plus round caps."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2, dx / ln * width / 2
    poly([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny),
          (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], c)
    circle(p0[0], p0[1], width / 2, c)
    circle(p1[0], p1[1], width / 2, c)


def path(pts, width, c):
    for a, b in zip(pts, pts[1:]):
        line(a, b, width, c)


def arc(cx, cy, rx, ry, a0, a1, width, c, steps=48):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    path(pts, width, c)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c)


def outlined_ellipse(cx, cy, rx, ry, fill, rot=0.0, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
    ellipse(cx, cy, rx, ry, fill, rot)


def cloud(circles, fill=FLUFF, ow=6):
    """Scalloped fluff: all ink discs first, then all fill discs."""
    for cx, cy, r in circles:
        circle(cx, cy, r + ow, INK)
    for cx, cy, r in circles:
        circle(cx, cy, r, fill)
    # plain white: the scalloped outline alone says stuffing


def tuft(cx, cy, s, seed):
    rng = random.Random(seed)
    cs = [(cx, cy, s)]
    for _ in range(5):
        a = rng.uniform(0, 6.283)
        d = s * rng.uniform(0.55, 0.95)
        cs.append((cx + d * math.cos(a), cy + d * math.sin(a) * 0.8,
                   s * rng.uniform(0.5, 0.75)))
    cloud(cs, ow=5)


def jagged(cx, cy, r_out, r_in, spikes, rot=0.0, squash=1.0):
    pts = []
    for i in range(spikes * 2):
        a = rot + i * math.pi / spikes
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * squash * math.sin(a)))
    return pts


def draw():
    # ---- room ----
    rect(0, 0, 1024, 1024, WALL)
    # wallpaper dots, subtle
    for gy in range(60, 760, 92):
        for gx in range(46 + (gy // 92 % 2) * 46, 1024, 92):
            circle(gx, gy, 7, WALL_D)
    rect(0, 782, 1024, 1024, FLOOR)
    line((0, 782), (1024, 782), 8, INK)
    for fx in range(-200, 1200, 170):
        line((fx, 1024), (fx + 130, 790), 5, FLOOR_D)
    # rug
    outlined_ellipse(512, 928, 430, 78, (150, 52, 58), ow=7)
    ellipse(512, 928, 372, 58, (178, 74, 66))
    ellipse(512, 928, 300, 42, (196, 96, 78))

    # crooked picture frame, knocked askew by the blast
    def frame(cx, cy, w, h, ang):
        ca, sa = math.cos(ang), math.sin(ang)
        def tr(x, y):
            return (cx + x * ca - y * sa, cy + x * sa + y * ca)
        poly([tr(-w, -h), tr(w, -h), tr(w, h), tr(-w, h)], INK)
        poly([tr(-w + 12, -h + 12), tr(w - 12, -h + 12),
              tr(w - 12, h - 12), tr(-w + 12, h - 12)], (250, 243, 222))
        # little hills + sun inside, no words anywhere
        sun = tr(-w * 0.45, -h * 0.35)
        circle(sun[0], sun[1], 20, (244, 183, 49))
        poly([tr(-w + 12, h - 12), tr(-w * 0.2, -h * 0.1),
              tr(w * 0.25, h - 12)], (96, 160, 110))
        poly([tr(-w * 0.1, h - 12), tr(w * 0.45, -h * 0.25),
              tr(w - 12, h - 12)], (64, 132, 92))
    frame(168, 168, 118, 88, -0.16)
    frame(856, 150, 92, 70, 0.10)

    # ---- sofa ----
    # backrest
    rrect(118, 372, 906, 712, 56, INK)
    rrect(128, 382, 896, 702, 48, SOFA)
    # back cushions: left mostly intact, right slumped
    rrect(158, 404, 452, 640, 40, INK)
    rrect(168, 414, 442, 630, 34, SOFA_L)
    rrect(586, 418, 872, 646, 40, INK)
    rrect(596, 428, 862, 636, 34, SOFA_L)
    # button tufts on intact cushions
    for bx, by in ((240, 500), (368, 500), (240, 580), (368, 580),
                   (668, 516), (796, 516)):
        circle(bx, by, 10, SOFA_D)
        circle(bx, by, 5, INK)
    # arms
    rrect(58, 512, 226, 824, 58, INK)
    rrect(68, 522, 216, 814, 50, SOFA)
    ellipse(142, 566, 62, 34, SOFA_L)
    rrect(798, 512, 966, 824, 58, INK)
    rrect(808, 522, 956, 814, 50, SOFA)
    ellipse(882, 566, 62, 34, SOFA_L)
    # seat base
    rrect(196, 664, 828, 846, 34, INK)
    rrect(206, 674, 818, 836, 28, SOFA_D)
    # legs
    for lx in (150, 842):
        poly([(lx, 836), (lx + 34, 836), (lx + 26, 902), (lx + 6, 902)], INK)

    # ---- the exploded centre cushion, behind the dog ----
    # burst teal shell: jagged star of torn fabric, points clear of the dog
    poly(jagged(512, 600, 372, 224, 12, rot=0.10, squash=0.66), INK)
    poly(jagged(512, 600, 354, 212, 12, rot=0.10, squash=0.66), SOFA_L)
    poly(jagged(512, 600, 292, 168, 12, rot=0.34, squash=0.64), SOFA)
    # white stuffing erupting from the burst, mounding round his hips
    cloud([(316, 576, 72), (414, 522, 80), (512, 510, 84), (610, 522, 80),
           (708, 578, 72), (372, 640, 78), (652, 640, 78), (512, 592, 92)])
    # stuffing poking from rips in the two back cushions
    tuft(252, 512, 36, 41)
    tuft(772, 516, 36, 42)
    # the burst seat cushion he is sitting in: torn teal strip across the
    # seat front, jagged lower edge, stuffing along its top
    seat = [(238, 724), (330, 706), (430, 722), (512, 706), (596, 722),
            (694, 706), (786, 724), (770, 786), (706, 756), (648, 800),
            (578, 762), (512, 806), (446, 762), (376, 800), (318, 756),
            (254, 788)]
    poly(seat, INK)
    cxm = sum(p[0] for p in seat) / len(seat)
    cym = sum(p[1] for p in seat) / len(seat)
    poly([(cxm + (x - cxm) * 0.97, cym + (y - cym) * 0.90) for x, y in seat],
         SOFA_L)
    cloud([(292, 722, 40), (732, 722, 40)])
    # torn flaps flying off the shell edges
    for fx, fy, ang in ((238, 500, -0.7), (786, 492, 0.7),
                        (286, 690, -2.4), (742, 694, 2.4)):
        pts = [(fx, fy),
               (fx + 92 * math.cos(ang), fy + 92 * math.sin(ang)),
               (fx + 58 * math.cos(ang + 0.55), fy + 58 * math.sin(ang + 0.55)),
               (fx + 30 * math.cos(ang - 0.4), fy + 30 * math.sin(ang - 0.4))]
        poly([(x, y) for x, y in pts], INK)
        cxm = sum(p[0] for p in pts) / 4
        cym = sum(p[1] for p in pts) / 4
        poly([(cxm + (x - cxm) * 0.78, cym + (y - cym) * 0.78)
              for x, y in pts], SOFA_L)

    # ---- tail: feathered plume sweeping right along the seat ----
    path([(632, 716), (730, 742), (818, 712), (852, 664)], 72, INK)
    path([(632, 716), (730, 742), (818, 712), (852, 664)], 54, GOLD)
    path([(690, 734), (786, 722), (838, 684)], 20, CREAM)
    arc(886, 596, 38, 24, -0.6, 1.2, 9, INK)   # thump motion marks
    arc(904, 580, 50, 32, -0.6, 1.2, 9, INK)

    # ---- dog body: sitting proudly, chest out ----
    # haunches spread wide on the wreckage
    outlined_ellipse(512, 690, 212, 128, GOLD, ow=8)
    outlined_ellipse(366, 716, 96, 84, GOLD, rot=0.5, ow=8)
    outlined_ellipse(658, 716, 96, 84, GOLD, rot=-0.5, ow=8)
    # torso
    outlined_ellipse(512, 556, 152, 168, GOLD, ow=8)
    # cream chest bib
    ellipse(512, 588, 96, 132, CREAM)
    ellipse(512, 500, 74, 76, CREAM)
    # plain cream bib: clean shape beats fussy feather marks at thumbnail size
    # planted right foreleg (viewer right), straight and dignified
    rrect(588, 596, 656, 788, 32, INK)
    rrect(597, 605, 647, 779, 26, GOLD)
    outlined_ellipse(622, 792, 52, 30, GOLD, ow=7)
    for tx in (596, 622, 648):
        line((tx, 776), (tx, 800), 6, INK)
    # hind paws splayed either side
    outlined_ellipse(316, 796, 66, 34, GOLD, rot=0.18, ow=7)
    outlined_ellipse(708, 796, 66, 34, GOLD, rot=-0.18, ow=7)
    for tx in (282, 312, 342):
        line((tx, 782), (tx - 4, 806), 6, INK)
    for tx in (682, 712, 742):
        line((tx, 782), (tx + 4, 806), 6, INK)

    # raised left foreleg reaching out clear of the ear; paw drawn later,
    # in front of the head, so the "stop, wasn't me" pad reads whole
    path([(424, 604), (336, 552), (282, 462)], 80, INK)
    path([(424, 604), (336, 552), (282, 462)], 62, GOLD)

    # ---- head: big, chin up, smug ----
    # floppy ears behind the skull, wavy feathered tips
    outlined_ellipse(368, 306, 64, 112, GOLD_D, rot=0.30, ow=8)
    outlined_ellipse(656, 306, 64, 112, GOLD_D, rot=-0.30, ow=8)
    ellipse(376, 324, 34, 80, GOLD_DD, rot=0.30)
    ellipse(648, 324, 34, 80, GOLD_DD, rot=-0.30)
    for ex, sgn in ((340, 1), (684, -1)):
        path([(ex, 392), (ex + 16 * sgn, 428), (ex + 40 * sgn, 404)],
             20, GOLD_D)
    # skull
    outlined_ellipse(512, 302, 168, 148, GOLD, ow=9)
    # centre-part fur lines on the crown
    path([(512, 168), (500, 206), (488, 228)], 7, GOLD_D)
    path([(512, 168), (526, 206), (540, 226)], 7, GOLD_D)
    # cheeks
    ellipse(420, 368, 62, 54, GOLD)
    ellipse(604, 368, 62, 54, GOLD)
    # muzzle
    outlined_ellipse(512, 392, 96, 68, CREAM, ow=7)
    # nose
    outlined_ellipse(512, 362, 40, 30, (38, 30, 30), ow=5)
    ellipse(498, 352, 13, 9, (120, 110, 110))
    # mouth: one-sided smirk, pure denial
    line((512, 392), (512, 414), 7, INK)
    arc(472, 396, 46, 34, 0.10, 1.70, 9, INK)          # left, flatter
    arc(558, 388, 50, 40, 1.30, 3.00, 9, INK)          # right, curls up
    # tongue tip poking out under the smirk corner
    outlined_ellipse(586, 436, 18, 24, PINK, rot=-0.35, ow=5)
    line((586, 420), (590, 448), 5, (196, 96, 104))
    # eyes: half-closed, side-eye to viewer left, unbothered
    for ex in (440, 584):
        outlined_ellipse(ex, 300, 30, 24, (255, 255, 255), ow=6)
        circle(ex - 13, 304, 13, INK)                  # pupils slid left
        circle(ex - 17, 299, 4, (255, 255, 255))
        # heavy smug lid across the top half
        ellipse(ex, 282, 32, 17, GOLD)
        arc(ex, 292, 32, 20, 3.35, 6.05, 8, INK)       # lid line
    # raised innocent brows
    arc(440, 252, 40, 24, 3.5, 5.9, 10, GOLD_DD)
    arc(584, 252, 40, 24, 3.5, 5.9, 10, GOLD_DD)
    # cheek blush of zero shame
    ellipse(404, 356, 26, 15, (240, 170, 110))
    ellipse(620, 356, 26, 15, (240, 170, 110))

    # the raised paw itself, pad to the viewer: stop. wasn't me.
    outlined_ellipse(272, 422, 58, 66, GOLD, ow=8)
    ellipse(272, 444, 32, 27, PINK)                    # main pad
    for tx, ty in ((226, 382), (256, 368), (288, 368), (316, 384)):
        outlined_ellipse(tx, ty, 15, 19, PINK, ow=5)  # toe beans

    # ---- fluff: the evidence, everywhere ----
    # tuft perched on his head like a tiny hat
    tuft(512, 150, 40, 11)
    # tuft stuck on the nose
    tuft(548, 340, 20, 12)
    # tuft in the mouth corner
    tuft(430, 442, 17, 13)
    # drifts on the sofa arms
    cloud([(120, 528, 44), (176, 516, 38), (84, 552, 34)])
    cloud([(884, 524, 46), (830, 514, 36), (932, 550, 34)])
    # drifts burying the seat base, kept off his planted paws
    cloud([(232, 826, 48), (150, 838, 38)])
    cloud([(800, 828, 46), (872, 840, 36)])
    cloud([(448, 846, 46), (552, 850, 48), (500, 830, 40)])
    # floor drifts and a fluff trail wandering off
    cloud([(150, 918, 56), (232, 934, 46), (84, 940, 40)])
    cloud([(872, 922, 54), (790, 940, 44), (940, 942, 38)])
    tuft(330, 962, 30, 21)
    tuft(668, 966, 26, 22)
    tuft(512, 972, 22, 23)
    # floating tufts still settling from the blast
    for fx, fy, s, sd in ((196, 330, 30, 31), (828, 318, 34, 32),
                          (282, 196, 24, 33), (742, 188, 26, 34),
                          (120, 660, 26, 35), (906, 664, 28, 36),
                          (392, 96, 20, 37), (636, 88, 22, 38)):
        tuft(fx, fy, s, sd)
    # one cushion button, blown clean off, mid-air
    circle(700, 268, 17, INK)
    circle(700, 268, 12, SOFA_D)
    circle(696, 264, 4, SOFA_L)
    arc(668, 300, 34, 22, 3.6, 5.6, 7, INK)

    # torn cushion half hanging off the front-right of the seat:
    # plump top still on the seat, jagged ripped bottom, stuffing spilling
    hang = [(688, 788), (720, 758), (800, 752), (838, 786), (830, 866),
            (796, 918), (772, 872), (742, 930), (716, 876), (688, 912),
            (676, 838)]
    poly(hang, INK)
    cxm = sum(p[0] for p in hang) / len(hang)
    cym = sum(p[1] for p in hang) / len(hang)
    poly([(cxm + (x - cxm) * 0.91, cym + (y - cym) * 0.92) for x, y in hang],
         SOFA_L)
    arc(758, 812, 58, 40, 3.4, 6.0, 7, SOFA_D)         # cushion piping
    circle(758, 816, 9, SOFA_D)                        # surviving button
    cloud([(742, 904, 34), (792, 888, 28), (712, 932, 26)])
    # stitching along the burst seam of the hanging half
    path([(700, 806), (738, 858), (726, 912)], 6, INK)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    data = png_bytes(downsample())
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(data)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(data)


if __name__ == "__main__":
    main()
