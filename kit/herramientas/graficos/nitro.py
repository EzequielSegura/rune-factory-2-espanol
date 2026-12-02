"""Fondos de Nintendo DS (NCGR + NCLR + NSCR) <-> PNG.

Uso:
    python nitro.py export <base> <salida.png>
    python nitro.py import <entrada.png> <base_original> <base_salida> [--palettes N]

<base> es la ruta sin extensión de los tres ficheros, p. ej.
build/unpacked/files/res/obj/natsume_logo (natsume_logo.NCGR/.NCLR/.NSCR).

- export: dibuja la pantalla completa (mapa NSCR) con sus tiles y paletas.
- import: convierte un PNG del mismo tamaño que la pantalla (normalmente 256x192 o
  256x256) a tiles de 8x8 con las mismas características que el original (bits por
  píxel, número de paletas). Reparte los colores en hasta N paletas de 15 colores (16
  en 8 bpp) más el color 0 (fondo), reutiliza los tiles repetidos y escribe los tres
  ficheros nuevos. No necesita librerías externas.

Formatos (todos con cabecera Nitro "RGCN"/"RLCN"/"RCSN" + un bloque):
- NCGR (bloque CHAR): alto y ancho en tiles, profundidad (3 = 4 bpp, 4 = 8 bpp),
  datos de tiles de 8x8 (4 bpp: 2 píxeles por byte, el de la izquierda en los 4 bits
  bajos).
- NCLR (bloque PLTT): colores BGR555 (16 bits: R en los bits 0-4, G 5-9, B 10-14).
- NSCR (bloque SCRN): ancho y alto en píxeles y una entrada de 16 bits por tile de
  pantalla: índice de tile (bits 0-9), espejo horizontal (10) y vertical (11), paleta
  (12-15).
"""
import os
import struct
import sys
import zlib

# ----------------------------------------------------------------------------- PNG


def png_write(path, width, height, rgb_rows):
    """rgb_rows: lista de filas bytes RGB."""
    raw = b"".join(b"\0" + bytes(r) for r in rgb_rows)

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


def png_read(path):
    """Devuelve (ancho, alto, píxeles RGB como lista de tuplas por fila).
    Admite PNG de 8 bits por canal (gris, RGB, RGBA, gris+alfa o con paleta), sin
    entrelazar. La transparencia se mezcla sobre negro."""
    d = open(path, "rb").read()
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("no es un PNG")
    p = 8
    idat = b""
    plte = None
    trns = None
    while p < len(d):
        n = struct.unpack(">I", d[p:p + 4])[0]
        tag = d[p + 4:p + 8]
        data = d[p + 8:p + 8 + n]
        p += 12 + n
        if tag == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data)
        elif tag == b"PLTE":
            plte = [tuple(data[i:i + 3]) for i in range(0, len(data), 3)]
        elif tag == b"tRNS":
            trns = data
        elif tag == b"IDAT":
            idat += data
    if interlace:
        raise ValueError("PNG entrelazado: guárdalo sin entrelazar")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    if depth != 8 and not (ctype == 3 and depth in (1, 2, 4)):
        raise ValueError("solo se admiten PNG de 8 bits por canal")
    bits = depth * channels
    stride = (w * bits + 7) // 8
    bpp = max(1, bits // 8)
    raw = zlib.decompress(idat)
    rows = []
    prev = bytearray(stride)
    for y in range(h):
        ft = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ft == 1:
                line[x] = (line[x] + a) & 255
            elif ft == 2:
                line[x] = (line[x] + b) & 255
            elif ft == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        prev = line
        row = []
        for x in range(w):
            if ctype == 3:
                if depth == 8:
                    i = line[x]
                else:
                    per = 8 // depth
                    i = (line[x // per] >> (8 - depth * (x % per + 1))) & ((1 << depth) - 1)
                r, g, bb = plte[i]
                alpha = trns[i] if trns and i < len(trns) else 255
            elif ctype == 0:
                r = g = bb = line[x]
                alpha = 255
            elif ctype == 4:
                r = g = bb = line[2 * x]
                alpha = line[2 * x + 1]
            else:
                r, g, bb = line[channels * x:channels * x + 3]
                alpha = line[channels * x + 3] if ctype == 6 else 255
            row.append((r * alpha // 255, g * alpha // 255, bb * alpha // 255))
        rows.append(row)
    return w, h, rows


# ----------------------------------------------------------------------------- Nitro


def bgr555_to_rgb(c):
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2)


def rgb_to_bgr555(rgb):
    r, g, b = rgb
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


class Nitro:
    """Un fichero Nitro con un único bloque: cabecera + bloque."""

    def __init__(self, data, magic, block):
        if data[:4] != magic:
            raise ValueError(f"se esperaba {magic!r}")
        self.data = bytearray(data)
        hdr = struct.unpack_from("<H", data, 0x0C)[0]
        if data[hdr:hdr + 4] != block:
            raise ValueError(f"se esperaba el bloque {block!r}")
        self.blk = hdr

    def u16(self, off):
        return struct.unpack_from("<H", self.data, self.blk + off)[0]

    def u32(self, off):
        return struct.unpack_from("<I", self.data, self.blk + off)[0]


def load(base, map_base=None, pal_base=None):
    """Carga un fondo. map_base / pal_base: nombre (sin extensión) del NSCR / NCLR si no se
    llaman como el NCGR (varios mapas pueden compartir los mismos tiles)."""
    ncgr = Nitro(open(base + ".NCGR", "rb").read(), b"RGCN", b"RAHC")
    # Algunos fondos no traen paleta propia (el juego carga otra): escala de grises.
    pal_base = pal_base or base
    nclr = Nitro(open(pal_base + ".NCLR", "rb").read(), b"RLCN", b"TTLP") if os.path.exists(pal_base + ".NCLR") else None
    nscr = Nitro(open((map_base or base) + ".NSCR", "rb").read(), b"RCSN", b"NRCS")
    bpp = 4 if ncgr.u32(0x0C) == 3 else 8
    tiles_data = ncgr.data[ncgr.blk + 8 + ncgr.u32(0x1C):][:ncgr.u32(0x18)]
    tsize = 8 * bpp
    tiles = []
    for t in range(len(tiles_data) // tsize):
        raw = tiles_data[t * tsize:(t + 1) * tsize]
        if bpp == 4:
            tiles.append([(raw[i // 2] >> (4 * (i & 1))) & 15 for i in range(64)])
        else:
            tiles.append(list(raw))
    if nclr:
        pal_off = nclr.blk + 8 + nclr.u32(0x14)
        pal_size = nclr.u32(0x10)
        colors = [struct.unpack_from("<H", nclr.data, pal_off + 2 * i)[0] for i in range(pal_size // 2)]
    else:
        n = 16 if bpp == 4 else 256
        colors = [rgb_to_bgr555((255 - i * 255 // (n - 1),) * 3) for i in range(n)] * (16 if bpp == 4 else 1)
    width, height = nscr.u16(0x08), nscr.u16(0x0A)
    map_size = nscr.u32(0x10)
    entries = [nscr.u16(0x14 + 2 * i) for i in range(map_size // 2)]
    return dict(ncgr=ncgr, nclr=nclr, nscr=nscr, bpp=bpp, tiles=tiles, colors=colors,
                width=width, height=height, entries=entries)


def render(g):
    w, h = g["width"], g["height"]
    tw = w // 8
    img = [[(0, 0, 0)] * w for _ in range(h)]
    ncol = 16 if g["bpp"] == 4 else 256
    for i, e in enumerate(g["entries"]):
        tx, ty = i % tw, i // tw
        if ty * 8 >= h:
            break
        tile = g["tiles"][e & 0x3FF] if (e & 0x3FF) < len(g["tiles"]) else [0] * 64
        # 4 bpp: 16 paletas de 16 colores. 8 bpp: una paleta de 256, o 16 «paletas
        # extendidas» de 256 si el NCLR trae más de 256 colores.
        pal = (e >> 12) if g["bpp"] == 4 or len(g["colors"]) > 256 else 0
        for y in range(8):
            for x in range(8):
                sx = 7 - x if e & 0x400 else x
                sy = 7 - y if e & 0x800 else y
                ci = tile[sy * 8 + sx]
                c = g["colors"][pal * ncol + ci] if pal * ncol + ci < len(g["colors"]) else 0
                img[ty * 8 + y][tx * 8 + x] = bgr555_to_rgb(c)
    return img


def export(base, out, map_base=None):
    g = load(base, map_base)
    img = render(g)
    png_write(out, g["width"], g["height"], [bytes(v for px in row for v in px) for row in img])
    print(f"{out}: {g['width']}x{g['height']}, {g['bpp']} bpp, {len(g['tiles'])} tiles, "
          f"{len(g['colors'])} colores")


# ----------------------------------------------------------------------------- importar


def dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def median_cut(colors, n):
    """Reduce una lista de (color, peso) a n colores representativos."""
    boxes = [colors]
    while len(boxes) < n:
        best = None
        for bi, box in enumerate(boxes):
            if len(box) < 2:
                continue
            rng = max(max(c[0][k] for c in box) - min(c[0][k] for c in box) for k in range(3))
            if best is None or rng > best[0]:
                best = (rng, bi)
        if best is None or best[0] == 0:
            break
        box = boxes.pop(best[1])
        k = max(range(3), key=lambda k: max(c[0][k] for c in box) - min(c[0][k] for c in box))
        box.sort(key=lambda c: c[0][k])
        total = sum(w for _, w in box)
        acc, cut = 0, 1
        for i, (_, w) in enumerate(box):
            acc += w
            if acc >= total / 2:
                cut = max(1, min(len(box) - 1, i + 1))
                break
        boxes += [box[:cut], box[cut:]]
    out = []
    for box in boxes:
        total = sum(w for _, w in box) or 1
        out.append(tuple(round(sum(c[k] * w for c, w in box) / total) for k in range(3)))
    return out


def snap(rgb):
    """Redondea a lo que el DS puede mostrar (5 bits por canal)."""
    return bgr555_to_rgb(rgb_to_bgr555(rgb))


def import_png(png, base_in, base_out, max_palettes=None):
    g = load(base_in)
    w, h, rows = png_read(png)
    sw, sh = g["width"], g["height"]
    if w != sw or h not in (sh, 192):
        raise ValueError(f"la imagen debe medir {sw}x{sh} o {sw}x192 (es {w}x{h})")
    rows = [[snap(p) for p in r] for r in rows] + [[(0, 0, 0)] * w for _ in range(sh - h)]
    bpp = g["bpp"]
    per_pal = 15 if bpp == 4 else 255
    orig_pals = max(1, len(g["colors"]) // (16 if bpp == 4 else 256))
    npal = min(max_palettes or orig_pals, orig_pals, 16 if bpp == 4 else 1)
    background = rows[0][0]  # color 0 de todas las paletas (fondo, esquina superior izquierda)
    tw, th = sw // 8, sh // 8
    tile_px = [[rows[ty * 8 + y][tx * 8 + x] for y in range(8) for x in range(8)]
               for ty in range(th) for tx in range(tw)]

    # 1) Colores de cada tile (sin el fondo), reducidos a como mucho `per_pal`.
    tile_cols = []
    for px in tile_px:
        hist = {}
        for c in px:
            if c != background:
                hist[c] = hist.get(c, 0) + 1
        cols = list(hist.items())
        if len(cols) > per_pal:
            cols = [(c, 1) for c in median_cut(cols, per_pal)]
        tile_cols.append(cols)

    # 2) Agrupar los tiles en paletas: cada paleta, como mucho `per_pal` colores.
    palettes = []  # lista de dict color -> peso
    order = sorted(range(len(tile_cols)), key=lambda i: -len(tile_cols[i]))
    assign = [0] * len(tile_cols)
    for i in order:
        cols = dict(tile_cols[i])
        best = None
        for pi, pal in enumerate(palettes):
            union = len(set(pal) | set(cols))
            if union <= per_pal:
                cost = union - len(pal)
                if best is None or cost < best[0]:
                    best = (cost, pi)
        if best is None:
            palettes.append({})
            best = (0, len(palettes) - 1)
        pal = palettes[best[1]]
        for c, wgt in cols.items():
            pal[c] = pal.get(c, 0) + wgt
        assign[i] = best[1]
    # 3) Si hay más paletas de las permitidas, fusionar las más parecidas.
    while len(palettes) > npal:
        a = min(range(len(palettes)), key=lambda i: sum(palettes[i].values()))
        pa = palettes.pop(a)
        b = min(range(len(palettes)),
                key=lambda j: sum(min(dist2(c, d) for d in palettes[j]) * wgt for c, wgt in pa.items())
                if palettes[j] else 0)
        merged = dict(palettes[b])
        for c, wgt in pa.items():
            merged[c] = merged.get(c, 0) + wgt
        if len(merged) > per_pal:
            merged = {c: 1 for c in median_cut(list(merged.items()), per_pal)}
        palettes[b] = merged
        assign = [b if x == a else (x - 1 if x > a else x) for x in assign]
        assign = [min(x, len(palettes) - 1) for x in assign]
    pal_lists = [[background] + list(p)[:per_pal] for p in palettes] or [[background]]

    # 4) Tiles indexados y deduplicados (también con espejos).
    tiles, index, entries = [], {}, []
    for i, px in enumerate(tile_px):
        pi = assign[i]
        pal = pal_lists[pi]
        idx = []
        for c in px:
            if c == background:
                idx.append(0)
            else:
                idx.append(min(range(1, len(pal)), key=lambda k: dist2(c, pal[k])) if len(pal) > 1 else 0)
        key = tuple(idx)
        flips = [(key, 0)]
        hflip = tuple(idx[y * 8 + 7 - x] for y in range(8) for x in range(8))
        vflip = tuple(idx[(7 - y) * 8 + x] for y in range(8) for x in range(8))
        hv = tuple(idx[(7 - y) * 8 + 7 - x] for y in range(8) for x in range(8))
        found = None
        for k, fl in ((key, 0), (hflip, 0x400), (vflip, 0x800), (hv, 0xC00)):
            if k in index:
                found = (index[k], fl)
                break
        if found is None:
            if len(tiles) >= 1024:
                raise ValueError("la imagen necesita más de 1024 tiles distintos")
            index[key] = len(tiles)
            tiles.append(key)
            found = (len(tiles) - 1, 0)
        entries.append(found[0] | found[1] | (pi << 12 if bpp == 4 else 0))

    # 5) Escribir los tres ficheros con las cabeceras del original.
    if bpp == 4:
        tdata = b"".join(bytes(t[i] | (t[i + 1] << 4) for i in range(0, 64, 2)) for t in tiles)
    else:
        tdata = b"".join(bytes(t) for t in tiles)
    ncgr = g["ncgr"]
    char_hdr = bytearray(ncgr.data[ncgr.blk:ncgr.blk + 8 + ncgr.u32(0x1C)])
    struct.pack_into("<HH", char_hdr, 0x08, (len(tiles) + 31) // 32, 32)  # alto x ancho en tiles
    struct.pack_into("<I", char_hdr, 0x18, len(tdata))
    struct.pack_into("<I", char_hdr, 0x04, len(char_hdr) + len(tdata))
    write_nitro(base_out + ".NCGR", ncgr, bytes(char_hdr) + tdata)

    ncol = 16 if bpp == 4 else 256
    colors = list(g["colors"])
    for pi, pal in enumerate(pal_lists):
        for k in range(ncol):
            colors[pi * ncol + k] = rgb_to_bgr555(pal[k]) if k < len(pal) else 0
    for pi in range(len(pal_lists), len(colors) // ncol):
        for k in range(ncol):
            colors[pi * ncol + k] = 0
    nclr = g["nclr"]
    pdata = b"".join(struct.pack("<H", c) for c in colors)
    pal_hdr = bytes(nclr.data[nclr.blk:nclr.blk + 8 + nclr.u32(0x14)])
    write_nitro(base_out + ".NCLR", nclr, pal_hdr + pdata, keep_tail=nclr)

    nscr = g["nscr"]
    mdata = bytearray(nscr.data[nscr.blk + 0x14:nscr.blk + 0x14 + nscr.u32(0x10)])
    for i, e in enumerate(entries):
        struct.pack_into("<H", mdata, 2 * i, e)
    scr_hdr = bytes(nscr.data[nscr.blk:nscr.blk + 0x14])
    write_nitro(base_out + ".NSCR", nscr, scr_hdr + bytes(mdata))
    print(f"{base_out}: {len(tiles)} tiles (original {len(g['tiles'])}), {len(pal_lists)} paletas")


def patch_png(png, base_in, base_out):
    """Importa un PNG que es una **modificación** de la imagen original: los bloques de
    8x8 que no cambiaron conservan exactamente sus datos originales (tile, paleta,
    transparencias); solo se recodifican los bloques modificados, con la paleta que ya
    usaban y añadiendo los colores nuevos en huecos libres de esa paleta. Devuelve False
    (sin escribir nada) si algún color nuevo no cabe: entonces hay que usar import_png."""
    g = load(base_in)
    w, h, rows = png_read(png)
    sw, sh = g["width"], g["height"]
    if w != sw or h not in (sh, 192):
        raise ValueError(f"la imagen debe medir {sw}x{sh} o {sw}x192 (es {w}x{h})")
    orig = render(g)
    rows = [[snap(p) for p in r] for r in rows] + [list(orig[y]) for y in range(h, sh)]
    bpp = g["bpp"]
    ncol = 16 if bpp == 4 else 256
    ext = bpp == 8 and len(g["colors"]) > 256
    colors = list(g["colors"])
    tiles = [list(t) for t in g["tiles"]]
    entries = list(g["entries"])
    tw = sw // 8
    refs = {}
    for e in entries:
        refs[e & 0x3FF] = refs.get(e & 0x3FF, 0) + 1
    # Índices de color usados por los tiles originales, por paleta.
    used = {}
    for e in entries:
        t = e & 0x3FF
        pal = (e >> 12) if (bpp == 4 or ext) else 0
        if t < len(tiles):
            used.setdefault(pal, set()).update(tiles[t])
    def tile_pals():
        out = {}
        for e in entries:
            out.setdefault(e & 0x3FF, set()).add((e >> 12) if (bpp == 4 or ext) else 0)
        return out

    def free_duplicate(pal):
        """Libera un hueco de la paleta que repite el color de otro: los píxeles que lo
        usan pasan a usar su gemelo (mismo color, la imagen no cambia)."""
        base = pal * ncol
        seen = {}
        for j in range(1, ncol):
            c = colors[base + j]
            if c in seen and j in used.get(pal, set()):
                keep = seen[c]
                tp = tile_pals()
                if any(pal in ps and len(ps) > 1 for ps in tp.values()):
                    return None  # tiles compartidos entre paletas: no se toca
                for t, ps in tp.items():
                    if pal in ps and t < len(tiles):
                        tiles[t] = [keep if v == j else v for v in tiles[t]]
                used.setdefault(pal, set()).discard(j)
                return j
            seen[c] = j
        return None

    # Antes de recodificar: liberar los huecos de color repetido de cada paleta llena.
    for pal in list(used):
        if len(used[pal]) >= ncol - 1:
            while free_duplicate(pal) is not None:
                pass

    changed = 0
    for i, e in enumerate(entries[:tw * (sh // 8)]):
        tx, ty = i % tw, i // tw
        new = [rows[ty * 8 + y][tx * 8 + x] for y in range(8) for x in range(8)]
        old = [orig[ty * 8 + y][tx * 8 + x] for y in range(8) for x in range(8)]
        if new == old:
            continue
        changed += 1
        t, pal = e & 0x3FF, ((e >> 12) if (bpp == 4 or ext) else 0)
        base = pal * ncol
        # Píxel a píxel en coordenadas del tile (deshaciendo los espejos de la entrada).
        src = tiles[t] if t < len(tiles) else [0] * 64
        data = [0] * 64
        for y in range(8):
            for x in range(8):
                sx = 7 - x if e & 0x400 else x
                sy = 7 - y if e & 0x800 else y
                c = new[y * 8 + x]
                k = src[sy * 8 + sx]
                if c == old[y * 8 + x]:
                    data[sy * 8 + sx] = k  # píxel sin cambios: mismo índice (incluido el 0)
                    continue
                idx = next((j for j in range(1, ncol)
                            if base + j < len(colors) and bgr555_to_rgb(colors[base + j]) == c), None)
                if idx is None:
                    free = next((j for j in range(1, ncol) if j not in used.get(pal, set())), None)
                    if free is None:
                        return False
                    colors[base + free] = rgb_to_bgr555(c)
                    used.setdefault(pal, set()).add(free)
                    idx = free
                data[sy * 8 + sx] = idx
        if refs.get(t, 0) == 1 and t < len(tiles):
            tiles[t] = data  # el tile solo se usaba aquí: se reescribe en su sitio
        else:
            refs[t] = refs.get(t, 1) - 1
            tiles.append(data)
            entries[i] = (e & 0xFC00) | (len(tiles) - 1)
            refs[len(tiles) - 1] = 1
    if len(tiles) > len(g["tiles"]):
        print(f"AVISO {base_out}: {len(tiles) - len(g['tiles'])} tiles más que el original")
    # Escribir con las cabeceras originales.
    if bpp == 4:
        tdata = b"".join(bytes(t[i] | (t[i + 1] << 4) for i in range(0, 64, 2)) for t in tiles)
    else:
        tdata = b"".join(bytes(t) for t in tiles)
    ncgr = g["ncgr"]
    char_hdr = bytearray(ncgr.data[ncgr.blk:ncgr.blk + 8 + ncgr.u32(0x1C)])
    if len(tiles) != len(g["tiles"]):
        struct.pack_into("<HH", char_hdr, 0x08, (len(tiles) + 31) // 32, 32)
    struct.pack_into("<I", char_hdr, 0x18, len(tdata))
    struct.pack_into("<I", char_hdr, 0x04, len(char_hdr) + len(tdata))
    write_nitro(base_out + ".NCGR", ncgr, bytes(char_hdr) + tdata)
    nclr = g["nclr"]
    pal_hdr = bytes(nclr.data[nclr.blk:nclr.blk + 8 + nclr.u32(0x14)])
    write_nitro(base_out + ".NCLR", nclr, pal_hdr + b"".join(struct.pack("<H", c) for c in colors), keep_tail=nclr)
    nscr = g["nscr"]
    mdata = bytearray(nscr.data[nscr.blk + 0x14:nscr.blk + 0x14 + nscr.u32(0x10)])
    for i, e in enumerate(entries):
        struct.pack_into("<H", mdata, 2 * i, e)
    write_nitro(base_out + ".NSCR", nscr, bytes(nscr.data[nscr.blk:nscr.blk + 0x14]) + bytes(mdata))
    print(f"{base_out}: {changed} bloques de 8x8 modificados (resto idéntico al original)")
    return True


def write_nitro(path, orig, block, keep_tail=None):
    """Cabecera del original + bloque nuevo (+ bloques posteriores del original, p. ej.
    el PCMP de algunas paletas)."""
    hdr = bytearray(orig.data[:orig.blk])
    old_block_size = struct.unpack_from("<I", orig.data, orig.blk + 4)[0]
    tail = bytes(orig.data[orig.blk + old_block_size:]) if keep_tail else b""
    out = bytearray(hdr + block + tail)
    struct.pack_into("<I", out, orig.blk + 4, len(block))
    struct.pack_into("<I", out, 0x08, len(out))
    open(path, "wb").write(out)


def main():
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "export":
        export(a[1], a[2])
    elif len(a) >= 4 and a[0] == "import":
        n = int(a[a.index("--palettes") + 1]) if "--palettes" in a else None
        import_png(a[1], a[2], a[3], n)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
