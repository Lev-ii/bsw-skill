"""Faux DaVinci Resolve pour tester build_timeline.py sans DaVinci.

Il reproduit les comportements piégeux mesurés sur la vraie API :
- AppendToTimeline abandonne en silence un plan qui chevauche un plan déjà posé ;
- CreateProject échoue si le projet ouvert « Untitled Project » contient des éléments ;
- SetSetting / SetClipProperty refusent les valeurs inconnues (on vérifie la relecture).
"""
from __future__ import annotations


class Item:
    def __init__(self, mpi, start, dur, track, kind):
        self.mpi, self.start, self.dur, self.track, self.kind = mpi, start, dur, track, kind
        self.fades, self.stabilized, self.lut, self.group, self.transitions = {}, False, None, None, []

    def GetStart(self): return self.start
    def GetDuration(self): return self.dur
    def SetFades(self, d): self.fades = d; return True
    def Stabilize(self): self.stabilized = True; return True
    def GetNodeGraph(self, layer=1): return Graph(self)
    def AssignToColorGroup(self, g): self.group = g.name; return True
    def AddTransition(self, opt): self.transitions.append(opt); return object()


class Graph:
    def __init__(self, it): self.it = it
    def SetLUT(self, n, path): self.it.lut = path; return True


class MPI:
    def __init__(self, path, fps):
        self.p = {'File Path': path, 'FPS': str(fps), 'Input Color Space': 'Rec.709'}

    def GetClipProperty(self, k): return self.p.get(k)

    def SetClipProperty(self, k, v):
        if k == 'Input Color Space' and v != 'S-Gamut3.Cine/S-Log3':
            return False
        self.p[k] = v
        return True


class Folder:
    def __init__(self, name): self.name, self.clips, self.subs = name, [], []
    def GetClipList(self): return self.clips


class Timeline:
    def __init__(self, name):
        self.name, self.v, self.a, self.items, self.markers, self.track_names = name, 1, 1, [], [], {}

    def GetName(self): return self.name
    def GetStartFrame(self): return 90000
    def GetTrackCount(self, k): return self.v if k == 'video' else self.a

    def AddTrack(self, k, sub=None):
        if k == 'video':
            self.v += 1
        else:
            self.a += 1
        return True

    def SetTrackName(self, k, i, n): self.track_names[(k, i)] = n; return True
    def AddMarker(self, f, c, n, note, d): self.markers.append((f, c, n, d)); return True
    def GetItemListInTrack(self, k, i): return [x for x in self.items if x.kind == k and x.track == i]


class MediaPool:
    def __init__(self, proj):
        self.proj, self.root, self.cur = proj, Folder('Master'), None

    def GetRootFolder(self): return self.root

    def AddSubFolder(self, parent, name):
        f = Folder(name)
        parent.subs.append(f)
        return f

    def SetCurrentFolder(self, f): self.cur = f; return True

    def ImportMedia(self, paths):
        out = [MPI(p, 100 if 'CAM_B' in p else 25) for p in paths]
        (self.cur or self.root).clips += out
        return out

    def CreateEmptyTimeline(self, name):
        tl = Timeline(name)
        self.proj.timelines.append(tl)
        return tl

    def AppendToTimeline(self, infos):
        res = []
        for i in infos:
            tl = self.proj.current_tl
            kind = 'video' if i.get('mediaType', 1) == 1 else 'audio'
            start, dur, tr = i['recordFrame'], i['endFrame'] - i['startFrame'], i['trackIndex']
            if any(x.kind == kind and x.track == tr and start < x.start + x.dur and x.start < start + dur
                   for x in tl.items):
                continue                      # comme Resolve : abandon silencieux
            it = Item(i['mediaPoolItem'], start, dur, tr, kind)
            tl.items.append(it)
            res.append(it)
        return res


class ColorGroup:
    def __init__(self, n): self.name = n
    def GetName(self): return self.name


class Project:
    def __init__(self, name):
        self.name, self.settings, self.timelines, self.current_tl = name, {}, [], None
        self.mp, self.groups = MediaPool(self), []

    def GetName(self): return self.name
    def GetTimelineCount(self): return len(self.timelines)
    def GetTimelineByIndex(self, i): return self.timelines[i - 1]
    def GetMediaPool(self): return self.mp

    def SetSetting(self, k, v):
        if k == 'colorScienceMode' and v not in ('davinciYRGB', 'davinciYRGBColorManagedv2'):
            return False
        self.settings[k] = v
        return True

    def GetSetting(self, k): return self.settings.get(k, '')
    def SetCurrentTimeline(self, tl): self.current_tl = tl; return True
    def RefreshLUTList(self): return True
    def AddColorGroup(self, n): g = ColorGroup(n); self.groups.append(g); return g
    def GetColorGroupsList(self): return self.groups


class ProjectManager:
    def __init__(self, current='Untitled Project', content=False):
        self.cur = Project(current)
        if content:
            self.cur.timelines.append(Timeline('x'))
        self.projects = {'Ancien projet': None}
        self.saved = 0

    def GetCurrentProject(self): return self.cur

    def SaveProject(self):
        if self.cur.name == 'Untitled Project':
            return False
        self.saved += 1
        return True

    def GetProjectListInCurrentFolder(self): return list(self.projects)

    def CreateProject(self, name):
        if name in self.projects:
            return None
        if self.cur.name == 'Untitled Project' and self.cur.timelines:
            return None
        self.cur = Project(name)
        self.projects[name] = self.cur
        return self.cur


class Resolve:
    def __init__(self, **kw): self.pm = ProjectManager(**kw)
    def GetProjectManager(self): return self.pm
    def GetProductName(self): return 'DaVinci Resolve Studio'
    def GetVersionString(self): return '21.1.0.14'
