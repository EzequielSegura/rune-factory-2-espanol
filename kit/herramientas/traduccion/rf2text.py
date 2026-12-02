"""Formatos de texto de Rune Factory 2 (DS): contenedores TEXT (.eng) y fuente NFTR.

Contenedor TEXT (res/obj/*.eng):
    0x00  "TEXT"
    0x04  u32 número de cadenas N
    0x08  N × {u32 longitud, u32 desplazamiento}   (desplazamiento 0 = cadena vacía)
    ...   cadenas UTF-8 terminadas en 0

El juego lee cada cadena por separado (FUN_0204216c): reserva longitud+1 bytes y lee
exactamente `longitud` bytes desde `desplazamiento`, así que la longitud debe ser la
real. En el original hay 5 entradas cuya longitud no coincide con la cadena: se respeta
lo que el juego muestra (los primeros `longitud` bytes).

Las cadenas contienen marcadores entre ＠ que el juego sustituye al mostrarlas
(rf2sScriptText_ExtendEscSeq): ＠カイル＠＠ (nombre del jugador), ＠アイテム０＠ (objeto),
＠数字８＠ (número), ＠マップ９＠ (lugar)... Deben conservarse tal cual.
"""
import re
import struct

PLACEHOLDER = re.compile("＠[^＠\n]*＠＠?")


def read_text(data):
    if data[:4] != b"TEXT":
        raise ValueError("no es un contenedor TEXT")
    n = struct.unpack_from("<I", data, 4)[0]
    out = []
    for i in range(n):
        length, off = struct.unpack_from("<II", data, 8 + 8 * i)
        if off == 0:
            out.append(None)  # entrada vacía (se conserva como tal)
            continue
        raw = data[off:off + length]
        out.append(raw.split(b"\0", 1)[0].decode("utf-8"))
    return out


def write_text(strings):
    n = len(strings)
    header = bytearray(b"TEXT" + struct.pack("<I", n) + b"\0" * (8 * n))
    body = bytearray()
    base = len(header)
    cache = {}  # cadenas idénticas comparten los bytes (como en el original)
    for i, s in enumerate(strings):
        if s is None:
            continue
        raw = s.encode("utf-8")
        if raw not in cache:
            cache[raw] = base + len(body)
            body += raw + b"\0"
        struct.pack_into("<II", header, 8 + 8 * i, len(raw), cache[raw])
    return bytes(header + body)


def placeholders(s):
    return sorted(PLACEHOLDER.findall(s))


class Font:
    """Métricas de una fuente NFTR (anchos de avance por carácter)."""

    def __init__(self, data):
        if data[:4] != b"RTFN":
            raise ValueError("no es una fuente NFTR")
        self.cmap = {}
        self.advance = []
        off = struct.unpack_from("<H", data, 0x0C)[0]
        while off + 8 <= len(data):
            tag = data[off:off + 4][::-1].decode("ascii")
            size = struct.unpack_from("<I", data, off + 4)[0]
            if tag == "CWDH":
                first, last = struct.unpack_from("<HH", data, off + 8)
                self.advance = [data[off + 16 + 3 * i + 2] for i in range(last - first + 1)]
            elif tag == "CMAP":
                first, last, kind = struct.unpack_from("<HHH", data, off + 8)
                p = off + 20
                if kind == 0:
                    base = struct.unpack_from("<H", data, p)[0]
                    for c in range(first, last + 1):
                        self.cmap[c] = base + c - first
                elif kind == 1:
                    for c in range(first, last + 1):
                        g = struct.unpack_from("<H", data, p + 2 * (c - first))[0]
                        if g != 0xFFFF:
                            self.cmap[c] = g
                else:
                    for k in range(struct.unpack_from("<H", data, p)[0]):
                        c, g = struct.unpack_from("<HH", data, p + 2 + 4 * k)
                        self.cmap[c] = g
            if size == 0:
                break
            off += size

    def has(self, ch):
        return ord(ch) in self.cmap

    def width(self, text, placeholder_width=48):
        """Ancho en píxeles de una línea. Los marcadores ＠…＠ se cuentan con un ancho fijo
        (nombre de 6 letras aprox.; el juego los sustituye al mostrar el texto)."""
        w = 0
        for part in re.split("(" + PLACEHOLDER.pattern + ")", text):
            if PLACEHOLDER.fullmatch(part):
                w += placeholder_width
            else:
                for ch in part:
                    g = self.cmap.get(ord(ch))
                    w += self.advance[g] if g is not None and g < len(self.advance) else 10
        return w
