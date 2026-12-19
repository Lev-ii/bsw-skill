"""Inventaire des rushs (lecture seule).

Usage : python3 inventory.py <dossier_mariage>
Écrit _BSW/inventory.json et affiche un résumé par section / caméra / cadence.
"""
from __future__ import annotations

import hashlib
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import (AUDIO_EXT, SECTIONS, VIDEO_EXT, WORK_DIR, get_logger, nominal_fps,  # noqa: E402
                        parse_rate, probe, work_dir, write_json)


def quick_hash(p: Path, n: int = 1 << 20) -> str:
    h = hashlib.sha1()
    with open(p, 'rb') as f:
        h.update(f.read(n))
        size = p.stat().st_size
        if size > 2 * n:
            f.seek(size - n)
            h.update(f.read(n))
    return h.hexdigest()


def describe(f: Path, root: Path) -> dict:
    d = probe(f)
    fmt, st = d.get('format', {}), d.get('streams', [])
    v = next((s for s in st if s.get('codec_type') == 'video' and
              not s.get('disposition', {}).get('attached_pic')), None)
    a = [s for s in st if s.get('codec_type') == 'audio']
    rel = f.relative_to(root).parts
    tags = {**fmt.get('tags', {}), **((v or {}).get('tags', {}))}
    rate = parse_rate((v or {}).get('r_frame_rate')) or parse_rate((v or {}).get('avg_frame_rate'))
    dur = float(fmt.get('duration', 0) or 0)
    rot = None
    for sd in (v or {}).get('side_data_list', []) or []:
        if 'rotation' in sd:
            rot = sd['rotation']
    item = {
        'file': str(f), 'name': f.name,
        'section': rel[0] if len(rel) > 1 else '',
        'camera': rel[1] if len(rel) > 2 else '',
        'kind': 'video' if v else 'audio',
        'readable': bool(fmt),
        'size': f.stat().st_size, 'duration': round(dur, 3),
        'fps': str(rate) if rate else None, 'fps_nominal': nominal_fps(rate),
        'frames': int(round(dur * float(rate))) if rate else None,
        'width': (v or {}).get('width'), 'height': (v or {}).get('height'), 'rotation': rot,
        'vcodec': (v or {}).get('codec_name'), 'pix_fmt': (v or {}).get('pix_fmt'),
        'color_transfer': (v or {}).get('color_transfer'),
        'acodec': a[0].get('codec_name') if a else None, 'audio_streams': len(a),
        'audio_channels': sum(int(s.get('channels', 0) or 0) for s in a),
        'sample_rate': int(a[0].get('sample_rate', 0) or 0) if a else None,
        'timecode': tags.get('timecode'), 'creation_time': tags.get('creation_time'),
        'device': tags.get('com.apple.quicktime.model') or tags.get('model') or tags.get('encoder'),
    }
    return item


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    if not root.is_dir():
        sys.exit(f'Dossier introuvable : {root}')
    wd = work_dir(root)
    log = get_logger(root, 'inventory')
    missing = [s for s in SECTIONS if not (root / s).is_dir()]
    items = []
    for f in sorted(root.rglob('*')):
        if WORK_DIR in f.relative_to(root).parts or f.name.startswith('.') or not f.is_file():
            continue
        if f.suffix.lower() not in VIDEO_EXT | AUDIO_EXT:
            continue
        it = describe(f, root)
        it['id'] = len(items)
        items.append(it)
        if not it['readable']:
            log.warning('ILLISIBLE : %s', f)
    # doublons potentiels : même taille + même durée + même empreinte partielle (aucune suppression)
    groups = defaultdict(list)
    for it in items:
        groups[(it['size'], it['duration'])].append(it)
    dups = []
    for g in groups.values():
        if len(g) > 1:
            by_hash = defaultdict(list)
            for it in g:
                by_hash[quick_hash(Path(it['file']))].append(it['file'])
            dups += [v for v in by_hash.values() if len(v) > 1]
    write_json(wd / 'inventory.json', items, root)
    write_json(wd / 'duplicates.json', dups, root)

    vids = [i for i in items if i['kind'] == 'video']
    log.info('%d fichiers (%d vidéo, %d audio), %.1f h de rushs vidéo',
             len(items), len(vids), len(items) - len(vids), sum(i['duration'] for i in vids) / 3600)
    by = Counter((i['section'], i['camera']) for i in items)
    for (sec, cam), n in sorted(by.items()):
        dur = sum(i['duration'] for i in items if i['section'] == sec and i['camera'] == cam)
        log.info('  %-20s %-8s %4d clips  %6.1f min', sec or '(racine)', cam, n, dur / 60)
    log.info('Cadences : %s', dict(Counter(i['fps_nominal'] for i in vids)))
    log.info('Résolutions : %s', dict(Counter(f"{i['width']}x{i['height']}" for i in vids)))
    odd = [i['name'] for i in vids if i['fps_nominal'] not in (25, 50, 100)]
    if odd:
        log.warning('Cadences hors 25/50/100 (téléphone, drone ?) : %s', ', '.join(odd[:15]))
    if missing:
        log.warning('Dossiers absents de l\'arborescence : %s', ', '.join(missing))
    if dups:
        log.warning('%d groupes de doublons probables (voir _BSW/duplicates.json, rien n\'est supprimé)', len(dups))


if __name__ == '__main__':
    main()
