"""Diferencias de fondos: guarda solo los píxeles que cambiaste respecto al original.

Sirve para compartir imágenes modificadas sin distribuir las imágenes del juego: el
PNG de diferencias es transparente donde la imagen no cambió, y quien lo use lo combina
con el fondo de su propia ROM.

Uso:
    python difpng.py crear    <dir_desempaquetado> <imagen.png> <diferencias.png>
    python difpng.py componer <dir_desempaquetado> <diferencias.png> <imagen.png>

<dir_desempaquetado> es la salida de `rf2tool unpack` de la ROM original; el fondo se
busca por el nombre del PNG (files/res/obj/<nombre>.NCGR/.NCLR/.NSCR).
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nitro import load, png_read, png_write, render  # noqa: E402


def write_rgba(path, w, h, rows):
    raw = b"".join(b"\0" + bytes(v for px in r for v in px) for r in rows)

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


def read_rgba(path):
    """PNG RGBA o RGB de 8 bits sin entrelazar -> (ancho, alto, filas de (r, g, b, a))."""
    d = open(path, "rb").read()
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: no es un PNG")
    p, idat = 8, b""
    while p < len(d):
        n, tag = struct.unpack(">I4s", d[p:p + 8])
        data = d[p + 8:p + 8 + n]
        if tag == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data)
        elif tag == b"IDAT":
            idat += data
        p += 12 + n
    if depth != 8 or ctype not in (2, 6) or interlace:
        raise ValueError(f"{path}: se esperaba un PNG RGB/RGBA de 8 bits sin entrelazar")
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    prev = bytearray(stride)
    rows, q = [], 0
    for _ in range(h):
        f = raw[q]
        line = bytearray(raw[q + 1:q + 1 + stride])
        q += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[x * bpp:x * bpp + 3]) + ((line[x * bpp + 3],) if bpp == 4 else (255,))
                     for x in range(w)])
        prev = line
    return w, h, rows


def original(unpacked, name):
    return render(load(os.path.join(unpacked, "files", "res", "obj", name)))


def crear(unpacked, png, out):
    """Devuelve el número de píxeles distintos del original."""
    name = os.path.splitext(os.path.basename(png))[0]
    w, h, rows = png_read(png)
    orig = original(unpacked, name)
    if w != len(orig[0]) or h > len(orig):
        raise ValueError(f"{png}: mide {w}x{h}; el fondo original mide {len(orig[0])}x{len(orig)}")
    diff = [[px + (255,) if px != orig[y][x] else (0, 0, 0, 0) for x, px in enumerate(r)]
            for y, r in enumerate(rows)]
    write_rgba(out, w, h, diff)
    return sum(1 for r in diff for px in r if px[3])


def componer(unpacked, dif, out):
    name = os.path.splitext(os.path.basename(dif))[0]
    w, h, rows = read_rgba(dif)
    orig = original(unpacked, name)
    img = [[px[:3] if px[3] else orig[y][x] for x, px in enumerate(r)] for y, r in enumerate(rows)]
    png_write(out, w, h, [bytes(v for px in r for v in px) for r in img])


def main():
    if len(sys.argv) != 5 or sys.argv[1] not in ("crear", "componer"):
        print(__doc__)
        sys.exit(2)
    if sys.argv[1] == "crear":
        n = crear(*sys.argv[2:])
        print(f"{sys.argv[4]}: {n} píxeles cambiados")
    else:
        componer(*sys.argv[2:])
        print(f"{sys.argv[4]}: imagen completa")


if __name__ == "__main__":
    main()
