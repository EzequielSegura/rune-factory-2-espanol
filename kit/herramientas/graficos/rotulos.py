"""Traducción de rótulos dibujados como imagen (menús, botones, cabeceras).

Trabaja en «espacio de índices»: lee los píxeles como índices de paleta, así no hace falta
saber los colores reales. Para cada gráfico:

1. Localiza las palabras inglesas (grupos de píxeles de texto separados por columnas
   vacías) y, sabiendo qué palabra es cada una, recorta sus letras: así se obtiene la
   fuente propia de ese gráfico («cosecha» de glifos).
2. Borra la palabra inglesa y escribe la española con esas mismas letras; las que no
   aparecen en ningún original se toman de la fuente de reserva (FALLBACK, dibujada a
   mano en el mismo estilo) o se construyen (Ñ = N con virgulilla, vocales con tilde).

Lienzos admitidos:
- BG: NCGR + NSCR (+ NCLR opcional). Los tiles compartidos por varias posiciones se
  duplican antes de modificarlos (copia al escribir).
- Celda de sprite: NCGR + NCER (ver sprites.py).
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nitro import load, write_nitro  # noqa: E402
from sprites import SpriteSet  # noqa: E402


# ------------------------------------------------------------------------------ lienzos


class BGCanvas:
    def __init__(self, base, map_base=None):
        self.base = base
        self.map_base = map_base or base
        self.g = load(base, self.map_base)
        self.tiles = [list(t) for t in self.g["tiles"]]
        self.entries = list(self.g["entries"])
        self.w, self.h = self.g["width"], self.g["height"]
        self.tw = self.w // 8
        self.refs = {}
        for e in self.entries:
            self.refs[e & 0x3FF] = self.refs.get(e & 0x3FF, 0) + 1
        self.dirty = False

    def _loc(self, x, y):
        i = (y // 8) * self.tw + x // 8
        e = self.entries[i]
        sx, sy = x % 8, y % 8
        if e & 0x400:
            sx = 7 - sx
        if e & 0x800:
            sy = 7 - sy
        return i, e, sy * 8 + sx

    def get(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return None
        i, e, k = self._loc(x, y)
        t = e & 0x3FF
        return self.tiles[t][k] if t < len(self.tiles) else None

    def put(self, x, y, v):
        i, e, k = self._loc(x, y)
        t = e & 0x3FF
        if self.tiles[t][k] == v:
            return
        if self.refs.get(t, 0) > 1:  # tile compartido: copia propia para esta posición
            self.refs[t] -= 1
            self.tiles.append(list(self.tiles[t]))
            t = len(self.tiles) - 1
            self.refs[t] = 1
            self.entries[i] = (e & 0xFC00) | t
        self.tiles[t][k] = v
        self.dirty = True

    def save(self):
        g = self.g
        bpp = g["bpp"]
        if bpp == 4:
            tdata = b"".join(bytes(t[i] | (t[i + 1] << 4) for i in range(0, 64, 2)) for t in self.tiles)
        else:
            tdata = b"".join(bytes(t) for t in self.tiles)
        ncgr = g["ncgr"]
        hdr = bytearray(ncgr.data[ncgr.blk:ncgr.blk + 8 + ncgr.u32(0x1C)])
        if len(self.tiles) != len(g["tiles"]):
            struct.pack_into("<HH", hdr, 0x08, (len(self.tiles) + 31) // 32, 32)
        struct.pack_into("<I", hdr, 0x18, len(tdata))
        write_nitro(self.base + ".NCGR", ncgr, bytes(hdr) + tdata)
        nscr = g["nscr"]
        m = bytearray(nscr.data[nscr.blk + 0x14:nscr.blk + 0x14 + nscr.u32(0x10)])
        for i, e in enumerate(self.entries):
            struct.pack_into("<H", m, 2 * i, e)
        write_nitro(self.map_base + ".NSCR", nscr, bytes(nscr.data[nscr.blk:nscr.blk + 0x14]) + bytes(m))
        return len(self.tiles) - len(g["tiles"])


class CellCanvas:
    def __init__(self, sprites, cell):
        self.s = sprites
        self.cell = cell
        x0, y0, x1, y1 = sprites.bbox(cell)
        self.w, self.h = x1 - x0, y1 - y0
        self.img = sprites.render(cell)[2]

    def get(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return None
        return self.img[y][x] or 0

    def put(self, x, y, v):
        if self.s.write(self.cell, x, y, v):
            self.img[y][x] = v


class SheetCanvas:
    """Tiles de un bloque vistos como una hoja de `width` tiles de ancho (para gráficos
    sin descripción de sprites: BNCG .bcg o NCGR sueltos). Si el ancho coincide con el de
    los sprites, cada palabra se ve entera y se puede reescribir en su sitio."""

    def __init__(self, path, block, width):
        self.path = path
        self.data = bytearray(open(path, "rb").read())
        if self.data[:4] == b"BNCG":
            e = 0x20 + 0x20 * block
            depth, = struct.unpack_from("<I", self.data, e + 4)
            size, off = struct.unpack_from("<II", self.data, e + 0x10)
        else:
            from nitro import Nitro
            n = Nitro(bytes(self.data), b"RGCN", b"RAHC")
            depth, size, off = n.u32(0x0C), n.u32(0x18), n.blk + 8 + n.u32(0x1C)
        self.bpp = 4 if depth == 3 else 8
        self.off, self.size = off, size
        self.tw = width
        self.ntiles = size // (8 * self.bpp)
        self.w, self.h = width * 8, ((self.ntiles + width - 1) // width) * 8

    def _addr(self, x, y):
        t = (y // 8) * self.tw + x // 8
        if not (0 <= x < self.w and 0 <= y < self.h) or t >= self.ntiles:
            return None, None
        if self.bpp == 8:
            return self.off + t * 64 + (y % 8) * 8 + x % 8, None
        return self.off + t * 32 + (y % 8) * 4 + (x % 8) // 2, x & 1

    def get(self, x, y):
        a, nib = self._addr(x, y)
        if a is None:
            return None
        b = self.data[a]
        return b if nib is None else (b >> (4 * nib)) & 15

    def put(self, x, y, v):
        a, nib = self._addr(x, y)
        if a is None:
            return
        if nib is None:
            self.data[a] = v
        else:
            self.data[a] = (self.data[a] & (0xF0 if nib == 0 else 0x0F)) | (v << (4 * nib))

    def save(self):
        open(self.path, "wb").write(self.data)
        return 0


class OamCanvas:
    """Imagen compuesta por sprites de un .bcg con su disposición en pantalla (tomada de
    la memoria OAM de un savestate, porque la define el código del juego).
    pieces: [(x, y, ancho, alto, tile)], tile en unidades de `unit` tiles de 4 bpp
    contadas desde el inicio de la VRAM de sprites; los bloques del .bcg dicen dónde
    se cargan. `shift`: unidades a sumar (para aplicar lo mismo a otra copia del dibujo)."""

    def __init__(self, path, pieces, unit=4, shift=0, data=None):
        self.path = path
        self.data = data if data is not None else bytearray(open(path, "rb").read())
        count = struct.unpack_from("<I", self.data, 8)[0]
        self.blocks = []
        for i in range(count):
            e = 0x20 + 0x20 * i
            size, off, vram = struct.unpack_from("<III", self.data, e + 0x10)
            self.blocks.append((vram, size, off))
        self.pieces = [(x, y, w, h, (t + shift) * unit * 32) for x, y, w, h, t in pieces]
        self.x0 = min(p[0] for p in self.pieces)
        self.y0 = min(p[1] for p in self.pieces)
        self.w = max(p[0] + p[2] for p in self.pieces) - self.x0
        self.h = max(p[1] + p[3] for p in self.pieces) - self.y0

    def _addr(self, x, y):
        sx, sy = x + self.x0, y + self.y0
        for px, py, w, h, vram in self.pieces:
            if px <= sx < px + w and py <= sy < py + h:
                lx, ly = sx - px, sy - py
                t = (ly // 8) * (w // 8) + lx // 8
                v = vram + t * 32 + (ly % 8) * 4 + (lx % 8) // 2
                for bv, size, off in self.blocks:
                    if bv <= v < bv + size:
                        return off + v - bv, lx & 1
                return None, None
        return None, None

    def get(self, x, y):
        a, nib = self._addr(x, y)
        return None if a is None else (self.data[a] >> (4 * nib)) & 15

    def put(self, x, y, v):
        a, nib = self._addr(x, y)
        if a is not None:
            self.data[a] = (self.data[a] & (0xF0 if nib == 0 else 0x0F)) | (v << (4 * nib))

    def save(self):
        open(self.path, "wb").write(self.data)
        return 0


# ------------------------------------------------------------------------------ palabras


def text_mask(cv, box, text_idx):
    x0, y0, x1, y1 = box
    return [[cv.get(x, y) in text_idx for x in range(x0, x1)] for y in range(y0, y1)]


def segments(flags, min_gap=1):
    """Tramos consecutivos de True separados por al menos min_gap False."""
    out, s, gap = [], None, 0
    for i, f in enumerate(list(flags) + [False] * (min_gap + 1)):
        if f:
            if s is None:
                s = i
            e, gap = i, 0
        elif s is not None:
            gap += 1
            if gap >= min_gap:
                out.append((s, e + 1))
                s = None
    return out


def find_lines(cv, box, text_idx):
    """Líneas de texto (filas con píxeles de texto) dentro de box."""
    m = text_mask(cv, box, text_idx)
    rows = [any(r) for r in m]
    return [(box[0], box[1] + a, box[2], box[1] + b) for a, b in segments(rows)]


def word_box(cv, box, text_idx):
    """Caja ajustada de los píxeles de texto dentro de box (o None)."""
    m = text_mask(cv, box, text_idx)
    ys = [y for y, r in enumerate(m) if any(r)]
    if not ys:
        return None
    xs = [x for x in range(len(m[0])) if any(m[y][x] for y in ys)]
    return (box[0] + xs[0], box[1] + ys[0], box[0] + xs[-1] + 1, box[1] + ys[-1] + 1)


# ------------------------------------------------------------------------------ fuentes

# Alfabeto de reserva (solo el «núcleo» de cada letra, 5x9, trazo de 1 píxel) en el
# mismo diseño que los rótulos del juego. Se usa para letras que no aparecen en ninguna
# palabra inglesa del gráfico. «#» = píxel de la letra.
FALLBACK_5x9 = {
    "A": [".###.", "#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "#...#", "####.", "#...#", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "#....", "####.", "#....", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "#....", "####.", "#....", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#....", "#.###", "#...#", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#", "#...#"],
    "I": ["#", "#", "#", "#", "#", "#", "#", "#", "#"],
    "J": ["....#", "....#", "....#", "....#", "....#", "....#", "#...#", "#...#", ".###."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "##...", "#.#..", "#..#.", "#...#", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "##..#", "#.#.#", "#.#.#", "#..##", "#..##", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "#...#", "####.", "#....", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "#...#", "####.", "#..#.", "#...#", "#...#", "#...#"],
    "S": [".###.", "#...#", "#....", "#....", ".###.", "....#", "....#", "#...#", ".###."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", ".#.#.", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", ".#.#.", "..#..", ".#.#.", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", ".#.#.", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#....", "#####"],
    ".": [".", ".", ".", ".", ".", ".", ".", ".", "#"],
    "-": ["...", "...", "...", "...", "###", "...", "...", "...", "..."],
}


def scale_rows(rows, height):
    """Adapta un glifo de reserva a otra altura de núcleo repitiendo o quitando filas
    centrales (las letras de los rótulos son de trazo uniforme)."""
    rows = list(rows)
    while len(rows) > height:
        del rows[len(rows) // 2 if len(rows) % 2 else len(rows) // 2 - 1]
    while len(rows) < height:
        rows.insert(len(rows) // 2, rows[len(rows) // 2])
    return rows


class Font:
    """Fuente de un gráfico: el núcleo de cada letra (matriz de bool) más un estilo de
    dibujo (índice del relleno y, si lo tiene, índice del contorno, que se genera como el
    anillo de 8 vecinos alrededor del núcleo, igual que en los rótulos originales)."""

    def __init__(self, core_h, gap=3, space=4, fill=None, outline=None, fallback=None, core_w=5, shadow=None):
        self.glyphs = {}          # carácter -> matriz de bool (núcleo)
        self.core_h = core_h      # altura del núcleo de una mayúscula
        self.gap = gap            # columnas entre los núcleos de dos letras
        self.space = space        # ancho de un espacio (además del gap)
        self.fill, self.outline = fill, outline
        self.shadow = shadow      # índice de la sombra (núcleo desplazado 1 px a la derecha y abajo)
        self.compact_accents = False  # tildes dentro de la altura de la letra
        self.hollow = False       # letra «hueca»: borde con `outline` e interior con `fill`
        self.cell_bg = None       # cada letra sobre su propio recuadro de este índice
        self.fallback = fallback if fallback is not None else FALLBACK_5x9
        self.core_w = core_w      # ancho de las letras de reserva (se ensanchan si > 5)

    # -- cosecha ----------------------------------------------------------------------
    def harvest(self, cv, box, word, core_idx):
        """Recorta las letras de `word` de la caja `box` (palabra sin espacios internos o con
        espacios anchos). Devuelve False si el número de letras no cuadra."""
        m = text_mask(cv, box, core_idx)
        cols = [any(m[y][x] for y in range(len(m))) for x in range(len(m[0]))]
        segs = segments(cols)
        letters = [c for c in word if c != " "]
        if len(segs) != len(letters):
            return False
        rows = [y for y in range(len(m)) if any(m[y])]
        top, bottom = rows[0], rows[-1] + 1
        for (a, b), ch in zip(segs, letters):
            if ch not in self.glyphs:
                self.glyphs[ch] = [m[y][a:b] for y in range(top, bottom)]
        return True

    # -- glifos -----------------------------------------------------------------------
    def glyph(self, ch):
        if ch == " ":
            return None
        if ch not in self.glyphs:
            g = self._derive(ch)
            if g is None:
                raise KeyError(f"la fuente no tiene «{ch}»")
            self.glyphs[ch] = g
        return self.glyphs[ch]

    def _derive(self, ch):
        base = ACCENTS.get(ch)
        if base:
            g = [list(r) for r in self.glyph(base)]
            w = len(g[0])
            mark = [[False] * w for _ in range(2)]
            if ch == "Ñ":
                xs = [(0, 1), (1, 0), (2, 0), (3, 1), (4, 0)] if w >= 5 else [(0, 1), (1, 0), (2, 1)]
            elif ch == "Ü":
                xs = [(1, 1), (w - 2, 1)]
            else:
                xs = [(w // 2, 1), (w // 2 + 1, 0)] if w >= 3 else [(0, 1)]
            for x, y in xs:
                if x < w:
                    mark[y][x] = True
            if self.compact_accents and len(g) > 5:
                # Sin sitio encima: la letra se acorta 3 filas y la marca queda dentro de
                # la altura normal.
                g = [[bool(c == "#") for c in r] for r in scale_rows(
                    ["".join("#" if v else "." for v in row) for row in g], len(g) - 3)]
            # La marca va encima, separada por una fila (el glifo queda más alto: draw lo
            # alinea por abajo).
            return mark + [[False] * w] + g
        if ch in self.fallback:
            rows = scale_rows(self.fallback[ch], self.core_h)
            if self.core_w > 5 and len(rows[0]) == 5:  # ensanchar repitiendo la columna central
                rows = [r[:2] + r[2] * (self.core_w - 4) + r[3:] for r in rows]
            if self.hollow:  # letras gruesas: engordar el trazo de 1 px a 3 px
                g = [[c == "#" for c in r] for r in rows]
                h, w = len(g), len(g[0])
                return [[any(g[yy][xx] for yy in range(max(0, y - 1), min(h, y + 2))
                             for xx in range(max(0, x - 1), min(w, x + 2))) for x in range(w)] for y in range(h)]
            return [[c == "#" for c in r] for r in rows]
        if ch.upper() != ch and ch.upper() in self.glyphs:
            return self.glyph(ch.upper())
        return None

    def width(self, text):
        w = 0
        for i, ch in enumerate(text):
            g = self.glyph(ch)
            w += self.space if g is None else len(g[0])
            if i < len(text) - 1:
                w += self.gap
        return w + (2 if self.outline is not None and not self.hollow else (1 if self.shadow is not None else 0))

    def draw(self, cv, x, y, text):
        """Dibuja `text` con la esquina superior izquierda del núcleo de una mayúscula en
        (x + 1, y + 1) si hay contorno ((x, y) si no)."""
        pad = 1 if self.outline is not None and not self.hollow else 0
        cx = x + pad
        core = set()
        for ch in text:
            g = self.glyph(ch)
            if g is None:
                cx += self.space + self.gap
                continue
            dy = self.core_h - len(g)  # alinear por abajo (las tildes sobresalen)
            if self.cell_bg is not None:
                for gy in range(min(0, dy), self.core_h):
                    for gx in range(len(g[0])):
                        cv.put(cx + gx, y + pad + gy, self.cell_bg)
            for gy, row in enumerate(g):
                for gx, v in enumerate(row):
                    if v:
                        core.add((cx + gx, y + pad + dy + gy))
            cx += len(g[0]) + self.gap
        if self.hollow:
            for px, py in core:
                edge = any((px + dx, py + dy) not in core for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                cv.put(px, py, self.outline if edge else self.fill)
            return
        if self.outline is not None:
            ring = {(px + dx, py + dy) for px, py in core for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - core
            for px, py in ring:
                cv.put(px, py, self.outline)
        if self.shadow is not None:
            for px, py in {(px + 1, py + 1) for px, py in core} - core:
                cv.put(px, py, self.shadow)
        for px, py in core:
            cv.put(px, py, self.fill)


ACCENTS = {"Á": "A", "É": "E", "Í": "I", "Ó": "O", "Ú": "U", "Ü": "U", "Ñ": "N"}


def erase(cv, box, idx, bg=0):
    """Borra los píxeles de índices `idx` dentro de box. bg: índice de fondo, o "row" para
    usar en cada fila el color que hay justo a la izquierda de la caja (fondos con franjas
    horizontales, como los botones)."""
    x0, y0, x1, y1 = box
    rowbg = {y: cv.get(x0 - 1, y) or 0 for y in range(y0, y1)} if bg == "row" else None
    for y in range(y0, y1):
        for x in range(x0, x1):
            if cv.get(x, y) in idx:
                cv.put(x, y, rowbg[y] if rowbg else bg)


def replace_word(cv, box, text, font, align="center", erase_idx=None, bg=0, area=None):
    """Sustituye la palabra de la caja `box` (ajustada al texto, contorno incluido) por
    `text`. `area` (x0, x1) limita el ancho disponible; si no cabe, se reduce el gap y,
    si aún no cabe, se lanza ValueError."""
    erase(cv, box, erase_idx if erase_idx is not None else {font.fill, font.outline}, bg)
    x0, y0, x1, y1 = box
    # Sin área explícita: la palabra puede crecer hasta su propio ancho a cada lado.
    ax0, ax1 = area if area else (max(0, x0 - (x1 - x0)), min(cv.w, x1 + (x1 - x0)))
    gap = font.gap
    w = font.width(text)
    while w > ax1 - ax0 and font.gap > 1:
        font.gap -= 1
        w = font.width(text)
    try:
        if w > ax1 - ax0:
            raise ValueError(f"«{text}» no cabe: {w}px > {ax1 - ax0}px")
        if align == "left":
            x = x0
        elif align == "right":
            x = x1 - w
        else:
            x = (x0 + x1 - w) // 2
        x = max(ax0, min(x, ax1 - w))
        font.draw(cv, x, y0, text)
    finally:
        font.gap = gap


def find_words(cv, core_idx, area=None, max_gap=3, min_h=5, max_h=16):
    """Palabras del lienzo: grupos de píxeles de relleno (core_idx) conectados, unidos si
    están en la misma línea a menos de max_gap columnas. Descarta líneas decorativas
    (muy bajas o muy altas). Devuelve cajas (x0, y0, x1, y1) ordenadas por filas."""
    x0, y0, x1, y1 = area or (0, 0, cv.w, cv.h)
    seen = set()
    comps = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            if (x, y) in seen or cv.get(x, y) not in core_idx:
                continue
            stack, pts = [(x, y)], []
            seen.add((x, y))
            while stack:
                px, py = stack.pop()
                pts.append((px, py))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        q = (px + dx, py + dy)
                        if q not in seen and x0 <= q[0] < x1 and y0 <= q[1] < y1 and cv.get(*q) in core_idx:
                            seen.add(q)
                            stack.append(q)
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            comps.append([min(xs), min(ys), max(xs) + 1, max(ys) + 1])
    comps = [c for c in comps if c[3] - c[1] <= max_h and not (c[3] - c[1] <= 2 and c[2] - c[0] > 20)]
    comps.sort(key=lambda c: (c[1], c[0]))
    words = []
    for c in comps:
        for w in words:
            same_line = not (c[3] <= w[1] or c[1] >= w[3])
            if same_line and c[0] - w[2] <= max_gap and w[0] - c[2] <= max_gap:
                w[0], w[1] = min(w[0], c[0]), min(w[1], c[1])
                w[2], w[3] = max(w[2], c[2]), max(w[3], c[3])
                break
        else:
            words.append(list(c))
    words = [w for w in words if w[3] - w[1] >= min_h]
    words.sort(key=lambda w: (round(w[1] / 6), w[0]))
    return [tuple(w) for w in words]


# ------------------------------------------------------------------------------ aplicar


def canvases(objdir, spec):
    """Lienzos de un gráfico: uno (BG) o uno por celda (sprites)."""
    base = os.path.join(objdir, spec["name"])
    if spec["kind"] == "bg":
        cv = BGCanvas(base, os.path.join(objdir, spec["map"]) if spec.get("map") else None)
        return [cv], cv.save
    if spec["kind"] == "sheet":  # fichero .bcg o NCGR suelto; un lienzo por bloque indicado
        path = base + (".bcg" if os.path.exists(base + ".bcg") else ".NCGR")
        cvs = [SheetCanvas(path, b, spec.get("width", 8)) for b in spec.get("blocks", [0])]
        # todos los lienzos comparten fichero: se guarda una vez combinando los cambios
        def save_all():
            data = bytearray(cvs[0].data)
            for cv in cvs:
                lo, hi = cv.off, cv.off + cv.size
                data[lo:hi] = cv.data[lo:hi]
            open(path, "wb").write(data)
            return 0
        return cvs, save_all
    s = SpriteSet(base)
    cells = spec.get("cells", range(len(s.cells)))
    return [CellCanvas(s, c) for c in cells], (lambda: s.save() or 0)


def apply_oam(objdir, spec):
    """Rótulos sintéticos (fuente de Windows + sombreado del juego) sobre sprites de un
    .bcg dispuestos según la OAM. spec: groups = [{pieces, lines: [{text, ...}]}],
    shifts = copias del dibujo en el fichero (en unidades de tile)."""
    path = os.path.join(objdir, spec["name"] + ".bcg")
    data = bytearray(open(path, "rb").read())
    notes = []
    styles = {"glow": glow_style, "thin": thin_glow_style, "outline": outline_style}
    for shift in spec.get("shifts", [0]):
        for group in spec["groups"]:
            cv = OamCanvas(path, group["pieces"], spec.get("unit", 4), shift, data)
            multi = len(group["lines"]) > 1
            if multi:  # varias líneas: se borra todo una vez y cada línea va a su sitio
                for y in range(cv.h):
                    for x in range(cv.w):
                        if cv.get(x, y):
                            cv.put(x, y, 0)
            for line in group["lines"]:
                opts = dict(line)
                text = opts.pop("text")
                opts["style"] = styles[opts.pop("style", "glow")]
                try:
                    synth_label(cv, text, clear=not multi, **opts)
                except ValueError as e:
                    notes.append(f"{spec['name']}: {e}")
    open(path, "wb").write(data)
    return notes


def apply_spec(objdir, spec, fonts=None):
    """Aplica una entrada de rotulos_es.SPECS. Devuelve una lista de avisos."""
    if spec["kind"] == "oam":
        return apply_oam(objdir, spec)
    notes = []
    cvs, save = canvases(objdir, spec)
    if "synth" in spec:  # texto sintético sobre un fondo con paleta conocida (.bcl / NCLR)
        from nitro import bgr555_to_rgb
        raw = open(os.path.join(objdir, spec["palette"]), "rb").read()
        pal = [bgr555_to_rgb(struct.unpack_from("<H", raw, 2 * i)[0]) for i in range(len(raw) // 2)]
        for cv in cvs:
            for item in spec["synth"]:
                opts = dict(item)
                try:
                    synth_bg(cv, pal, opts.pop("box"), opts.pop("text"), **opts)
                except ValueError as e:
                    notes.append(f"{spec['name']}: {e}")
        added = save()
        if added:
            notes.append(f"{spec['name']}: {added} tiles añadidos")
        return notes
    if "bitmap" in spec:  # dibujo completo hecho a mano: «X» = color fill, «.» = transparente
        for cv in cvs:
            for y in range(cv.h):
                for x in range(cv.w):
                    row = spec["bitmap"][y] if y < len(spec["bitmap"]) else ""
                    cv.put(x, y, spec["fill"] if x < len(row) and row[x] == "X" else 0)
        save()
        return notes
    core = set(spec["core"])
    font = Font(core_h=spec.get("core_h", 9), gap=spec.get("gap", 3), space=spec.get("space", 4),
                fill=spec["fill"], outline=spec.get("outline"), core_w=spec.get("core_w", 5),
                shadow=spec.get("shadow"))
    font.compact_accents = spec.get("compact_accents", False)
    font.hollow = spec.get("hollow", False)
    font.cell_bg = spec.get("cell_bg")
    if spec.get("font") and fonts is not None:  # letras cosechadas en otro gráfico del mismo estilo
        for ch, g in fonts.get(spec["font"], {}).items():
            font.glyphs.setdefault(ch, g)
    # 1) Detectar todas las palabras antes de tocar nada.
    found = []
    for ci, cv in enumerate(cvs):
        ws = find_words(cv, core, spec.get("area"), max_gap=spec.get("word_gap", 3),
                        min_h=spec.get("min_h", 5), max_h=spec.get("max_h", 16))
        found.append(ws)
    labels = spec["labels"]
    # labels: lista por lienzo (sprites) o lista simple (un lienzo)
    if labels and not isinstance(labels[0], list):
        labels = [labels]
    for ci, (ws, ls) in enumerate(zip(found, labels)):
        if len(ws) != len(ls):
            notes.append(f"{spec['name']}[{ci}]: {len(ws)} palabras detectadas, {len(ls)} esperadas")
            continue
        for box, lab in zip(ws, ls):
            if lab and lab[0]:
                font.harvest(cvs[ci], box, lab[0], core)
    if fonts is not None and spec.get("export_font"):
        fonts[spec["export_font"]] = dict(font.glyphs)
    # 2) Sustituir.
    for ci, (ws, ls) in enumerate(zip(found, labels)):
        if len(ws) != len(ls):
            continue
        for box, lab in zip(ws, ls):
            if not lab or len(lab) < 2 or lab[1] is None:
                continue
            en, es = lab[0], lab[1]
            opts = lab[2] if len(lab) > 2 else {}
            pad = 1 if spec.get("outline") is not None and not spec.get("hollow") else 0
            sh = 1 if spec.get("shadow") is not None else 0
            b = opts.get("box", (box[0] - pad, box[1] - pad, box[2] + pad + sh, box[3] + pad + sh))
            try:
                replace_word(cvs[ci], b, es, font, align=opts.get("align", spec.get("align", "center")),
                             erase_idx=set(spec.get("erase", core | ({spec["outline"]} if pad else set())
                                                    | ({spec["shadow"]} if sh else set()))),
                             bg=opts.get("bg", spec.get("bg", 0)), area=opts.get("area"))
            except (ValueError, KeyError) as e:
                notes.append(f"{spec['name']}[{ci}] {en}: {e}")
    added = save()
    if added:
        notes.append(f"{spec['name']}: {added} tiles añadidos")
    return notes


def inspect(objdir, name, kind, cell=None):
    """Muestra los índices de color y las palabras que se detectan con cada uno."""
    from collections import Counter
    spec = {"name": name, "kind": kind}
    if cell is not None:
        spec["cells"] = [cell]
        spec["blocks"] = [cell]
    spec["width"] = int(os.environ.get("RF2_SHEET_WIDTH", "8"))
    cvs, _ = canvases(objdir, spec)
    for ci, cv in enumerate(cvs):
        cnt = Counter(cv.get(x, y) for y in range(cv.h) for x in range(cv.w))
        print(f"lienzo {ci} ({cv.w}x{cv.h}): índices {dict(cnt.most_common())}")
        for idx in [i for i, _ in cnt.most_common() if i]:
            ws = find_words(cv, {idx})
            if ws:
                print(f"  núcleo {idx}: {len(ws)} palabras: {ws[:40]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "inspect":
        inspect(a[1], a[2], a[3] if len(a) > 3 else "bg", int(a[4]) if len(a) > 4 else None)
    else:
        print(__doc__)


# ------------------------------------------------------------------------------ texto sintético


def outline_style(cov):
    """Solo relleno claro y un contorno oscuro de 1 píxel (textos muy pequeños)."""
    return glow_style(cov, rings=((1.0, 2), (1.5, 3)))


def thin_glow_style(cov):
    """Como glow_style pero con un halo más fino (textos pequeños)."""
    return glow_style(cov, rings=((1.0, 2), (1.5, 4), (2.2, 6)))


def glow_style(cov, rings=((1.0, 2), (1.5, 3), (2.3, 5), (3.0, 7), (3.7, 8))):
    """Convierte cobertura (0..255) al sombreado de los botones del título: relleno claro
    (índices 10-15, 15 = blanco) con antialias, y un halo oscuro (2..8) según la distancia
    a la letra, como el original."""
    h, w = len(cov), len(cov[0])
    P = 4
    ink = [(x, y) for y in range(h) for x in range(w) if cov[y][x] >= 128]
    out = [[0] * (w + 2 * P) for _ in range(h + 2 * P)]
    for y in range(h + 2 * P):
        for x in range(w + 2 * P):
            cx, cy = x - P, y - P
            c = cov[cy][cx] if 0 <= cx < w and 0 <= cy < h else 0
            if c >= 24:
                out[y][x] = 10 + min(5, c * 6 // 256)
                continue
            d = min((((cx - ix) ** 2 + (cy - iy) ** 2) ** 0.5 for ix, iy in ink
                     if abs(cx - ix) <= 4 and abs(cy - iy) <= 4), default=9)
            out[y][x] = next((v for lim, v in rings if d <= lim), 0)
    return out


def synth_label(cv, text, face="Times New Roman", bold=True, cap_h=None, max_w=None, style=glow_style,
                center=None, clear=True):
    """Dibuja `text` con una fuente de Windows y el sombreado `style`. Por defecto borra
    todo el lienzo y centra el texto donde estaba el original, a su misma altura; center
    (x, y), cap_h y max_w permiten colocarlo a mano (p. ej. varias líneas en un lienzo)."""
    from gdi import render
    pts = [(x, y) for y in range(cv.h) for x in range(cv.w) if cv.get(x, y)]
    light = [(x, y) for x, y in pts if cv.get(x, y) >= 10]
    ys = [y for _, y in light] or [0]
    cap_h = cap_h or (max(ys) - min(ys) + 1)
    if center:
        cx, cy = center
    else:
        cx = (min(x for x, _ in pts) + max(x for x, _ in pts) + 1) / 2
        cy = (min(ys) + max(ys) + 1) / 2
    max_w = max_w or cv.w - 2
    em, width = int(cap_h * 1.45), 0
    cov = render(text, face, em, bold)
    while cov and len(cov) > cap_h and em > 6:  # ajustar a la altura de las mayúsculas
        em -= 1
        cov = render(text, face, em, bold)
    while cov and len(cov[0]) + 8 > max_w:  # estrechar hasta que quepa
        width = (width or max(1, em // 2)) - 1
        if width < 2:
            raise ValueError(f"«{text}» no cabe en {max_w}px")
        cov = render(text, face, em, bold, width)
    img = style(cov)
    if clear:
        for x, y in pts:
            cv.put(x, y, 0)
    ox = int(round(cx - len(img[0]) / 2))
    oy = int(round(cy - len(img) / 2))
    for y, row in enumerate(img):
        for x, v in enumerate(row):
            if v and 0 <= ox + x < cv.w and 0 <= oy + y < cv.h:
                cv.put(ox + x, oy + y, v)
    return len(cov[0]), len(cov), em, width


def synth_bg(cv, palette, box, text, face="Times New Roman", bold=True, cap_h=None, bg=None, max_w=None):
    """Sustituye el texto de `box` en un fondo con paleta propia (8 bpp o paleta conocida):
    borra la caja al color de fondo y dibuja `text` con una fuente de Windows; cada tono
    del antialias se convierte en el color de la paleta más parecido a la mezcla entre el
    fondo y la tinta original de esa fila (conserva el degradado vertical del original)."""
    from gdi import render
    x0, y0, x1, y1 = box
    lum = lambda i: sum(palette[i]) if i is not None and i < len(palette) else 0
    if bg is None:
        from collections import Counter
        bg = Counter(cv.get(x, y) for y in range(y0, y1) for x in range(x0, x1)).most_common(1)[0][0]
    rows_ink = {}
    for y in range(y0, y1):
        best = max((cv.get(x, y) for x in range(x0, x1)), key=lum)
        rows_ink[y] = palette[best] if lum(best) > lum(bg) + 60 else None
    known = [y for y in rows_ink if rows_ink[y]]
    for y in rows_ink:  # filas sin tinta: la de la fila con tinta más cercana
        if rows_ink[y] is None and known:
            rows_ink[y] = rows_ink[min(known, key=lambda k: abs(k - y))]
    cap_h = cap_h or (max(known) - min(known) + 1)
    em, width = int(cap_h * 1.45), 0
    cov = render(text, face, em, bold)
    while len(cov) > cap_h and em > 6:
        em -= 1
        cov = render(text, face, em, bold)
    max_w = max_w or (x1 - x0)
    while len(cov[0]) > max_w:
        width = (width or max(1, em // 2)) - 1
        if width < 2:
            raise ValueError(f"«{text}» no cabe")
        cov = render(text, face, em, bold, width)
    for y in range(y0, y1):
        for x in range(x0, x1):
            cv.put(x, y, bg)
    ox = x0 + (max_w - len(cov[0])) // 2  # centrado en los primeros max_w píxeles de la caja
    oy = min(known) + (cap_h - len(cov)) // 2
    bgc = palette[bg]
    cache = {}
    for y, r in enumerate(cov):
        ink = rows_ink.get(oy + y) or rows_ink[known[-1]]
        for x, c in enumerate(r):
            if c < 16:
                continue
            want = tuple(round(bgc[k] + (ink[k] - bgc[k]) * c / 255) for k in range(3))
            if want not in cache:
                cache[want] = min(range(len(palette)), key=lambda i: sum((palette[i][k] - want[k]) ** 2 for k in range(3)))
            cv.put(ox + x, oy + y, cache[want])
    return len(cov[0]), len(cov), em, width
