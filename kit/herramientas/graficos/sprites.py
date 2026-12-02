"""Sprites de Nintendo DS (NCGR + NCER): cada «celda» es un dibujo hecho de varias piezas
OAM. Permite verlas montadas y modificarlas píxel a píxel.

Uso:
    python sprites.py export <base> <salida.png> [--zoom Z]

Formato NCER (bloque CEBK):
    +0x08 u16 número de celdas, u16 tipo (1 = con caja envolvente de 8 bytes)
    +0x0C u32 desplazamiento de la tabla de celdas (desde +0x08)
    +0x10 u32 modo de mapeo (0..3 = 1D 32/64/128/256 KiB: el índice de tile va en unidades
          de 1, 2, 4 u 8 tiles de 4 bpp)
    celda: u16 piezas, u16 atributos, u32 desplazamiento de sus piezas (+ caja si tipo 1)
    pieza (OAM, 3 x u16): attr0 (y con signo de 8 bits, bit 13 = 8 bpp, bits 14-15 forma),
          attr1 (x con signo de 9 bits, bit 12/13 espejo H/V, bits 14-15 tamaño),
          attr2 (bits 0-9 tile, bits 12-15 paleta)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nitro import Nitro, png_write  # noqa: E402

# (forma, tamaño) -> (ancho, alto) en píxeles
OBJ_SIZES = {
    (0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8), (1, 1): (32, 8), (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64),
}


class Piece:
    def __init__(self, a0, a1, a2, shift):
        y = a0 & 0xFF
        self.y = y - 256 if y >= 128 else y
        x = a1 & 0x1FF
        self.x = x - 512 if x >= 256 else x
        self.bpp8 = bool(a0 & 0x2000)
        self.w, self.h = OBJ_SIZES[((a0 >> 14) & 3, (a1 >> 14) & 3)]
        self.hflip, self.vflip = bool(a1 & 0x1000), bool(a1 & 0x2000)
        self.tile = (a2 & 0x3FF) << shift  # en tiles de 4 bpp
        self.pal = a2 >> 12


class SpriteSet:
    """NCGR + NCER de un mismo nombre. Los tiles se guardan como índices de color."""

    def __init__(self, base):
        self.base = base
        self.ncgr = Nitro(open(base + ".NCGR", "rb").read(), b"RGCN", b"RAHC")
        n = self.ncgr
        self.bpp = 4 if n.u32(0x0C) == 3 else 8
        self.data_off = n.blk + 8 + n.u32(0x1C)
        self.data_size = n.u32(0x18)
        ncer = open(base + ".NCER", "rb").read()
        c = Nitro(ncer, b"RECN", b"KBEC")
        count, kind = c.u16(0x08), c.u16(0x0A)
        table = c.blk + 8 + c.u32(0x0C)
        shift = {0: 0, 1: 1, 2: 2, 3: 3}.get(c.u32(0x10), 0)
        entry = 16 if kind == 1 else 8
        oam_base = table + entry * count
        self.cells = []
        for i in range(count):
            npieces, _, off = struct.unpack_from("<HHI", ncer, table + entry * i)
            pieces = []
            for k in range(npieces):
                a0, a1, a2 = struct.unpack_from("<HHH", ncer, oam_base + off + 6 * k)
                pieces.append(Piece(a0, a1, a2, shift))
            self.cells.append(pieces)

    def ntiles(self):
        return self.data_size // (8 * self.bpp)

    def _pixel_addr(self, piece, px, py):
        """(desplazamiento del byte, nibble) del píxel (px, py) de la pieza."""
        sx = piece.w - 1 - px if piece.hflip else px
        sy = piece.h - 1 - py if piece.vflip else py
        tiles_w = piece.w // 8
        t = piece.tile + (sy // 8) * tiles_w * (2 if piece.bpp8 else 1) + (sx // 8) * (2 if piece.bpp8 else 1)
        if piece.bpp8:
            return self.data_off + t * 32 + (sy % 8) * 8 + (sx % 8), None
        return self.data_off + t * 32 + (sy % 8) * 4 + (sx % 8) // 2, (sx % 8) & 1

    def get(self, piece, px, py):
        off, nib = self._pixel_addr(piece, px, py)
        if off >= self.data_off + self.data_size:
            return None  # tile fuera de este fichero (se carga de otro)
        b = self.ncgr.data[off]
        return b if nib is None else (b >> (4 * nib)) & 15

    def put(self, piece, px, py, v):
        off, nib = self._pixel_addr(piece, px, py)
        if off >= self.data_off + self.data_size:
            return False
        if nib is None:
            self.ncgr.data[off] = v
        else:
            b = self.ncgr.data[off]
            self.ncgr.data[off] = (b & (0xF0 if nib == 0 else 0x0F)) | (v << (4 * nib))
        return True

    def bbox(self, cell):
        ps = self.cells[cell]
        if not ps:
            return (0, 0, 1, 1)  # celda vacía
        return (min(p.x for p in ps), min(p.y for p in ps),
                max(p.x + p.w for p in ps), max(p.y + p.h for p in ps))

    def render(self, cell):
        """Matriz de índices de la celda (None = transparente o fuera del fichero).
        Devuelve (x0, y0, matriz)."""
        x0, y0, x1, y1 = self.bbox(cell)
        img = [[None] * (x1 - x0) for _ in range(y1 - y0)]
        for p in reversed(self.cells[cell]):  # la primera pieza queda encima
            for py in range(p.h):
                for px in range(p.w):
                    v = self.get(p, px, py)
                    if v:
                        img[p.y + py - y0][p.x + px - x0] = v
        return x0, y0, img

    def write(self, cell, x, y, v):
        """Escribe el índice v en el píxel (x, y) de la celda (coordenadas de render)."""
        x0, y0, _, _ = self.bbox(cell)
        ok = False
        for p in self.cells[cell]:
            px, py = x + x0 - p.x, y + y0 - p.y
            if 0 <= px < p.w and 0 <= py < p.h:
                ok = self.put(p, px, py, v) or ok
        return ok

    def save(self, path=None):
        open(path or self.base + ".NCGR", "wb").write(self.ncgr.data)


def gray(v, bpp):
    if v is None:
        return (255, 0, 255)
    g = 255 - v * 255 // (15 if bpp == 4 else 255)
    return (g, g, g)


def export(base, out, zoom=1):
    s = SpriteSet(base)
    imgs = [s.render(i)[2] for i in range(len(s.cells))]
    w = max(len(im[0]) for im in imgs) + 4
    rows = []
    for im in imgs:
        for r in im:
            rows.append([gray(v, s.bpp) for v in r] + [(0, 0, 80)] * (w - len(r)))
        rows += [[(0, 0, 80)] * w] * 3
    rows = [[px for px in r for _ in range(zoom)] for r in rows for _ in range(zoom)]
    png_write(out, w * zoom, len(rows), [bytes(v for px in r for v in px) for r in rows])
    print(f"{out}: {len(imgs)} celdas, {s.ntiles()} tiles, {s.bpp} bpp")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "export":
        export(a[1], a[2], int(a[a.index("--zoom") + 1]) if "--zoom" in a else 1)
    else:
        print(__doc__)
        sys.exit(2)
