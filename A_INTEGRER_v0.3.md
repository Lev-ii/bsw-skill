# BSW v0.3 — à intégrer dans le skill (v0.2 sur l'Asus)

Ajoute le **style maison** appris sur les films livrés « WEDDING DAKOU » et « Wedding Nancy & David » et les décisions de l'équipe du 03/12/2026 (25p, 15 à 20 min, 25 max, témoignages inclus).

## Fichiers à copier dans le skill

- `references/style-bethel.md` → `bsw-bethel-wedding-film/references/style-bethel.md`
- `references/analyse_dakou_brute.md` → même dossier (mesures brutes de l'export XML, pour mémoire)
- `scripts/analyze_reference.py` → `bsw-bethel-wedding-film/scripts/analyze_reference.py`

## Modifications à faire dans SKILL.md

1. **Étape 1 (questions au monteur)** : ajouter « Durée visée : 15 min (base) ou 20 min (matière riche) ? 25 min maximum, avec ton accord. » Garder 25p.
2. **Étape 5 (plan de montage)**, au début : « Lis `references/style-bethel.md`. Utilise son modèle en 9 sections (témoignages inclus) au lieu de l'ancien modèle en 7 sections, et applique ses règles de montage : plans de 1,5 à 3 s dans les parties musicales, parole en piste 1 coupée de réactions et de ralentis en piste 2, coupes franches, fondus au début et à la fin, chronologie de la journée. »
3. **Étape 5** : remplacer le tableau du modèle de film par celui de `style-bethel.md` (colonnes base 15 min / riche 20 min, couleurs des marqueurs).
4. **Étape 7 (rapport)** : ajouter la liste des plans proposés pour une poussée lente ou un recadrage serré, et la suite de musiques proposée par partie.
5. **Nouvelle commande « BSW analyse »** : quand le monteur fournit un film déjà livré, analyser le **rendu** (planches d'images toutes les 10 s, détection des coupes avec `ffmpeg … scdet`) et, s'il existe, l'XML (`<py> _BSW/analyze_reference.py <timeline.xml> _BSW/reference`). Le rendu fait foi pour les durées. Proposer ensuite au monteur les ajouts à `references/style-bethel.md`.
6. **README / Versions** : ajouter
   `v0.3 (03/12/2026) : style maison appris sur les films Dakou et Nancy & David ; modèle en 9 sections avec témoignages (15 min, 20 min si matière, 25 max) ; 25p ; script analyze_reference.py.`
