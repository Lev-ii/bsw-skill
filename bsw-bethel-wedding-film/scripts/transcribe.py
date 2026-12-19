"""Transcription locale des prises de parole (faster-whisper, rien n'est envoyé en ligne).

Usage : python3 transcribe.py <dossier_mariage> [--model small|medium] [--only ID,ID]
Écrit _BSW/transcripts.json (reprend là où il s'est arrêté). Chaque segment garde :
start/end (secondes source), texte, mots horodatés, et un indicateur 'doute' quand
la reconnaissance est incertaine (à vérifier à l'oreille avant de couper).
Les clips 50p/100p sont ignorés : ce sont des ralentis sans parole utile.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import SPEECH_SECTIONS, get_logger, read_json, work_dir, write_json  # noqa: E402

PROMPT = ('Mariage, mairie, monsieur le maire, pasteur, bénédiction, alliances, consentement, '
          'discours, témoignages, les mariés, la dot, Dieu, Seigneur, amen.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('wedding')
    ap.add_argument('--model', default='small')
    ap.add_argument('--only', default='', help='IDs de clips séparés par des virgules')
    ap.add_argument('--lang', default='fr')
    a = ap.parse_args()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit('faster-whisper manquant : python3 -m pip install --user faster-whisper (demande l\'accord avant).')
    root = Path(a.wedding).resolve()
    wd = work_dir(root)
    log = get_logger(root, 'transcribe')
    inv = read_json(wd / 'inventory.json', [])
    only = {int(x) for x in a.only.split(',') if x.strip()}
    outp = wd / 'transcripts.json'
    done = read_json(outp, {}) or {}
    todo = []
    for c in inv:
        if not c['readable'] or c['file'] in done:
            continue
        if only and c['id'] not in only:
            continue
        if not only and c['section'] not in SPEECH_SECTIONS:
            continue
        if c['kind'] == 'video' and ((c['fps_nominal'] or 0) > 30 or not c['audio_streams']):
            continue
        todo.append(c)
    log.info('%d clips à transcrire (modèle %s)', len(todo), a.model)
    if not todo:
        return
    m = WhisperModel(a.model, device='cpu', compute_type='int8')
    for i, c in enumerate(todo, 1):
        fd, wav = tempfile.mkstemp(suffix='.wav')
        os.close(fd)
        try:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', c['file'], '-vn', '-ac', '1', '-ar', '16000', wav],
                           check=True)
            segs, info = m.transcribe(wav, language=a.lang, vad_filter=True, beam_size=5,
                                      word_timestamps=True, initial_prompt=PROMPT)
            out = []
            for s in segs:
                out.append({'start': round(s.start, 2), 'end': round(s.end, 2), 'text': s.text.strip(),
                            'doute': bool(s.avg_logprob < -1.0 or s.no_speech_prob > 0.6),
                            'words': [[round(w.start, 2), round(w.end, 2), w.word.strip()] for w in (s.words or [])]})
            done[c['file']] = out
        except subprocess.CalledProcessError:
            log.warning('audio illisible : %s', c['file'])
            done[c['file']] = []
        finally:
            os.remove(wav)
        write_json(outp, done, root)
        log.info('  %d/%d #%s %s : %d phrases', i, len(todo), c['id'], c['name'], len(done[c['file']]))


if __name__ == '__main__':
    main()
