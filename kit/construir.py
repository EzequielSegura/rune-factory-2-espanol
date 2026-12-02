"""Construye Rune Factory 2 traducido a partir de TU copia del juego (USA, CRC32 75B65AFD).

Uso:
    python construir.py <rom.nds> [--idioma es]   genera salida/rf2_<idioma>.nds y .bps
    python construir.py comprobar [--idioma es]   revisa los textos sin generar la ROM
    python construir.py exportar [--idioma es]    guarda tu trabajo en idiomas/<idioma>

La primera vez se crea trabajo/<idioma>/ a partir de idiomas/<idioma>/ y de tu ROM:
    trabajo/<idioma>/textos/    textos con el inglés al lado ("en") y la traducción ("es")
    trabajo/<idioma>/graficos/  imágenes completas y rotulos.py
Edita siempre trabajo/<idioma>/. Si quieres empezar de cero, borra esa carpeta.
Un idioma sin carpeta en idiomas/ empieza sin traducir (todo saldrá en inglés).
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "herramientas")
TR = os.path.join(TOOLS, "traduccion")
GR = os.path.join(TOOLS, "graficos")
RF2TOOL = os.path.join(TOOLS, "rf2tool.exe" if os.name == "nt" else "rf2tool")
WORK = os.path.join(HERE, "trabajo")
ORIGINAL = os.path.join(WORK, "original")
CRC_USA = 0x75B65AFD

sys.path.insert(0, GR)


def run(*args):
    cmd = [str(a) for a in args]
    if cmd[0].endswith(".py"):
        cmd.insert(0, sys.executable)
    r = subprocess.run(cmd)
    if r.returncode:
        sys.exit(f"\nERROR: falló {os.path.basename(cmd[1] if cmd[0] == sys.executable else cmd[0])} "
                 f"(código {r.returncode}); revisa los mensajes de arriba.")


def crc32_file(path):
    crc = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 22)
            if not b:
                return crc
            crc = zlib.crc32(b, crc)


def unpack(rom, dst):
    shutil.rmtree(dst, ignore_errors=True)
    run(RF2TOOL, "unpack", rom, dst)


def objdir(unpacked):
    return os.path.join(unpacked, "files", "res", "obj")


def need_original():
    if not os.path.exists(os.path.join(objdir(ORIGINAL), "rf2Font.NFTR")):
        sys.exit("ERROR: todavía no hay una ROM desempaquetada en trabajo/original.\n"
                 "Ejecuta primero:  python construir.py <tu_rom.nds>")


def group(rel):
    """Fichero del juego al que pertenece un .jsonl (los bloques del guion son uno solo)."""
    parts = rel.replace("\\", "/").split("/")
    return parts[0] if len(parts) > 1 else os.path.splitext(parts[0])[0]


def jsonl_files(d):
    return sorted(glob.glob(os.path.join(d, "*.jsonl")) + glob.glob(os.path.join(d, "*", "*.jsonl")))


def prepare(lang):
    """Crea trabajo/<idioma> a partir de idiomas/<idioma> y de la ROM original."""
    work = os.path.join(WORK, lang)
    if os.path.isdir(work):
        return work
    src = os.path.join(HERE, "idiomas", lang)
    print(f"\n== Preparando trabajo/{lang} ==")
    textos = os.path.join(work, "textos")
    run(os.path.join(TR, "extract.py"), ORIGINAL, textos)
    # Traducciones del paquete: solo {"i", "es"}; se rellenan por fichero e índice.
    trans = {}
    for p in jsonl_files(os.path.join(src, "textos")):
        g = group(os.path.relpath(p, os.path.join(src, "textos")))
        with open(p, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    e = json.loads(line)
                    trans.setdefault(g, {})[e["i"]] = e["es"]
    filled = 0
    for p in jsonl_files(textos):
        t = trans.get(group(os.path.relpath(p, textos)), {})
        with open(p, encoding="utf-8") as f:
            entries = [json.loads(l) for l in f if l.strip()]
        for e in entries:
            if e["i"] in t:
                e["es"] = t[e["i"]]
                filled += 1
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            for e in entries:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"{filled} textos traducidos incorporados")
    graf = os.path.join(work, "graficos")
    os.makedirs(graf, exist_ok=True)
    if os.path.exists(os.path.join(src, "graficos", "rotulos.py")):
        shutil.copy(os.path.join(src, "graficos", "rotulos.py"), graf)
    from difpng import componer
    for p in sorted(glob.glob(os.path.join(src, "graficos", "*.png"))):
        componer(ORIGINAL, p, os.path.join(graf, os.path.basename(p)))
        print(f"imagen {os.path.basename(p)}")
    if not os.path.isdir(src):
        print(f"(no hay idiomas/{lang}: empiezas una traducción nueva, todo está sin traducir)")
    return work


def build(rom, lang, force):
    if not os.path.exists(rom):
        sys.exit(f"ERROR: no encuentro la ROM {rom}")
    crc = crc32_file(rom)
    if crc != CRC_USA:
        msg = (f"La ROM tiene CRC32 {crc:08X}; se esperaba {CRC_USA:08X} "
               "(Rune Factory 2 USA sin modificar).")
        if not force:
            sys.exit("ERROR: " + msg + "\nSi sabes lo que haces, repite con --forzar.")
        print("AVISO: " + msg)
    if not os.path.exists(os.path.join(objdir(ORIGINAL), "rf2Font.NFTR")):
        print("== Desempaquetando tu ROM (solo la primera vez) ==")
        unpack(rom, ORIGINAL)
    work = prepare(lang)
    tmp = os.path.join(WORK, f"rom_{lang}")
    print("\n== Copia de trabajo de la ROM ==")
    unpack(rom, tmp)
    print("\n== Textos ==")
    run(os.path.join(TR, "build.py"), tmp, os.path.join(work, "textos"),
        "--report", os.path.join(work, "informe.txt"))
    print("\n== Gráficos ==")
    run(os.path.join(GR, "aplicar.py"), tmp, os.path.join(work, "graficos"))
    out_dir = os.path.join(HERE, "salida")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"rf2_{lang}.nds")
    print("\n== ROM y parche ==")
    run(RF2TOOL, "pack", tmp, out)
    run(os.path.join(TR, "bps.py"), "make", rom, out, out[:-4] + ".bps")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nListo:\n  {out}\n  {out[:-4]}.bps\n"
          f"Textos rechazados o que no caben: {os.path.join(work, 'informe.txt')}")


def check(lang):
    need_original()
    work = os.path.join(WORK, lang)
    if not os.path.isdir(work):
        sys.exit(f"ERROR: no existe trabajo/{lang}; genera primero la ROM con --idioma {lang}")
    files = jsonl_files(os.path.join(work, "textos"))
    r = subprocess.run([sys.executable, os.path.join(TR, "check.py"), *files,
                        "--font", os.path.join(objdir(ORIGINAL), "rf2Font.NFTR")])
    sys.exit(r.returncode)


def export(lang):
    """trabajo/<idioma> -> idiomas/<idioma>, sin el texto inglés ni las imágenes originales."""
    need_original()
    work = os.path.join(WORK, lang)
    if not os.path.isdir(work):
        sys.exit(f"ERROR: no existe trabajo/{lang}")
    dst = os.path.join(HERE, "idiomas", lang)
    for sub in ("textos", "graficos"):
        shutil.rmtree(os.path.join(dst, sub), ignore_errors=True)
    n = 0
    textos = os.path.join(work, "textos")
    for p in jsonl_files(textos):
        rel = os.path.relpath(p, textos)
        with open(p, encoding="utf-8") as f:
            entries = [json.loads(l) for l in f if l.strip()]
        keep = [{"i": e["i"], "es": e["es"]} for e in entries if e.get("es")]
        if not keep:
            continue
        q = os.path.join(dst, "textos", rel)
        os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, "w", encoding="utf-8", newline="\n") as f:
            for e in keep:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        n += len(keep)
    graf = os.path.join(dst, "graficos")
    os.makedirs(graf, exist_ok=True)
    if os.path.exists(os.path.join(work, "graficos", "rotulos.py")):
        shutil.copy(os.path.join(work, "graficos", "rotulos.py"), graf)
    from difpng import crear
    imgs = 0
    for p in sorted(glob.glob(os.path.join(work, "graficos", "*.png"))):
        crear(ORIGINAL, p, os.path.join(graf, os.path.basename(p)))
        imgs += 1
    print(f"idiomas/{lang}: {n} textos traducidos y {imgs} imágenes (solo los píxeles cambiados).\n"
          f"Puedes compartir esa carpeta: no contiene el texto ni las imágenes originales.")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # en orden con los subprocesos
    ap =argparse.ArgumentParser(description="Construye Rune Factory 2 traducido.",
                                 epilog="Ver GUIA.md para más detalles.")
    ap.add_argument("orden", help="ruta de tu ROM, 'comprobar' o 'exportar'")
    ap.add_argument("--idioma", default="es", help="carpeta de idiomas/ (por defecto es)")
    ap.add_argument("--forzar", action="store_true", help="aceptar una ROM con otro CRC32")
    a = ap.parse_args()
    if not os.path.exists(RF2TOOL):
        sys.exit(f"ERROR: falta {RF2TOOL} (en Linux/macOS, compílalo desde herramientas/rf2tool_src)")
    if a.orden == "comprobar":
        check(a.idioma)
    elif a.orden == "exportar":
        export(a.idioma)
    else:
        build(a.orden, a.idioma, a.forzar)


if __name__ == "__main__":
    main()
