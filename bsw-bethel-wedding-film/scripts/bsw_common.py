"""Outils partagés par les scripts BSW (Bethel Studio Wedding film).

Règles appliquées partout :
- les rushs sont en lecture seule : aucun script n'écrit hors du dossier _BSW/ ;
- les timecodes sont calculés en images entières avec des fractions exactes
  (jamais d'arrondi flottant cumulé) ;
- chaque script écrit un journal dans _BSW/logs/.
"""
from __future__ import annotations

import json
import logging
import os
import platform
import subprocess
import sys
from datetime import datetime
from fractions import Fraction
from pathlib import Path

TIMELINE_FPS = 25
VIDEO_EXT = {'.mp4', '.mov', '.mxf', '.m4v', '.mts', '.avi'}
AUDIO_EXT = {'.wav', '.mp3', '.m4a', '.aac', '.aif', '.aiff', '.flac'}
WORK_DIR = '_BSW'

SECTIONS = ['00_INFOS', '01_PREPARATIFS', '02_MAIRIE', '03_CEREMONIE', '04_RECEPTION',
            '05_TEMOIGNAGES', '06_PLANS_DE_COUPE', '07_SON', '08_MUSIQUE']
SPEECH_SECTIONS = {'02_MAIRIE', '03_CEREMONIE', '04_RECEPTION', '05_TEMOIGNAGES', '07_SON'}


# ---------------------------------------------------------------- fichiers / journaux

def work_dir(wedding: Path) -> Path:
    d = Path(wedding) / WORK_DIR
    d.mkdir(exist_ok=True)
    (d / 'logs').mkdir(exist_ok=True)
    return d


def wedding_from_bsw_path(p: Path) -> Path:
    """Remonte au dossier du mariage à partir d'un chemin situé dans _BSW/."""
    p = Path(p).resolve()
    for parent in [p] + list(p.parents):
        if parent.name == WORK_DIR:
            return parent.parent
    return p.parent


def get_logger(wedding: Path, name: str) -> logging.Logger:
    log = logging.getLogger(name)
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    fh = logging.FileHandler(work_dir(wedding) / 'logs' / f'{name}_{stamp}.log', encoding='utf-8')
    fh.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(logging.Formatter('%(message)s'))
    log.addHandler(fh)
    log.addHandler(sh)
    return log


def assert_inside_workdir(target: Path, wedding: Path) -> None:
    """Refuse toute écriture hors de _BSW/ (protection des rushs)."""
    target = Path(target).resolve()
    wd = (Path(wedding) / WORK_DIR).resolve()
    if wd != target and wd not in target.parents:
        raise SystemExit(f'REFUS : écriture hors de {wd} interdite ({target}).')


def write_json(path: Path, data, wedding: Path | None = None) -> None:
    path = Path(path)
    if wedding is not None:
        assert_inside_workdir(path, wedding)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, path)


def read_json(path: Path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding='utf-8'))


# ---------------------------------------------------------------- ffprobe

def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def probe(path: Path) -> dict:
    r = run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', str(path)])
    try:
        return json.loads(r.stdout or '{}')
    except json.JSONDecodeError:
        return {}


def parse_rate(s: str | None) -> Fraction | None:
    """'100/1' -> Fraction(100), '30000/1001' -> Fraction(30000, 1001)."""
    if not s or s in ('0/0', '0/1'):
        return None
    try:
        n, d = s.split('/') if '/' in s else (s, '1')
        f = Fraction(int(n), int(d))
        return f if f > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def nominal_fps(rate: Fraction | None) -> int | None:
    """Cadence nominale entière (29.97 -> 30, 100 -> 100)."""
    return None if rate is None else int(round(float(rate)))


# ---------------------------------------------------------------- timecodes

def sec_to_frames(sec: float, fps: Fraction) -> int:
    """Seconde source -> index d'image source (arrondi à l'image la plus proche)."""
    return int(round(Fraction(str(sec)) * fps))


def frames_to_tc(frames: int, fps: int = TIMELINE_FPS) -> str:
    sign = '-' if frames < 0 else ''
    frames = abs(int(frames))
    f = frames % fps
    s = frames // fps
    return f'{sign}{s // 3600:02d}:{(s // 60) % 60:02d}:{s % 60:02d}:{f:02d}'


def tc_to_frames(tc: str, fps: int = TIMELINE_FPS) -> int:
    h, m, s, f = (int(x) for x in tc.replace(';', ':').split(':'))
    if f >= fps or m >= 60 or s >= 60:
        raise ValueError(f'timecode invalide pour {fps} i/s : {tc}')
    return ((h * 60 + m) * 60 + s) * fps + f


def fmt_dur(frames: int, fps: int = TIMELINE_FPS) -> str:
    s = frames // fps
    return f'{s // 60}:{s % 60:02d}'


# ---------------------------------------------------------------- DaVinci Resolve

def resolve_paths() -> tuple[str, str]:
    sysname = platform.system()
    if sysname == 'Darwin':
        api = '/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting'
        lib = '/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so'
    elif sysname == 'Windows':
        api = os.path.expandvars(r'%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting')
        lib = r'C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll'
    else:
        api, lib = '/opt/resolve/Developer/Scripting', '/opt/resolve/libs/Fusion/fusionscript.so'
    return os.environ.get('RESOLVE_SCRIPT_API', api), os.environ.get('RESOLVE_SCRIPT_LIB', lib)


def connect_resolve():
    """Retourne l'objet resolve, ou None avec un message clair (jamais d'exception muette)."""
    api, lib = resolve_paths()
    os.environ.setdefault('RESOLVE_SCRIPT_API', api)
    os.environ.setdefault('RESOLVE_SCRIPT_LIB', lib)
    mod = os.path.join(api, 'Modules')
    if mod not in sys.path:
        sys.path.append(mod)
    try:
        import DaVinciResolveScript as dvr  # type: ignore
    except ImportError as e:
        return None, f'module de scripting DaVinci introuvable ({mod}) : {e}'
    try:
        r = dvr.scriptapp('Resolve')
    except Exception as e:  # noqa: BLE001
        return None, f'connexion à DaVinci impossible : {e}'
    if not r:
        return None, ('DaVinci ne répond pas. Ouvre DaVinci Resolve Studio, puis Préférences > Général > '
                      'External scripting using = Local, et relance.')
    return r, ''


def has_method(obj, name: str) -> bool:
    """Test de capacité fiable : hasattr() renvoie toujours True sur les objets Resolve."""
    try:
        return name in dir(obj)
    except Exception:  # noqa: BLE001
        return False
