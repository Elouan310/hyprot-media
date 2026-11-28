### TABLE CIQUAL 2025

Composition nutritionnelle des aliments publiée par l'Anses* (ciqual.anses.fr), version 2025 : 3 484 aliments. Licence ouverte Etalab 2.0.

**Fichiers**
- `ciqual-2025-macros.csv` : code, nom, groupes, énergie (kcal et kJ), eau, protéines, glucides, lipides, fibres, sucres, acides gras saturés, sel. C'est le fichier à utiliser pour les posts.
- `ciqual-2025-complet.csv` : toutes les colonnes du fichier (minéraux, vitamines, acides gras…).
- `source/table-ciqual-2025.xlsx` : fichier Excel d'origine, fourni par GLENAT Elouan le 28/11/2026.
- Pour réimporter une nouvelle version : `python3 outil/ciqual_import.py <fichier.xlsx> donnees/ciqual`.

**Règles de lecture**
- Toutes les valeurs sont pour 100 g de partie comestible.
- Cellule vide : valeur non renseignée dans Ciqual. Ne jamais la remplacer par une estimation.
- 0 : valeur nulle ou « traces ».
- Valeurs « < x » de l'Anses (sous la limite de mesure) : reportées à x dans ce fichier.
- Cru et cuit sont deux aliments différents : un poids cru se calcule avec l'aliment « cru », un poids cuit avec l'aliment « cuit ».

**Outil**
- Chercher : `python3 outil/ciqual.py cherche riz basmati`
- Calculer un repas (code Ciqual:grammes) : `python3 outil/ciqual.py calcule 36017:135 9119:115 20057:200 17270:10`
- Exemple ci-dessus (exemple autorisé de la charte) : poulet filet cru 135 g, riz thaï ou basmati cru 115 g, brocoli cru 200 g, huile d'olive vierge extra 10 g = 706 kcal et 45,6 g de protéines.

#### Dictionnaire
Un astérisque (*) signale un sigle, expliqué ci-dessous.
- **Anses** : Agence nationale de sécurité sanitaire de l'alimentation, de l'environnement et du travail. C'est l'organisme public français qui gère la table Ciqual.
