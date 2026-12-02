"""Vista previa de los rótulos traducidos sin generar la ROM.

Uso:
    python previa.py <dir_desempaquetado> <dir_idioma> <dir_salida> [nombre ...]

Copia a <dir_salida> los gráficos que modifica <dir_idioma>/rotulos.py (o solo los
nombrados), aplica los rótulos y exporta cada uno como <nombre>.png (fondos) o
<nombre>.png con todas sus celdas (sprites), junto al original <nombre>_orig.png.
"""
import importlib.util
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nitro  # noqa: E402
import sprites  # noqa: E402
from rotulos import apply_spec  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    unpacked, lang, out = sys.argv[1:4]
    only = set(sys.argv[4:])
    src = os.path.join(unpacked, "files", "res", "obj")
    sp = importlib.util.spec_from_file_location("rotulos_lang", os.path.join(lang, "rotulos.py"))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    tmp = os.path.join(out, "files", "res", "obj")
    shutil.rmtree(os.path.join(out, "files"), ignore_errors=True)
    os.makedirs(tmp)
    fonts = {}
    for spec in mod.SPECS:
        for ext in (".NCGR", ".NSCR", ".NCER", ".NCLR", ".bcg"):
            if os.path.exists(os.path.join(src, spec["name"] + ext)):
                shutil.copy(os.path.join(src, spec["name"] + ext), tmp)
        if spec.get("map"):
            shutil.copy(os.path.join(src, spec["map"] + ".NSCR"), tmp)
        notes = apply_spec(tmp, spec, fonts)  # se aplican todos (comparten fuentes)
        if only and spec["name"] not in only:
            continue
        for n in notes:
            print("AVISO", n)
        for base, suffix in ((os.path.join(tmp, spec["name"]), ""), (os.path.join(src, spec["name"]), "_orig")):
            png = os.path.join(out, spec["name"] + suffix + ".png")
            if spec["kind"] == "bg":
                d = os.path.dirname(base)
                nitro.export(base, png, os.path.join(d, spec["map"]) if spec.get("map") else None)
            else:
                sprites.export(base, png, zoom=2)


if __name__ == "__main__":
    main()
