#!/usr/bin/env python3
"""纯 Python 生成 Synology 套件图标（PACKAGE_ICON.PNG 64x64 / PACKAGE_ICON_256.PNG 256x256）。
不依赖 Pillow/外网，仅用 zlib + struct 手写 PNG。
设计：深蓝圆角方块 + 白色 “A” 字母 + 右下角绿色对勾徽章。
"""
import struct, zlib, os

def png_chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

def make_png(size, pixels):
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter: None
        for x in range(size):
            raw += bytes(pixels[y * size + x])
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8bit RGBA
    return (b"\x89PNG\r\n\x1a\n"
            + png_chunk(b"IHDR", ihdr)
            + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + png_chunk(b"IEND", b""))

def rounded_rect(px, size, x0, y0, x1, y1, r, color):
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    for y in range(y0, y1):
        for x in range(x0, x1):
            # 距离四角圆心的距离判断
            cx = min(max(x, x0 + r), x1 - r - 1)
            cy = min(max(y, y0 + r), y1 - r - 1)
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                px[y * size + x] = color
            elif (x0 + r <= x < x1 - r) or (y0 + r <= y < y1 - r):
                px[y * size + x] = color

def fill_rect(px, size, x0, y0, x1, y1, color):
    for y in range(max(0, y0), min(size, y1)):
        for x in range(max(0, x0), min(size, x1)):
            px[y * size + x] = color

def draw_line(px, size, x0, y0, x1, y1, thickness, color):
    """Bresenham 直线 + 方头厚度"""
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    dx = abs(x1 - x0); dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    t = max(1, int(round(thickness)))
    while True:
        fill_rect(px, size, x0 - t // 2, y0 - t // 2, x0 + (t - t // 2), y0 + (t - t // 2), color)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy; x0 += sx
        if e2 <= dx:
            err += dx; y0 += sy

def draw_check(px, size, cx, cy, arm, thickness, color):
    """绿色对勾（两个线段）"""
    draw_line(px, size, cx - arm, cy, cx - arm * 0.35, cy + arm * 0.9, thickness, color)
    draw_line(px, size, cx - arm * 0.35, cy + arm * 0.9, cx + arm, cy - arm * 0.7, thickness, color)

def draw(size):
    px = [(0, 0, 0, 0)] * (size * size)
    s = size
    bg = (21, 101, 192, 255)      # #1565C0
    bg2 = (13, 71, 161, 255)      # #0D47A1
    white = (255, 255, 255, 255)
    green = (67, 160, 71, 255)    # #43A047

    # 背景圆角方块（上下双色，近似渐变）
    m = int(0.03 * s)
    rounded_rect(px, size, m, m, s - m, s - m, int(0.16 * s), bg)
    rounded_rect(px, size, m, int(0.5 * s), s - m, s - m, int(0.16 * s), bg2)

    # 白色 “A”
    stroke = max(2, 0.075 * s)
    apex_y = 0.20 * s
    base_y = 0.78 * s
    draw_line(px, size, 0.30 * s, base_y, 0.50 * s, apex_y, stroke, white)   # 左斜
    draw_line(px, size, 0.50 * s, apex_y, 0.70 * s, base_y, stroke, white)   # 右斜
    draw_line(px, size, 0.38 * s, 0.52 * s, 0.62 * s, 0.52 * s, stroke, white)  # 横杠

    # 右下角绿色徽章 + 白色对勾
    if s >= 64:
        r = int(0.16 * s)
        bx, by = s - m - r - int(0.02 * s), s - m - r - int(0.02 * s)
        fill_rect(px, size, bx, by, bx + 2 * r, by + 2 * r, green)
        draw_check(px, size, bx + r, by + r, int(0.42 * r), max(2, 0.09 * s), white)

    return make_png(size, px)

if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    spkdir = os.path.join(base, "spk-src")
    uidir = os.path.join(spkdir, "target", "ui")
    os.makedirs(uidir, exist_ok=True)

    # 套件中心图标
    for name, size in (("PACKAGE_ICON.PNG", 64), ("PACKAGE_ICON_256.PNG", 256)):
        with open(os.path.join(spkdir, name), "wb") as f:
            f.write(draw(size))
        print("wrote", os.path.join(spkdir, name), size)

    # Web Station 服务图标（webservice resource: ui/acmesh_{0}.png）
    for size in (16, 24, 32, 48, 64, 72, 256):
        name = f"acmesh_{size}.png"
        with open(os.path.join(uidir, name), "wb") as f:
            f.write(draw(size))
        print("wrote", os.path.join(uidir, name), size)
