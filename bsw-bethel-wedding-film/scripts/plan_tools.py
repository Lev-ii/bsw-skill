"""Vérifie et compile le plan de montage avant toute écriture dans DaVinci.

Usage :
  python3 plan_tools.py check   <dossier_mariage>          # contrôle, n'écrit rien
  python3 plan_tools.py fix     <dossier_mariage>          # corrige les coupes en pleine phrase
                                                           # (sauvegarde plan.json -> plan_avant_fix_N.json)
  python3 plan_tools.py compile <dossier_mariage> [--no-snap]
        # calcule chaque placement en images entières, cale les coupes sur la musique,
        # écrit _BSW/edl.json + _BSW/edl_resume.md (à montrer au monteur avant validation)

Le plan (_BSW/plan.json) est écrit par Claude. Format : voir references/format-plan.md.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import (TIMELINE_FPS, fmt_dur, frames_to_tc, read_json, sec_to_frames,  # noqa: E402
                        work_dir, write_json)

FPS = TIMELINE_FPS
SNAP_TOL = 12          # images : on déplace une coupe de 0,48 s au plus pour tomber sur un temps
MIN_CLIP = 13          # images : un plan de moins d'environ 0,5 s est refusé
SPEECH_MARGIN = 0.10   # s : une coupe à moins de 0,1 s à l'intérieur d'un mot est une coupe en pleine parole
PAD_IN, PAD_OUT = 0.25, 0.35
MARKER_COLORS = {'Blue', 'Cyan', 'Green', 'Yellow', 'Red', 'Pink', 'Purple', 'Fuchsia', 'Rose', 'Lavender',
                 'Sky', 'Mint', 'Lemon', 'Sand', 'Cocoa', 'Cream'}


class Report:
    def __init__(self):
        self.errors, self.warnings, self.infos = [], [], []

    def err(self, m):
        self.errors.append(m)

    def warn(self, m):
        self.warnings.append(m)

    def info(self, m):
        self.infos.append(m)

    def dump(self):
        for m in self.errors:
            print('ERREUR    :', m)
        for m in self.warnings:
            print('ATTENTION :', m)
        for m in self.infos:
            print('INFO      :', m)
        print(f'\n{len(self.errors)} erreur(s), {len(self.warnings)} avertissement(s).')


# ---------------------------------------------------------------- données

def load(root: Path):
    wd = work_dir(root)
    plan = read_json(wd / 'plan.json')
    if plan is None:
        sys.exit('Pas de _BSW/plan.json.')
    inv = {c['file']: c for c in read_json(wd / 'inventory.json', [])}
    tr = read_json(wd / 'transcripts.json', {}) or {}
    shots = {s['file']: s for s in (read_json(wd / 'shots.json', {}) or {}).values() if 'file' in s}
    music = read_json(wd / 'music.json', {}) or {}
    return wd, plan, inv, tr, shots, music


def src_fps(c: dict) -> Fraction:
    if c['kind'] == 'audio':
        return Fraction(FPS)           # les audios sont comptés à la cadence du projet (25)
    return Fraction(c['fps']) if c.get('fps') else Fraction(FPS)


def is_slowmo(c: dict, clip: dict) -> bool:
    return c['kind'] == 'video' and (c.get('fps_nominal') or 0) > 30 and clip.get('slowmo', True)


def rec_length(src_len: int, c: dict, clip: dict) -> int:
    if c['kind'] == 'audio' or is_slowmo(c, clip):
        return src_len                 # ralenti « conformé » : 1 image source = 1 image timeline
    return int(src_len * FPS // src_fps(c))   # Resolve arrondit à l'image inférieure


def src_delta(rec_delta: int, c: dict, clip: dict) -> int:
    if c['kind'] == 'audio' or is_slowmo(c, clip):
        return rec_delta
    return int(round(Fraction(rec_delta) * src_fps(c) / FPS))


def speech_cuts(segs: list, t: float) -> list:
    """Mots ou phrases coupés si on coupe au temps t (secondes source)."""
    hits = []
    for s in segs:
        words = s.get('words') or [[s['start'], s['end'], s['text']]]
        for w0, w1, w in words:
            if w0 + SPEECH_MARGIN < t < w1 - SPEECH_MARGIN:
                hits.append((s, w))
        if not hits and s['start'] + SPEECH_MARGIN < t < s['end'] - SPEECH_MARGIN and s.get('words') is None:
            hits.append((s, ''))
    return hits


def uses_audio(c: dict, clip: dict, track: int, sec: dict | None = None) -> bool:
    """Son du plan gardé ? Par défaut oui, sauf dans les sections montées sur la musique."""
    if c['kind'] == 'audio':
        return True
    default = (sec or {}).get('rhythm') != 'music'
    return (track == 1 and clip.get('audio', default) and c.get('audio_streams', 0) > 0
            and not is_slowmo(c, clip))


# ---------------------------------------------------------------- contrôle

def check(plan, inv, tr, rep: Report) -> None:
    if plan.get('fps', FPS) != FPS:
        rep.err(f'le plan doit être en {FPS} i/s (timeline Studio Bethel).')
    if not plan.get('sections'):
        rep.err('aucune section dans le plan.')
    used = {}
    for si, sec in enumerate(plan.get('sections', [])):
        name = sec.get('name', f'section {si}')
        if sec.get('color', 'Blue') not in MARKER_COLORS:
            rep.warn(f'{name} : couleur de marqueur inconnue « {sec.get("color")} », Blue utilisé.')
        for ci, clip in enumerate(sec.get('clips', [])):
            where = f'{name} #{ci} ({Path(clip.get("file", "?")).name})'
            c = inv.get(clip.get('file'))
            if not c:
                rep.err(f'{where} : fichier absent de l\'inventaire (chemin exact ?).')
                continue
            if not c['readable']:
                rep.err(f'{where} : fichier illisible.')
                continue
            a, b = float(clip.get('in', -1)), float(clip.get('out', -1))
            if not 0 <= a < b:
                rep.err(f'{where} : in/out invalides ({a} -> {b}).')
                continue
            if b > c['duration'] + 0.02:
                rep.err(f'{where} : out {b} s dépasse la durée du clip ({c["duration"]} s).')
            track = int(clip.get('track', 1))
            if track >= 2 and 'at' not in clip and c['kind'] == 'video':
                rep.err(f'{where} : un plan en piste {track} doit avoir « at » (secondes depuis le début de la section).')
            if c['kind'] == 'audio' and 'at' not in clip:
                rep.err(f'{where} : un son séparé doit avoir « at ».')
            fr = sec_to_frames(b, src_fps(c)) - sec_to_frames(a, src_fps(c))
            if rec_length(fr, c, clip) < MIN_CLIP:
                rep.err(f'{where} : plan trop court à l\'écran (< 0,5 s).')
            if uses_audio(c, clip, track, sec) and c['file'] in tr:
                for t, label in ((a, 'début'), (b, 'fin')):
                    hits = speech_cuts(tr[c['file']], t)
                    if hits:
                        s, w = hits[0]
                        msg = f'{where} : coupe en pleine parole au {label} ({t:.2f} s, « {s["text"][:60]} »).'
                        (rep.err if clip.get('keep_whole') or sec.get('rhythm') == 'speech' else rep.warn)(msg)
            for (f, ua, ub, uw) in used.get(c['file'], []):
                if a < ub and ua < b:
                    rep.warn(f'{where} : même passage déjà utilisé ({uw}).')
            used.setdefault(c['file'], []).append((c['file'], a, b, where))
        for mi, m in enumerate(sec.get('music', [])):
            c = inv.get(m.get('file'))
            if not c:
                rep.err(f'{name} musique #{mi} : fichier absent de l\'inventaire.')
            elif float(m.get('out', c['duration'])) > c['duration'] + 0.02:
                rep.err(f'{name} musique #{mi} : out dépasse la durée du morceau.')


def fix(plan, inv, tr, rep: Report) -> int:
    n = 0
    for sec in plan.get('sections', []):
        for clip in sec.get('clips', []):
            c = inv.get(clip.get('file'))
            if not c or not uses_audio(c, clip, int(clip.get('track', 1)), sec) or c['file'] not in tr:
                continue
            segs = tr[c['file']]
            a, b = float(clip['in']), float(clip['out'])
            for s in segs:
                if s['start'] + SPEECH_MARGIN < a < s['end'] - SPEECH_MARGIN or speech_cuts([s], a):
                    a = max(0.0, s['start'] - PAD_IN)
                if s['start'] + SPEECH_MARGIN < b < s['end'] - SPEECH_MARGIN or speech_cuts([s], b):
                    b = min(c['duration'], s['end'] + PAD_OUT)
            if (a, b) != (float(clip['in']), float(clip['out'])):
                rep.info(f'{Path(c["file"]).name} : {clip["in"]}-{clip["out"]} -> {a:.2f}-{b:.2f} (phrase entière)')
                clip['in'], clip['out'] = round(a, 2), round(b, 2)
                n += 1
    return n


# ---------------------------------------------------------------- compilation

def stable_choice(shot: dict | None, a: float, b: float) -> tuple[float, list]:
    if not shot or 'windows' not in shot:
        return 0.0, []
    w = [x for x in shot['windows'] if a - 1 <= x['t'] <= b + 1] or shot['windows']
    return max(x['shake'] for x in w), shot.get('flags', [])


def compile_plan(plan, inv, tr, shots, music, rep: Report, snap: bool = True) -> dict:
    opts = plan.get('options', {})
    stab_mode = opts.get('stabilize', 'auto')
    items, markers, beat_marks = [], [], []
    beat_frames, down_frames = [], []
    cursor = 0
    music_lane = 0
    for sec in plan['sections']:
        name = sec.get('name', '?')
        sec_start = cursor
        # 1) musiques de la section (positions connues dès le début de la section)
        for m in sec.get('music', []):
            c = inv[m['file']]
            m_in = float(m.get('in', 0))
            m_out = float(m.get('out', c['duration']))
            s0, s1 = sec_to_frames(m_in, Fraction(FPS)), sec_to_frames(m_out, Fraction(FPS))
            rec = sec_start + int(round(float(m.get('at', 0)) * FPS))
            items.append({'kind': 'audio', 'role': 'musique', 'track': 3 + (music_lane % 2), 'file': c['file'],
                          'src_start': s0, 'src_end': s1, 'rec_start': rec, 'rec_len': s1 - s0, 'section': name,
                          'fade_in': int(round(float(m.get('fade_in', 1.0)) * FPS)),
                          'fade_out': int(round(float(m.get('fade_out', 2.0)) * FPS)), 'why': m.get('why', 'musique')})
            music_lane += 1
            mb = music.get(c['file'])
            if mb:
                for t in mb['beats']:
                    if m_in <= t < m_out:
                        beat_frames.append(rec + int(round((t - m_in) * FPS)))
                for t in mb['downbeats']:
                    if m_in <= t < m_out:
                        down_frames.append(rec + int(round((t - m_in) * FPS)))
            elif sec.get('rhythm') == 'music':
                rep.warn(f'{name} : {Path(c["file"]).name} pas analysée (beats.py) : coupes non calées.')
        beat_frames.sort()
        down_frames.sort()
        # 2) plans
        for ci, clip in enumerate(sec.get('clips', [])):
            c = inv[clip['file']]
            fps = src_fps(c)
            track = int(clip.get('track', 1))
            s0, s1 = sec_to_frames(float(clip['in']), fps), sec_to_frames(float(clip['out']), fps)
            length = rec_length(s1 - s0, c, clip)
            audio = uses_audio(c, clip, track, sec)
            if c['kind'] == 'audio':
                rec = sec_start + int(round(float(clip['at']) * FPS))
            elif track == 1:
                rec = cursor
            else:
                rec = sec_start + int(round(float(clip['at']) * FPS))
            # calage sur la musique : seulement les plans sans parole des sections rythmées
            can_snap = (snap and opts.get('snap', True) and sec.get('rhythm') == 'music' and track == 1
                        and not audio and not clip.get('keep_whole') and c['kind'] == 'video')
            if can_snap and beat_frames:
                end = rec + length
                last = ci == len(sec['clips']) - 1 or all(int(x.get('track', 1)) != 1 for x in sec['clips'][ci + 1:])
                pool = down_frames if last and down_frames else beat_frames
                cands = [bf for bf in pool if abs(bf - end) <= SNAP_TOL and bf - rec >= MIN_CLIP]
                if not cands and pool is down_frames:
                    cands = [bf for bf in beat_frames if abs(bf - end) <= SNAP_TOL and bf - rec >= MIN_CLIP]
                if cands:
                    target = min(cands, key=lambda bf: abs(bf - end))
                    d = target - end
                    nd = src_delta(d, c, clip)
                    max_src = c['frames'] or s1
                    if s1 + nd <= max_src and s1 + nd - s0 > 0:
                        s1 += nd
                        length = rec_length(s1 - s0, c, clip)
                        if rec + length != target:      # arrondi cadence non entière : on vérifie
                            length = target - rec if c['kind'] == 'audio' or is_slowmo(c, clip) else length
                        clip['_snapped'] = d
            shake, flags = stable_choice(shots.get(c['file']), float(clip['in']), float(clip['out']))
            stab = bool(clip.get('stabilize')) if 'stabilize' in clip else (
                stab_mode == 'auto' and shake >= 1.2 and c['kind'] == 'video')
            if stab_mode == 'off':
                stab = False
            if shake >= 3.0:
                rep.warn(f'{name} #{ci} {Path(c["file"]).name} : plan très tremblé (score {shake}), à remplacer si possible.')
            base = {'file': c['file'], 'src_start': s0, 'src_end': s1, 'rec_start': rec, 'rec_len': length,
                    'section': name, 'why': clip.get('why', ''), 'keep_whole': bool(clip.get('keep_whole')),
                    'camera': c.get('camera', ''), 'section_folder': c.get('section', '')}
            if c['kind'] == 'video':
                items.append({**base, 'kind': 'video', 'track': track, 'conform': is_slowmo(c, clip),
                              'native_fps': c.get('fps_nominal'), 'stabilize': stab, 'shake': shake, 'flags': flags})
            if audio:
                role = 'son' if c['kind'] == 'audio' else 'dialogue'
                items.append({**base, 'kind': 'audio', 'role': role, 'track': 2 if role == 'son' else 1,
                              'fade_in': int(clip.get('fade_in', 0) * FPS), 'fade_out': int(clip.get('fade_out', 0) * FPS)})
            if c['kind'] == 'video' and track == 1:
                cursor = rec + length
        dur = cursor - sec_start
        if dur > 0:
            markers.append({'frame': sec_start, 'color': sec.get('color', 'Blue') if sec.get('color') in MARKER_COLORS
                            else 'Blue', 'name': name, 'note': sec.get('note', ''), 'duration': dur})
        tgt = sec.get('target')
        if tgt and abs(dur / FPS - tgt) > max(15, 0.25 * tgt):
            rep.warn(f'{name} : {fmt_dur(dur)} pour une cible de {fmt_dur(int(tgt * FPS))}.')
        for bf in down_frames:
            if sec_start <= bf < cursor:
                beat_marks.append(bf)
    # 3) collisions (AppendToTimeline abandonne en silence un plan qui en chevauche un autre)
    lanes = {}
    for it in items:
        lanes.setdefault((it['kind'], it['track']), []).append(it)
    for (kind, track), lst in lanes.items():
        lst.sort(key=lambda x: x['rec_start'])
        for x, y in zip(lst, lst[1:]):
            if y['rec_start'] < x['rec_start'] + x['rec_len']:
                rep.err(f'chevauchement {kind} piste {track} à {frames_to_tc(y["rec_start"])} : '
                        f'{Path(x["file"]).name} / {Path(y["file"]).name}')
    total = max([cursor] + [i['rec_start'] + i['rec_len'] for i in items]) if items else 0
    for it in items:
        if it.get('role') == 'musique' and it['rec_start'] + it['rec_len'] > cursor + 2 * FPS:
            rep.warn(f"musique {Path(it['file']).name} : dépasse la fin des images de "
                     f"{fmt_dur(it['rec_start'] + it['rec_len'] - cursor)} (régler son « out »).")
    for i, it in enumerate(sorted(items, key=lambda x: (x['kind'], x['track'], x['rec_start']))):
        it['id'] = i
    return {'version': 2, 'fps': FPS, 'resolution': plan.get('resolution', [3840, 2160]),
            'project_name': plan['project_name'], 'timeline_name': plan.get('timeline_name', 'BSW_ebauche'),
            'color': plan.get('color', {'mode': 'rcm'}), 'options': opts, 'total_frames': total,
            'items': sorted(items, key=lambda x: x['id']), 'markers': markers,
            'beat_markers': sorted(set(beat_marks)) if opts.get('beat_markers', True) else []}


def summary_md(edl: dict, rep: Report) -> str:
    L = [f"# Résumé de la timeline « {edl['timeline_name']} »", '',
         f"Durée totale : **{fmt_dur(edl['total_frames'])}** ({frames_to_tc(edl['total_frames'])}) · "
         f"{edl['resolution'][0]}×{edl['resolution'][1]} · {edl['fps']} i/s · couleur : {edl['color'].get('mode')}", '',
         '| Section | Début | Durée | Plans V1 | Plans V2+ | Paroles gardées | Ralentis | À stabiliser |',
         '|---|---|---|---|---|---|---|---|']
    for m in edl['markers']:
        its = [i for i in edl['items'] if i['section'] == m['name']]
        v1 = sum(1 for i in its if i['kind'] == 'video' and i['track'] == 1)
        v2 = sum(1 for i in its if i['kind'] == 'video' and i['track'] > 1)
        sp = sum(1 for i in its if i.get('role') == 'dialogue')
        sl = sum(1 for i in its if i.get('conform'))
        st = sum(1 for i in its if i.get('stabilize'))
        L.append(f"| {m['name']} | {frames_to_tc(m['frame'])} | {fmt_dur(m['duration'])} | {v1} | {v2} | {sp} | {sl} | {st} |")
    mus = [i for i in edl['items'] if i.get('role') == 'musique']
    if mus:
        L += ['', '## Musique', '']
        L += [f"- {Path(i['file']).name} : {frames_to_tc(i['rec_start'])} → {frames_to_tc(i['rec_start'] + i['rec_len'])}"
              for i in mus]
    if edl['beat_markers']:
        L.append(f"\n{len(edl['beat_markers'])} coupes possibles sur les premiers temps (marqueurs Sand).")
    if rep.errors or rep.warnings:
        L += ['', '## Points à vérifier', ''] + [f'- ❌ {e}' for e in rep.errors] + [f'- ⚠️ {w}' for w in rep.warnings]
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'fix', 'compile'])
    ap.add_argument('wedding')
    ap.add_argument('--no-snap', action='store_true')
    a = ap.parse_args()
    root = Path(a.wedding).resolve()
    wd, plan, inv, tr, shots, music = load(root)
    rep = Report()
    if a.cmd == 'fix':
        n = fix(plan, inv, tr, rep)
        if n:
            k = 1
            while (wd / f'plan_avant_fix_{k}.json').exists():
                k += 1
            shutil.copy(wd / 'plan.json', wd / f'plan_avant_fix_{k}.json')
            write_json(wd / 'plan.json', plan, root)
        rep.info(f'{n} plan(s) élargi(s) pour garder les phrases entières.')
    check(plan, inv, tr, rep)
    if a.cmd == 'compile' and not rep.errors:
        edl = compile_plan(plan, inv, tr, shots, music, rep, snap=not a.no_snap)
        if not rep.errors:
            write_json(wd / 'edl.json', edl, root)
            (wd / 'edl_resume.md').write_text(summary_md(edl, rep), encoding='utf-8')
            snapped = sum(1 for s in plan['sections'] for c in s.get('clips', []) if c.get('_snapped'))
            rep.info(f'edl.json écrit : {len(edl["items"])} éléments, {fmt_dur(edl["total_frames"])}, '
                     f'{snapped} coupe(s) calée(s) sur la musique. Résumé : _BSW/edl_resume.md')
    rep.dump()
    sys.exit(1 if rep.errors else 0)


if __name__ == '__main__':
    main()
