# Format de `_BSW/plan.json` (v0.2)

```json
{
  "project_name": "BSW_2026-12-20_Awa_Kouame",
  "timeline_name": "BSW_ebauche_v0.2",
  "fps": 25,
  "resolution": [3840, 2160],
  "color": {"mode": "rcm"},
  "options": {"stabilize": "auto", "snap": true, "beat_markers": true},
  "sections": [
    {
      "name": "Ouverture", "color": "Blue", "rhythm": "music", "target": 45,
      "music": [
        {"file": "/chemin/absolu/08_MUSIQUE/morceau1.wav", "in": 12.0, "out": 75.0, "at": 0,
         "fade_in": 1.0, "fade_out": 2.0, "why": "intro douce puis montée"}
      ],
      "clips": [
        {"file": "/chemin/absolu/05_TEMOIGNAGES/MERE.mp4", "in": 41.2, "out": 46.8, "audio": true,
         "keep_whole": true, "why": "phrase forte de la mère"},
        {"file": "/chemin/absolu/04_RECEPTION/CAM_B/C0044.MP4", "in": 3.0, "out": 5.0,
         "why": "ralenti danse"},
        {"file": "/chemin/absolu/01_PREPARATIFS/CAM_A/C0012.MP4", "in": 8.0, "out": 10.5,
         "track": 2, "at": 1.0, "why": "détail alliances par-dessus la phrase"}
      ]
    }
  ],
  "notes_monteur": ["baisser la musique sous la phrase de la mère"]
}
```

## Champs

| Champ | Où | Sens |
|---|---|---|
| `color.mode` | plan | `rcm` (gestion couleur DaVinci, recommandé), `lut` (LUT Sony sur le nœud 1) ou `none` |
| `color.lut` | plan | LUT relative au dossier LUT de DaVinci (mode `lut`), défaut `Sony/SLog3SGamut3.CineToLC-709TypeA.cube` |
| `options.stabilize` | plan | `auto` (plans signalés tremblés), `plan` (seulement `stabilize: true`), `off` |
| `options.snap` | plan | caler les coupes des sections `music` sur les temps (défaut oui) |
| `rhythm` | section | `music`, `speech` ou `free` |
| `target` | section | durée visée en secondes (contrôle) |
| `music[].at` | section | début du morceau en secondes **depuis le début de la section** |
| `file` | plan / musique | chemin **absolu**, exactement comme dans `inventory.json` |
| `in`, `out` | plan | secondes dans le fichier source, à sa cadence d'origine |
| `track` | plan | `1` = histoire, mis bout à bout ; `2`, `3`… = par-dessus, placé à `at` |
| `at` | plan piste 2+ ou son séparé | secondes depuis le début de la section |
| `audio` | plan | garder le son du plan (défaut : oui, sauf section `music` et ralentis) |
| `keep_whole` | plan | parole à ne jamais couper : une coupe en pleine phrase devient une erreur |
| `slowmo` | plan | `false` pour lire un 50p/100p en vitesse réelle (défaut : ralenti) |
| `stabilize` | plan | forcer (`true`) ou interdire (`false`) la stabilisation de ce plan |
| `fade_in`, `fade_out` | plan audio / musique | fondus du son en secondes |
| `why` | partout | raison du choix (reprise dans le rapport) |

Un fichier de `07_SON/` (son séparé) se met dans `clips` avec `at` : il va en piste A2.

## Durée à l'écran

- 25p : `out − in`.
- 50p en ralenti : `(out − in) × 2` ; 100p en ralenti : `(out − in) × 4`.
- 29,97p / 30p (téléphone, drone) : vitesse réelle.
`plan_tools.py compile` fait ces calculs en images entières ; ne les fais pas de tête.
