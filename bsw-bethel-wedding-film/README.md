# BSW — Bethel Studio Wedding film (skill Claude) · v0.2

Analyse les rushs d'un mariage Studio Bethel et pré-monte le film dans DaVinci Resolve Studio.
Se lance en tapant **BSW**.

## Contenu

```
bsw-bethel-wedding-film/
  SKILL.md                 instructions pour Claude
  references/              montage, étalonnage S-Log3, format du plan, API DaVinci, contrôle qualité
  scripts/                 outils locaux (Python 3.10+, ffmpeg)
    check_env.py           audit lecture seule de la machine
    inventory.py           inventaire des rushs + doublons
    analyze_shots.py       tremblement, netteté, exposition
    thumbs.py              planches de vignettes (aperçu Rec.709 avec la LUT Sony)
    transcribe.py          transcription locale (faster-whisper)
    beats.py               tempo, temps et premiers temps des musiques
    plan_tools.py          contrôle / correction / compilation du plan
    build_timeline.py      création de l'ébauche dans un NOUVEAU projet DaVinci
  tests/                   python3 -m pytest tests -q   (sans rushs ni DaVinci)
```

## Installer

- **App Claude** : compresser le dossier `bsw-bethel-wedding-film` en `.zip` (le `SKILL.md` à la racine
  du dossier), puis Paramètres › Capacités › Skills › importer le `.zip`. À refaire à chaque version.
- **Claude Code** : `git clone https://github.com/Lev-ii/bsw-skill` puis copier (ou lier)
  `bsw-bethel-wedding-film/` dans `~/.claude/skills/`. Mise à jour : `git pull`.

## Sur la machine de montage, avant le premier mariage

1. `python3 scripts/check_env.py --resolve` et installer ce qui manque (après accord).
2. DaVinci Resolve **Studio** 21 (21.1+ conseillé), Préférences › Général › External scripting
   using = **Local**.
3. Tester d'abord sur un petit mariage (10 à 20 clips) et noter les écarts dans le rapport.

## Versions

- **v0.2 (19/12/2026)** : scripts livrés avec le skill (plus réécrits à chaque fois) ; analyse
  tremblement/netteté/exposition ; aperçu Rec.709 ; transcription mot à mot ; analyse du rythme des
  musiques et calage des coupes sur les temps ; contrôle des paroles coupées (avec correction) ;
  compilation à l'image près avec détection des chevauchements ; gestion couleur S-Log3 ; LUT posée
  par la bonne méthode ; stabilisation ; groupes couleur par caméra ; fondus (21.1+) ; protection du
  projet ouvert ; journal relu ; tests automatisés. Pas encore testé sur un vrai mariage ni sur DaVinci.
- v0.1 (02/12/2026) : première version, jamais testée sur de vrais rushs.
