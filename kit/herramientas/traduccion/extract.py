"""Extrae los textos del juego a ficheros de traducción JSONL.

Uso:
    python extract.py <dir_desempaquetado> <dir_traduccion> [--block 500]

<dir_desempaquetado> es la salida de `rf2tool unpack` (contiene files/res/obj/*.eng).
Por cada fichero .eng se escriben sus cadenas **únicas**, en orden de primera
aparición, como líneas JSON {"i": índice, "en": "original", "es": ""}:

    <dir_traduccion>/<Fichero>.jsonl                  ficheros pequeños
    <dir_traduccion>/rf2mc/NNNN.jsonl                 guion principal, en bloques

Si un fichero de traducción ya existe, se conservan las traducciones ("es") ya hechas
y solo se añaden las cadenas nuevas.
"""
import argparse
import json
import os

from rf2text import read_text

BIG = {"rf2mc"}  # ficheros que se dividen en bloques


def load_jsonl(path):
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    e = json.loads(line)
                    out[e["en"]] = e.get("es", "")
    return out


def write_jsonl(path, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def unique_entries(strings):
    seen, out = set(), []
    for i, s in enumerate(strings):
        if s is None or s.strip() == "" or s in seen:
            continue
        seen.add(s)
        out.append({"i": i, "en": s, "es": ""})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("unpacked")
    ap.add_argument("outdir")
    ap.add_argument("--block", type=int, default=500)
    a = ap.parse_args()
    objdir = os.path.join(a.unpacked, "files", "res", "obj")
    total = 0
    for name in sorted(os.listdir(objdir)):
        if not name.endswith(".eng"):
            continue
        base = name[:-4]
        entries = unique_entries(read_text(open(os.path.join(objdir, name), "rb").read()))
        total += len(entries)
        if base in BIG:
            for k in range(0, len(entries), a.block):
                path = os.path.join(a.outdir, base, f"{k // a.block:04d}.jsonl")
                old = load_jsonl(path)
                chunk = entries[k:k + a.block]
                for e in chunk:
                    e["es"] = old.get(e["en"], "")
                write_jsonl(path, chunk)
        else:
            path = os.path.join(a.outdir, base + ".jsonl")
            old = load_jsonl(path)
            for e in entries:
                e["es"] = old.get(e["en"], "")
            write_jsonl(path, entries)
        print(f"{name}: {len(entries)} cadenas únicas")
    print(f"total: {total}")


if __name__ == "__main__":
    main()
