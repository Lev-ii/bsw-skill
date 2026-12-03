"""BSW - analyse d'un film de mariage deja livre (export XML FCP7 de DaVinci).

Usage : <py> analyze_reference.py <timeline.xml> <sortie_dossier>
Produit : reference_tl.json (tous les plans) et reference_style.md (mesures de style).
Export dans DaVinci : Fichier > Exporter > Timeline > Final Cut Pro 7 XML.
"""
import json, sys, statistics as st, collections
import xml.etree.ElementTree as ET
from pathlib import Path

xml, outdir = Path(sys.argv[1]), Path(sys.argv[2]); outdir.mkdir(parents=True, exist_ok=True)
seq = ET.parse(xml).getroot().find('sequence')
F = int(seq.findtext('rate/timebase')); total = int(seq.findtext('duration'))

def speed(ci):
    for f in ci.findall('filter'):
        e = f.find('effect')
        if e is not None and e.findtext('name') == 'Time Remap':
            for p in e.findall('parameter'):
                if p.findtext('parameterid') == 'speed':
                    try: return float(p.findtext('value'))
                    except (TypeError, ValueError): return 100.0
    return 100.0

def scale(ci):
    for f in ci.findall('filter'):
        e = f.find('effect')
        if e is not None and e.findtext('name') == 'Basic Motion':
            for p in e.findall('parameter'):
                if p.findtext('parameterid') == 'scale':
                    return p.findtext('value')
    return '100'

clips = {'video': [], 'audio': []}; transitions = collections.Counter()
for kind in ('video', 'audio'):
    for ti, tr in enumerate(seq.find('media/' + kind).findall('track')):
        for el in tr:
            if el.tag == 'transitionitem':
                transitions[el.findtext('effect/name')] += 1
            elif el.tag == 'clipitem' and el.findtext('enabled') != 'FALSE':
                s, e = int(el.findtext('start')), int(el.findtext('end'))
                if s < 0 or e < 0:
                    continue
                clips[kind].append({'track': ti + 1, 'name': el.findtext('name'), 'start_s': s / F, 'dur_s': (e - s) / F,
                                    'src_fps': el.findtext('file/rate/timebase'), 'speed': speed(el), 'scale': scale(el)})
(outdir / 'reference_tl.json').write_text(json.dumps({'fps': F, 'duration_s': total / F, **clips}, indent=1, ensure_ascii=False), encoding='utf-8')

v = sorted(clips['video'], key=lambda c: c['start_s'])
L = [f'# Analyse de reference : {xml.name}', '',
     f'- Cadence timeline : **{F} i/s** ; duree : **{total / F / 60:.1f} min** ; plans video : {len(v)}',
     f"- Duree mediane d'un plan : {st.median([c['dur_s'] for c in v]):.2f} s",
     f"- Vitesses : {collections.Counter(round(c['speed']) for c in v).most_common(6)}",
     f"- Rampes de vitesse (ni 25, 50 ni 100 %) : {sum(1 for c in v if round(c['speed']) not in (25, 50, 100))}",
     f"- Pistes video utilisees : {dict(sorted(collections.Counter(c['track'] for c in v).items()))}",
     f"- Transitions : {dict(transitions) or 'aucune (coupes franches)'}",
     f"- Recadrages (echelle != 100) : {sum(1 for c in v if c['scale'] not in ('100', None))} (les zooms animes de DaVinci ne sortent pas dans ce XML)",
     '', '## Minute par minute', '', '| Min | Plans | Ralentis | Duree mediane | Pistes |', '|---|---|---|---|---|']
for m in range(int(total / F / 60) + 1):
    xs = [c for c in v if m * 60 <= c['start_s'] < (m + 1) * 60]
    if xs:
        L.append(f"| {m:02d} | {len(xs)} | {sum(1 for c in xs if c['speed'] < 100)} | {st.median([c['dur_s'] for c in xs]):.1f} s | {sorted({c['track'] for c in xs})} |")
    else:
        L.append(f'| {m:02d} | 0 | 0 | plan long en cours | |')
L += ['', '## Sons et musiques (hors rushs camera)', '']
for c in sorted(clips['audio'], key=lambda c: c['start_s']):
    if not c['name'].upper().startswith(('C0', 'A0')):
        L.append(f"- A{c['track']} {c['start_s'] / 60:05.2f} min, {c['dur_s']:.0f} s : {c['name']}")
(outdir / 'reference_style.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
print('OK :', outdir / 'reference_style.md')
