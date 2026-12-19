# API de scripting DaVinci Resolve : ce que BSW utilise et ses limites

Sources : référence officielle de l'API (Developer/Scripting/README.txt, journal des changements 21.1)
et le registre des limites mesurées du serveur MCP `samuelgursky/davinci-resolve-mcp`
(docs/reference/api-limitations.md, consulté le 19/12/2026). **Rien ici n'a encore été testé par
Studio Bethel sur DaVinci 21 : à confirmer au premier vrai mariage.**

## Utilisé par `build_timeline.py`

| Besoin | Méthode | Attention |
|---|---|---|
| Nouveau projet | `ProjectManager.CreateProject` | remplace le projet ouvert ; un projet non enregistré est **perdu** → le script enregistre d'abord, ou s'arrête |
| Réglages | `Project.SetSetting` + `GetSetting` | toujours relire ; `timelinePlaybackFrameRate` refuse toute valeur (on ne l'utilise plus) |
| Import | `MediaPool.ImportMedia` | importe dans le chutier courant (`SetCurrentFolder` avant) |
| Ralentis | `MediaPoolItem.SetClipProperty('FPS', '25')` | relu ; sinon le script le signale (ralenti à faire à la main) |
| Placement | `MediaPool.AppendToTimeline([{clipInfo}])` | **un plan qui chevauche un plan existant est abandonné sans erreur** → `compile` refuse les chevauchements ; recomptage par piste après placement |
| Cadences mixtes | idem | DaVinci arrondit à l'image inférieure (29,97 → 25) ; `compile` fait le même calcul |
| LUT | `TimelineItem.GetNodeGraph().SetLUT(1, chemin)` | `TimelineItem.SetLUT` est **obsolète** (v0.1 l'utilisait et masquait l'erreur) ; le chemin doit être dans le dossier LUT principal |
| Couleur | `SetSetting('colorScienceMode', …)`, `SetClipProperty('Input Color Space', …)` | les libellés varient selon la version : le script essaie plusieurs noms et relit |
| Marqueurs | `Timeline.AddMarker` | position en images depuis le début de la timeline |
| Stabilisation | `TimelineItem.Stabilize()` | Studio ; réglages par défaut de DaVinci |
| Groupes couleur | `Project.AddColorGroup`, `TimelineItem.AssignToColorGroup` | |
| Fondus | `TimelineItem.SetFades({FadeIn, FadeOut})` | **21.1+** |
| Fondus enchaînés | `TimelineItem.AddTransition({...})` | **21.1+** ; refusé s'il n'y a pas de marge dans le rush (c'est normal) |
| Test de capacité | `name in dir(obj)` | `hasattr()` répond toujours vrai sur les objets DaVinci |

## Pas possible par script (à faire à la main)

- Créer, supprimer ou relier des nœuds ; régler roues, courbes, qualifications, masques.
- Générer des proxies ou des médias optimisés (on peut seulement lier des proxies existants).
- Modes de montage insertion / écrasement / remplacement ; couper un plan déjà posé.
- Rampes de vitesse (une vitesse constante est possible en 21.1+ avec `SetSpeed`).
- Mixage Fairlight (niveaux, EQ, automation) ; l'assistant audio IA n'a pas de commande.
- Choisir le moteur de transcription de DaVinci (BSW utilise faster-whisper en local).

## Pistes pour les prochaines versions

- `MediaPool.AutoSyncAudio` (forme d'onde) pour le son de `07_SON/`, avec relecture de la propriété
  « Synced Audio » (le booléen renvoyé n'est pas fiable).
- `MediaPool.CreateMulticamClip` et `Timeline.AutoAlignClips` (21.1) pour la cérémonie multicaméra.
- `TimelineItem.SmartReframe()` pour les reels verticaux.
- `Timeline.NormalizeAudioLevel` (21.1) pour égaliser les paroles.
- Serveur MCP `davinci-resolve-mcp` (v11.4.0, très actif) : à évaluer sur la machine de montage, en
  lecture seule d'abord. BSW n'en dépend pas.
