"""Planches de vignettes pour juger les plans (lecture seule des rushs).

Usage : python3 thumbs.py <dossier_mariage> [--lut chemin.cube] [--per-sheet 20]
- Avec --lut (LUT Sony S-Log3 -> Rec.709), les vignettes sont converties pour l'aperçu :
  on juge les visages, la lumière et les couleurs comme dans le film final.
- La vignette est prise au moment le plus stable du clip si analyze_shots.py a tourné.
Écrit _BSW/thumbs/NNNN.jpg et _BSW/thumbs/planche_XXX.jpg.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import get_logger, read_json, run, work_dir  # noqa: E402

from PIL import Image, ImageDraw  # noqa: E402

TW, TH, COLS, LABEL = 384, 216, 5, 30


def esc(p: str) -> str:
    return p.replace('\\', '\\\\').replace("'", r"\'").replace(':', r'\:')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('wedding')
    ap.add_argument('--lut', default='')
    ap.add_argument('--per-sheet', type=int, default=20)
    a = ap.parse_args()
    root = Path(a.wedding).resolve()
    wd = work_dir(root)
    log = get_logger(root, 'thumbs')
    inv = [c for c in read_json(wd / 'inventory.json', []) if c['kind'] == 'video' and c['readable']]
    shots = read_json(wd / 'shots.json', {}) or {}
    out = wd / 'thumbs'
    out.mkdir(exist_ok=True)
    vf = f'scale={TW}:{TH}:force_original_aspect_ratio=decrease'
    if a.lut:
        if not Path(a.lut).exists():
            sys.exit(f'LUT introuvable : {a.lut}')
        vf = f"format=rgb48le,lut3d=file='{esc(a.lut)}',{vf}"
    for c in inv:
        t_file = out / f"{c['id']:04d}.jpg"
        if t_file.exists():
            continue
        s = shots.get(str(c['id']), {})
        t = s.get('most_stable_t', c['duration'] / 2)
        r = run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(t, 0):.2f}', '-i', c['file'], '-frames:v', '1',
                 '-vf', vf, '-q:v', '3', str(t_file)])
        if r.returncode:
            log.warning('vignette impossible #%s %s : %s', c['id'], c['name'], r.stderr.strip()[:200])
    sheets = 0
    for s0 in range(0, len(inv), a.per_sheet):
        chunk = inv[s0:s0 + a.per_sheet]
        rows = (len(chunk) + COLS - 1) // COLS
        sheet = Image.new('RGB', (TW * COLS, (TH + LABEL) * rows), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for k, c in enumerate(chunk):
            x, y = (k % COLS) * TW, (k // COLS) * (TH + LABEL)
            p = out / f"{c['id']:04d}.jpg"
            if p.exists():
                im = Image.open(p)
                im.thumbnail((TW, TH))
                sheet.paste(im, (x, y + LABEL))
            flags = ','.join(f[:6] for f in shots.get(str(c['id']), {}).get('flags', []))
            d.text((x + 4, y + 2), f"#{c['id']} {c['camera']} {c['fps_nominal']}p {c['duration']:.0f}s", fill=(255, 220, 0))
            d.text((x + 4, y + 15), f"{c['section'][3:15]} {flags}", fill=(255, 120, 120) if flags else (170, 170, 170))
        sheet.save(out / f'planche_{s0 // a.per_sheet:03d}.jpg', quality=85)
        sheets += 1
    log.info('%d vignettes, %d planches dans %s%s', len(inv), sheets, out,
             ' (aperçu converti en Rec.709)' if a.lut else ' (images Log, grises : c\'est normal)')


if __name__ == '__main__':
    main()
