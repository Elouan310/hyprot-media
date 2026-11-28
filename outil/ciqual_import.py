"""Convertit le fichier Excel de la table Ciqual en CSV pour le dépôt.

Usage : python3 outil/ciqual_import.py <table-ciqual.xlsx> donnees/ciqual
Produit :
  ciqual-2025-complet.csv  toutes les colonnes du fichier
  ciqual-2025-macros.csv   colonnes utiles pour HYPROT (énergie, macros, fibres, sucres, sel)
Valeurs pour 100 g de partie comestible ; cellule vide = non renseigné.
"""
import csv
import os
import sys

import openpyxl

FEUILLE = "Table Ciqual 2025"
MACROS = [
    "Code Ciqual", "Aliment", "Groupe", "Sous-groupe", "Sous-sous-groupe",
    "Énergie (kcal/100 g)", "Énergie (kJ/100 g)", "Eau (g/100 g)",
    "Protéines (g/100 g)", "Glucides (g/100 g)", "Lipides (g/100 g)",
    "Fibres alimentaires (g/100 g)", "Sucres totaux (g/100 g)",
    "Acides gras saturés (g/100 g)", "Sel (g/100 g)",
]


def cell(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    wb = openpyxl.load_workbook(src, read_only=True)
    rows = list(wb[FEUILLE].iter_rows(values_only=True))
    hdr = [str(h) for h in rows[0]]
    data = [r for r in rows[1:] if r[0] is not None]
    idx = [hdr.index(c) for c in MACROS]
    with open(os.path.join(out, "ciqual-2025-complet.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(hdr)
        for r in data:
            w.writerow([cell(v) for v in r])
    with open(os.path.join(out, "ciqual-2025-macros.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(MACROS)
        for r in data:
            w.writerow([cell(r[i]) for i in idx])
    print(f"{len(data)} aliments, {len(hdr)} colonnes")


if __name__ == "__main__":
    main()
