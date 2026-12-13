#!/usr/bin/env python3
"""The Cat Is Innocent.

One flat-shape picture, drawn with the standard library only:
a white cat sits in perfect, haloed serenity, eyes closed, chin up,
front paws placed neatly side by side. One of those paws is bright
red. Behind it, a trail of large red pawprints leads straight back
across the floor to a tipped-over can of red paint. The other paw
is spotless. No caption: the alibi and the evidence collide in a
single glance, even at thumbnail size.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# Palette: warm cream room, white cat, one loud red.
WALL = (156, 189, 181)
WALL_SHADE = (138, 171, 163)
FLOOR = (216, 180, 140)
FLOOR_LINE = (198, 162, 122)
RUG = (240, 216, 180)
RUG_EDGE = (222, 194, 152)
FUR = (253, 251, 246)
FUR_SHADE = (232, 228, 218)
PATCH = (96, 104, 118)
PATCH_DARK = (74, 82, 96)
INNER_EAR = (244, 183, 183)
NOSE = (232, 122, 140)
INK = (52, 50, 58)
WHISKER = (150, 148, 152)
HALO = (245, 190, 66)
HALO_LIGHT = (252, 214, 110)
RED = (216, 32, 39)
RED_DARK = (178, 22, 30)
RED_LIGHT = (238, 74, 74)
CAN_BODY = (188, 194, 200)
CAN_DARK = (140, 148, 156)
CAN_RIM = (226, 231, 235)
SHADOW = (196, 164, 126)

canvas = [bytearray(W * 3) for _ in range(H)]


def blend(x, y, color, alpha):
    """Alpha-blend one pixel; alpha is clamped to 0..1."""
    if alpha <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    # Quantize coverage to eighths: edges stay smooth, but the
    # palette stays small enough for the PNG to compress well.
    alpha = round(alpha * 8) / 8.0
    if alpha <= 0.0:
        return
    row = canvas[y]
    i = x * 3
    inv = 1.0 - alpha
    row[i] = int(color[0] * alpha + row[i] * inv)
    row[i + 1] = int(color[1] * alpha + row[i + 1] * inv)
    row[i + 2] = int(color[2] * alpha + row[i + 2] * inv)


def fill_rect(x0, y0, x1, y1, color):
    """Fill an axis-aligned rectangle, clipped to the canvas."""
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(W, int(x1))
    y1 = min(H, int(y1))
    seg = bytes(color) * max(0, x1 - x0)
    for y in range(y0, y1):
        canvas[y][x0 * 3:x1 * 3] = seg


def ellipse(cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
    """Filled ellipse with a one-pixel anti-aliased edge.

    Coverage comes from a signed-distance approximation, so edges
    stay smooth without supersampling the whole frame.
    """
    cos_r = math.cos(rot)
    sin_r = math.sin(rot)
    reach = max(rx, ry) + 2
    x_lo = max(0, int(cx - reach))
    x_hi = min(W - 1, int(cx + reach))
    y_lo = max(0, int(cy - reach))
    y_hi = min(H - 1, int(cy + reach))
    small = min(rx, ry)
    for y in range(y_lo, y_hi + 1):
        dy = y + 0.5 - cy
        for x in range(x_lo, x_hi + 1):
            dx = x + 0.5 - cx
            u = (dx * cos_r + dy * sin_r) / rx
            v = (-dx * sin_r + dy * cos_r) / ry
            d = math.sqrt(u * u + v * v)
            cover = 0.5 + (1.0 - d) * small
            if cover > 0.0:
                blend(x, y, color, alpha * min(1.0, cover))


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, 0.0, alpha)


def capsule(x1, y1, x2, y2, width, color, alpha=1.0):
    """Thick round-capped line segment (legs, whiskers, strokes)."""
    r = width / 2.0
    x_lo = max(0, int(min(x1, x2) - r - 2))
    x_hi = min(W - 1, int(max(x1, x2) + r + 2))
    y_lo = max(0, int(min(y1, y2) - r - 2))
    y_hi = min(H - 1, int(max(y1, y2) + r + 2))
    vx = x2 - x1
    vy = y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    for y in range(y_lo, y_hi + 1):
        for x in range(x_lo, x_hi + 1):
            px = x + 0.5 - x1
            py = y + 0.5 - y1
            t = (px * vx + py * vy) / length2
            t = max(0.0, min(1.0, t))
            dx = px - t * vx
            dy = py - t * vy
            dist = math.sqrt(dx * dx + dy * dy)
            cover = r + 0.5 - dist
            if cover > 0.0:
                blend(x, y, color, alpha * min(1.0, cover))


def polygon(points, color, alpha=1.0):
    """Filled polygon; edge pixels get coverage from edge distance."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x_lo = max(0, int(min(xs)) - 2)
    x_hi = min(W - 1, int(max(xs)) + 2)
    y_lo = max(0, int(min(ys)) - 2)
    y_hi = min(H - 1, int(max(ys)) + 2)
    n = len(points)
    for y in range(y_lo, y_hi + 1):
        for x in range(x_lo, x_hi + 1):
            px = x + 0.5
            py = y + 0.5
            inside = False
            nearest = 1e9
            for i in range(n):
                ax, ay = points[i]
                bx, by = points[(i + 1) % n]
                if (ay > py) != (by > py):
                    cross_x = ax + (py - ay) * (bx - ax) / (by - ay)
                    if px < cross_x:
                        inside = not inside
                vx = bx - ax
                vy = by - ay
                seg2 = vx * vx + vy * vy or 1.0
                t = ((px - ax) * vx + (py - ay) * vy) / seg2
                t = max(0.0, min(1.0, t))
                dx = px - (ax + t * vx)
                dy = py - (ay + t * vy)
                dist = math.sqrt(dx * dx + dy * dy)
                if dist < nearest:
                    nearest = dist
            if inside:
                blend(x, y, color, alpha * min(1.0, 0.5 + nearest))
            elif nearest < 0.5:
                blend(x, y, color, alpha * (0.5 - nearest))


def arc(cx, cy, rx, ry, start, end, width, color, alpha=1.0):
    """Elliptical arc stroke, drawn as short capsules."""
    steps = max(8, int(abs(end - start) * max(rx, ry) / 2.5))
    prev = None
    for i in range(steps + 1):
        ang = start + (end - start) * i / steps
        point = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
        if prev is not None:
            capsule(prev[0], prev[1], point[0], point[1],
                    width, color, alpha)
        prev = point


def rounded_rect(cx, cy, hw, hh, radius, color, rot=0.0, alpha=1.0):
    """Rotated rounded rectangle via a signed distance field."""
    cos_r = math.cos(rot)
    sin_r = math.sin(rot)
    reach = math.hypot(hw, hh) + 2
    x_lo = max(0, int(cx - reach))
    x_hi = min(W - 1, int(cx + reach))
    y_lo = max(0, int(cy - reach))
    y_hi = min(H - 1, int(cy + reach))
    for y in range(y_lo, y_hi + 1):
        dy = y + 0.5 - cy
        for x in range(x_lo, x_hi + 1):
            dx = x + 0.5 - cx
            u = abs(dx * cos_r + dy * sin_r) - (hw - radius)
            v = abs(-dx * sin_r + dy * cos_r) - (hh - radius)
            outside = math.hypot(max(u, 0.0), max(v, 0.0))
            dist = outside + min(max(u, v), 0.0) - radius
            cover = 0.5 - dist
            if cover > 0.0:
                blend(x, y, color, alpha * min(1.0, cover))


def pawprint(cx, cy, scale, heading):
    """One big red pawprint; toes point along the heading."""
    cos_h = math.cos(heading)
    sin_h = math.sin(heading)

    def place(u, v):
        return (cx + (u * cos_h - v * sin_h) * scale,
                cy + (u * sin_h + v * cos_h) * scale)

    pad_x, pad_y = place(-6, 0)
    ellipse(pad_x, pad_y, 30 * scale, 26 * scale, RED, heading)
    toe_offsets = [(-26, 26), (-9, 38), (9, 38), (26, 26)]
    for side, ahead in toe_offsets:
        toe_x, toe_y = place(ahead, side)
        ellipse(toe_x, toe_y, 14 * scale, 17 * scale, RED, heading)


def sparkle(cx, cy, size, color):
    """Small four-point star, for the halo's saintly glow."""
    points = []
    for i in range(8):
        ang = i * math.pi / 4
        reach = size if i % 2 == 0 else size * 0.32
        points.append((cx + reach * math.cos(ang),
                       cy + reach * math.sin(ang)))
    polygon(points, color)


def draw_room():
    fill_rect(0, 0, W, H, WALL)
    fill_rect(0, 756, W, H, FLOOR)
    fill_rect(0, 740, W, 758, WALL_SHADE)
    for i, y in enumerate((812, 872, 938)):
        fill_rect(0, y, W, y + 4, FLOOR_LINE)
    ellipse(590, 908, 372, 100, RUG_EDGE)
    ellipse(590, 904, 356, 92, RUG)
    ellipse(600, 936, 300, 48, SHADOW, alpha=0.45)
    ellipse(175, 922, 130, 30, SHADOW, alpha=0.4)


def draw_evidence():
    """Tipped paint can, its puddle, and the trail to the paw."""
    # Paint spilling out and pooling on the floor.
    ellipse(238, 914, 72, 26, RED)
    ellipse(198, 926, 56, 20, RED_DARK, alpha=0.85)
    ellipse(282, 902, 36, 14, RED_LIGHT, alpha=0.8)
    for x, y, r in ((150, 952, 8), (112, 900, 6), (262, 956, 6)):
        circle(x, y, r, RED)
    # The can itself, on its side, mouth toward the trail.
    arc(150, 798, 84, 56, math.pi, 2 * math.pi, 8, CAN_DARK)
    rounded_rect(150, 842, 96, 76, 18, CAN_BODY, rot=0.10)
    rounded_rect(126, 845, 48, 76, 14, FUR, rot=0.10)
    rounded_rect(126, 845, 48, 30, 10, RED, rot=0.10)
    ellipse(244, 852, 25, 71, CAN_RIM, rot=0.10)
    ellipse(246, 852, 17, 58, RED_DARK, rot=0.10)
    ellipse(248, 870, 12, 36, RED, rot=0.10)
    capsule(70, 786, 62, 902, 9, CAN_DARK, alpha=0.55)


def draw_trail():
    """Foreground pawprints: puddle to guilty paw, nothing hidden.

    Drawn after the cat so the prints sit on the floor in front of
    its haunch, alternating left-right like real steps, and stop
    one stride short of the red paw they incriminate.
    """
    pawprint(322, 940, 1.15, -0.70)
    pawprint(412, 978, 1.05, -0.70)


def draw_halo():
    """A slightly tilted halo: innocence, overdone."""
    cx, cy = 600, 92
    tilt = -0.13
    prev = None
    first = None
    for i in range(65):
        ang = 2 * math.pi * i / 64
        u = 118 * math.cos(ang)
        v = 31 * math.sin(ang)
        point = (cx + u * math.cos(tilt) - v * math.sin(tilt),
                 cy + u * math.sin(tilt) + v * math.cos(tilt))
        if first is None:
            first = point
        if prev is not None:
            capsule(prev[0], prev[1], point[0], point[1], 21, HALO)
        prev = point
    arc(cx - 30, cy - 8, 62, 17, math.pi * 1.05, math.pi * 1.75,
        8, HALO_LIGHT)
    sparkle(415, 78, 26, HALO_LIGHT)
    sparkle(798, 58, 20, HALO_LIGHT)
    sparkle(762, 150, 14, HALO_LIGHT)


def draw_cat():
    cx = 600
    # Tail curled around the right side, tip resting in front.
    arc(cx + 40, 800, 285, 150, -0.55, 1.15, 62, FUR)
    arc(cx + 40, 800, 285, 150, -0.55, 1.15, 62, FUR_SHADE,
        alpha=0.35)
    # Haunches and the upright, pear-shaped body.
    ellipse(428, 822, 112, 132, FUR)
    ellipse(772, 822, 112, 132, FUR)
    ellipse(cx, 688, 238, 268, FUR)
    ellipse(cx, 742, 152, 196, FUR_SHADE, alpha=0.5)
    ellipse(cx, 712, 128, 172, FUR)
    # Front legs placed neatly together, like a statue.
    capsule(512, 716, 494, 902, 104, FUR_SHADE)
    capsule(688, 716, 706, 902, 104, FUR_SHADE)
    capsule(512, 716, 494, 902, 88, FUR)
    capsule(688, 716, 706, 902, 88, FUR)
    # The guilty paw: paint climbed the ankle and stayed.
    rounded_rect(492, 906, 43, 28, 12, RED)
    ellipse(488, 922, 62, 36, RED)
    for dx in (-24, 0, 24):
        capsule(488 + dx, 896, 488 + dx, 922, 6, RED_DARK,
                alpha=0.65)
    # The innocent paw: spotless, toes primly lined.
    ellipse(712, 920, 60, 38, FUR)
    for dx in (-24, 0, 24):
        capsule(712 + dx, 898, 712 + dx, 924, 6, INK, alpha=0.32)
    # Ears: one white, one grey patch, both pricked and blameless.
    polygon([(448, 312), (468, 118), (592, 222)], FUR)
    polygon([(752, 312), (732, 118), (608, 222)], PATCH)
    polygon([(484, 252), (494, 162), (556, 218)], INNER_EAR)
    polygon([(716, 252), (706, 162), (644, 218)], INNER_EAR)
    # Head, chin up.
    circle(cx, 368, 206, FUR)
    for dx in (-52, 0, 52):
        capsule(cx + dx, 196, cx + dx * 1.15, 244, 13, PATCH,
                alpha=0.4)
    # Serene closed eyes and raised, saintly brows.
    arc(512, 372, 44, 32, math.pi * 0.12, math.pi * 0.88, 12, INK)
    arc(688, 372, 44, 32, math.pi * 0.12, math.pi * 0.88, 12, INK)
    arc(512, 322, 40, 24, math.pi * 1.15, math.pi * 1.85, 8, INK,
        alpha=0.45)
    arc(688, 322, 40, 24, math.pi * 1.15, math.pi * 1.85, 8, INK,
        alpha=0.45)
    # Nose and the tiniest, most satisfied mouth.
    polygon([(580, 428), (620, 428), (600, 452)], NOSE)
    arc(584, 452, 17, 13, 0.0, math.pi, 7, INK)
    arc(616, 452, 17, 13, 0.0, math.pi, 7, INK)
    # Blush and whiskers.
    ellipse(458, 462, 36, 19, INNER_EAR, alpha=0.5)
    ellipse(742, 462, 36, 19, INNER_EAR, alpha=0.5)
    for side in (-1, 1):
        for i, lift in enumerate((-26, 0, 26)):
            capsule(cx + side * 92, 448 + lift * 0.5,
                    cx + side * 238, 438 + lift * 1.5,
                    5, WHISKER, alpha=0.85)


def draw():
    draw_room()
    draw_evidence()
    draw_halo()
    draw_cat()
    draw_trail()


def chunk(tag, payload):
    """One PNG chunk with its CRC."""
    return (struct.pack(">I", len(payload)) + tag + payload
            + struct.pack(">I", zlib.crc32(tag + payload)
                          & 0xFFFFFFFF))


def filtered_rows():
    """Pick the cheapest PNG filter per row to keep bytes small."""
    out = bytearray()
    prev = bytes(W * 3)
    for row in canvas:
        raw = bytes(row)
        candidates = []
        candidates.append((0, raw))
        sub = bytearray(len(raw))
        for i, value in enumerate(raw):
            left = raw[i - 3] if i >= 3 else 0
            sub[i] = (value - left) & 0xFF
        candidates.append((1, bytes(sub)))
        up = bytes((value - prev[i]) & 0xFF
                   for i, value in enumerate(raw))
        candidates.append((2, up))
        best = min(candidates,
                   key=lambda item: sum(
                       byte if byte < 128 else 256 - byte
                       for byte in item[1]))
        out.append(best[0])
        out.extend(best[1])
        prev = raw
    return bytes(out)


def write_png(path):
    header = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(filtered_rows(), 9))
            + chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(data)
    return len(data)


def main():
    draw()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
    except OSError:
        path = "entry.png"
    size = write_png(path)
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
