# Montage d'un film de mariage Studio Bethel

## Intention

Le film fait **revivre le mariage avec émotion**. On ne colle pas les « plus beaux plans » : chaque
séquence a une fonction dans l'histoire (installer, faire monter, faire respirer, toucher, célébrer,
conclure). Un moment vrai et imparfait vaut mieux qu'un plan parfait sans émotion.

## Modèle de film validé (≈ 15:00, timeline 25p)

| Section | Dossiers sources | Durée cible | Couleur | `rhythm` | Intention |
|---|---|---|---|---|---|
| Ouverture | meilleurs moments de tout le mariage | 0:45 | Blue | music | accrocher : une phrase forte (vœux, témoignage) sur des ralentis |
| Préparatifs | 01_PREPARATIFS, 06_PLANS_DE_COUPE | 1:30 | Cyan | music | installer : lieux, détails, tenues, complicité, attente |
| Mairie | 02_MAIRIE | 1:30 | Green | speech | officialiser : consentements et paroles des mariés en entier |
| Cérémonie | 03_CEREMONIE | 3:30 | Yellow | speech | le cœur : entrée, vœux, alliances, bénédiction, baiser, sortie |
| Témoignages | 05_TEMOIGNAGES | 2:30 | Purple | speech | toucher : une phrase forte par personne (5 personnes ou plus) |
| Réception | 04_RECEPTION | 4:00 | Pink | music | célébrer : entrée, danses, discours demandés, réjouissances |
| Final | moment émotion + générique | 1:15 | Red | music | conclure : regard, étreinte, dernière phrase, sortie en musique |

Mets la durée cible dans `target` (secondes) pour que `plan_tools.py` signale les écarts. Section
absente : redistribue son temps. On dépasse 15 min **seulement** si la matière est forte (20 max,
25 en dernier recours).

## Règles de sélection (validées par l'équipe)

- La caméra **master** passe en priorité pour les paroles.
- Un bon plan : bien exposé, net, stable, pertinent, visage visible. Utilise `shots.json` :
  évite `tres_tremble` et `flou_probable` sauf moment unique (alors note-le pour le monteur) ;
  prends l'extrait autour de `most_stable_t` quand c'est possible.
- Parole importante mais image mauvaise : garde la parole en piste 1 et couvre l'image en piste 2
  (`track: 2`, `at`) jusqu'à ce que l'image redevienne bonne.
- **Jamais coupés** (`keep_whole: true`) : paroles des mariés à la mairie, échange des vœux, moment
  demandé par le monteur, prise de parole voulue par les mariés.
- **Resserrés** : inserts, émotion, déco, danses, réjouissances (2 à 4 s par plan, plus court au climax).
- Témoignages : une phrase forte par personne, phrase entière.
- Montre les invités venus de loin et les surprises (danse, réactions, accolades), même sans parole.
- Ralentis : les 100p sont lus à 25 % (2 s de source = 8 s à l'écran), les 50p à 50 %. À réserver
  aux danses, déco, tenues, détails, regards. Pas de son sur un ralenti.
- Ne réutilise pas deux fois le même passage (le contrôle le signale).
- Varie les valeurs de plan : large → moyen → serré → détail ; évite deux plans de même valeur et
  même axe à la suite (saute visuelle).
- Raccords : coupe dans le mouvement ou sur un regard ; ne coupe pas au milieu d'un mouvement de
  caméra qui démarre.

## Construction avec la musique

- Une section `rhythm: "music"` : son des plans coupé par défaut, coupes calées automatiquement sur
  les temps (`compile` déplace une coupe de 0,48 s au plus ; la dernière coupe de la section vise un
  premier temps de mesure).
- Place les parties du morceau sur l'histoire : intro calme pour installer, montée pour l'attente,
  **climax du morceau (`music.json` → `climax`) sur le moment le plus fort** de la section.
- Respiration : après un moment fort, laisse 2 à 4 s d'ambiance ou un plan plus long.
- Sous une parole, la musique reste discrète (le monteur baissera le niveau ; note-le dans `notes_monteur`).
- Enchaîner deux morceaux : fais-les se chevaucher de 2 à 4 s (ils vont automatiquement sur A3 et A4)
  avec `fade_out` sur le premier et `fade_in` sur le second.
- Règle `out` de chaque musique sur la fin réelle de ses images (le contrôle signale une musique qui
  dépasse).

## Sections `rhythm: "speech"`

Le montage suit la parole : plans de la caméra master en piste 1 (son gardé), plans de réaction et
de détails en piste 2 par-dessus. Pas de calage sur la musique.

## Livrables annexes (pas encore automatisés)

Teaser 30 s, reels verticaux 30-50 s, version 3 min : à faire à partir de l'ébauche validée.
