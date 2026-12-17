#!/usr/bin/env python3
"""A tiny flour-dusted kitchen robot proudly hoisting a lopsided sourdough.

Pure Python stdlib: a small supersampled raster canvas, hand-drawn shapes,
and a zlib PNG encoder. Deterministic; writes a 1024x1024 entry.png.
"""
import math
import os
import random
import struct
import zlib
from pathlib import Path

OUT_W = OUT_H = 1024
SS = 2                      # supersample factor, box-downsampled at the end
W = OUT_W * SS
H = OUT_H * SS


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---- palette -------------------------------------------------------------
INK      = C("#27404a")   # soft dark-teal outline
WALL_TOP = C("#fff0d2")
WALL_BOT = C("#ffd9a8")
ARCH     = C("#fff8e8")
ARCH_RIM = C("#f6c177")
COUNTER  = C("#a85a2e")
COUNTER_D = C("#8a451f")
TEAL     = C("#25b2a4")
TEAL_D   = C("#17857c")
TEAL_L   = C("#7fe0d2")
CREAM    = C("#fff6e6")
FACE     = C("#21333f")
EYE      = C("#bff3ff")
PINK     = C("#ff9d9d")
RED      = C("#e84a4a")
RED_D    = C("#c23333")
LOAF     = C("#dd8f3e")
LOAF_L   = C("#f4b45e")
LOAF_XL  = C("#ffc978")
LOAF_D   = C("#9a5518")
CRUST    = C("#7a3f14")
SLASH    = C("#ffedc9")
FLOUR    = C("#ffffff")
GOLD     = C("#ffb703")
WOOD     = C("#c97e45")
SACK     = C("#f3e2c2")
SACK_D   = C("#d9bd8d")


class Canvas:
    """RGB raster; all public coordinates are in 1024-space."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _span(self, y, x0, x1, col, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0); x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 0.999:
            self.px[base:base + n * 3] = bytes(col) * n
        else:
            ia = 1.0 - alpha
            r, g, b = col
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i]     = int(px[i] * ia + r * alpha)
                px[i + 1] = int(px[i + 1] * ia + g * alpha)
                px[i + 2] = int(px[i + 2] * ia + b * alpha)

    def gradient(self, top, bot):
        for y in range(H):
            t = y / (H - 1)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self._span(y, 0, W - 1, col, 1.0)

    def rect(self, x0, y0, x1, y1, col, alpha=1.0):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(y, int(cx - dx), int(cx + dx), col, alpha)

    def circle(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, alpha)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=1.0):
        x0, y0, x1, y1, r = x0 * SS, y0 * SS, x1 * SS, y1 * SS, r * SS
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + r:
                dy = (y0 + r - y) / r
                inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
            elif y > y1 - r:
                dy = (y - (y1 - r)) / r
                inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
            else:
                inset = 0
            self._span(y, int(x0 + inset), int(x1 - inset), col, alpha)

    def poly(self, pts, col, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), col, alpha)

    def capsule(self, x0, y0, x1, y1, w, col, alpha=1.0):
        x0, y0, x1, y1, w = x0 * SS, y0 * SS, x1 * SS, y1 * SS, w * SS / 2
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy or 1.0
        for y in range(int(min(y0, y1) - w), int(max(y0, y1) + w) + 1):
            # x-extent of the capsule on this row, sampled finely
            lo = None; hi = None
            xa = int(min(x0, x1) - w); xb = int(max(x0, x1) + w)
            for x in range(xa, xb + 1):
                t = ((x - x0) * dx + (y - y0) * dy) / length2
                t = 0.0 if t < 0 else 1.0 if t > 1 else t
                ex = x0 + t * dx - x
                ey = y0 + t * dy - y
                if ex * ex + ey * ey <= w * w:
                    if lo is None:
                        lo = x
                    hi = x
            if lo is not None:
                self._span(y, lo, hi, col, alpha)

    def polyline(self, pts, w, col, alpha=1.0):
        for a, b in zip(pts, pts[1:]):
            self.capsule(a[0], a[1], b[0], b[1], w, col, alpha)
        for x, y in pts:
            self.circle(x, y, w / 2, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col, alpha=1.0):
        pts = []
        steps = max(8, int(abs(a1 - a0) / 6))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, w, col, alpha)

    def star(self, cx, cy, r, col, alpha=1.0):
        pts = []
        for i in range(8):
            ang = math.radians(i * 45 - 90)
            rad = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(pts, col, alpha)

    def heart(self, cx, cy, s, col, alpha=1.0):
        self.circle(cx - s * 0.42, cy - s * 0.25, s * 0.48, col, alpha)
        self.circle(cx + s * 0.42, cy - s * 0.25, s * 0.48, col, alpha)
        self.poly([(cx - s * 0.86, cy - s * 0.05), (cx + s * 0.86, cy - s * 0.05),
                   (cx, cy + s * 1.0)], col, alpha)


def speckle(cv, rng, cx, cy, rx, ry, count, rmin=2, rmax=6, alpha=0.9):
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        d = math.sqrt(rng.uniform(0, 1))
        x = cx + math.cos(a) * rx * d
        y = cy + math.sin(a) * ry * d
        cv.circle(x, y, rng.uniform(rmin, rmax), FLOUR, alpha * rng.uniform(0.5, 1.0))


def loaf(cv, grow, col, alpha=1.0):
    """The hilariously lopsided loaf: one huge bulge, one flat droopy end.
    `grow` inflates every lobe so the same shape can serve as its outline."""
    g = grow
    # flat, sad right-hand end, drooping well below the bulge
    cv.ellipse(736, 284, 132 + g, 44 + g, col, alpha)
    cv.ellipse(820, 306, 58 + g, 34 + g, col, alpha)
    # main body sweeping up to the left
    cv.ellipse(552, 246, 206 + g, 96 + g, col, alpha)
    # the enormous bulge, towering over the flat end
    cv.ellipse(348, 188, 172 + g, 152 + g, col, alpha)
    cv.ellipse(296, 138, 112 + g, 98 + g, col, alpha)


def draw():
    cv = Canvas()
    rng = random.Random(20261217)

    # ---- warm kitchen backdrop ------------------------------------------
    cv.gradient(WALL_TOP, WALL_BOT)
    # big soft arch = spotlight behind the hero
    cv.rrect(150, 60, 874, 900, 360, ARCH_RIM)
    cv.rrect(168, 78, 856, 900, 342, ARCH)
    # faint wall tiles outside the arch
    for ty in range(70, 820, 92):
        for tx in range(36, 1000, 92):
            if 150 < tx < 874 and ty < 880:
                continue
            cv.rrect(tx, ty, tx + 76, ty + 76, 12, C("#ffffff"), 0.20)
    # hanging bunting, top corners only (keeps the loaf clear)
    for sx, flip in ((28, 1), (996, -1)):
        pts = [(sx + flip * i * 34, 26 + 26 * math.sin(i / 4 * math.pi))
               for i in range(5)]
        cv.polyline(pts, 5, INK, 0.55)
        cols = [RED, TEAL, GOLD, PINK]
        for i in range(4):
            x, y = pts[i]
            cv.poly([(x, y), (x + flip * 34, pts[i + 1][1]),
                     (x + flip * 17, y + 40)], cols[i], 0.9)

    # ---- counter ---------------------------------------------------------
    cv.rect(0, 842, 1024, 1024, COUNTER)
    cv.rect(0, 842, 1024, 866, C("#c97e45"))
    for i in range(5):
        cv.rect(0, 896 + i * 30, 1024, 900 + i * 30, COUNTER_D, 0.5)
    # checked cloth under the robot
    cv.poly([(300, 846), (724, 846), (770, 946), (254, 946)], CREAM)
    for i in range(6):
        x = 300 + i * 72
        cv.poly([(x, 846), (x + 36, 846), (x + 42, 946), (x + 6, 946)], RED, 0.75)
    cv.poly([(254, 946), (770, 946), (762, 962), (262, 962)], RED_D)

    # ---- giant flour sack (left) — makes the robot read as tiny ---------
    cv.ellipse(512, 884, 300, 40, C("#7a3f14"), 0.28)      # hero shadow
    cv.poly([(96, 862), (108, 690), (150, 648), (238, 648), (272, 700),
             (282, 862)], SACK)
    cv.poly([(96, 862), (108, 690), (150, 648), (238, 648), (272, 700),
             (282, 862)], SACK_D, 0.0)
    cv.rrect(140, 626, 248, 668, 18, SACK_D)               # rolled top
    cv.ellipse(194, 632, 56, 20, FLOUR)                    # flour inside
    cv.rrect(140, 716, 248, 812, 14, C("#fffaf0"))         # label
    # wheat mark on the label
    cv.capsule(194, 800, 194, 736, 7, GOLD)
    for i, yy in enumerate((748, 766, 784)):
        cv.ellipse(176, yy, 16, 9, GOLD)
        cv.ellipse(212, yy, 16, 9, GOLD)
    speckle(cv, rng, 194, 862, 120, 16, 40, 2, 6, 0.95)    # spilt flour

    # ---- giant wooden spoon (right), leaning -----------------------------
    cv.capsule(902, 852, 848, 470, 34, WOOD)
    cv.capsule(902, 852, 848, 470, 34, INK, 0.0)
    cv.ellipse(842, 408, 62, 86, WOOD)
    cv.ellipse(842, 408, 44, 66, C("#a8622f"))
    cv.ellipse(830, 386, 20, 34, C("#e0a061"), 0.8)
    speckle(cv, rng, 842, 408, 34, 54, 26, 2, 5, 0.8)

    # ---- robot legs + red boots (knees bent under the effort) ------------
    cv.capsule(452, 800, 438, 862, 40, TEAL_D)
    cv.capsule(572, 800, 588, 862, 40, TEAL_D)
    for bx in (438, 588):
        cv.rrect(bx - 52, 848, bx + 58, 890, 20, INK)
        cv.rrect(bx - 46, 842, bx + 52, 884, 18, RED)
        cv.rrect(bx - 46, 842, bx + 52, 862, 18, RED_D)
        cv.ellipse(bx + 22, 856, 20, 8, FLOUR, 0.75)       # flour on boots

    # ---- arms raised high (drawn before head/loaf, hands after) ----------
    for sx, hx, hy, bend in ((392, 300, 330, 322), (632, 700, 322, 706)):
        cv.capsule(sx, 668, bend, 500, 52, INK)
        cv.capsule(sx, 668, bend, 500, 40, TEAL)
        cv.capsule(bend, 500, hx, hy, 52, INK)
        cv.capsule(bend, 500, hx, hy, 40, TEAL)
        cv.circle(sx, 668, 34, TEAL_D)                     # shoulder joint
        cv.circle(sx, 668, 15, GOLD)

    # ---- body -------------------------------------------------------------
    cv.rrect(368, 618, 656, 828, 92, INK)
    cv.rrect(378, 628, 646, 818, 84, TEAL)
    cv.ellipse(440, 676, 58, 96, TEAL_L, 0.55)             # sheen
    # apron
    cv.poly([(428, 648), (596, 648), (626, 818), (398, 818)], INK)
    cv.poly([(436, 656), (588, 656), (616, 810), (408, 810)], CREAM)
    cv.capsule(436, 656, 588, 656, 14, RED)
    cv.rrect(472, 736, 552, 800, 14, C("#ffe3c2"))         # pocket
    cv.capsule(472, 748, 552, 748, 8, RED, 0.8)
    cv.heart(512, 700, 26, RED)
    # flour handprint slapped on the apron
    hx, hy = 452, 712
    cv.ellipse(hx, hy, 22, 26, FLOUR, 0.92)
    for fx, fy in ((-24, -34), (-8, -42), (8, -42), (24, -32)):
        cv.capsule(hx + fx * 0.5, hy - 14, hx + fx, hy + fy, 11, FLOUR, 0.92)
    speckle(cv, rng, 512, 730, 120, 82, 70, 2, 6, 0.85)

    # ---- head -------------------------------------------------------------
    cv.circle(330, 520, 40, INK)                           # ear pods
    cv.circle(694, 520, 40, INK)
    cv.circle(330, 520, 30, TEAL)
    cv.circle(694, 520, 30, TEAL)
    cv.circle(330, 520, 13, GOLD)
    cv.circle(694, 520, 13, GOLD)
    cv.rrect(330, 392, 694, 648, 118, INK)
    cv.rrect(342, 404, 682, 636, 108, CREAM)
    cv.ellipse(420, 452, 70, 44, FLOUR, 0.9)               # flour patch
    # face screen
    cv.rrect(384, 448, 640, 612, 82, FACE)
    cv.ellipse(452, 482, 66, 26, C("#ffffff"), 0.14)       # screen gloss
    # huge eyes, gazing up at the loaf in triumph
    for ex in (462, 562):
        cv.ellipse(ex, 522, 40, 48, FLOUR)
        cv.ellipse(ex, 504, 26, 32, EYE)
        cv.ellipse(ex, 498, 15, 20, INK)
        cv.circle(ex - 8, 486, 8, FLOUR)
        cv.circle(ex + 9, 510, 4, FLOUR)
    # raised proud brows
    cv.arc(462, 486, 42, 30, 205, 320, 11, CREAM)
    cv.arc(562, 486, 42, 30, 220, 335, 11, CREAM)
    # open, delighted grin
    cv.poly([(472, 566), (552, 566), (540, 606), (484, 606)], C("#7a2e2e"))
    cv.ellipse(512, 598, 24, 11, PINK)
    cv.rrect(478, 562, 546, 578, 7, FLOUR)
    # rosy cheeks, one dusted white
    cv.ellipse(420, 566, 26, 16, PINK, 0.9)
    cv.ellipse(604, 566, 26, 16, PINK, 0.9)
    speckle(cv, rng, 604, 560, 26, 16, 16, 2, 5, 0.95)
    speckle(cv, rng, 512, 430, 150, 30, 46, 2, 6, 0.9)     # flour on head
    # ---- chef hat, squashed flat by the loaf's weight --------------------
    for hx, hy, hrx, hry in ((428, 384, 66, 38), (512, 370, 80, 42),
                             (596, 386, 62, 36)):
        cv.ellipse(hx, hy, hrx, hry, C("#c9d6dd"))          # puff outline
        cv.ellipse(hx, hy - 5, hrx - 6, hry - 6, FLOUR)
    cv.ellipse(512, 410, 130, 34, INK)
    cv.ellipse(512, 404, 124, 30, FLOUR)
    cv.ellipse(512, 416, 118, 20, C("#dfe9ee"), 0.8)       # hat band shade
    cv.arc(452, 396, 30, 18, 20, 160, 6, C("#c9d6dd"))     # squash creases
    cv.arc(572, 396, 30, 18, 20, 160, 6, C("#c9d6dd"))
    speckle(cv, rng, 512, 382, 110, 26, 30, 2, 5, 0.7)

    # ---- THE LOAF ----------------------------------------------------------
    loaf(cv, 13, CRUST)                                    # outline
    loaf(cv, 0, LOAF)
    # baked shading: darker base, glowing bulge
    cv.ellipse(520, 306, 250, 46, LOAF_D, 0.55)
    cv.ellipse(352, 196, 150, 124, LOAF_L, 0.85)
    cv.ellipse(318, 152, 96, 72, LOAF_XL, 0.9)
    cv.ellipse(742, 262, 112, 40, LOAF_L, 0.7)
    cv.ellipse(560, 226, 180, 78, LOAF_L, 0.45)
    # flour dusting across the crust
    speckle(cv, rng, 380, 150, 140, 70, 90, 2, 7, 0.75)
    speckle(cv, rng, 640, 232, 170, 52, 50, 2, 6, 0.6)
    # bold scoring slashes on the bulge
    for sx, sy in ((268, 128), (348, 112), (424, 140)):
        cv.capsule(sx - 34, sy + 30, sx + 38, sy - 26, 26, LOAF_D, 0.85)
        cv.capsule(sx - 34, sy + 26, sx + 38, sy - 30, 17, SLASH)
    # one brave little slash on the flat end
    cv.capsule(716, 286, 786, 252, 20, LOAF_D, 0.8)
    cv.capsule(716, 282, 786, 248, 12, SLASH)
    # steam curls rising off the warm crust
    for sx, sy in ((150, 150), (668, 196), (872, 238)):
        cv.arc(sx, sy, 15, 24, 90, 300, 8, FLOUR, 0.8)
        cv.arc(sx + 8, sy - 36, 11, 17, 90, 300, 7, FLOUR, 0.65)

    # ---- hands gripping the loaf from underneath -------------------------
    for hx, hy in ((300, 330), (700, 322)):
        cv.circle(hx, hy, 38, INK)
        cv.circle(hx, hy, 31, TEAL)
        for fx in (-20, 0, 20):                            # fingers over crust
            cv.capsule(hx + fx, hy - 8, hx + fx, hy - 40, 17, INK)
            cv.capsule(hx + fx, hy - 8, hx + fx, hy - 40, 12, TEAL_L)
        speckle(cv, rng, hx, hy, 26, 26, 18, 2, 5, 0.95)   # floury hands

    # ---- flour clouds + proud sparkles ------------------------------------
    for cx, cy, r in ((356, 866, 34), (404, 878, 26), (640, 870, 32),
                      (688, 882, 24), (238, 372, 26), (796, 210, 22)):
        cv.circle(cx, cy, r, FLOUR, 0.85)
        cv.circle(cx + r * 0.8, cy + 6, r * 0.7, FLOUR, 0.8)
        cv.circle(cx - r * 0.8, cy + 8, r * 0.65, FLOUR, 0.8)
    speckle(cv, rng, 512, 300, 430, 260, 130, 2, 5, 0.55)  # dust in the air
    for sx, sy, sr in ((176, 176, 30), (884, 330, 26), (852, 128, 20),
                       (140, 470, 18)):
        cv.star(sx, sy, sr, GOLD)
        cv.star(sx, sy, sr * 0.45, C("#ffe9a8"))
    cv.heart(862, 520, 20, PINK)
    cv.heart(158, 560, 16, PINK)

    return cv


def downsample(cv):
    out = bytearray(OUT_W * OUT_H * 3)
    px = cv.px
    for y in range(OUT_H):
        row0 = (2 * y) * W * 3
        row1 = row0 + W * 3
        obase = y * OUT_W * 3
        for x in range(OUT_W):
            i0 = row0 + x * 6
            i1 = row1 + x * 6
            o = obase + x * 3
            out[o]     = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3] + 2) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4] + 2) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5] + 2) >> 2
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = OUT_W * 3
    for y in range(OUT_H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT_W, OUT_H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def main():
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    write_png(out_dir / "entry.png", downsample(draw()))


if __name__ == "__main__":
    main()
