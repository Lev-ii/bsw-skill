---
name: "bsw-bethel-wedding-film"
description: "BSW (Bethel Studio Wedding film) : pré-monte un film de mariage Studio Bethel dans DaVinci Resolve Studio à partir des rushs rangés. À utiliser dès que l'utilisateur tape BSW."
---

# BSW — Pré-montage d'un film de mariage Studio Bethel (v0.1)

But : livrer au monteur une **première ébauche** d'environ 15 min dans DaVinci Resolve Studio, qui fait **revivre le mariage avec émotion**. Le monteur finit (rythme, étalonnage, mixage, effets). On parle au monteur en français, simplement.

Cette version est un prototype : à chaque étape, si quelque chose échoue, explique clairement le problème au monteur, propose une solution, et note-le pour le rapport final.

## 0. Vérifications avant de commencer

1. Tu dois pouvoir lancer des commandes sur l'ordinateur où se trouvent les rushs et DaVinci. Si tu n'as pas de terminal sur cette machine, arrête-toi et dis-le.
2. Vérifie `python3`, `ffmpeg` et `ffprobe`. S'il en manque, propose l'installation (Mac : `brew install ffmpeg`), puis `python3 -m pip install --user faster-whisper pillow`.
3. DaVinci Resolve **Studio** doit être ouvert, avec Préférences › Général › *External scripting using* = **Local**.
4. Demande le chemin du dossier du mariage. Il doit suivre l'arborescence validée :

```
MARIAGE_AAAA-MM-JJ_NomMariés/
  00_INFOS/          programme, noms des mariés, parents, témoins
  01_PREPARATIFS/    CAM_A/  CAM_B/
  02_MAIRIE/         CAM_A/  CAM_B/
  03_CEREMONIE/      CAM_A/  CAM_B/  CAM_C/
  04_RECEPTION/      CAM_A/  CAM_B/  CAM_C/
  05_TEMOIGNAGES/    un fichier par personne (PERE.mp4, MERE.mp4…)
  06_PLANS_DE_COUPE/
  07_SON/            son de la table de mixage / récepteur
  08_MUSIQUE/
```

Si l'arborescence n'est pas respectée, dis au monteur quels dossiers manquent et demande s'il veut continuer quand même.

Crée un dossier de travail `_BSW/` dans le dossier du mariage. Tout ce que tu produis va dedans. Ne modifie, ne déplace et ne supprime **jamais** un rush.

## 1. Questions au monteur (toutes d'un coup, une seule fois)

1. Noms des mariés (pour le titre) et type de mariage (dot, mairie, religieux, réception).
2. Le son a-t-il été enregistré séparément (table de mixage / récepteur) ? Si oui, est-il dans `07_SON/` ?
3. Y a-t-il une caméra **master** qui a filmé en continu ? Laquelle (CAM_A, CAM_B…) ?
4. As-tu entendu un moment très pertinent que tu veux absolument dans le film ?
5. Les mariés ont-ils demandé une prise de parole précise ?
6. Y a-t-il des invités venus de loin ou des éléments surprise à faire apparaître ? Comment les reconnaître (tenue, moment) ?
7. Musique : as-tu déjà les morceaux (dans `08_MUSIQUE/`) ou veux-tu une proposition ?
8. Résolution de la timeline : UHD 3840×2160 (par défaut) ou 1920×1080 ?
9. Modèle de transcription : `small` (rapide, par défaut) ou `medium` (plus précis, plus lent) ?

## 2. Inventaire des rushs

Écris `_BSW/inventory.py` avec ce contenu, puis lance `python3 _BSW/inventory.py <dossier_mariage> <dossier_mariage>/_BSW/inventory.json`.

```python
import json, subprocess, sys
from pathlib import Path
VIDEO = {'.mp4', '.mov', '.mxf', '.m4v'}
AUDIO = {'.wav', '.mp3', '.m4a', '.aac'}

def probe(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', str(p)], capture_output=True, text=True)
    try:
        return json.loads(r.stdout or '{}')
    except json.JSONDecodeError:
        return {}

def fps(s):
    n, d = (s.get('avg_frame_rate') or s.get('r_frame_rate') or '0/1').split('/')
    return round(float(n) / float(d), 3) if float(d) else 0

root = Path(sys.argv[1]); out = []
for f in sorted(root.rglob('*')):
    if '_BSW' in f.parts or f.name.startswith('.') or not f.is_file():
        continue
    ext = f.suffix.lower()
    if ext not in VIDEO | AUDIO:
        continue
    d = probe(f); fmt = d.get('format', {}); st = d.get('streams', [])
    v = next((s for s in st if s.get('codec_type') == 'video'), None)
    rel = f.relative_to(root).parts
    tags = {**fmt.get('tags', {}), **((v or {}).get('tags', {}))}
    out.append({
        'file': str(f), 'section': rel[0] if len(rel) > 1 else '',
        'camera': rel[1] if len(rel) > 2 else '',
        'kind': 'video' if v else 'audio', 'duration': float(fmt.get('duration', 0) or 0),
        'fps': fps(v) if v else None, 'width': (v or {}).get('width'), 'height': (v or {}).get('height'),
        'timecode': tags.get('timecode'), 'creation_time': tags.get('creation_time'),
        'audio_streams': sum(1 for s in st if s.get('codec_type') == 'audio')})
Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(len(out), 'fichiers')
```

Résume au monteur : nombre de clips par section et par caméra, durée totale, cadences trouvées (25p, 50p, 100p).

## 3. Planches d'images (pour juger les plans)

Écris `_BSW/thumbs.py` puis lance `python3 _BSW/thumbs.py <dossier>/_BSW/inventory.json <dossier>/_BSW/thumbs`.

```python
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw
inv = [c for c in json.loads(Path(sys.argv[1]).read_text()) if c['kind'] == 'video']
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
index = {}
for i, c in enumerate(inv):
    t = out / f'{i:04d}.jpg'
    if not t.exists():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(max(c['duration'] / 2, 0)), '-i', c['file'], '-frames:v', '1', '-vf', 'scale=320:-2', str(t)])
    index[i] = c['file']
Path(out / 'index.json').write_text(json.dumps(index, indent=1, ensure_ascii=False))
ids = sorted(index); W, H, COLS = 320, 180, 5
for s in range(0, len(ids), 20):
    chunk = ids[s:s + 20]; rows = (len(chunk) + COLS - 1) // COLS
    sheet = Image.new('RGB', (W * COLS, (H + 18) * rows), 'black'); d = ImageDraw.Draw(sheet)
    for k, i in enumerate(chunk):
        x, y = (k % COLS) * W, (k // COLS) * (H + 18)
        try:
            im = Image.open(out / f'{i:04d}.jpg'); im.thumbnail((W, H)); sheet.paste(im, (x, y + 18))
        except Exception:
            pass
        d.text((x + 4, y + 2), f'#{i}', fill='yellow')
    sheet.save(out / f'planche_{s // 20:03d}.jpg')
print(len(ids), 'vignettes')
```

Regarde les planches. Les images sont en **S-Log3** : elles paraissent grises et peu contrastées, c'est normal. Juge surtout le flou, le bougé, le cadrage, les visages et les sur/sous-expositions marquées.

## 4. Transcription des prises de parole

Écris `_BSW/transcribe.py` puis lance `python3 _BSW/transcribe.py <dossier>/_BSW/inventory.json <dossier>/_BSW/transcripts.json small` (ou `medium`). Le script reprend là où il s'est arrêté si on le relance.

```python
import json, os, subprocess, sys, tempfile
from pathlib import Path
from faster_whisper import WhisperModel
inv = json.loads(Path(sys.argv[1]).read_text()); outp = Path(sys.argv[2])
model = sys.argv[3] if len(sys.argv) > 3 else 'small'
SPEECH = {'02_MAIRIE', '03_CEREMONIE', '04_RECEPTION', '05_TEMOIGNAGES', '07_SON'}
done = json.loads(outp.read_text()) if outp.exists() else {}
m = WhisperModel(model, device='cpu', compute_type='int8')
for c in inv:
    if c['section'] not in SPEECH or c['file'] in done:
        continue
    if c['kind'] == 'video' and ((c['fps'] or 0) > 30 or not c['audio_streams']):
        continue
    fd, wav = tempfile.mkstemp(suffix='.wav'); os.close(fd)
    try:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', c['file'], '-vn', '-ac', '1', '-ar', '16000', wav], check=True)
        segs, _ = m.transcribe(wav, language='fr', vad_filter=True, beam_size=5,
                               initial_prompt='Mariage, mairie, pasteur, bénédiction, alliances, discours, témoignages, les mariés.')
        done[c['file']] = [{'start': round(s.start, 2), 'end': round(s.end, 2), 'text': s.text.strip()} for s in segs]
    finally:
        os.remove(wav)
    outp.write_text(json.dumps(done, indent=1, ensure_ascii=False)); print('ok', c['file'])
```

Les clips en 50p/100p ne sont pas transcrits : ce sont des ralentis sans parole utile.

## 5. Construire le plan de montage (c'est ton travail de monteur)

À partir de l'inventaire, des planches, des transcriptions et des réponses du monteur, écris `_BSW/plan.json`.

### Modèle de film validé (total visé ≈ 15:00)

| Section | Dossiers sources | Durée cible | Couleur du marqueur |
|---|---|---|---|
| Ouverture | meilleurs moments de tout le mariage | 0:45 | Blue |
| Préparatifs | 01_PREPARATIFS, 06_PLANS_DE_COUPE | 1:30 | Cyan |
| Mairie | 02_MAIRIE | 1:30 | Green |
| Cérémonie | 03_CEREMONIE | 3:30 | Yellow |
| Témoignages | 05_TEMOIGNAGES | 2:30 | Purple |
| Réception | 04_RECEPTION | 4:00 | Pink |
| Final | moment émotion + générique | 1:15 | Red |

S'il n'y a pas de mairie (ou une autre section), redistribue son temps. On peut dépasser légèrement 15 min **seulement** si la matière est forte et sert l'émotion.

### Règles de sélection (validées par l'équipe)

- La caméra **master** passe en priorité.
- Un bon plan : bien exposé, pertinent, net, stable, visage visible.
- Si aucun plan n'est bon mais que la parole est importante : garde la parole (piste 1) et illustre avec un autre plan en piste 2 jusqu'à ce que l'image redevienne bonne.
- **Jamais coupés** : prises de parole des mariés à la mairie, échange des vœux. Garde aussi le moment demandé par le monteur et la prise de parole voulue par les mariés.
- **Resserrés** : inserts, émotion, déco, danses, réjouissances.
- Témoignages : une phrase forte par personne (au moins 5 personnes si possible).
- Montre les invités venus de loin et les éléments surprise (danse, réactions, accolades), même sans prise de parole.
- Les clips en 100p sont des **ralentis** (lus à 25 %) : utilise-les pour danses, déco, tenues, détails. Les clips 50p sont lus à 50 %. Choisis des passages courts : 2 s de source 100p = 8 s à l'écran.
- Évite de réutiliser deux fois le même passage.
- Commence l'Ouverture par une phrase forte (vœux, témoignage) sur des ralentis.

### Format de plan.json

```json
{
  "project_name": "BSW_2026-12-16_NomMaries",
  "timeline_name": "BSW_ebauche_v0.1",
  "resolution": [3840, 2160],
  "sections": [
    {"name": "Ouverture", "color": "Blue", "clips": [
      {"file": "/chemin/absolu/C0012.MP4", "in": 12.5, "out": 18.0, "track": 1, "why": "vœux de la mariée"},
      {"file": "/chemin/absolu/C0044.MP4", "in": 3.0, "out": 5.0, "track": 2, "at": 1.0, "why": "ralenti danse pour illustrer"}
    ]}
  ],
  "music": "proposition de style ou titres",
  "notes_monteur": ["points d'attention"]
}
```

- `in` / `out` : secondes dans le fichier source, à sa cadence d'origine.
- `track: 1` = image + son, mis bout à bout. `track: 2` = image seule par-dessus, placée à `at` secondes du début de la section.
- Vérifie la durée : pour un clip 100p, durée à l'écran = (out − in) × 4 ; 50p = × 2 ; 25p = × 1.

Montre au monteur la liste des sections avec leurs durées et les moments choisis, et demande son accord avant l'étape 6.

## 6. Créer la timeline dans DaVinci

Cherche un LUT de conversion Sony S-Log3 → Rec.709 dans le dossier LUT de DaVinci (Mac : `/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT`, Windows : `%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT`), par exemple un fichier `.cube` contenant `SLog3` et `709` dans son nom. Si tu n'en trouves pas, demande au monteur le chemin du LUT maison.

Écris `_BSW/build_timeline.py` puis lance `python3 _BSW/build_timeline.py <dossier>/_BSW/plan.json "<chemin_du_lut>"`.

```python
import json, os, platform, sys
from pathlib import Path

def load_resolve():
    sysname = platform.system()
    if sysname == 'Darwin':
        api = '/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting'
        lib = '/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so'
    elif sysname == 'Windows':
        api = os.path.expandvars(r'%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting')
        lib = r'C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll'
    else:
        api, lib = '/opt/resolve/Developer/Scripting', '/opt/resolve/libs/Fusion/fusionscript.so'
    os.environ.setdefault('RESOLVE_SCRIPT_API', api); os.environ.setdefault('RESOLVE_SCRIPT_LIB', lib)
    sys.path.append(os.path.join(api, 'Modules'))
    import DaVinciResolveScript as dvr
    r = dvr.scriptapp('Resolve')
    if not r:
        sys.exit('DaVinci ne répond pas : ouvre DaVinci Resolve Studio et règle Préférences > Général > External scripting using = Local.')
    return r

plan = json.loads(Path(sys.argv[1]).read_text())
lut = sys.argv[2] if len(sys.argv) > 2 else ''
FPS = 25
resolve = load_resolve(); pm = resolve.GetProjectManager()
base = plan['project_name']; proj = pm.CreateProject(base); n = 2
while not proj:
    proj = pm.CreateProject(f'{base}_{n}'); n += 1
for k, v in {'timelineFrameRate': str(FPS), 'timelinePlaybackFrameRate': str(FPS),
             'timelineResolutionWidth': str(plan.get('resolution', [3840, 2160])[0]),
             'timelineResolutionHeight': str(plan.get('resolution', [3840, 2160])[1])}.items():
    proj.SetSetting(k, v)
mp = proj.GetMediaPool()
files = sorted({c['file'] for s in plan['sections'] for c in s['clips']})
items = mp.ImportMedia(files) or []
by_path, native = {}, {}
for it in items:
    p = it.GetClipProperty('File Path'); by_path[p] = it
    try:
        f = float(it.GetClipProperty('FPS'))
    except (TypeError, ValueError):
        f = FPS
    native[p] = f
    if f > FPS + 1:
        it.SetClipProperty('FPS', str(FPS))  # 100p -> 25 %, 50p -> 50 %
tl = mp.CreateEmptyTimeline(plan.get('timeline_name', 'BSW_ebauche'))
proj.SetCurrentTimeline(tl)
t0 = tl.GetStartFrame(); rec = 0; problems = []
for sec in plan['sections']:
    sec_start = rec
    for c in sec['clips']:
        it = by_path.get(c['file'])
        if not it:
            problems.append('introuvable : ' + c['file']); continue
        nf = native.get(c['file'], FPS)
        s, e = int(round(c['in'] * nf)), int(round(c['out'] * nf))
        if e <= s:
            problems.append('in/out invalides : ' + c['file']); continue
        if c.get('track', 1) == 1:
            info = {'mediaPoolItem': it, 'startFrame': s, 'endFrame': e, 'recordFrame': t0 + rec, 'trackIndex': 1}
            rec += e - s
        else:
            if tl.GetTrackCount('video') < c['track']:
                tl.AddTrack('video')
            info = {'mediaPoolItem': it, 'startFrame': s, 'endFrame': e, 'mediaType': 1,
                    'recordFrame': t0 + sec_start + int(round(c.get('at', 0) * FPS)), 'trackIndex': c['track']}
        res = mp.AppendToTimeline([info]) or []
        if not res:
            problems.append('non placé : ' + c['file'])
        for ti in res:
            if lut:
                try:
                    ti.SetLUT(1, lut)
                except Exception:
                    pass
    if rec > sec_start:
        tl.AddMarker(sec_start, sec.get('color', 'Blue'), sec['name'], sec.get('note', ''), rec - sec_start)
pm.SaveProject()
m, s = divmod(rec // FPS, 60)
print(f'Timeline créée : {m} min {s:02d} s')
for p in problems:
    print('PROBLÈME :', p)
```

Si `AppendToTimeline` refuse `recordFrame` ou `trackIndex` (version de l'API), relance en mettant les clips de piste 1 bout à bout sans ces clés, et note les plans de piste 2 dans le rapport au lieu de les placer.

## 7. Rapport final

Écris `_BSW/rapport_BSW.md` et résume-le au monteur :

- durée de la timeline par section et totale ;
- moments gardés en entier (vœux, mairie, demandes des mariés et du monteur) ;
- témoignages et invités venus de loin retenus ;
- proposition de musique ;
- ce qui manquait (sections vides, son séparé non synchronisé, problèmes de l'étape 6) ;
- temps pris par chaque étape.

Limites de la v0.1 à rappeler au monteur : le son séparé de `07_SON/` n'est pas encore synchronisé automatiquement (utiliser la synchro audio de DaVinci), pas de multicam, pas d'effets ni de transitions maison, pas de teaser ni de reels.

Enfin, demande au monteur sa note de l'ébauche (1 à 5) et ses remarques. Si Notion est connecté, propose d'ajouter une ligne dans le « Journal du skill » et une ligne par remarque dans « Retours et améliorations » (projet Studio Bethel).