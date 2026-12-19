# Image : S-Log3, exposition, cohérence, stabilisation

Rushs Studio Bethel : Sony FX3 et A7 IV en **S-Log3 / S-Gamut3.Cine**, FX3 en **Cine EI**,
100p pour les ralentis, 25p pour les discours. Timeline 25p.

## Ce que fait le skill, ce qui reste au monteur

| Le skill fait | Le monteur fait |
|---|---|
| Gestion couleur : S-Gamut3.Cine/S-Log3 → DaVinci Wide Gamut/Intermediate → Rec.709 Gamma 2.4 | Équilibrage plan par plan (exposition, balance des blancs) |
| Ou, en mode LUT : LUT Sony sur le nœud 1 | Raccord entre caméras et le look du film |
| Un groupe couleur par caméra (CAM_A, CAM_B…) pour étalonner une caméra d'un coup | Peaux, ciel, fenêtres (masques, qualifications) |
| Signale les plans sous/surexposés et écrêtés (`shots.json`) | Réduction de bruit sur les plans sombres |
| Stabilise les plans tremblés | Vérifie les bords et le rendu de la stabilisation |

L'API de DaVinci ne permet pas de créer des nœuds ni de régler les roues de couleur : l'étalonnage
fin reste manuel (voir `davinci-api.md`).

## Pourquoi la gestion couleur plutôt qu'une LUT

- On étalonne **avant** la conversion vers Rec.709 : les hautes lumières (robe blanche, fenêtres) se
  récupèrent au lieu d'être écrêtées par la LUT.
- Toutes les caméras arrivent dans le même espace de travail : raccord plus simple.
- Mode LUT : la LUT est posée sur le nœud 1 ; **ajoute un nœud avant elle** pour corriger l'exposition et
  la balance (sinon tu corriges une image déjà écrêtée). LUT conseillée :
  `Sony/SLog3SGamut3.CineToLC-709TypeA.cube` (fournie avec DaVinci).

Si le script n'arrive pas à régler l'espace d'entrée d'un clip, il le liste (`espace_couleur_a_regler`) :
clic droit sur le clip › Input Color Space › S-Gamut3.Cine/S-Log3.

## Exposition en S-Log3 et Cine EI

- En S-Log3 bien exposé, un gris moyen est vers 41 % et une peau claire à moyenne vers 45-55 %. Une
  image Log paraît grise : c'est normal.
- **Cine EI** : la FX3 enregistre toujours à son ISO de base (800 ou 12800). L'EI réglé ne change que
  l'aperçu. Si l'opérateur a réglé un EI plus bas que la base (ex. EI 400 sur base 800) et exposé
  « à l'œil », l'image enregistrée est **plus claire d'autant** (ici +1 diaphragme). C'est voulu : moins
  de bruit. En étalonnage, il faut **baisser l'exposition** d'autant (ex. −1 en Exposition, palette HDR)
  avant tout autre réglage. Demande l'EI utilisé (question 6) et note-le dans le rapport.
- `shots.json` : `luma` < 0,22 → sous-exposé probable (bruit en remontant) ; `luma` > 0,68 ou `hi` > 3 %
  → surexposé ou écrêté (détails perdus dans les blancs, robe incluse). Ces valeurs sont des repères
  pour trier, pas des mesures d'oscilloscope.

## Cohérence entre caméras

FX3 et A7 IV en S-Log3 n'ont pas exactement le même rendu : étalonne une caméra de référence (la
master), puis raccorde l'autre groupe à elle sur un plan commun (même moment, même lumière). Contrôle
les peaux sur le vecteurscope (ligne des teintes chair).

## Export et affichage sur Mac

Écran du Mac : Préférences DaVinci › Général › « Use Mac display color profiles for viewers » activé,
sinon l'image paraît différente du rendu final. Un fichier Rec.709 Gamma 2.4 peut paraître délavé dans
QuickTime : c'est un problème de lecture, pas d'étalonnage. Teste toujours l'export sur un téléphone
avant de livrer.

## Stabilisation

- `analyze_shots.py` mesure les à-coups du cadre : un panoramique régulier ou un plan sur Ronin reste
  bas ; la marche à l'épaule et les micro-tremblements montent. `tremble_stabiliser` (score ≥ 1,2) →
  stabilisé automatiquement ; `tres_tremble` (≥ 3) → à remplacer si possible.
- Ces seuils ont été réglés sur des images de test : ajuste-les après les premiers vrais mariages
  (`SHAKE_LIMIT` / `SHAKE_BAD` dans `analyze_shots.py`).
- La stabilisation recadre l'image (léger zoom) : vérifie les bords, les visages coupés et les
  déformations sur les lignes droites. Ne stabilise pas un mouvement voulu (panoramique, travelling).
- Sur un ralenti 100p, la stabilisation donne en général un résultat très propre.
