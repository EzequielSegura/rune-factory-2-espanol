"""Parches BPS (formato «beat», el habitual en traducciones de fans).

Uso:
    python bps.py make  <original> <modificada> <parche.bps>
    python bps.py apply <original> <parche.bps> <salida>

Los parches BPS comprueban el CRC32 de la ROM original y de la resultante, y pueden
copiar bloques desplazados de la original (aquí: todos los ficheros que se mueven
porque el guion traducido ocupa más), así que el parche solo contiene lo nuevo.
Se aplican con Floating IPS (flips), beat o Rom Patcher JS.
"""
import sys
import zlib

SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)
BLOCK = 32  # tamaño de los bloques que se indexan de la original


def varint(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def read_varint(d, p):
    n, shift = 0, 1
    while True:
        x = d[p]
        p += 1
        n += (x & 0x7F) * shift
        if x & 0x80:
            return n, p
        shift <<= 7
        n += shift


def match_len(a, ai, b, bi, limit):
    """Longitud del prefijo común de a[ai:] y b[bi:] (como mucho `limit`)."""
    n, step = 0, 16  # empieza pequeño: en zonas distintas falla enseguida
    while n < limit:
        k = min(step, limit - n)
        if a[ai + n:ai + n + k] == b[bi + n:bi + n + k]:
            n += k
            step *= 2
        else:
            if k == 1:
                break
            step = max(1, k // 2)
    return n


def make(src, dst):
    out = bytearray(b"BPS1" + varint(len(src)) + varint(len(dst)) + varint(0))
    index = {}
    for k in range(0, len(src) - BLOCK + 1, BLOCK):
        index.setdefault(src[k:k + BLOCK], k)
    t = 0
    src_rel = 0  # posición relativa que usa SourceCopy
    literal = bytearray()

    def flush():
        nonlocal literal
        if literal:
            out.extend(varint(((len(literal) - 1) << 2) | TARGET_READ))
            out.extend(literal)
            literal = bytearray()

    while t < len(dst):
        limit = len(dst) - t
        # 1) Mismo contenido en la misma posición: SourceRead.
        same = match_len(src, t, dst, t, min(limit, len(src) - t)) if t < len(src) else 0
        if same >= 8:
            flush()
            out.extend(varint(((same - 1) << 2) | SOURCE_READ))
            t += same
            continue
        # 2) Bloque que existe en otra posición de la original: SourceCopy.
        s = index.get(dst[t:t + BLOCK]) if limit >= BLOCK else None
        if s is not None:
            n = match_len(src, s, dst, t, min(limit, len(src) - s))
            flush()
            delta = s - src_rel
            out.extend(varint(((n - 1) << 2) | SOURCE_COPY))
            out.extend(varint((abs(delta) << 1) | (1 if delta < 0 else 0)))
            src_rel = s + n
            t += n
            continue
        # 3) Byte nuevo.
        literal.append(dst[t])
        t += 1
    flush()
    out.extend(zlib.crc32(src).to_bytes(4, "little"))
    out.extend(zlib.crc32(dst).to_bytes(4, "little"))
    out.extend(zlib.crc32(out).to_bytes(4, "little"))
    return bytes(out)


def apply(src, patch):
    if patch[:4] != b"BPS1":
        raise ValueError("no es un parche BPS")
    if zlib.crc32(patch[:-4]) != int.from_bytes(patch[-4:], "little"):
        raise ValueError("el parche está dañado (CRC)")
    if zlib.crc32(src) != int.from_bytes(patch[-12:-8], "little"):
        raise ValueError("la ROM original no es la esperada (CRC distinto)")
    p = 4
    src_size, p = read_varint(patch, p)
    dst_size, p = read_varint(patch, p)
    meta, p = read_varint(patch, p)
    p += meta
    out = bytearray()
    src_rel = tgt_rel = 0
    end = len(patch) - 12
    while p < end:
        v, p = read_varint(patch, p)
        cmd, n = v & 3, (v >> 2) + 1
        if cmd == SOURCE_READ:
            out += src[len(out):len(out) + n]
        elif cmd == TARGET_READ:
            out += patch[p:p + n]
            p += n
        else:
            d, p = read_varint(patch, p)
            d = -(d >> 1) if d & 1 else d >> 1
            if cmd == SOURCE_COPY:
                src_rel += d
                out += src[src_rel:src_rel + n]
                src_rel += n
            else:
                tgt_rel += d
                for _ in range(n):
                    out.append(out[tgt_rel])
                    tgt_rel += 1
    if len(out) != dst_size or zlib.crc32(out) != int.from_bytes(patch[-8:-4], "little"):
        raise ValueError("el resultado no coincide con el esperado (CRC)")
    return bytes(out)


def main():
    if len(sys.argv) != 5 or sys.argv[1] not in ("make", "apply"):
        print(__doc__)
        sys.exit(2)
    a = open(sys.argv[2], "rb").read()
    b = open(sys.argv[3], "rb").read()
    if sys.argv[1] == "make":
        patch = make(a, b)
        assert apply(a, patch) == b, "el parche generado no reproduce la ROM"
        open(sys.argv[4], "wb").write(patch)
        print(f"parche: {len(patch)} bytes ({sys.argv[4]})")
    else:
        open(sys.argv[4], "wb").write(apply(a, b))
        print(f"ROM parcheada: {sys.argv[4]}")


if __name__ == "__main__":
    main()
