"""Analyse du rythme des musiques (local) : tempo, temps, premiers temps de mesure, énergie.

Usage : python3 beats.py <dossier_mariage> [fichier ...]
Sans fichier : analyse tout 08_MUSIQUE/. Écrit _BSW/music.json :
 { "<fichier>": {tempo, duration, beats[], downbeats[], energy[] (toutes les 0,5 s, 0-1),
                 climax: [début, fin], parts: [{start, end, level}] } }
Utilise librosa s'il est installé, sinon un détecteur intégré (numpy seul).
Ces temps servent à caler les coupes sur la musique (plan_tools.py compile --snap).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import AUDIO_EXT, get_logger, read_json, work_dir, write_json  # noqa: E402

SR, HOP, NFFT = 22050, 512, 2048


def load(path: str) -> np.ndarray:
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def stft_mag(y: np.ndarray) -> np.ndarray:
    pad = np.pad(y, NFFT // 2)
    n = 1 + (len(pad) - NFFT) // HOP
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    return np.abs(np.fft.rfft(pad[idx] * np.hanning(NFFT), axis=1))


def onset_env(mag: np.ndarray, fmax_bin: int | None = None) -> np.ndarray:
    m = np.log1p(100 * mag[:, :fmax_bin] if fmax_bin else 100 * mag)
    flux = np.maximum(0, np.diff(m, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, mode='same')
    flux = np.maximum(flux, 0)
    return flux / (flux.max() or 1)


def tempo_from(env: np.ndarray, fps: float) -> float:
    ac = np.correlate(env, env, mode='full')[len(env) - 1:]
    lags = np.arange(len(ac))
    bpm = np.where(lags > 0, 60 * fps / np.maximum(lags, 1), 0)
    ok = (bpm >= 60) & (bpm <= 180)
    w = np.exp(-0.5 * (np.log2(np.maximum(bpm, 1) / 110) / 0.9) ** 2)
    score = np.where(ok, ac * w, 0)
    return float(bpm[int(np.argmax(score))])


def track(env: np.ndarray, fps: float, bpm: float, tightness: float = 100) -> np.ndarray:
    period = 60 * fps / bpm
    n = len(env)
    score = env.copy()
    back = np.full(n, -1)
    lo, hi = int(round(period / 2)), int(round(2 * period))
    for t in range(n):
        a, b = max(0, t - hi), t - lo
        if b <= a:
            continue
        prev = np.arange(a, b)
        pen = -tightness * np.log((t - prev) / period) ** 2
        cand = score[prev] + pen
        k = int(np.argmax(cand))
        if cand[k] > 0:
            score[t] += cand[k]
            back[t] = prev[k]
    t = int(np.argmax(score[-int(hi):]) + n - hi) if n > hi else int(np.argmax(score))
    beats = []
    while t >= 0:
        beats.append(t)
        t = back[t]
    return np.array(beats[::-1])


def analyse(path: str) -> dict:
    y = load(path)
    dur = len(y) / SR
    fps = SR / HOP
    try:
        import librosa  # type: ignore
        bpm, bf = librosa.beat.beat_track(y=y, sr=SR, hop_length=HOP, units='frames')
        bpm = float(np.atleast_1d(bpm)[0])
        mag = stft_mag(y)
        engine = 'librosa'
    except Exception:  # noqa: BLE001 - librosa absent ou en échec : détecteur intégré
        mag = stft_mag(y)
        env = onset_env(mag)
        bpm = tempo_from(env, fps)
        bf = track(env, fps, bpm)
        engine = 'interne'
    beats = np.asarray(bf) / fps
    beats = beats[(beats >= 0) & (beats <= dur)]
    # premiers temps : phase (0..3) où l'énergie des basses est la plus forte juste après le temps
    lowb = int(150 / (SR / NFFT)) + 1
    bass = mag[:, 1:lowb].sum(axis=1)
    bfr = np.clip((beats * fps).astype(int), 0, len(bass) - 1)
    strength = np.array([bass[f:f + 6].max() if f < len(bass) else 0 for f in bfr])
    phase = int(np.argmax([strength[k::4].mean() if len(strength[k::4]) else 0 for k in range(4)])) if len(bfr) >= 8 else 0
    downbeats = beats[phase::4]
    # énergie toutes les 0,5 s
    step = int(SR * 0.5)
    rms = np.array([np.sqrt(np.mean(y[i:i + step] ** 2)) for i in range(0, max(len(y) - step, 1), step)] or [0.0])
    db = 20 * np.log10(np.maximum(rms, 1e-5))
    energy = np.clip((db - np.percentile(db, 5)) / max(np.percentile(db, 98) - np.percentile(db, 5), 1e-6), 0, 1)
    win = min(len(energy), 40)  # 20 s
    sm = np.convolve(energy, np.ones(win) / win, mode='valid')
    k = int(np.argmax(sm)) if len(sm) else 0
    climax = [round(k * 0.5, 2), round(min(dur, (k + win) * 0.5), 2)]
    # parties : niveau d'énergie lissé sur 8 s, découpé aux premiers temps
    sm8 = np.convolve(energy, np.ones(16) / 16, mode='same')
    parts, cur, start = [], None, 0.0
    for t in list(downbeats) + [dur]:
        lvl = 'fort' if sm8[min(int(t * 2), len(sm8) - 1)] > 0.66 else 'calme' if sm8[min(int(t * 2), len(sm8) - 1)] < 0.4 else 'moyen'
        if cur is None:
            cur = lvl
        elif lvl != cur and t - start >= 6:
            parts.append({'start': round(start, 2), 'end': round(float(t), 2), 'level': cur})
            start, cur = float(t), lvl
    parts.append({'start': round(start, 2), 'end': round(dur, 2), 'level': cur or 'moyen'})
    return {'engine': engine, 'tempo': round(bpm, 1), 'duration': round(dur, 2),
            'beats': [round(float(b), 3) for b in beats], 'downbeats': [round(float(b), 3) for b in downbeats],
            'energy': [round(float(e), 2) for e in energy], 'climax': climax, 'parts': parts}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    wd = work_dir(root)
    log = get_logger(root, 'beats')
    files = sys.argv[2:] or [str(p) for p in sorted((root / '08_MUSIQUE').rglob('*'))
                             if p.suffix.lower() in AUDIO_EXT and not p.name.startswith('.')]
    if not files:
        sys.exit('Aucune musique trouvée dans 08_MUSIQUE/.')
    out = wd / 'music.json'
    res = read_json(out, {}) or {}
    for f in files:
        f = str(Path(f).resolve())
        if f in res:
            continue
        r = analyse(f)
        res[f] = r
        write_json(out, res, root)
        log.info('%s : %.0f BPM (%s), %d temps, %d mesures, climax %s s', Path(f).name, r['tempo'], r['engine'],
                 len(r['beats']), len(r['downbeats']), r['climax'])


if __name__ == '__main__':
    main()
