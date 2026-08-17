#!/usr/bin/env python3
"""按 DSM 桌面图标规范导出：全透明底、去掉白边/底座、收缩杂边、四周留 8% 安全距。"""
import os
import struct
import zlib
from collections import deque

BASE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(BASE, "icons", "acmesh-source.png")
MASTER = os.path.join(BASE, "icons", "acmesh-master.png")
SPK = os.path.join(BASE, "spk-src")
UI = os.path.join(SPK, "target", "ui")
MASTER_SIZE = 512
MARGIN = 0.08
ERODE_PX = 2


def png_chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path, size, pixels):
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            raw += bytes(pixels[y * size + x])
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + png_chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(blob)


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path):
    data = open(path, "rb").read()
    off = 8
    idat = b""
    w = h = color = None
    while off < len(data):
        ln = struct.unpack(">I", data[off:off + 4])[0]
        typ = data[off + 4:off + 8]
        chunk = data[off + 8:off + 8 + ln]
        off += 12 + ln
        if typ == b"IHDR":
            w, h, _bit, color, _c, _f, _i = struct.unpack(">IIBBBBB", chunk)
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
    raw = zlib.decompress(idat)
    bpp = {2: 3, 6: 4}[color]
    stride = w * bpp
    prev = bytearray(stride)
    rows = []
    i = 0
    for _y in range(h):
        f = raw[i]
        i += 1
        cur = bytearray(raw[i:i + stride])
        i += stride
        if f == 1:
            for x in range(stride):
                left = cur[x - bpp] if x >= bpp else 0
                cur[x] = (cur[x] + left) & 255
        elif f == 2:
            for x in range(stride):
                cur[x] = (cur[x] + prev[x]) & 255
        elif f == 3:
            for x in range(stride):
                left = cur[x - bpp] if x >= bpp else 0
                cur[x] = (cur[x] + ((left + prev[x]) // 2)) & 255
        elif f == 4:
            for x in range(stride):
                left = cur[x - bpp] if x >= bpp else 0
                up = prev[x]
                ul = prev[x - bpp] if x >= bpp else 0
                cur[x] = (cur[x] + paeth(left, up, ul)) & 255
        elif f != 0:
            raise RuntimeError("png filter %s" % f)
        rows.append(cur)
        prev = cur
    px = []
    for y in range(h):
        row = rows[y]
        for x in range(w):
            if color == 6:
                px.append(tuple(row[x * 4:x * 4 + 4]))
            else:
                r, g, b = row[x * 3:x * 3 + 3]
                px.append((r, g, b, 255))
    return w, h, px


def is_outer_matte(p):
    r, g, b, a = p
    if a < 16:
        return True
    mx, mn = max(r, g, b), min(r, g, b)
    # 浅灰/白衬底与半透明杂边
    return mn >= 190 and (mx - mn) <= 36


def punch_matte(w, h, px):
    out = list(px)
    seen = bytearray(w * h)
    q = deque()

    def push(x, y):
        i = y * w + x
        if seen[i] or not is_outer_matte(out[i]):
            return
        seen[i] = 1
        q.append(i)

    for x in range(w):
        push(x, 0)
        push(x, h - 1)
    for y in range(h):
        push(0, y)
        push(w - 1, y)
    while q:
        i = q.popleft()
        out[i] = (0, 0, 0, 0)
        x, y = i % w, i // w
        if x:
            push(x - 1, y)
        if x + 1 < w:
            push(x + 1, y)
        if y:
            push(x, y - 1)
        if y + 1 < h:
            push(x, y + 1)
    return out


def is_dark_base(p):
    r, g, b, a = p
    if a < 16:
        return False
    mx, mn = max(r, g, b), min(r, g, b)
    luma = (r + g + b) / 3.0
    # 自带圆角深色底座 / 大投影：暗且不饱和，且不是绿色盾面
    return luma < 70 and (mx - mn) < 45 and g < 90


def punch_dark_base(w, h, px):
    out = list(px)
    seen = bytearray(w * h)
    q = deque()

    def push(x, y):
        i = y * w + x
        if seen[i]:
            return
        p = out[i]
        if p[3] < 16 or is_dark_base(p):
            seen[i] = 1
            q.append(i)

    for x in range(w):
        push(x, 0)
        push(x, h - 1)
    for y in range(h):
        push(0, y)
        push(w - 1, y)
    while q:
        i = q.popleft()
        if is_dark_base(out[i]) or out[i][3] < 16:
            out[i] = (0, 0, 0, 0)
        x, y = i % w, i // w
        if x:
            push(x - 1, y)
        if x + 1 < w:
            push(x + 1, y)
        if y:
            push(x, y - 1)
        if y + 1 < h:
            push(x, y + 1)
    return out


def punch_enclosed_matte(w, h, px):
    """抠掉锁梁内浅灰衬底，保留盾牌中心的白锁孔。"""
    out = list(px)
    seen = bytearray(w * h)

    def is_light(p):
        r, g, b, a = p
        return a > 16 and min(r, g, b) >= 200 and (max(r, g, b) - min(r, g, b)) <= 32

    def kind(p):
        r, g, b, a = p
        if a < 16:
            return "empty"
        if g > 140 and b > 100 and g - r > 30:
            return "teal"
        if g > r + 25 and g > 60:
            return "green"
        return "other"

    for i in range(w * h):
        if seen[i] or not is_light(out[i]):
            continue
        blob = []
        q = deque([i])
        seen[i] = 1
        teal = green = 0
        while q:
            j = q.popleft()
            blob.append(j)
            x, y = j % w, j // w
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                xx, yy = x + dx, y + dy
                if xx < 0 or yy < 0 or xx >= w or yy >= h:
                    continue
                k = yy * w + xx
                if is_light(out[k]):
                    if not seen[k]:
                        seen[k] = 1
                        q.append(k)
                else:
                    t = kind(out[k])
                    if t == "teal":
                        teal += 1
                    elif t == "green":
                        green += 1
        if teal >= green:
            for j in blob:
                out[j] = (0, 0, 0, 0)
    return out


def erode(w, h, px, radius):
    alpha = [p[3] for p in px]
    out = list(px)
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if alpha[i] == 0:
                continue
            drop = False
            for dy in range(-radius, radius + 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    drop = True
                    break
                for dx in range(-radius, radius + 1):
                    xx = x + dx
                    if xx < 0 or xx >= w or alpha[yy * w + xx] == 0:
                        drop = True
                        break
                if drop:
                    break
            if drop:
                out[i] = (0, 0, 0, 0)
    return out


def bbox(w, h, px, thresh=24):
    x0, y0, x1, y1 = w, h, 0, 0
    found = False
    for y in range(h):
        row = y * w
        for x in range(w):
            if px[row + x][3] > thresh:
                found = True
                if x < x0:
                    x0 = x
                if y < y0:
                    y0 = y
                if x > x1:
                    x1 = x
                if y > y1:
                    y1 = y
    if not found:
        raise RuntimeError("empty icon after punch")
    return x0, y0, x1, y1


def sample(px, src_w, src_h, fx, fy):
    if fx < 0 or fy < 0 or fx >= src_w or fy >= src_h:
        return (0, 0, 0, 0)
    x0 = int(fx)
    y0 = int(fy)
    x1 = min(x0 + 1, src_w - 1)
    y1 = min(y0 + 1, src_h - 1)
    tx, ty = fx - x0, fy - y0
    p00 = px[y0 * src_w + x0]
    p10 = px[y0 * src_w + x1]
    p01 = px[y1 * src_w + x0]
    p11 = px[y1 * src_w + x1]

    def lerp(a, b, t):
        return [a[i] * (1 - t) + b[i] * t for i in range(4)]

    top = lerp(p00, p10, tx)
    bot = lerp(p01, p11, tx)
    v = lerp(top, bot, ty)
    return tuple(int(max(0, min(255, c))) for c in v)


def fit_canvas(w, h, px, dst, margin):
    x0, y0, x1, y1 = bbox(w, h, px)
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    inner = int(dst * (1 - 2 * margin))
    scale = inner / float(max(bw, bh))
    dw, dh = max(1, int(round(bw * scale))), max(1, int(round(bh * scale)))
    ox = (dst - dw) // 2
    oy = (dst - dh) // 2
    canvas = [(0, 0, 0, 0)] * (dst * dst)
    for y in range(dh):
        sy = y0 + (y + 0.5) / scale
        for x in range(dw):
            sx = x0 + (x + 0.5) / scale
            canvas[(oy + y) * dst + (ox + x)] = sample(px, w, h, sx, sy)
    return canvas


def downsample(src_w, src_h, px, dst):
    scale = src_w / float(dst)
    out = []
    for y in range(dst):
        y0 = int(y * scale)
        y1 = max(y0 + 1, int((y + 1) * scale))
        for x in range(dst):
            x0 = int(x * scale)
            x1 = max(x0 + 1, int((x + 1) * scale))
            rs = gs = bs = as_ = 0
            n = 0
            for yy in range(y0, y1):
                row = yy * src_w
                for xx in range(x0, x1):
                    r, g, b, a = px[row + xx]
                    rs += r * a
                    gs += g * a
                    bs += b * a
                    as_ += a
                    n += 1
            if as_ == 0 or as_ // n < 40:
                out.append((0, 0, 0, 0))
            else:
                out.append((rs // as_, gs // as_, bs // as_, as_ // n))
    return out


if __name__ == "__main__":
    src = SOURCE if os.path.isfile(SOURCE) else MASTER
    if not os.path.isfile(src):
        raise SystemExit("missing source icon")
    w, h, px = read_png(src)
    px = punch_matte(w, h, px)
    px = punch_dark_base(w, h, px)
    px = punch_enclosed_matte(w, h, px)
    px = erode(w, h, px, ERODE_PX)
    master = fit_canvas(w, h, px, MASTER_SIZE, MARGIN)
    write_png(MASTER, MASTER_SIZE, master)
    print("master", MASTER, MASTER_SIZE)

    os.makedirs(UI, exist_ok=True)
    os.makedirs(os.path.join(UI, "images"), exist_ok=True)
    jobs = [
        (os.path.join(SPK, "PACKAGE_ICON.PNG"), 64),
        (os.path.join(SPK, "PACKAGE_ICON_256.PNG"), 256),
        (os.path.join(UI, "acmesh_512.png"), 512),
    ]
    for size in (16, 24, 32, 48, 64, 72, 256):
        jobs.append((os.path.join(UI, "acmesh_%s.png" % size), size))
    for path, size in jobs:
        write_png(path, size, downsample(MASTER_SIZE, MASTER_SIZE, master, size) if size != MASTER_SIZE else master)
        print("wrote", path, size)
    for size in (16, 24, 32, 48, 64, 72, 256, 512):
        srcp = os.path.join(UI, "acmesh_%s.png" % size)
        if os.path.isfile(srcp):
            open(os.path.join(UI, "images", "acmesh_%s.png" % size), "wb").write(open(srcp, "rb").read())
