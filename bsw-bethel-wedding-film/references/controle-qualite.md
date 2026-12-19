# Contrôle qualité de l'ébauche

À faire après `build_timeline.py`, avant de rendre la main au monteur. Note chaque point dans
`_BSW/rapport_BSW.md` : ✅ vérifié, ⚠️ à vérifier par le monteur, ❌ problème.

## Vérifiable par toi (fichiers et journal)

- `build_log.json` : aucun placement refusé, nombre d'éléments par piste = celui de `edl.json`.
- Tous les médias importés (aucun « média absent »).
- Ralentis conformés (sinon liste `ralentis_a_faire`).
- Espace couleur réglé sur tous les clips (sinon liste `espace_couleur_a_regler`).
- Stabilisations réussies (sinon liste dans `problems`).
- Durées par section proches des cibles ; durée totale annoncée au monteur.
- `plan_tools.py check` sans erreur de parole coupée.
- Musiques : aucune ne dépasse la fin des images ; enchaînements avec fondus.

## À vérifier par le monteur dans DaVinci (donne-lui la liste)

- Lecture complète : médias hors ligne (rouge), images noires involontaires, sauts d'image.
- Paroles : début et fin de chaque phrase gardée, niveau des voix, musique sous les paroles.
- Audio écrêté (vumètres dans le rouge) ; niveau de diffusion visé (ex. −14 LUFS pour le web).
- Synchro image/son sur les plans avec son séparé.
- Stabilisation : bords, déformations, visages.
- Couleur : raccord entre caméras, peaux, hautes lumières de la robe.
- Fondus et fondus enchaînés : durée, pas de flash.
- Droits des musiques confirmés avant livraison.
- Réglages d'export (cadence 25, résolution, débit) et test de lecture sur téléphone.
