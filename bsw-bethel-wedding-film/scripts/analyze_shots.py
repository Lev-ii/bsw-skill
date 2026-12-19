"""Analyse technique des plans vidéo (lecture seule) : netteté, tremblement, exposition.

Usage : python3 analyze_shots.py <dossier_mariage> [--every 4]
Lit _BSW/inventory.json, écrit _BSW/shots.json (reprend là où il s'est arrêté).

Pour chaque clip, le script prélève de courtes rafales de 7 images (à 25 i/s quelle que
soit la cadence source, pour comparer 25p, 50p et 100p sur la même base) et mesure :
- shake  : tremblement = accélération moyenne du cadre entre images (px à 480 px de large).
           Un panoramique régulier ou un plan sur Ronin reste bas ; une caméra à l'épaule monte.
- sharp  : netteté (variance du laplacien), comparée aux autres clips de la même caméra.
- luma   : luminance moyenne 0-1 de l'image S-Log3 (≈ 0,35-0,55 pour une exposition normale).
- hi/lo  : part de pixels écrêtés en haut / bouchés en bas.
Chaque rafale garde son temps (t) : on peut choisir la fenêtre la plus stable d'un clip.
"""
from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import get_logger, read_json, work_dir, write_json  # noqa: E402

try:
    import cv2
except ImportError:  # pragma: no cover
    sys.exit('opencv manquant : python3 -m pip install --user opencv-python (demande l\'accord avant).')

W = 480
BURST = 7
SHAKE_LIMIT = 1.2      # au-delà : plan tremblé, stabilisation conseillée
SHAKE_BAD = 3.0        # au-delà : plan inutilisable même stabilisé (sauf moment unique)


def burst_bytes(path: str, t: float, w: int, h: int) -> np.ndarray | None:
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', path, '-an', '-frames:v', str(BURST),
                        '-vf', f'fps=25,scale={w}:{h},format=gray', '-f', 'rawvideo', '-'],
                       capture_output=True, timeout=120)
    n = len(p.stdout) // (w * h)
    if n < 3:
        return None
    return np.frombuffer(p.stdout[: n * w * h], np.uint8).reshape(n, h, w)


def measure(frames: np.ndarray) -> dict:
    win = cv2.createHanningWindow(frames.shape[1:][::-1], cv2.CV_32F)
    f32 = [f.astype(np.float32) for f in frames]
    shifts = [cv2.phaseCorrelate(f32[i], f32[i + 1], win)[0] for i in range(len(f32) - 1)]
    d = np.array(shifts)                     # déplacement image à image (vitesse)
    acc = np.diff(d, axis=0)                 # variation de vitesse = à-coups
    shake = float(np.mean(np.linalg.norm(acc, axis=1))) if len(acc) else 0.0
    mid = frames[len(frames) // 2]
    sharp = float(cv2.Laplacian(mid, cv2.CV_64F).var())
    v = mid.astype(np.float32) / 255.0
    return {'shake': round(shake, 3), 'sharp': round(sharp, 1), 'luma': round(float(v.mean()), 3),
            'hi': round(float((v > 0.92).mean()), 4), 'lo': round(float((v < 0.04).mean()), 4),
            'motion': round(float(np.mean(np.linalg.norm(d, axis=1))), 2)}


def analyze(c: dict, every: float) -> dict:
    w = W
    h = int(round(W * (c['height'] or 1080) / (c['width'] or 1920) / 2) * 2)
    if c.get('rotation') in (90, -90, 270, -270):
        h, w = w, int(round(W * (c['width'] or 1920) / (c['height'] or 1080) / 2) * 2)
    dur = c['duration']
    n = max(1, min(15, int(dur // every)))
    ts = [min(max(0.3, (k + 0.5) * dur / n), max(0.0, dur - 0.5)) for k in range(n)]
    wins = []
    for t in ts:
        fr = burst_bytes(c['file'], t, w, h)
        if fr is not None:
            m = measure(fr)
            m['t'] = round(t, 2)
            wins.append(m)
    if not wins:
        return {'id': c['id'], 'file': c['file'], 'error': 'décodage impossible'}
    med = lambda k: round(statistics.median(x[k] for x in wins), 3)  # noqa: E731
    best = min(wins, key=lambda x: (x['shake'], -x['sharp']))
    return {'id': c['id'], 'file': c['file'], 'camera': c['camera'], 'section': c['section'],
            'duration': dur, 'fps_nominal': c['fps_nominal'],
            'shake': med('shake'), 'shake_max': max(x['shake'] for x in wins), 'sharp': med('sharp'),
            'luma': med('luma'), 'hi': med('hi'), 'lo': med('lo'), 'motion': med('motion'),
            'most_stable_t': best['t'], 'windows': wins}


def add_flags(shots: dict) -> None:
    per_cam: dict[str, list[float]] = {}
    for s in shots.values():
        if 'sharp' in s:
            per_cam.setdefault(s['camera'] or '?', []).append(s['sharp'])
    ref = {k: statistics.median(v) for k, v in per_cam.items()}
    for s in shots.values():
        if 'sharp' not in s:
            continue
        f = []
        if s['shake'] >= SHAKE_BAD:
            f.append('tres_tremble')
        elif s['shake'] >= SHAKE_LIMIT:
            f.append('tremble_stabiliser')
        if s['sharp'] < 0.35 * ref.get(s['camera'] or '?', s['sharp']):
            f.append('flou_probable')
        if s['luma'] < 0.22:
            f.append('sous_expose')
        if s['luma'] > 0.68 or s['hi'] > 0.03:
            f.append('surexpose_ou_ecrete')
        if s['duration'] < 2:
            f.append('tres_court')
        s['flags'] = f
        s['stabilize_suggested'] = 'tremble_stabiliser' in f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('wedding')
    ap.add_argument('--every', type=float, default=4.0, help='une rafale toutes les N secondes (max 15/clip)')
    a = ap.parse_args()
    root = Path(a.wedding).resolve()
    wd = work_dir(root)
    log = get_logger(root, 'analyze_shots')
    inv = [c for c in read_json(wd / 'inventory.json', []) if c['kind'] == 'video' and c['readable']]
    if not inv:
        sys.exit('Lance d\'abord inventory.py.')
    out = wd / 'shots.json'
    shots = {str(k): v for k, v in (read_json(out, {}) or {}).items()}
    todo = [c for c in inv if str(c['id']) not in shots]
    log.info('%d clips à analyser (%d déjà faits)', len(todo), len(inv) - len(todo))
    with ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) // 2)) as ex:
        for i, res in enumerate(ex.map(lambda c: analyze(c, a.every), todo), 1):
            shots[str(res['id'])] = res
            if i % 10 == 0 or i == len(todo):
                add_flags(shots)
                write_json(out, shots, root)
                log.info('  %d/%d', i, len(todo))
    add_flags(shots)
    write_json(out, shots, root)
    flagged = {}
    for s in shots.values():
        for f in s.get('flags', []):
            flagged[f] = flagged.get(f, 0) + 1
    log.info('Terminé. Signalements : %s', flagged or 'aucun')


if __name__ == '__main__':
    main()
