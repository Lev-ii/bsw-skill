# AUDIT — BSW / Wedding Film Editor · 19/12/2026

Étape A et B du cahier des charges « Wedding Film Editor ». Aucune installation ni modification n'a
été faite sur le Mac. Les seules actions : lecture de noms de dossiers et listage (accordé) des dossiers
`Developer` et `LUT` de DaVinci.

## 1. Environnement détecté — Mac de création du skill (pas utilisé pour le montage)

| Élément | Constat | Comment |
|---|---|---|
| Machine | MacBook Pro « leviiiis-macbook-pro », **processeur Intel (x86_64)** | infos de l'app |
| macOS | non lisible (pas de terminal dans cette session) | — |
| Claude Desktop | installé, version 1.46388.4 | infos de l'app |
| Claude Code | installé via Homebrew (`/usr/local/Caskroom/claude-code`), version non lisible ; pas de dossier `~/.claude` visible | listage |
| Homebrew | présent (`/usr/local`) | listage |
| Python | python.org 3.14 + Homebrew 3.11 et 3.12 | listage |
| Node.js | nvm : v20.20.2 et v24.14.0 | listage |
| FFmpeg | **absent** de Homebrew | listage du Cellar |
| DaVinci Resolve | **application absente** de /Applications ; restes d'une ancienne installation (fichiers du 04/12/2023 : doc de scripting, LUT Sony S-Log3) | listage |
| Serveurs MCP locaux | obscura, pdf-viewer, Figma ; aucun serveur DaVinci | infos de l'app |

**Conséquence :** ce Mac sert à écrire et tester le skill, pas à le faire tourner sur un mariage.
Tous les scripts ont été testés ici dans le cloud (Linux, Python 3.13, ffmpeg 6.1) sur des médias de
synthèse, et la partie DaVinci sur un DaVinci simulé. **Le premier essai réel doit se faire sur une
machine de montage** (MacBook M1 Max ou MacBook Air M5, DaVinci Resolve Studio 21).

### Commandes à lancer sur la machine de montage (lecture seule)

```bash
sw_vers; uname -m; sysctl -n machdep.cpu.brand_string
python3 --version; which python3; python3 -c "import platform; print(platform.machine())"
ffmpeg -version | head -1
claude --version
python3 bsw-bethel-wedding-film/scripts/check_env.py --resolve
```

Point de vigilance Apple Silicon : le Python utilisé doit être **arm64** (Homebrew `/opt/homebrew`
ou python.org universel), comme DaVinci ; un Python Intel sous Rosetta ne peut pas charger le module
de scripting de DaVinci.

### Installations proposées (à faire seulement après ton accord, sur la machine de montage)

```bash
brew install ffmpeg
python3 -m pip install --user numpy opencv-python pillow faster-whisper   # librosa facultatif
```

## 2. Audit du skill v0.1 — failles trouvées

| # | Gravité | Faille v0.1 | Correction v0.2 |
|---|---|---|---|
| 1 | Critique | `CreateProject` lancé sans enregistrer le projet ouvert : DaVinci **jette un projet non enregistré** sans prévenir | enregistre d'abord, s'arrête si impossible ; refuse un « Untitled Project » non vide |
| 2 | Critique | `AppendToTimeline` abandonne **sans erreur** un plan qui en chevauche un autre ; v0.1 pouvait perdre des plans en piste 2 sans le savoir | compilation qui refuse les chevauchements + recomptage par piste après placement |
| 3 | Majeure | LUT posée avec `TimelineItem.SetLUT` (obsolète) dans un `try/except: pass` : échec invisible, image restée en Log | `GetNodeGraph().SetLUT`, relu ; par défaut, gestion couleur DaVinci (meilleure pour les hautes lumières) |
| 4 | Majeure | Recherche de LUT « contient SLog3 et 709 » : pouvait choisir `CineToSLog2-709` (mauvaise LUT) | LUT nommée explicitement : `Sony/SLog3SGamut3.CineToLC-709TypeA.cube` |
| 5 | Majeure | Aucune protection contre les coupes en pleine phrase (règle de l'équipe et du cahier) | transcription mot à mot + contrôle + correction automatique (`plan_tools.py fix`) |
| 6 | Majeure | Calculs de durée à faire de tête par Claude (×4, ×2) | calcul en images entières (fractions exactes), arrondi identique à DaVinci |
| 7 | Majeure | Pas de calage sur la musique, pas de stabilisation, pas de mesure de qualité des plans (demandes Studio Bethel) | `beats.py`, calage des coupes, `analyze_shots.py`, `Stabilize()` |
| 8 | Moyenne | Ralentis : `SetClipProperty('FPS')` sans relecture | relu ; sinon listé « ralenti à faire » |
| 9 | Moyenne | `timelinePlaybackFrameRate` : DaVinci refuse toujours ce réglage par script | retiré ; seuls des réglages relus |
| 10 | Moyenne | Scripts réécrits par Claude à chaque lancement (risque d'erreur, rien de testé) | scripts livrés avec le skill + 11 tests automatiques |
| 11 | Moyenne | Vignettes en Log : visages et couleurs difficiles à juger | aperçu converti en Rec.709 avec la LUT Sony |
| 12 | Moyenne | Aucune validation du monteur avant d'écrire dans DaVinci | résumé `edl_resume.md` + « oui » obligatoire + essai à blanc |
| 13 | Mineure | Pas de journal ni de mention de confidentialité | journaux dans `_BSW/logs/`, `build_log.json`, accord sur l'envoi des vignettes/textes à Claude |
| 14 | Mineure | README : installation par « lien du gist » | lien du dépôt |

Remarque : le dépôt `Lev-ii/bsw-skill` s'est cloné **sans identifiant**, il est donc **public**. Il ne
contient aucun secret, mais rends-le privé si tu préfères (GitHub › Settings › Danger Zone).

## 3. Ce que j'ai repris du cahier des charges, et ce que j'ai écarté

Repris : originaux en lecture seule ; travail dans un nouveau projet ; validation avant toute écriture ;
liste de montage (EDL logique) indépendante de DaVinci comme source de vérité ; timecodes exacts liés
au fichier source ; paroles jamais coupées ; faits observés séparés des suppositions ; traitements
locaux ; journaux ; « absence de réponse de DaVinci = échec » ; contrôle qualité avant export ;
structure `references/ scripts/ tests/`.

Écarté ou reporté, avec la raison :
- **Serveur MCP complet + moteur + SQLite** : trop lourd pour l'équipe à ce stade. Le skill et ses
  scripts couvrent le besoin ; les fichiers JSON de `_BSW/` jouent le rôle de la base. Le serveur
  `samuelgursky/davinci-resolve-mcp` (v11.4.0, mis à jour le 18/12/2026, installeur pour Claude Desktop
  et Claude Code) est sérieux : à évaluer **en lecture seule** sur la machine de montage, comme
  complément. Ne pas lancer son installeur (`npx … setup`) sans l'avoir lu.
- **Génération de proxies par script** : impossible avec l'API DaVinci (seulement lier des proxies
  existants). À faire dans DaVinci si besoin.
- **Analyse d'image par un service cloud** : non. Claude lit seulement des vignettes, avec accord.
- **Multicam, synchro du son séparé, reels, teaser** : prévus en v0.3 (voir `references/davinci-api.md`).

## 4. Architecture retenue (v0.2)

```
BSW (SKILL.md)  ──>  scripts locaux sur la machine de montage  ──>  _BSW/*.json  ──>  DaVinci (nouveau projet)
 questions          inventory → analyze_shots → thumbs              inventory, shots,      build_timeline.py
 histoire           transcribe → beats                              transcripts, music,    (relu, journalisé)
 plan.json          plan_tools check / fix / compile                plan, edl
 validation monteur
```

## 5. Prochaines étapes proposées

1. Sur une machine de montage : `check_env.py --resolve`, puis installer ffmpeg et les bibliothèques
   (après ton accord).
2. Premier essai sur un petit mariage déjà livré (10-20 clips), avec `build_timeline.py --dry-run`
   puis en vrai.
3. Ajuster les seuils de tremblement/exposition et les noms d'espaces couleur selon le journal.
4. v0.3 : synchro du son séparé, multicam cérémonie, reels verticaux (Smart Reframe), teaser.
