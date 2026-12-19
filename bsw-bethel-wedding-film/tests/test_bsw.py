"""Tests BSW : python3 -m pytest tests/ -q  (aucun rush ni DaVinci nécessaire)."""
from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
sys.path.insert(0, str(HERE))

import bsw_common as bc  # noqa: E402
import plan_tools as pt  # noqa: E402


# ---------------------------------------------------------------- timecodes

def test_timecode_roundtrip():
    for f in (0, 1, 24, 25, 1499, 90000, 2159999):
        assert bc.tc_to_frames(bc.frames_to_tc(f)) == f
    assert bc.frames_to_tc(90000) == '01:00:00:00'
    with pytest.raises(ValueError):
        bc.tc_to_frames('00:00:00:25')


def test_rates():
    assert bc.parse_rate('100/1') == 100
    assert bc.parse_rate('30000/1001') == Fraction(30000, 1001)
    assert bc.parse_rate('0/0') is None
    assert bc.nominal_fps(Fraction(30000, 1001)) == 30
    assert bc.sec_to_frames(1.6, Fraction(100)) == 160      # pas d'erreur flottante
    assert bc.sec_to_frames(0.1, Fraction(30000, 1001)) == 3


# ---------------------------------------------------------------- plan

def clip(path, sec, fps, dur, kind='video', audio=1, cam='CAM_A'):
    return {'file': path, 'name': Path(path).name, 'section': sec, 'camera': cam, 'kind': kind, 'readable': True,
            'duration': dur, 'fps': str(fps) if kind == 'video' else None,
            'fps_nominal': fps if kind == 'video' else None,
            'frames': int(dur * fps) if kind == 'video' else None, 'audio_streams': audio}


@pytest.fixture
def world():
    inv = {c['file']: c for c in [
        clip('/m/01/A.mp4', '01_PREPARATIFS', 25, 20),
        clip('/m/01/B.mp4', '01_PREPARATIFS', 100, 8, audio=1, cam='CAM_B'),
        clip('/m/03/V.mp4', '03_CEREMONIE', 25, 30),
        clip('/m/03/P.mp4', '03_CEREMONIE', 30000 / 1001, 10, cam='DRONE'),
        clip('/m/08/song.wav', '08_MUSIQUE', 0, 60, kind='audio'),
    ]}
    inv['/m/03/P.mp4']['fps'] = '30000/1001'
    tr = {'/m/03/V.mp4': [{'start': 2.0, 'end': 6.0, 'text': 'oui je le veux',
                           'words': [[2.0, 2.5, 'oui'], [2.5, 3.0, 'je'], [3.0, 3.5, 'le'], [3.5, 6.0, 'veux']]}]}
    music = {'/m/08/song.wav': {'beats': [0.5 * k for k in range(120)], 'downbeats': [2.0 * k for k in range(30)]}}
    return inv, tr, music


def base_plan(sections):
    return {'project_name': 'P', 'timeline_name': 'T', 'fps': 25, 'sections': sections, 'options': {}}


def test_speech_cut_detected_and_fixed(world):
    inv, tr, _ = world
    plan = base_plan([{'name': 'Cérémonie', 'rhythm': 'speech',
                       'clips': [{'file': '/m/03/V.mp4', 'in': 2.7, 'out': 4.0, 'keep_whole': True}]}])
    r = pt.Report()
    pt.check(plan, inv, tr, r)
    assert len(r.errors) == 2
    assert pt.fix(plan, inv, tr, pt.Report()) == 1
    assert plan['sections'][0]['clips'][0]['in'] == 1.75 and plan['sections'][0]['clips'][0]['out'] == 6.35
    r2 = pt.Report()
    pt.check(plan, inv, tr, r2)
    assert not r2.errors


def test_slowmo_and_drone_lengths(world):
    inv, tr, music = world
    plan = base_plan([{'name': 'Prépa', 'rhythm': 'free', 'clips': [
        {'file': '/m/01/B.mp4', 'in': 1.0, 'out': 3.0},          # 2 s de 100p -> 8 s à l'écran
        {'file': '/m/03/P.mp4', 'in': 0.0, 'out': 2.0},          # 29,97p en temps réel
    ]}])
    r = pt.Report()
    edl = pt.compile_plan(plan, inv, tr, {}, music, r, snap=False)
    v = [i for i in edl['items'] if i['kind'] == 'video']
    assert v[0]['conform'] and v[0]['rec_len'] == 200 and v[0]['src_end'] - v[0]['src_start'] == 200
    audio = [i for i in edl['items'] if i['kind'] == 'audio']
    assert [Path(i['file']).name for i in audio] == ['P.mp4']          # ralenti : pas de son, drone : son gardé
    assert v[1]['rec_start'] == 200 and v[1]['rec_len'] == 50            # 60 images à 29,97 = 50,05 -> 50 (arrondi bas)


def test_snap_on_beats(world):
    inv, tr, music = world
    plan = base_plan([{'name': 'Ouverture', 'rhythm': 'music',
                       'music': [{'file': '/m/08/song.wav', 'in': 0, 'out': 30, 'at': 0}],
                       'clips': [{'file': '/m/01/A.mp4', 'in': 1.0, 'out': 3.3},       # finit à 2,3 s -> 2,5 s
                                 {'file': '/m/01/A.mp4', 'in': 5.0, 'out': 6.4}]}])   # dernier -> 1er temps 4,0 s ?
    edl = pt.compile_plan(plan, inv, tr, {}, music, pt.Report())
    v = [i for i in edl['items'] if i['kind'] == 'video']
    assert v[0]['rec_start'] + v[0]['rec_len'] == 50 or v[0]['rec_start'] + v[0]['rec_len'] == 62
    end2 = v[1]['rec_start'] + v[1]['rec_len']
    assert end2 % 50 == 0 or end2 % 12 in (0, 1)       # sur un temps (toutes les 12,5 images)
    assert not [i for i in edl['items'] if i.get('role') == 'dialogue']   # section musique : son coupé


def test_no_snap_for_speech(world):
    inv, tr, music = world
    plan = base_plan([{'name': 'Cérémonie', 'rhythm': 'music',
                       'music': [{'file': '/m/08/song.wav', 'in': 0, 'out': 30, 'at': 0}],
                       'clips': [{'file': '/m/03/V.mp4', 'in': 1.0, 'out': 6.7, 'audio': True}]}])
    edl = pt.compile_plan(plan, inv, tr, {}, music, pt.Report())
    v = [i for i in edl['items'] if i['kind'] == 'video'][0]
    assert v['rec_len'] == 168 - 25                        # longueur exacte, pas recalée


def test_overlap_reported(world):
    inv, tr, music = world
    plan = base_plan([{'name': 'S', 'clips': [
        {'file': '/m/01/A.mp4', 'in': 0, 'out': 10},
        {'file': '/m/03/V.mp4', 'in': 10, 'out': 14, 'track': 2, 'at': 1, 'audio': False},
        {'file': '/m/03/V.mp4', 'in': 20, 'out': 24, 'track': 2, 'at': 3, 'audio': False}]}])
    r = pt.Report()
    pt.compile_plan(plan, inv, tr, {}, music, r, snap=False)
    assert any('chevauchement' in e for e in r.errors)


def test_bad_inputs(world):
    inv, tr, _ = world
    plan = base_plan([{'name': 'S', 'clips': [
        {'file': '/m/inconnu.mp4', 'in': 0, 'out': 2},
        {'file': '/m/01/A.mp4', 'in': 5, 'out': 4},
        {'file': '/m/01/A.mp4', 'in': 15, 'out': 25},
        {'file': '/m/01/A.mp4', 'in': 1, 'out': 1.2},
        {'file': '/m/01/A.mp4', 'in': 1, 'out': 3, 'track': 2}]}])
    r = pt.Report()
    pt.check(plan, inv, tr, r)
    txt = ' '.join(r.errors)
    for k in ('inventaire', 'in/out invalides', 'dépasse la durée', 'trop court', '« at »'):
        assert k in txt


# ---------------------------------------------------------------- DaVinci simulé

def run_build(tmp_path, world, monkeypatch, **mock_kw):
    import build_timeline as bt
    import mock_resolve
    inv, tr, music = world
    plan = base_plan([
        {'name': 'Ouverture', 'color': 'Blue', 'rhythm': 'music',
         'music': [{'file': '/m/08/song.wav', 'in': 0, 'out': 20, 'at': 0}],
         'clips': [{'file': '/m/01/B.mp4', 'in': 1, 'out': 2},
                   {'file': '/m/01/A.mp4', 'in': 1, 'out': 4, 'stabilize': True}]},
        {'name': 'Cérémonie', 'color': 'Yellow', 'rhythm': 'speech',
         'clips': [{'file': '/m/03/V.mp4', 'in': 1.75, 'out': 6.35, 'keep_whole': True}]}])
    edl = pt.compile_plan(plan, inv, tr, {}, music, pt.Report())
    root = tmp_path / 'MARIAGE'
    (root / '_BSW').mkdir(parents=True)
    fake = mock_resolve.Resolve(**mock_kw)
    monkeypatch.setattr(bt, 'connect_resolve', lambda: (fake, ''))
    args = SimpleNamespace(dry_run=False, lut='', no_stabilize=False, no_transitions=False)
    b = bt.Build(root, edl, args)
    return b, fake, edl, root


def test_build_with_mock(tmp_path, world, monkeypatch):
    b, fake, edl, root = run_build(tmp_path, world, monkeypatch, current='Ancien projet')
    fake.pm.projects['Ancien projet'] = fake.pm.cur
    b.run()
    rep = json.loads((root / '_BSW' / 'build_log.json').read_text())
    proj = fake.pm.cur
    assert proj.name == 'P' and fake.pm.saved >= 2
    tl = proj.timelines[0]
    assert len(tl.items) == len(edl['items'])
    assert [m[2] for m in tl.markers[:2]] == ['Ouverture', 'Cérémonie']
    assert any(it.stabilized for it in tl.items)
    assert proj.settings['colorScienceMode'] == 'davinciYRGBColorManagedv2'
    assert not [p for p in rep['problems'] if 'placé' in p or 'refusé' in p]


def test_build_refuses_unsaved_untitled(tmp_path, world, monkeypatch):
    b, fake, edl, root = run_build(tmp_path, world, monkeypatch, current='Untitled Project', content=True)
    with pytest.raises(SystemExit):
        b.run()
    assert fake.pm.cur.name == 'Untitled Project'          # rien n'a été perdu


def test_build_never_writes_outside_workdir(tmp_path):
    with pytest.raises(SystemExit):
        bc.write_json(tmp_path / 'rush.json', {}, tmp_path)
