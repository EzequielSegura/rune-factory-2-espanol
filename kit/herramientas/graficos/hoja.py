"""Dibuja los tiles de un gráfico como una hoja PNG (para localizar textos e iconos).

Uso:
    python hoja.py <fichero.NCGR|.bcg> <salida.png> [--ancho T] [--paleta fichero.NCLR|.bcl] [--pal N] [--zoom Z]

- NCGR: tiles del bloque CHAR.  BNCG (.bcg, formato propio del juego): varios bloques de
  tiles de sprites; cada bloque se dibuja por separado, uno debajo de otro.
- Sin --paleta se usa una escala de grises por índice de color (el texto se lee igual).
- --ancho: tiles por fila (4 u 8 suelen dejar legibles los sprites de 32/64 px).

Formato BNCG (cabecera de 0x20 bytes + una entrada de 0x20 por bloque):
    0x00 "BNCG"  0x04 inicio de los datos  0x08 número de bloques
    entrada: 0x00 -1  0x04 profundidad (3 = 4 bpp)  0x08 u16 16, u16 32
             0x10 tamaño  0x14 desplazamiento en el fichero  0x18 posición en VRAM
             0x1C número de tiles
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nitro import Nitro, bgr555_to_rgb, png_write  # noqa: E402


def read_tiles(path):
    """Devuelve [(nombre del bloque, bpp, [tiles de 64 índices])]."""
    d = open(path, "rb").read()
    blocks = []
    if d[:4] == b"RGCN":
        n = Nitro(d, b"RGCN", b"RAHC")
        bpp = 4 if n.u32(0x0C) == 3 else 8
        blocks.append(("CHAR", bpp, n.data[n.blk + 8 + n.u32(0x1C):][:n.u32(0x18)]))
    elif d[:4] == b"BNCG":
        count = struct.unpack_from("<I", d, 8)[0]
        for i in range(count):
            e = 0x20 + 0x20 * i
            depth, = struct.unpack_from("<I", d, e + 4)
            size, off, vram, ntiles = struct.unpack_from("<IIII", d, e + 0x10)
            blocks.append((f"bloque {i} (VRAM {vram:#x})", 4 if depth == 3 else 8, d[off:off + size]))
    else:
        raise ValueError("formato no reconocido")
    out = []
    for name, bpp, raw in blocks:
        ts = 8 * bpp
        tiles = []
        for t in range(len(raw) // ts):
            r = raw[t * ts:(t + 1) * ts]
            tiles.append([(r[i // 2] >> (4 * (i & 1))) & 15 for i in range(64)] if bpp == 4 else list(r))
        out.append((name, bpp, tiles))
    return out


def read_palette(path):
    d = open(path, "rb").read()
    if d[:4] == b"RLCN":
        n = Nitro(d, b"RLCN", b"TTLP")
        off, size = n.blk + 8 + n.u32(0x14), n.u32(0x10)
        d = d[off:off + size]
    return [bgr555_to_rgb(struct.unpack_from("<H", d, 2 * i)[0]) for i in range(len(d) // 2)]


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        sys.exit(2)
    src, dst = a[0], a[1]
    width = int(a[a.index("--ancho") + 1]) if "--ancho" in a else 16
    pal = read_palette(a[a.index("--paleta") + 1]) if "--paleta" in a else None
    paln = int(a[a.index("--pal") + 1]) if "--pal" in a else 0
    rows = []
    for name, bpp, tiles in read_tiles(src):
        ncol = 16 if bpp == 4 else 256
        h = (len(tiles) + width - 1) // width
        block = [[(255, 0, 255)] * (width * 8) for _ in range(h * 8)]
        for t, tile in enumerate(tiles):
            tx, ty = t % width, t // width
            for i, v in enumerate(tile):
                if pal and paln * ncol + v < len(pal):
                    c = pal[paln * ncol + v] if v else (40, 40, 40)
                else:
                    g = 255 - v * 255 // (ncol - 1)
                    c = (g, g, g)
                block[ty * 8 + i // 8][tx * 8 + i % 8] = c
        rows += block + [[(255, 0, 255)] * (width * 8)] * 4  # separador entre bloques
    zoom = int(a[a.index("--zoom") + 1]) if "--zoom" in a else 1
    rows = [[px for px in r for _ in range(zoom)] for r in rows for _ in range(zoom)]
    png_write(dst, width * 8 * zoom, len(rows), [bytes(v for px in r for v in px) for r in rows])
    print(f"{dst}: {width * 8}x{len(rows)}")


if __name__ == "__main__":
    main()
