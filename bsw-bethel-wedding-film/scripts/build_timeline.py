"""Crée l'ébauche dans DaVinci Resolve Studio à partir de _BSW/edl.json (déjà vérifié et validé).

Usage : python3 build_timeline.py <dossier_mariage> [--dry-run] [--lut "Sony/SLog3SGamut3.CineToLC-709TypeA.cube"]
        [--no-stabilize] [--no-transitions]

Sécurité :
- travaille TOUJOURS dans un NOUVEAU projet (jamais dans un projet existant) ;
- refuse de démarrer si le projet ouvert n'est pas enregistré (DaVinci le perdrait) ;
- ne supprime rien, ne déplace aucun rush ; chaque action est relue et journalisée ;
- une réponse vide de DaVinci est comptée comme un ÉCHEC, jamais comme un succès.
Résultat : _BSW/build_log.json (+ journal texte dans _BSW/logs/).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import (connect_resolve, fmt_dur, frames_to_tc, get_logger, has_method,  # noqa: E402
                        read_json, work_dir, write_json)

DEFAULT_LUT = 'Sony/SLog3SGamut3.CineToLC-709TypeA.cube'
# Libellés possibles selon les versions de DaVinci : on essaie, puis on relit ce qui a été pris.
RCM_SETTINGS = [
    ('colorScienceMode', ['davinciYRGBColorManagedv2', 'davinciYRGBColorManaged']),
    ('rcmPresetMode', ['Custom']),
    ('separateColorSpaceAndGamma', ['0']),
    ('colorSpaceTimeline', ['DaVinci WG/Intermediate', 'DaVinci Wide Gamut Intermediate']),
    ('colorSpaceOutput', ['Rec.709 Gamma 2.4', 'Rec.709 (Scene)']),
]
SLOG3_INPUT = ['S-Gamut3.Cine/S-Log3', 'Sony S-Gamut3.Cine/S-Log3', 'Sony S-Gamut3.Cine S-Log3']
AUDIO_TRACKS = {1: 'Paroles', 2: 'Son table', 3: 'Musique A', 4: 'Musique B'}


class Build:
    def __init__(self, root: Path, edl: dict, args):
        self.root, self.edl, self.a = root, edl, args
        self.log = get_logger(root, 'build_timeline')
        self.report = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'steps': [], 'problems': []}

    def step(self, name, ok, detail=''):
        self.report['steps'].append({'step': name, 'ok': bool(ok), 'detail': detail})
        (self.log.info if ok else self.log.warning)('%s %s %s', 'OK ' if ok else 'ÉCHEC', name, detail)
        if not ok:
            self.report['problems'].append(f'{name} : {detail}')
        return ok

    def stop(self, msg):
        self.step('ARRÊT', False, msg)
        self.save_report()
        sys.exit('ARRÊT : ' + msg)

    def save_report(self):
        self.report['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
        write_json(work_dir(self.root) / 'build_log.json', self.report, self.root)

    # ------------------------------------------------------------------ projet
    def open_new_project(self, r):
        pm = r.GetProjectManager()
        cur = pm.GetCurrentProject()
        if cur:
            name = cur.GetName()
            if name == 'Untitled Project':
                has_content = (cur.GetTimelineCount() or 0) > 0 or bool(
                    cur.GetMediaPool().GetRootFolder().GetClipList())
                if has_content:
                    self.stop('le projet ouvert « Untitled Project » contient des éléments et n\'est pas enregistré. '
                              'Enregistre-le (ou ferme-le) dans DaVinci, puis relance.')
            elif not pm.SaveProject():
                self.stop(f'impossible d\'enregistrer le projet ouvert « {name} ». Enregistre-le à la main, puis relance.')
            else:
                self.step('projet ouvert enregistré', True, name)
        existing = set(pm.GetProjectListInCurrentFolder() or [])
        base, n = self.edl['project_name'], 2
        name = base
        while name in existing:
            name = f'{base}_{n}'
            n += 1
        proj = pm.CreateProject(name)
        if not proj:
            self.stop(f'DaVinci a refusé de créer le projet « {name} » (ouvre un projet vide enregistré puis relance).')
        self.step('nouveau projet', True, name)
        self.report['project'] = name
        return pm, proj

    def settings(self, proj):
        w, h = self.edl['resolution']
        for k, v in {'timelineFrameRate': '25', 'timelineResolutionWidth': str(w),
                     'timelineResolutionHeight': str(h)}.items():
            proj.SetSetting(k, v)
            got = str(proj.GetSetting(k))
            self.step(f'réglage {k}', got.split('.')[0] == v, f'demandé {v}, lu {got}')
        mode = self.edl['color'].get('mode', 'rcm')
        self.color_mode = mode
        if mode == 'rcm':
            for key, cands in RCM_SETTINGS:
                ok = False
                for v in cands:
                    if proj.SetSetting(key, v) and str(proj.GetSetting(key)) == v:
                        ok = True
                        break
                self.step(f'couleur {key}', ok, f'lu : {proj.GetSetting(key)}')
                if key == 'colorScienceMode' and not ok:
                    self.log.warning('Gestion couleur DaVinci impossible : repli sur la LUT S-Log3 -> Rec.709.')
                    self.color_mode = 'lut'
                    break
        if self.color_mode == 'lut':
            proj.RefreshLUTList()

    # ------------------------------------------------------------------ médias
    def import_media(self, proj):
        mp = proj.GetMediaPool()
        root_f = mp.GetRootFolder()
        bins = {}
        by_path, failed = {}, []
        files = {}
        for it in self.edl['items']:
            folder = it.get('section_folder') or ('08_MUSIQUE' if it.get('role') == 'musique' else 'AUTRES')
            files.setdefault(folder, set()).add(it['file'])
        for folder, paths in sorted(files.items()):
            b = mp.AddSubFolder(root_f, folder) or root_f
            bins[folder] = b
            mp.SetCurrentFolder(b)
            got = mp.ImportMedia(sorted(paths)) or []
            for g in got:
                by_path[g.GetClipProperty('File Path')] = g
            missing = [p for p in paths if p not in by_path]
            failed += missing
            self.step(f'import {folder}', not missing, f'{len(got)}/{len(paths)} fichiers')
        mp.SetCurrentFolder(root_f)
        self.mp, self.by_path = mp, by_path
        # ralentis : conformer 50p/100p en 25 i/s (50 % / 25 %), relu ensuite
        for p in sorted({i['file'] for i in self.edl['items'] if i.get('conform')}):
            mpi = by_path.get(p)
            if not mpi:
                continue
            ok = mpi.SetClipProperty('FPS', '25') and abs(float(mpi.GetClipProperty('FPS') or 0) - 25) < 0.01
            self.step('ralenti (cadence 25)', ok, Path(p).name)
            if not ok:
                self.report.setdefault('ralentis_a_faire', []).append(Path(p).name)
        if self.color_mode == 'rcm':
            for p in sorted({i['file'] for i in self.edl['items'] if i['kind'] == 'video'}):
                mpi = by_path.get(p)
                if not mpi:
                    continue
                ok = False
                for v in SLOG3_INPUT:
                    if mpi.SetClipProperty('Input Color Space', v) and mpi.GetClipProperty('Input Color Space') == v:
                        ok = True
                        break
                if not ok:
                    self.report.setdefault('espace_couleur_a_regler', []).append(Path(p).name)
            n = len(self.report.get('espace_couleur_a_regler', []))
            self.step('espace couleur S-Gamut3.Cine/S-Log3', n == 0,
                      f'{n} clip(s) à régler à la main (clic droit > Input Color Space)' if n else 'tous les clips')
        return failed

    # ------------------------------------------------------------------ timeline
    def timeline(self, proj):
        name, n = self.edl['timeline_name'], 2
        existing = {proj.GetTimelineByIndex(i + 1).GetName() for i in range(proj.GetTimelineCount() or 0)}
        while name in existing:
            name = f"{self.edl['timeline_name']}_{n}"
            n += 1
        tl = self.mp.CreateEmptyTimeline(name)
        if not tl:
            self.stop('création de la timeline refusée.')
        proj.SetCurrentTimeline(tl)
        need_v = max([i['track'] for i in self.edl['items'] if i['kind'] == 'video'] or [1])
        need_a = max([i['track'] for i in self.edl['items'] if i['kind'] == 'audio'] or [1])
        while tl.GetTrackCount('video') < need_v:
            if not tl.AddTrack('video'):
                break
        while tl.GetTrackCount('audio') < need_a:
            if not tl.AddTrack('audio', 'stereo'):
                break
        for k, v in AUDIO_TRACKS.items():
            if k <= tl.GetTrackCount('audio'):
                tl.SetTrackName('audio', k, v)
        self.step('timeline', True, f'{name} : {tl.GetTrackCount("video")} pistes vidéo, {tl.GetTrackCount("audio")} audio')
        self.report['timeline'] = name
        return tl

    def place(self, tl):
        t0 = tl.GetStartFrame()
        placed = {}
        order = sorted(self.edl['items'], key=lambda i: (0 if i['kind'] == 'video' else 1, i['track'], i['rec_start']))
        for it in order:
            mpi = self.by_path.get(it['file'])
            if not mpi:
                self.step('placement', False, f"média absent : {Path(it['file']).name}")
                continue
            info = {'mediaPoolItem': mpi, 'startFrame': it['src_start'], 'endFrame': it['src_end'],
                    'recordFrame': t0 + it['rec_start'], 'trackIndex': it['track'],
                    'mediaType': 1 if it['kind'] == 'video' else 2}
            res = self.mp.AppendToTimeline([info]) or []
            ti = res[0] if res else None
            if not ti:
                self.step('placement', False, f"refusé : {Path(it['file']).name} à {frames_to_tc(it['rec_start'])}")
                continue
            start, dur = ti.GetStart() - t0, ti.GetDuration()
            if abs(start - it['rec_start']) > 1 or abs(dur - it['rec_len']) > 1:
                self.report['problems'].append(
                    f"{Path(it['file']).name} : attendu {frames_to_tc(it['rec_start'])} ({it['rec_len']} i), "
                    f"placé {frames_to_tc(start)} ({dur} i)")
            placed[it['id']] = ti
        # vérification par relecture : nombre d'éléments par piste
        for kind in ('video', 'audio'):
            for tr in range(1, tl.GetTrackCount(kind) + 1):
                want = sum(1 for i in self.edl['items'] if i['kind'] == kind and i['track'] == tr)
                got = len(tl.GetItemListInTrack(kind, tr) or [])
                if want:
                    self.step(f'relecture {kind} {tr}', got >= want, f'{got}/{want} éléments')
        return placed

    def markers(self, tl):
        ok = 0
        for m in self.edl['markers']:
            ok += bool(tl.AddMarker(m['frame'], m['color'], m['name'], m.get('note', ''), max(1, m['duration'])))
        self.step('marqueurs de sections', ok == len(self.edl['markers']), f'{ok}/{len(self.edl["markers"])}')
        if self.edl.get('beat_markers'):
            taken = {m['frame'] for m in self.edl['markers']}
            nb = sum(bool(tl.AddMarker(f, 'Sand', 'temps fort', 'coupe possible sur la musique', 1))
                     for f in self.edl['beat_markers'] if f not in taken)
            self.step('marqueurs temps forts (Sand)', nb > 0, f'{nb}')

    def color_and_stab(self, proj, placed):
        vids = [i for i in self.edl['items'] if i['kind'] == 'video' and i['id'] in placed]
        if self.color_mode == 'lut':
            lut = self.a.lut or self.edl['color'].get('lut') or DEFAULT_LUT
            ok = sum(bool(placed[i['id']].GetNodeGraph().SetLUT(1, lut)) for i in vids)
            self.step('LUT S-Log3 -> Rec.709 (nœud 1)', ok == len(vids), f'{ok}/{len(vids)} — {lut}')
        groups = {}
        if has_method(proj, 'AddColorGroup'):
            for i in vids:
                cam = i.get('camera') or 'CAM'
                if cam not in groups:
                    existing = {g.GetName(): g for g in (proj.GetColorGroupsList() or [])}
                    groups[cam] = existing.get(cam) or proj.AddColorGroup(cam)
                g = groups[cam]
                if g:
                    placed[i['id']].AssignToColorGroup(g)
            self.step('groupes couleur par caméra', bool(groups), ', '.join(groups))
        if self.a.no_stabilize:
            return
        todo = [i for i in vids if i.get('stabilize')]
        ok = 0
        for k, i in enumerate(todo, 1):
            res = placed[i['id']].Stabilize()
            ok += bool(res)
            if not res:
                self.report['problems'].append(f"stabilisation refusée : {Path(i['file']).name}")
            if k % 10 == 0:
                self.log.info('  stabilisation %d/%d', k, len(todo))
        if todo:
            self.step('stabilisation', ok == len(todo), f'{ok}/{len(todo)} plans')

    def transitions(self, tl, placed):
        items = [i for i in self.edl['items'] if i['id'] in placed]
        v1 = sorted([i for i in items if i['kind'] == 'video' and i['track'] == 1], key=lambda i: i['rec_start'])
        if not v1:
            return
        first, last = placed[v1[0]['id']], placed[v1[-1]['id']]
        if has_method(first, 'SetFades'):
            self.step('fondu d\'ouverture', bool(first.SetFades({'FadeIn': 25})), '1 s')
            self.step('fondu de fin', bool(last.SetFades({'FadeOut': 50})), '2 s')
            for i in items:
                if i['kind'] == 'audio' and (i.get('fade_in') or i.get('fade_out')):
                    placed[i['id']].SetFades({'FadeIn': int(i.get('fade_in', 0)), 'FadeOut': int(i.get('fade_out', 0))})
        else:
            self.report['problems'].append('fondus : DaVinci < 21.1, à faire à la main')
        if self.a.no_transitions or not has_method(first, 'AddTransition'):
            return
        n = ok = 0
        for a, b in zip(v1, v1[1:]):
            if a['section'] != b['section'] and a['rec_start'] + a['rec_len'] == b['rec_start']:
                n += 1
                ok += bool(placed[b['id']].AddTransition({'type': 'Cross Dissolve', 'category': 'simple',
                                                          'position': 'start', 'alignment': 'center', 'duration': 12}))
        if n:
            self.step('fondus enchaînés entre sections', ok == n,
                      f'{ok}/{n} (refusé = pas assez de marge dans le rush, à faire à la main)')

    def run(self):
        e = self.edl
        self.log.info('Ébauche : %d éléments, %s, projet « %s »', len(e['items']), fmt_dur(e['total_frames']),
                      e['project_name'])
        if self.a.dry_run:
            for it in e['items']:
                self.log.info('  %s%d %s %s +%d i  %s', it['kind'][0].upper(), it['track'], frames_to_tc(it['rec_start']),
                              Path(it['file']).name, it['rec_len'],
                              (' [ralenti]' if it.get('conform') else '') + (' [stab]' if it.get('stabilize') else ''))
            self.log.info('Essai à blanc : rien n\'a été envoyé à DaVinci.')
            return
        r, err = connect_resolve()
        if not r:
            self.stop(err)
        product, ver = r.GetProductName() or '', r.GetVersionString() or ''
        self.report['resolve'] = f'{product} {ver}'
        if 'Studio' not in product:
            self.stop(f'{product} {ver} : le skill demande DaVinci Resolve Studio (scripting externe et outils IA).')
        self.step('DaVinci', True, f'{product} {ver}')
        pm, proj = self.open_new_project(r)
        self.settings(proj)
        self.import_media(proj)
        tl = self.timeline(proj)
        placed = self.place(tl)
        self.markers(tl)
        self.color_and_stab(proj, placed)
        self.transitions(tl, placed)
        self.step('enregistrement du projet', bool(pm.SaveProject()), self.report.get('project', ''))
        self.save_report()
        self.log.info('Terminé : %d problème(s). Détail : _BSW/build_log.json', len(self.report['problems']))
        for p in self.report['problems']:
            self.log.info('  - %s', p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('wedding')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--lut', default='')
    ap.add_argument('--no-stabilize', action='store_true')
    ap.add_argument('--no-transitions', action='store_true')
    a = ap.parse_args()
    root = Path(a.wedding).resolve()
    edl = read_json(work_dir(root) / 'edl.json')
    if not edl:
        sys.exit('Pas de _BSW/edl.json : lance plan_tools.py compile, puis fais valider le résumé.')
    plan_m = (work_dir(root) / 'plan.json').stat().st_mtime
    if plan_m > (work_dir(root) / 'edl.json').stat().st_mtime:
        sys.exit('plan.json a changé après la compilation : relance plan_tools.py compile.')
    Build(root, edl, a).run()


if __name__ == '__main__':
    main()
