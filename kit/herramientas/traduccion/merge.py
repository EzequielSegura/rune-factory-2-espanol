"""Incorpora traducciones parciales a un fichero de traducción JSONL.

Uso:
    python merge.py <bloque.jsonl> <parte.jsonl> [<parte2.jsonl> ...] [--clean]

Cada parte tiene líneas {"i": índice, "es": "traducción"} (solo el índice y el texto
español: así quien traduce no tiene que reescribir el inglés). Se rellenan las entradas
del bloque con el mismo "i", se valida el resultado con check.py y, con --clean, se
borran las partes si todo fue bien. Las partes con errores de JSON se indican con su
número de línea.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252
    args = [a for a in sys.argv[1:] if a != "--clean"]
    clean = "--clean" in sys.argv
    if len(args) < 2:
        print(__doc__)
        sys.exit(2)
    block, parts = args[0], args[1:]
    with open(block, encoding="utf-8") as f:
        entries = [json.loads(l) for l in f if l.strip()]
    by_i = {e["i"]: e for e in entries}
    bad = 0
    applied = 0
    for p in parts:
        with open(p, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    e = json.loads(line)
                    i, es = e["i"], e["es"]
                except Exception as ex:  # noqa: BLE001
                    print(f"ERROR {os.path.basename(p)}:{n}: {ex}")
                    bad += 1
                    continue
                if i not in by_i:
                    print(f"ERROR {os.path.basename(p)}:{n}: el índice {i} no está en {os.path.basename(block)}")
                    bad += 1
                    continue
                by_i[i]["es"] = es
                applied += 1
    with open(block, "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    missing = [e["i"] for e in entries if not e.get("es")]
    print(f"{applied} traducciones incorporadas; faltan {len(missing)}" +
          (f" (índices {missing[:20]}{'...' if len(missing) > 20 else ''})" if missing else ""))
    r = subprocess.run([sys.executable, os.path.join(HERE, "check.py"), block])
    if clean and bad == 0 and r.returncode == 0:
        for p in parts:
            os.remove(p)
    sys.exit(1 if bad or r.returncode else 0)


if __name__ == "__main__":
    main()
