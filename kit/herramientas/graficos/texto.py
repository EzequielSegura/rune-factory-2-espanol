"""Escribe texto sobre un PNG con la fuente del propio juego (rf2Font.NFTR).

Uso:
    python texto.py <entrada.png> <salida.png> <fuente.NFTR> <y> <color RRGGBB> "texto" [--x X]

Sin --x el texto se centra horizontalmente. Útil para retocar pantallas (logos,
títulos) con la misma letra que usa el juego.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "traduccion"))
from nitro import png_read, png_write  # noqa: E402
from rf2text import Font  # noqa: E402


class GlyphFont(Font):
    """Font con acceso a los mapas de bits de los glifos (bloque CGLP, 1 bpp)."""

    def __init__(self, data):
        super().__init__(data)
        off = struct.unpack_from("<H", data, 0x0C)[0]
        while off + 8 <= len(data):
            tag = data[off:off + 4][::-1].decode("ascii")
            size = struct.unpack_from("<I", data, off + 4)[0]
            if tag == "CGLP":
                self.cw, self.ch, self.csize = data[off + 8], data[off + 9], struct.unpack_from("<H", data, off + 10)[0]
                self.bpp = data[off + 14]
                self.glyphs = data[off + 16:off + size]
            if size == 0:
                break
            off += size

    def glyph(self, ch):
        g = self.cmap.get(ord(ch))
        if g is None:
            return None
        raw = self.glyphs[g * self.csize:(g + 1) * self.csize]
        bits = int.from_bytes(raw, "big")
        total = self.csize * 8
        return [[(bits >> (total - 1 - (y * self.cw + x) * self.bpp)) & ((1 << self.bpp) - 1)
                 for x in range(self.cw)] for y in range(self.ch)]


def main():
    a = sys.argv[1:]
    if len(a) < 6:
        print(__doc__)
        sys.exit(2)
    src, dst, fontp, y0, color, text = a[:6]
    y0 = int(y0)
    rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    font = GlyphFont(open(fontp, "rb").read())
    w, h, rows = png_read(src)
    width = font.width(text)
    x0 = int(a[a.index("--x") + 1]) if "--x" in a else (w - width) // 2
    x = x0
    for ch in text:
        gl = font.glyph(ch)
        if gl:
            for gy, line in enumerate(gl):
                for gx, v in enumerate(line):
                    if v and 0 <= y0 + gy < h and 0 <= x + gx < w:
                        rows[y0 + gy][x + gx] = rgb
        g = font.cmap.get(ord(ch))
        x += font.advance[g] if g is not None else 10
    png_write(dst, w, h, [bytes(v for px in r for v in px) for r in rows])
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{dst}: «{text}» en x={x0}, y={y0} ({width} px de ancho)")


if __name__ == "__main__":
    main()
