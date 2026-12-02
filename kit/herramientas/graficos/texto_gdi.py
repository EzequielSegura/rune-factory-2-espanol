"""Reescribe líneas de texto en un PNG con una fuente de Windows (antialias), usando solo
los tonos que ya tiene la imagen (así el PNG vuelve a entrar en la paleta original).

Uso:
    python texto_gdi.py <entrada.png> <salida.png> --borrar y0:y1 [--borrar ...]
                        --linea "texto|centro_y|alto_mayúsculas|fuente[|centro_x]" [...]
                        [--tinta RRGGBB] [--fondo RRGGBB]

Ejemplo (pantalla de licencia del arranque):
    python texto_gdi.py op_text01.png op_text01_es.png --borrar 50:140 \\
        --linea "Con licencia de Nintendo|63|11|Arial"
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdi import render  # noqa: E402
from nitro import png_read, png_write  # noqa: E402


def hexrgb(s):
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        sys.exit(2)
    src, dst = a[0], a[1]
    ink = hexrgb(a[a.index("--tinta") + 1]) if "--tinta" in a else (0, 0, 0)
    bg = hexrgb(a[a.index("--fondo") + 1]) if "--fondo" in a else (255, 255, 255)
    w, h, rows = png_read(src)
    # Tonos disponibles: los que hay entre la tinta y el fondo en la imagen original.
    tones = sorted({p for r in rows for p in r}, key=lambda c: sum(c))
    for i, arg in enumerate(a):
        if arg == "--borrar":
            y0, y1 = map(int, a[i + 1].split(":"))
            for y in range(y0, y1):
                rows[y] = [bg] * w
    for i, arg in enumerate(a):
        if arg != "--linea":
            continue
        parts = a[i + 1].split("|")
        text, cy, cap = parts[0], float(parts[1]), int(parts[2])
        face = parts[3] if len(parts) > 3 else "Arial"
        cx = float(parts[4]) if len(parts) > 4 else w / 2
        em = int(cap * 1.45)
        cov = render(text, face, em, False)
        while len(cov) > cap + 3 and em > 6:  # cap + descendentes aproximados
            em -= 1
            cov = render(text, face, em, False)
        ox, oy = int(round(cx - len(cov[0]) / 2)), int(round(cy - len(cov) / 2))
        for y, r in enumerate(cov):
            for x, c in enumerate(r):
                if c and 0 <= ox + x < w and 0 <= oy + y < h:
                    want = tuple(round(bg[k] + (ink[k] - bg[k]) * c / 255) for k in range(3))
                    rows[oy + y][ox + x] = min(tones, key=lambda t: sum((t[k] - want[k]) ** 2 for k in range(3)))
        print(f"«{text}»: {len(cov[0])}x{len(cov)} px en ({ox}, {oy})")
    png_write(dst, w, h, [bytes(v for p in r for v in p) for r in rows])


if __name__ == "__main__":
    main()
