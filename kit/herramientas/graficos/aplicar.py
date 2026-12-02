"""Sustituye fondos del juego por los PNG de una carpeta.

Uso:
    python aplicar.py <dir_desempaquetado> <dir_png>

Por cada <nombre>.png de <dir_png> busca files/res/obj/<nombre>.NCGR/.NCLR/.NSCR en
<dir_desempaquetado> (la salida de `rf2tool unpack`) y los reemplaza con la imagen
convertida (ver nitro.py). Los PNG cuyo nombre no corresponde a ningún fondo se
indican y se ignoran.
"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nitro import import_png, patch_png  # noqa: E402


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    objdir = os.path.join(sys.argv[1], "files", "res", "obj")
    pngs = sorted(glob.glob(os.path.join(sys.argv[2], "*.png")))
    errors = 0
    for png in pngs:
        name = os.path.splitext(os.path.basename(png))[0]
        base = os.path.join(objdir, name)
        if not all(os.path.exists(base + ext) for ext in (".NCGR", ".NCLR", ".NSCR")):
            print(f"AVISO {name}.png: no hay un fondo {name}.NCGR/.NCLR/.NSCR en la ROM; se ignora")
            continue
        try:
            # Primero como retoque del original (conserva todo lo no modificado); si los
            # colores nuevos no caben en la paleta, conversión completa.
            if not patch_png(png, base, base):
                print(f"{name}.png: los colores nuevos no caben en la paleta original; conversión completa")
                import_png(png, base, base)
        except ValueError as e:
            print(f"ERROR {name}.png: {e}")
            errors += 1
    print(f"{len(pngs)} imágenes procesadas, {errors} errores")

    # Rótulos traducidos (graficos/<idioma>/rotulos.py, ver tools/graficos/rotulos.py).
    spec_file = os.path.join(sys.argv[2], "rotulos.py")
    if os.path.exists(spec_file):
        import importlib.util

        from rotulos import apply_spec
        sp = importlib.util.spec_from_file_location("rotulos_lang", spec_file)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        fonts = {}
        notes = []
        for spec in mod.SPECS:
            notes += apply_spec(objdir, spec, fonts)
        for n in notes:
            print("AVISO", n)
        print(f"{len(mod.SPECS)} gráficos con rótulos traducidos, {len(notes)} avisos")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
