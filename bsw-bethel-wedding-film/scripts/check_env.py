"""Audit en LECTURE SEULE de la machine de montage. N'installe rien, ne modifie rien.

Usage : python3 check_env.py [--resolve] [--json sortie.json]
  --resolve : tente aussi une connexion à DaVinci (lecture du nom de version et du projet ouvert).
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsw_common import connect_resolve, has_method, resolve_paths, run  # noqa: E402

LIBS = {'numpy': 'analyse', 'cv2': 'analyse des plans (opencv-python)', 'PIL': 'planches (pillow)',
        'faster_whisper': 'transcription', 'librosa': 'rythme musique (facultatif, sinon détecteur intégré)'}


def first_line(cmd):
    if not shutil.which(cmd[0]):
        return None
    r = run(cmd)
    return (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr) else ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--resolve', action='store_true')
    ap.add_argument('--json')
    a = ap.parse_args()
    rep = {'os': platform.platform(), 'machine': platform.machine(), 'python': sys.version.split()[0],
           'python_path': sys.executable}
    if platform.system() == 'Darwin':
        rep['macos'] = first_line(['sw_vers', '-productVersion'])
        rep['cpu'] = first_line(['sysctl', '-n', 'machdep.cpu.brand_string'])
        mem = first_line(['sysctl', '-n', 'hw.memsize'])
        rep['ram_go'] = round(int(mem) / 2**30) if mem and mem.isdigit() else None
    rep['ffmpeg'] = first_line(['ffmpeg', '-hide_banner', '-version'])
    rep['ffprobe'] = first_line(['ffprobe', '-hide_banner', '-version'])
    rep['claude_code'] = first_line(['claude', '--version'])
    rep['node'] = first_line(['node', '--version'])
    rep['brew'] = first_line(['brew', '--version'])
    rep['libs'] = {}
    for mod, role in LIBS.items():
        try:
            m = importlib.import_module(mod)
            rep['libs'][mod] = getattr(m, '__version__', 'ok')
        except Exception:  # noqa: BLE001
            rep['libs'][mod] = None
    api, lib = resolve_paths()
    rep['resolve_scripting_dir'] = os.path.isdir(api)
    rep['resolve_fusionscript'] = os.path.exists(lib)
    if a.resolve:
        r, err = connect_resolve()
        if not r:
            rep['resolve'] = {'connected': False, 'error': err}
        else:
            pm = r.GetProjectManager()
            proj = pm.GetCurrentProject()
            rep['resolve'] = {
                'connected': True, 'product': r.GetProductName(), 'version': r.GetVersionString(),
                'studio': 'Studio' in (r.GetProductName() or ''),
                'current_project': proj.GetName() if proj else None,
                'timelines_in_project': proj.GetTimelineCount() if proj else None,
                'api_21_1': _ver_tuple(r.GetVersionString()) >= (21, 1),
                'methodes_21_1': {m: has_method(proj.GetMediaPool(), m) for m in ('CreateMulticamClip',)}
                if proj else {},
            }
    missing = []
    if not rep['ffmpeg'] or not rep['ffprobe']:
        missing.append('ffmpeg/ffprobe  ->  brew install ffmpeg')
    need = [m for m in ('numpy', 'cv2', 'PIL', 'faster_whisper') if not rep['libs'].get(m)]
    if need:
        pipn = {'cv2': 'opencv-python', 'PIL': 'pillow', 'faster_whisper': 'faster-whisper'}
        missing.append('python3 -m pip install --user ' + ' '.join(pipn.get(m, m) for m in need))
    rep['a_installer_apres_accord'] = missing
    out = json.dumps(rep, indent=1, ensure_ascii=False)
    print(out)
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            f.write(out)


def _ver_tuple(v):
    parts = []
    for x in (v or '0').split('.')[:2]:
        digits = ''.join(ch for ch in x if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


if __name__ == '__main__':
    main()
