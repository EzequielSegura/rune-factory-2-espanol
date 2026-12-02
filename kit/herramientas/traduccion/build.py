"""Genera los ficheros .eng traducidos a partir de las traducciones JSONL.

Uso:
    python build.py <dir_desempaquetado> <dir_traduccion> [--report informe.txt]

Sobrescribe files/res/obj/*.eng dentro de <dir_desempaquetado> (haz antes una copia
o desempaqueta de nuevo: `rf2tool unpack`). Por cada cadena original:

- Si no hay traducción, se deja en inglés.
- Si la traducción pierde o cambia marcadores ＠…＠, o usa caracteres que la fuente no
  tiene, se deja en inglés y se avisa (un marcador mal escrito podría colgar el juego).
- Si alguna línea no cabe, se recoloca el párrafo al ancho en píxeles de la fuente del
  juego (rf2Font.NFTR). El ancho y el número de líneas máximos salen del propio texto
  inglés de cada fichero (lo que el juego ya muestra sin problemas).
"""
import argparse
import collections
import glob
import json
import os
import re

from rf2text import PLACEHOLDER, Font, placeholders, read_text, write_text

# Ancho estimado de cada marcador al sustituirse (el inglés ya se maquetó con ellos).
PLACEHOLDER_WIDTHS = [("数字", 20), ("アイテム", 72), ("マップ", 72)]
DEFAULT_PLACEHOLDER_WIDTH = 48  # nombres de personaje, monstruo, granja


class Measure:
    def __init__(self, font):
        self.font = font

    def width(self, line):
        w = 0
        for part in re.split("(" + PLACEHOLDER.pattern + ")", line):
            if PLACEHOLDER.fullmatch(part):
                w += next((pw for key, pw in PLACEHOLDER_WIDTHS if key in part), DEFAULT_PLACEHOLDER_WIDTH)
            elif part:
                w += self.font.width(part)
        return w


def percentile(values, p):
    v = sorted(values)
    return v[min(len(v) - 1, int(len(v) * p))] if v else 0


def load_translations(tdir, base):
    paths = sorted(glob.glob(os.path.join(tdir, base, "*.jsonl")))
    single = os.path.join(tdir, base + ".jsonl")
    if os.path.exists(single):
        paths.append(single)
    out = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                e = json.loads(line)
                if e.get("es"):
                    out[e["en"]] = (e["es"], f"{os.path.basename(p)}:{n}")
    return out


def wrap(text, limit, measure):
    """Recoloca cada párrafo (separados por línea en blanco) al ancho `limit`."""
    out = []
    for para in text.split("\n\n"):
        words = " ".join(l.strip() for l in para.split("\n")).split()
        line = ""
        lines = []
        for w in words:
            cand = w if not line else line + " " + w
            if measure.width(cand) <= limit or not line:
                line = cand
            else:
                lines.append(line)
                line = w
        lines.append(line)
        out.append("\n".join(lines))
    return "\n\n".join(out)


def file_limits(english, measure):
    """Límites de un fichero, sacados de su texto inglés (cadenas únicas): ancho máximo en
    píxeles y número de líneas (percentil 99,5) y si admite varias líneas."""
    en = sorted({s for s in english if s and s.strip()})
    lines = [l for s in en for l in s.split("\n")]
    width = max(percentile([measure.width(l) for l in lines], 0.995), 120)
    count = max(percentile([text_lines(s) for s in en], 0.99), 1)
    return width, count, any("\n" in s for s in en)


def text_lines(s):
    """Líneas visibles (un salto de línea final no ocupa una línea más)."""
    return len(s.rstrip("\n").split("\n"))


def fit(en, es, limits, measure):
    """Aplica a la traducción `es` de `en` el recolocado que hará el juego final.
    Devuelve (texto final, lista de problemas, si se recolocó). Cada cadena puede usar
    lo que ya usaba el inglés aunque supere los límites del fichero."""
    width_limit, line_limit, multi_line = limits
    en_lines = en.split("\n")
    wl = max(width_limit, max(measure.width(l) for l in en_lines))
    ll = max(line_limit, text_lines(en))
    problems = []
    wrapped = False
    if any(measure.width(l) > wl for l in es.split("\n")):
        if multi_line:
            es = wrap(es, wl, measure)
            wrapped = True
        if any(measure.width(l) > wl for l in es.split("\n")):
            problems.append(f"línea demasiado ancha (> {wl}px)")
    n = text_lines(es)
    if n > ll:
        problems.append(f"{n} líneas tras recolocar (máx. {ll})")
    return es, problems, wrapped


def build_file(name, strings, trans, measure, font, issues):
    limits = file_limits(strings, measure)
    stats = collections.Counter()
    out = []
    for idx, s in enumerate(strings):
        if s is None or s.strip() == "":
            out.append(s)
            continue
        t = trans.get(s)
        if not t:
            stats["sin traducir"] += 1
            out.append(s)
            continue
        es, where = t
        es = es.replace("\r\n", "\n")
        if placeholders(es) != placeholders(s):
            issues.append(f"{name}[{idx}] ({where}): marcadores distintos {placeholders(s)} -> {placeholders(es)}")
            stats["rechazadas"] += 1
            out.append(s)
            continue
        missing = sorted({c for c in PLACEHOLDER.sub("", es) if c not in "\n\t" and not font.has(c)})
        if missing:
            issues.append(f"{name}[{idx}] ({where}): caracteres sin glifo {missing}")
            stats["rechazadas"] += 1
            out.append(s)
            continue
        es, problems, wrapped = fit(s, es, limits, measure)
        if wrapped:
            stats["recolocadas"] += 1
        for p in problems:
            issues.append(f"{name}[{idx}] ({where}): {p}: {es!r}")
        if problems:
            stats["desbordan"] += 1
        stats["traducidas"] += 1
        out.append(es)
    return out, stats, limits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("unpacked")
    ap.add_argument("tdir")
    ap.add_argument("--report", default=None)
    a = ap.parse_args()
    objdir = os.path.join(a.unpacked, "files", "res", "obj")
    font = Font(open(os.path.join(objdir, "rf2Font.NFTR"), "rb").read())
    measure = Measure(font)
    issues = []
    total = collections.Counter()
    for path in sorted(glob.glob(os.path.join(objdir, "*.eng"))):
        name = os.path.basename(path)
        strings = read_text(open(path, "rb").read())
        trans = load_translations(a.tdir, name[:-4])
        out, stats, limits = build_file(name, strings, trans, measure, font, issues)
        open(path, "wb").write(write_text(out))
        total.update(stats)
        print(f"{name:34s} {dict(stats)}  (máx. {limits[0]}px, {limits[1]} líneas)")
    print("TOTAL", dict(total))
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(issues) + "\n")
        print(f"{len(issues)} avisos en {a.report}")


if __name__ == "__main__":
    main()
