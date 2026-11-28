"""Chercher un aliment dans la table Ciqual 2025 et calculer un repas.

Usage (depuis la racine du dépôt) :
  python3 outil/ciqual.py cherche riz basmati
      -> code, aliment et valeurs pour 100 g de chaque aliment contenant tous les mots
  python3 outil/ciqual.py calcule 36017:135 9119:115 20057:200 17270:10
      -> détail et total pour ces quantités (code Ciqual:grammes)

Attention cru / cuit : un poids cru se calcule avec l'aliment « cru », un poids cuit avec l'aliment « cuit ».
"""
import csv
import os
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "..", "donnees", "ciqual", "ciqual-2025-macros.csv")
COLS = [
    ("kcal", "Énergie (kcal/100 g)"),
    ("protéines g", "Protéines (g/100 g)"),
    ("glucides g", "Glucides (g/100 g)"),
    ("lipides g", "Lipides (g/100 g)"),
    ("fibres g", "Fibres alimentaires (g/100 g)"),
]


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def table():
    with open(CSV, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(v):
    return float(v) if v not in ("", None) else None


def fmt(v):
    return "n.r." if v is None else f"{v:g}"


def cherche(mots):
    mots = [norm(m) for m in mots]
    for r in table():
        nom = norm(r["Aliment"])
        if all(m in nom for m in mots):
            vals = " | ".join(f"{k} {fmt(num(r[c]))}" for k, c in COLS)
            print(f"{r['Code Ciqual']} | {r['Aliment']} | pour 100 g : {vals}")


def calcule(items):
    t = {r["Code Ciqual"]: r for r in table()}
    total = {k: 0.0 for k, _ in COLS}
    manque = set()
    for it in items:
        code, g = it.split(":")
        r = t.get(code)
        if r is None:
            sys.exit(f"Code Ciqual inconnu : {code}")
        g = float(g)
        parts = []
        for k, c in COLS:
            v = num(r[c])
            if v is None:
                manque.add(k)
                parts.append(f"{k} n.r.")
            else:
                total[k] += v * g / 100
                parts.append(f"{k} {v * g / 100:.1f}")
        print(f"{g:g} g {r['Aliment']} ({code}) : " + " | ".join(parts))
    print("TOTAL : " + " | ".join(f"{k} {v:.1f}" for k, v in total.items()))
    if manque:
        print("Valeur non renseignée dans Ciqual pour : " + ", ".join(sorted(manque)))


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("cherche", "calcule"):
        sys.exit(__doc__)
    (cherche if sys.argv[1] == "cherche" else calcule)(sys.argv[2:])
