"""Valida ficheros de traducción JSONL antes de construir la ROM.

Uso:
    python check.py <fichero.jsonl> [...] [--font rf2Font.NFTR] [--strict]

Comprueba, para cada línea:
- JSON válido con los campos "i", "en", "es";
- que "es" no esté vacío (con --strict) y conserve exactamente los marcadores ＠…＠;
- que solo use caracteres que la fuente del juego puede dibujar;
- el ancho en píxeles de cada línea y el número de líneas frente al original.
Sale con código 1 si hay errores (los avisos de ancho no cuentan como error).
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build import Measure, file_limits, fit  # noqa: E402
from rf2text import PLACEHOLDER, Font, placeholders  # noqa: E402

DEFAULT_FONT = os.path.join(HERE, "..", "..", "build", "unpacked", "files", "res", "obj", "rf2Font.NFTR")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--font", default=DEFAULT_FONT)
    ap.add_argument("--strict", action="store_true", help="exigir que todo esté traducido")
    a = ap.parse_args()
    font = Font(open(a.font, "rb").read())
    m = Measure(font)
    errors = warnings = done = total = 0
    cache = {}

    def limits_for(path):
        """Límites del fichero del juego al que pertenece `path` (el guion rf2mc se reparte
        en bloques: sus límites salen de todos ellos), calculados como en build.py."""
        d = os.path.dirname(os.path.abspath(path))
        group = sorted(glob.glob(os.path.join(d, "[0-9][0-9][0-9][0-9].jsonl"))) if os.path.basename(d) == "rf2mc" else [path]
        key = tuple(group)
        if key not in cache:
            english = []
            for g in group:
                with open(g, encoding="utf-8") as f:
                    english += [json.loads(l)["en"] for l in f if l.strip()]
            cache[key] = file_limits(english, m)
        return cache[key]
    for path in a.files:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        for n, line in enumerate(lines, 1):
            where = f"{os.path.basename(path)}:{n}"
            if not line.strip():
                continue
            try:
                e = json.loads(line)
                en, es = e["en"], e.get("es", "")
                e["i"]
            except Exception as ex:  # noqa: BLE001
                print(f"ERROR {where}: JSON no válido ({ex})")
                errors += 1
                continue
            total += 1
            if not es:
                if a.strict:
                    print(f"ERROR {where}: sin traducir")
                    errors += 1
                continue
            done += 1
            if placeholders(es) != placeholders(en):
                print(f"ERROR {where}: marcadores {placeholders(en)} != {placeholders(es)}")
                errors += 1
            if chr(92) in es:  # barra invertida: casi siempre un "\n" escapado dos veces
                print(f"ERROR {where}: contiene una barra invertida (¿salto de línea escrito como texto?): {es!r}")
                errors += 1
            bad = sorted({c for c in PLACEHOLDER.sub("", es) if c not in "\n" and not font.has(c)})
            if bad:
                print(f"ERROR {where}: caracteres que la fuente no tiene: {bad}")
                errors += 1
            for p in fit(en, es, limits_for(path), m)[1]:
                print(f"AVISO {where}: {p}: {es!r}")
                warnings += 1
    print(f"{done}/{total} traducidas, {errors} errores, {warnings} avisos")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
