"""Revisión de coherencia de la traducción.

Uso:
    python consistencia.py <dir_traduccion>            informe de variantes y regionalismos
    python consistencia.py <dir_traduccion> --apply    aplica las sustituciones seguras

Las sustituciones (SUSTITUCIONES) unifican términos que distintos traductores escribieron
de forma diferente; solo se aplican al texto corrido (guion y descripciones), nunca a
los ficheros de nombres, que son la referencia. REVISAR lista palabras que suelen ser
regionalismos: se informan para revisarlas a mano.
"""
import glob
import json
import os
import re
import sys

# Ficheros de nombres/etiquetas: son la referencia y no se tocan.
REFERENCIA = {"rf2TxtItemName", "rf2TxtMapName", "rf2TxtMonsterName", "rf2TxtMonsterCategory",
              "rf2TxtNpcName", "rf2TxtQuestName", "rf2TxtCalendar", "rf2TxtShopName",
              "rf2TxtDefaultName", "rf2TxtLessonNameTeacher01", "rf2TxtLessonNameTeacher02"}

SUSTITUCIONES = [
    (r"\bOmni-Puerta\b", "Puerta Omni"),
    (r"\bConcurso Monstruos\b", "Concurso de Monstruos"),
    (r"\bConcurso Aventura\b", "Concurso de Aventura"),
    (r"\bConcurso Cocina\b", "Concurso de Cocina"),
    (r"\bConcurso Comida\b", "Concurso de Comida"),
    (r"\bConcurso Doma\b", "Concurso de Doma"),
    (r"¿vale\?", "¿sí?"),
    (r"\bchaval(es)?\b", r"chico\1"),
    (r"\bzumo\b", "jugo"),
    (r"\bguay\b", "genial"),
    (r"\ble coges(\s+)el truco\b", r"le agarras\1la mano"),
    (r"\bcog(ido|ida)\b", r"tom\1"),
    (r"\bcoger\b", "tomar"),
    (r"\bla roña\b", "la mancha"),
    (r"\bal pilla-pilla\b", "a la mancha"),
    # «vale» como interjección (España) -> «de acuerdo»/«bueno». No toca «más vale»,
    # «vale la pena», «no vale», «vale 100G»...: solo cuando va seguido de puntuación.
    (r"\b([VvDd]-)?(?<![Mm]ás )(?<![Nn]o )(?<![Qq]ue )\b([Vv])ale(?=\s*(?:[.,!?…]|$))",
     lambda m: ("D-De acuerdo" if m.group(1) else ("De acuerdo" if m.group(2) == "V" else "de acuerdo"))),
]

REVISAR = [r"\bvale\b", r"\bcog(er|e|es|emos|en|í|ió|ido|ida|iste|erlo|erla)\b", r"\btío\b", r"\btía\b",
           r"\bordenador\b", r"\bvosotr[oa]s\b", r"\bpatatas?\b", r"\bpilla-pilla\b", r"\broña\b",
           r"\bmolar?\b", r"\bche\b", r"\bgüey\b", r"\bpibe\b", r"\bplaticar\b", r"\bcuate\b"]


def files(tdir):
    out = sorted(glob.glob(os.path.join(tdir, "*.jsonl")) + glob.glob(os.path.join(tdir, "rf2mc", "[0-9]*.jsonl")))
    return [f for f in out if os.path.basename(f)[:-6] not in REFERENCIA]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tdir = sys.argv[1]
    apply = "--apply" in sys.argv
    counts = {}
    review = {}
    for f in files(tdir):
        lines = open(f, encoding="utf-8").readlines()
        changed = False
        for n, line in enumerate(lines):
            e = json.loads(line)
            es = e.get("es", "")
            if not es:
                continue
            new = es
            for pat, rep in SUSTITUCIONES:
                new, k = re.subn(pat, rep, new)
                if k:
                    counts[pat] = counts.get(pat, 0) + k
            for pat in REVISAR:
                for m in re.finditer(pat, new, re.IGNORECASE):
                    review.setdefault(pat, []).append(f"{os.path.basename(f)}:{n + 1}: {new!r}")
            if new != es and apply:
                e["es"] = new
                lines[n] = json.dumps(e, ensure_ascii=False) + "\n"
                changed = True
        if changed:
            open(f, "w", encoding="utf-8", newline="\n").writelines(lines)
    print("Sustituciones" + (" aplicadas:" if apply else " pendientes:"))
    for pat, k in counts.items():
        print(f"  {pat}: {k}")
    print("Para revisar:")
    for pat, hits in review.items():
        print(f"  {pat}: {len(hits)}")
        for h in hits[:4]:
            print("     ", h[:140])


if __name__ == "__main__":
    main()
