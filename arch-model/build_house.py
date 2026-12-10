#!/usr/bin/env python3
"""
build_house.py  -  parametrischer Haus-Generator (pro Geschoss)

  house.json  --(dieses Script)-->  house.glb   (Blender: File > Import > glTF 2.0)
                                                 (WebGL:  viewer/index.html, GLTFLoader)

Eine Quelle der Wahrheit: ALLE Masse stehen in house.json. Jedes Geschoss ist ein
eigenes "level" mit eigenem Fussabdruck und optionalem Grundriss (plan). Neue Masse
-> JSON anpassen -> dieses Script laufen lassen. Nichts von Hand nachmodellieren.

    python3 build_house.py                       # schreibt house.glb
    python3 build_house.py --preview preview.png  # zusaetzlich eine Vorschau-PNG

Koordinaten: Meter, Y = oben (glTF). Grundriss in X (Breite) / Z (Tiefe).
Geschosse werden zentriert uebereinander gestapelt (building.align = "center").
Plan-Koordinaten sind LOKAL pro Geschoss: 0..width / 0..depth.
"""

import argparse, json, os, math
from collections import defaultdict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

MATS = {
    # Huelle bewusst durchsichtig (Vogelperspektive), alles Innere als "weisses Architekturmodell"
    "shell":  {"rgba": (0.86, 0.88, 0.92, 0.14), "blend": True,  "double": True},
    "slab":   {"rgba": (0.80, 0.81, 0.84, 0.24), "blend": True,  "double": True},
    "roof":   {"rgba": (0.56, 0.42, 0.37, 0.22), "blend": True,  "double": True},
    "part":   {"rgba": (0.95, 0.94, 0.92, 1.00), "blend": False, "double": True},
    "stair":  {"rgba": (0.74, 0.74, 0.76, 1.00), "blend": False, "double": True},
    "rail":   {"rgba": (0.16, 0.17, 0.19, 1.00), "blend": False, "double": True},
    "column": {"rgba": (0.58, 0.58, 0.61, 1.00), "blend": False, "double": False},
    "appli":  {"rgba": (0.94, 0.95, 0.97, 1.00), "blend": False, "double": False},
    "ctop":   {"rgba": (0.72, 0.52, 0.31, 1.00), "blend": False, "double": False},
    "cbase":  {"rgba": (0.22, 0.22, 0.25, 1.00), "blend": False, "double": False},
    "beam":   {"rgba": (0.71, 0.55, 0.35, 1.00), "blend": False, "double": True},
    "door":   {"rgba": (0.47, 0.34, 0.24, 1.00), "blend": False, "double": True},
    "frame":  {"rgba": (0.20, 0.21, 0.23, 1.00), "blend": False, "double": True},
    "sill":   {"rgba": (0.90, 0.90, 0.90, 1.00), "blend": False, "double": False},
    "glass":  {"rgba": (0.62, 0.80, 0.95, 0.28), "blend": True,  "double": True},
    "trott":  {"rgba": (0.55, 0.56, 0.58, 1.00), "blend": True,  "double": True},
}
def room_material(c): return {"rgba": (c[0], c[1], c[2], 1.0), "blend": False, "double": False}


# ===========================================================================
# Geometrie-Sammler: Dreiecke, gruppiert nach (gruppe, material)
# ===========================================================================
class MeshBuilder:
    def __init__(self):
        self.prims = defaultdict(lambda: {"pos": [], "nrm": []})
        self.materials = {}
        self.level = None      # aktuelles Stockwerk -> Gruppen heissen "EG/Shell" usw.

    def tri(self, group, matkey, mat, p0, p1, p2):
        self.materials.setdefault(matkey, mat)
        a = np.array(p1) - np.array(p0); b = np.array(p2) - np.array(p0)
        n = np.cross(a, b); ln = np.linalg.norm(n)
        n = (n / ln) if ln > 1e-9 else np.array([0.0, 1.0, 0.0])
        if self.level: group = self.level + "/" + group
        d = self.prims[(group, matkey)]
        for p in (p0, p1, p2):
            d["pos"].extend([float(p[0]), float(p[1]), float(p[2])])
            d["nrm"].extend([float(n[0]), float(n[1]), float(n[2])])

    def quad(self, group, matkey, mat, p0, p1, p2, p3):
        self.tri(group, matkey, mat, p0, p1, p2)
        self.tri(group, matkey, mat, p0, p2, p3)

    def box(self, group, matkey, mat, cx, cy, cz, sx, sy, sz):
        hx, hy, hz = sx/2, sy/2, sz/2
        x0, x1 = cx-hx, cx+hx; y0, y1 = cy-hy, cy+hy; z0, z1 = cz-hz, cz+hz
        v = {"000":(x0,y0,z0),"100":(x1,y0,z0),"110":(x1,y1,z0),"010":(x0,y1,z0),
             "001":(x0,y0,z1),"101":(x1,y0,z1),"111":(x1,y1,z1),"011":(x0,y1,z1)}
        q = lambda a,b,c,d: self.quad(group, matkey, mat, v[a], v[b], v[c], v[d])
        q("001","101","111","011"); q("100","000","010","110")
        q("101","100","110","111"); q("000","001","011","010")
        q("010","011","111","110"); q("000","100","101","001")


def beam_seg(mb, group, matkey, mat, p0, p1, w, h):
    """Quader entlang der Strecke p0->p1 (beliebige Richtung), Querschnitt w x h."""
    p0 = np.array(p0, float); p1 = np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d)
    if L < 1e-6: return
    d /= L; up = np.array([0.0, 1.0, 0.0])
    if abs(np.dot(d, up)) > 0.95: up = np.array([1.0, 0.0, 0.0])
    sv = np.cross(d, up); sv /= np.linalg.norm(sv); uv = np.cross(sv, d)
    sv *= w/2; uv *= h/2
    c = [p0-sv-uv, p0+sv-uv, p0+sv+uv, p0-sv+uv, p1-sv-uv, p1+sv-uv, p1+sv+uv, p1-sv+uv]
    for a, b_, c_, d_ in ((0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)):
        mb.quad(group, matkey, mat, c[a], c[b_], c[c_], c[d_])


def prism(mb, group, matkey, mat, cx, cz, r, y0, y1, sides=12):
    """Senkrechter Zylinder (Prisma) - z.B. Treppenspindel."""
    pts = [(cx + r*math.cos(2*math.pi*i/sides), cz + r*math.sin(2*math.pi*i/sides)) for i in range(sides)]
    for i in range(sides):
        (x0, z0), (x1, z1) = pts[i], pts[(i+1) % sides]
        mb.quad(group, matkey, mat, (x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0))
        mb.tri(group, matkey, mat, (cx, y1, cz), (x1, y1, z1), (x0, y1, z0))


# ===========================================================================
# Bau-Helfer
# ===========================================================================
def wall(mb, group, matkey, mat, axis, at, s_from, s_to, base_y, height, thick, openings=None, swing=1):
    """Achsparallele Wand mit Oeffnungen (Pfosten/Bruestung/Sturz, kein CSG).
    axis='x': laeuft in X, z fix=at.  axis='z': laeuft in Z, x fix=at.
    openings in ABSOLUTEN Laufkoordinaten (gleiche Achse wie s_from/s_to)."""
    openings = sorted(openings or [], key=lambda o: o["from"])
    def panel(a, b, y_lo, y_hi):
        if b-a <= 1e-6 or y_hi-y_lo <= 1e-6: return
        cy, sy = (y_lo+y_hi)/2, (y_hi-y_lo)
        if axis == "x": cx, cz, sx, sz = (a+b)/2, at, (b-a), thick
        else:           cx, cz, sx, sz = at, (a+b)/2, thick, (b-a)
        mb.box(group, matkey, mat, cx, base_y+cy, cz, sx, sy, sz)
    cur = s_from
    for o in openings:
        o0, o1 = max(s_from, o["from"]), min(s_to, o["to"])
        if o1 <= o0: continue
        panel(cur, o0, 0, height); panel(o0, o1, 0, o["y0"]); panel(o0, o1, o["y1"], height)
        cur = o1
        opening_parts(mb, axis, at, o0, o1, base_y, min(o["y1"], height), o["y0"], thick, o.get("kind"), swing)
    panel(cur, s_to, 0, height)


def opening_parts(mb, axis, at, o0, o1, base_y, y1, y0, thick, kind, swing):
    """Tuerblatt(er) bzw. Fenster in eine Wandoeffnung setzen (Gruppe "Openings")."""
    W = o1 - o0
    def put(matkey, s_c, s_len, y_c, y_len, n_c, n_len):      # s = entlang Wand, n = quer (Normale)
        if axis == "x": mb.box("Openings", matkey, MATS[matkey], s_c, y_c, n_c, s_len, y_len, n_len)
        else:           mb.box("Openings", matkey, MATS[matkey], n_c, y_c, s_c, n_len, y_len, s_len)
    if kind == "opening" or W < 0.3:
        return
    if y0 <= 0.02:                                              # Tuer: Blatt 90 Grad offen zur Raumseite
        lh = y1 - 0.02
        leaves = [(o0, 1, W)] if W <= 1.3 else [(o0, 1, W/2), (o1, -1, W/2)]
        for s_h, dsg, lw in leaves:
            put("door", s_h + dsg*0.03, 0.04, base_y + lh/2, lh, at + swing*(thick/2 + lw/2), lw)
        return
    # Fenster: Glas mittig, Rahmen ringsum, Sprossen ab ~1.2 m, Fensterbank
    h = y1 - y0; yc = base_y + (y0 + y1)/2; f = 0.05
    put("glass", (o0+o1)/2, W, yc, h, at, 0.02)
    put("frame", (o0+o1)/2, W, base_y + y1 - f/2, f, at, 0.07)
    put("frame", (o0+o1)/2, W, base_y + y0 + f/2, f, at, 0.07)
    put("frame", o0 + f/2, f, yc, h, at, 0.07)
    put("frame", o1 - f/2, f, yc, h, at, 0.07)
    n = max(0, int(round(W / 0.9)) - 1)
    for k in range(1, n+1):
        put("frame", o0 + W*k/(n+1), 0.04, yc, h, at, 0.06)
    put("sill", (o0+o1)/2, W + 0.08, base_y + y0 - 0.02, 0.04, at, thick + 0.08)


def slab(mb, group, matkey, mat, x0, x1, z0, z1, y_top, thick, hole=None):
    """Horizontale Platte, Oberkante y_top. hole=(hx0,hx1,hz0,hz1) -> Rahmenplatte."""
    cy = y_top - thick/2
    if hole is None:
        mb.box(group, matkey, mat, (x0+x1)/2, cy, (z0+z1)/2, x1-x0, thick, z1-z0); return
    hx0, hx1, hz0, hz1 = hole
    hx0=max(x0,hx0); hx1=min(x1,hx1); hz0=max(z0,hz0); hz1=min(z1,hz1)
    if hz0 > z0: mb.box(group, matkey, mat, (x0+x1)/2, cy, (z0+hz0)/2, x1-x0, thick, hz0-z0)
    if hz1 < z1: mb.box(group, matkey, mat, (x0+x1)/2, cy, (hz1+z1)/2, x1-x0, thick, z1-hz1)
    if hx0 > x0: mb.box(group, matkey, mat, (x0+hx0)/2, cy, (hz0+hz1)/2, hx0-x0, thick, hz1-hz0)
    if hx1 < x1: mb.box(group, matkey, mat, (hx1+x1)/2, cy, (hz0+hz1)/2, x1-hx1, thick, hz1-hz0)


def gable_roof(mb, x0, x1, z0, z1, base_y, height, overhang):
    xo0, xo1 = x0-overhang, x1+overhang; zo0, zo1 = z0-overhang, z1+overhang
    xc = (x0+x1)/2; ry = base_y+height; mat = MATS["roof"]
    mb.quad("Roof","roof",mat,(xo0,base_y,zo0),(xo0,base_y,zo1),(xc,ry,zo1),(xc,ry,zo0))
    mb.quad("Roof","roof",mat,(xc,ry,zo0),(xc,ry,zo1),(xo1,base_y,zo1),(xo1,base_y,zo0))
    mb.tri("Roof","roof",mat,(x0,base_y,zo0),(x1,base_y,zo0),(xc,ry,zo0))
    mb.tri("Roof","roof",mat,(x0,base_y,zo1),(x1,base_y,zo1),(xc,ry,zo1))


def stair_steps(mb, x0, x1, z0, z1, base_y, floor_to_floor, direction="+z", steps=12):
    """Einfache gerade Treppe (Platzhalter). direction = Aufstiegsrichtung."""
    riser = floor_to_floor/steps
    span = (z1-z0); tread = span/steps; mat = MATS["stair"]
    for k in range(steps):
        if direction == "+z": zc = z0 + (k+0.5)*tread
        else:                 zc = z1 - (k+0.5)*tread
        h = (k+1)*riser
        mb.box("Stairs","stair",mat,(x0+x1)/2, base_y+h/2, zc, (x1-x0), h, tread)


def spiral_stair(mb, cx, cz, r_in, r_out, base_y, ff, start=0.0, turn=math.pi*1.6, steps=14, group="Stairs"):
    """Wendeltreppe: Trittstufen als Keile um einen zentralen Schacht."""
    mat = MATS["stair"]; riser = ff/steps; thick = max(0.05, riser*0.55)
    def P(r, a, y): return (cx + r*math.cos(a), y, cz + r*math.sin(a))
    for k in range(steps):
        a0 = start + k*(turn/steps); a1 = start + (k+1)*(turn/steps)
        yt = base_y + (k+1)*riser; yb2 = yt - thick
        A=P(r_in,a0,yt); B=P(r_out,a0,yt); C=P(r_out,a1,yt); D=P(r_in,a1,yt)
        a=P(r_in,a0,yb2); b=P(r_out,a0,yb2); c=P(r_out,a1,yb2); d=P(r_in,a1,yb2)
        mb.quad(group,"stair",mat, A,B,C,D)   # Trittflaeche
        mb.quad(group,"stair",mat, d,c,b,a)   # Unterseite
        mb.quad(group,"stair",mat, A,D,d,a)   # innen
        mb.quad(group,"stair",mat, B,b,c,C)   # aussen
        mb.quad(group,"stair",mat, A,a,b,B)   # Setzstufe (Anfang)
    # Spindel in der Mitte
    prism(mb, group, "stair", mat, cx, cz, r_in*0.85, base_y - 0.02, base_y + ff, 14)
    # Handlauf als Spirale aussen + Staebe auf jeder Stufe
    rr = r_out - 0.04; rail = MATS["rail"]; pts = []
    for k in range(steps):
        a = start + (k+0.5)*(turn/steps); yt = base_y + (k+1)*riser
        x_, z_ = cx + rr*math.cos(a), cz + rr*math.sin(a)
        mb.box(group, "rail", rail, x_, yt + 0.45, z_, 0.022, 0.90, 0.022)
        pts.append((x_, yt + 0.90, z_))
    for p0, p1 in zip(pts, pts[1:]):
        beam_seg(mb, group, "rail", rail, p0, p1, 0.045, 0.045)


def spiral_stair_in_rect(mb, ox, oz, rect, base_y, ff, group="Stairs"):
    """Wendeltreppe passend in das (lokale) Treppen-Rechteck."""
    cx = ox + rect["x"] + rect["w"]/2; cz = oz + rect["z"] + rect["d"]/2
    r_out = min(rect["w"], rect["d"])/2 * 0.96
    spiral_stair(mb, cx, cz, r_out*0.18, r_out, base_y, ff,
                 start=float(rect.get("start_angle", 0.0)),
                 turn=math.pi*float(rect.get("turns", 0.8))*2, group=group)


def derived_partitions(b, lv):
    """Waende, die sich aus dem Gebaeudekern ableiten (auf offenen Geschossen):
    Treppenhaus um die Wendeltreppe + WC/Bad im alten Liftschacht.
    Seiten, die auf einer Aussenwand liegen, werden weggelassen."""
    pl = lv.get("plan", {}); parts = []
    if not pl.get("open_plan"):
        return parts
    fw, fd = footprint_of(b, lv); te = b["wall_exterior_thickness"]; eps = 0.02

    def enclose(r, side, pid, door_w, door_pos):
        x0, z0 = r["x"], r["z"]; x1, z1 = x0 + r["w"], z0 + r["d"]
        def op(lo, hi):
            dw = min(door_w, (hi - lo) * 0.7)
            a = hi - 0.10 - dw if door_pos == "end" else (lo + 0.10 if door_pos == "start" else (lo + hi - dw) / 2)
            return [{"from": a, "to": a + dw, "y0": 0.0, "y1": 2.10}]
        out = []
        if z1 < fd - te - eps: out.append({"id": pid+"_n", "axis": "x", "at": z1, "from": x0, "to": x1, "openings": op(x0, x1) if side == "N" else []})
        if z0 > te + eps:      out.append({"id": pid+"_s", "axis": "x", "at": z0, "from": x0, "to": x1, "openings": op(x0, x1) if side == "S" else []})
        if x1 < fw - te - eps: out.append({"id": pid+"_e", "axis": "z", "at": x1, "from": z0, "to": z1, "openings": op(z0, z1) if side == "E" else []})
        if x0 > te + eps:      out.append({"id": pid+"_w", "axis": "z", "at": x0, "from": z0, "to": z1, "openings": op(z0, z1) if side == "W" else []})
        return out

    sw = b.get("stairwell")
    if sw:
        side = pl.get("stairwell_door", sw.get("door", "N"))
        parts += enclose(sw, side, "treppenhaus", sw.get("door_w", 0.80), "end" if side in ("N", "S") else "start")
    lift = b.get("lift_shaft")
    if lift and pl.get("wc_in_shaft", True):
        parts += enclose(lift, lift.get("door", "N"), "wc", 0.70, "center")
    return parts


# ===========================================================================
# Modell aus house.json
# ===========================================================================
def footprint_of(b, lv):
    fp = lv.get("footprint") or b["default_footprint"]
    return fp["width_x"], fp["depth_z"]

def build(spec):
    mb = MeshBuilder()
    b = spec["building"]
    te = b["wall_exterior_thickness"]; ti = b["wall_interior_thickness"]; st = b["slab_thickness"]
    df = b["default_footprint"]; Cx, Cz = df["width_x"]/2, df["depth_z"]/2
    levels = b["levels"]; n = len(levels)
    lift = b.get("lift_shaft"); cols = b.get("columns", []); stair_core = b.get("stair_core")
    beams = b.get("ceiling_beams"); trott = b.get("trottoir")

    def stair_rect_of(lv):
        pl = lv.get("plan", {})
        if pl.get("open_plan") and stair_core: return stair_core
        return pl.get("stair")

    base = [0.0]
    for lv in levels: base.append(base[-1] + lv["floor_to_floor"])
    roof_base = base[n]

    def offset(lv):                      # Welt-Koordinate der lokalen (0,0)-Ecke
        fw, fd = footprint_of(b, lv)
        fp = lv.get("footprint") or {}
        if "x0" in fp and "z0" in fp:    # explizit platziert (z.B. Keller unter dem Treppenkern)
            return (fp["x0"], fp["z0"], fw, fd)
        return (Cx - fw/2, Cz - fd/2, fw, fd)

    # ---- Waende, Innenwaende, Raeume, Features, Treppen pro Geschoss ----
    for i, lv in enumerate(levels):
        mb.level = lv["name"]
        ox, oz, fw, fd = offset(lv)
        y0 = base[i]; h = lv["floor_to_floor"]; plan = lv.get("plan", {})

        # Aussenwaende
        if "plan" in lv:
            exo = defaultdict(list)
            for o in plan.get("ext_openings", []):
                exo[o["side"]].append(o)
        else:  # Geschoss ohne Grundriss: Standardfenster auf Laengsseiten
            win = [{"from": fd*0.30, "to": fd*0.70, "y0": 0.9, "y1": 2.1}]
            exo = {"E": win, "W": win}
        def shift(side, lst):
            start = ox if side in ("S", "N") else oz
            return [{**o, "from": start+o["from"], "to": start+o["to"]} for o in (lst or [])]
        mat = MATS["shell"]
        wall(mb,"Shell","shell",mat,"x", oz+te/2,     ox, ox+fw, y0, h, te, shift("S", exo.get("S")),  1)
        wall(mb,"Shell","shell",mat,"x", oz+fd-te/2,  ox, ox+fw, y0, h, te, shift("N", exo.get("N")), -1)
        wall(mb,"Shell","shell",mat,"z", ox+te/2,     oz, oz+fd, y0, h, te, shift("W", exo.get("W")),  1)
        wall(mb,"Shell","shell",mat,"z", ox+fw-te/2,  oz, oz+fd, y0, h, te, shift("E", exo.get("E")), -1)

        yb = y0 + st; clear = h - st
        # Innenwaende (aus dem Plan + Treppenhaus/WC-Schacht aus dem Kern)
        for p in plan.get("partitions", []) + derived_partitions(b, lv):
            if p["axis"] == "x":
                at = oz + p["at"]; fr, to = ox+p["from"], ox+p["to"]
                ops = [{**o, "from": ox+o["from"], "to": ox+o["to"]} for o in p.get("openings", [])]
            else:
                at = ox + p["at"]; fr, to = oz+p["from"], oz+p["to"]
                ops = [{**o, "from": oz+o["from"], "to": oz+o["to"]} for o in p.get("openings", [])]
            wall(mb,"Interior","part",MATS["part"], p["axis"], at, fr, to, yb, clear, ti, ops, p.get("swing", 1))
        # Raum-Pads
        for ri, r in enumerate(plan.get("rooms", [])):
            mk = "room:"+r["id"]
            mb.box("RoomPads", mk, room_material(r["color"]),
                   ox+r["x"]+r["w"]/2, yb+0.02+0.004*ri, oz+r["z"]+r["d"]/2, r["w"], 0.04, r["d"])
        # Features (Stuetzen, Geraete)
        for f in plan.get("features", []):
            gname = "Features#" + f["id"]          # eigenes Teil pro Objekt (Auswahl im Viewer)
            if f.get("type") == "column":
                mb.box(gname,"column",MATS["column"],
                       ox+f["x"]+f["w"]/2, yb+clear/2, oz+f["z"]+f["d"]/2, f["w"], clear, f["d"])
            elif f.get("type") == "ceiling":
                mb.box("Slabs","slab",MATS["slab"],
                       ox+f["x"]+f["w"]/2, yb+clear-st/2+st, oz+f["z"]+f["d"]/2, f["w"], st, f["d"])
            elif f.get("style") == "counter":   # Theke/Kuechenzeile: Korpus + Abdeckplatte
                fh = f.get("h", 0.90); cx_, cz_ = ox+f["x"]+f["w"]/2, oz+f["z"]+f["d"]/2
                mb.box(gname,"cbase",MATS["cbase"], cx_, yb+(fh-0.04)/2, cz_, max(0.05, f["w"]-0.06), fh-0.04, max(0.05, f["d"]-0.06))
                mb.box(gname,"ctop", MATS["ctop"],  cx_, yb+fh-0.02,     cz_, f["w"]+0.03, 0.04, f["d"]+0.03)
            else:  # appliance
                fh = f.get("h", 0.85)
                mb.box(gname,"appli",MATS["appli"],
                       ox+f["x"]+f["w"]/2, yb+fh/2, oz+f["z"]+f["d"]/2, f["w"], fh, f["d"])
        # Offener Grundriss: WC/Bad im alten Liftschacht + Deckenstuetzen (Pfeiler)
        if plan.get("open_plan"):
            if lift and plan.get("wc_in_shaft", True):
                mb.box("RoomPads#bad", "room:wc", room_material(lift.get("color", [0.40, 0.80, 0.86])),
                       ox+lift["x"]+lift["w"]/2, yb+0.06, oz+lift["z"]+lift["d"]/2, lift["w"], 0.04, lift["d"])
            for k, c in enumerate(cols):
                cw, cd = c.get("w", 0.30), c.get("d", 0.30)
                mb.box("Features#stuetze%d" % (k+1),"column",MATS["column"],
                       ox+c["x"]+cw/2, yb+clear/2, oz+c["z"]+cd/2, cw, clear, cd)
        # Holzbalkendecke: Balken quer (in X) ueber die Breite, knapp unter der Decke
        if plan.get("beam_ceiling") and beams:
            bh = beams.get("height", 0.20); bd = beams.get("depth", 0.12); sp = beams.get("spacing", 0.55)
            by = y0 + h - st - bh/2
            z = oz + te + bd
            while z < oz + fd - te:
                mb.box("Beams","beam",MATS["beam"], ox+fw/2, by, z, fw-2*te, bh, bd)
                z += sp
        # Wendeltreppe: Kern durch alle Geschosse ausser dem obersten
        sr = stair_rect_of(lv)
        if sr and i < n-1:
            spiral_stair_in_rect(mb, ox, oz, sr, yb, h, "Stairs#treppe")

    # ---- Boden-/Deckenplatten (eine je Geschoss + oberste Decke) ----
    for sidx in range(n+1):
        mb.level = levels[sidx]["name"] if sidx < n else "Dach"   # Boden gehoert zum Stockwerk, oberste Decke zum Dach
        lv = levels[sidx] if sidx < n else levels[n-1]
        ox, oz, fw, fd = offset(lv)
        y = base[sidx]
        hole = None
        if 1 <= sidx <= n-1:                 # Loch von der Treppe des Geschosses darunter
            below = levels[sidx-1]
            bs = stair_rect_of(below)
            if bs:
                bx, bz, _, _ = offset(below)
                hole = (bx+bs["x"], bx+bs["x"]+bs["w"], bz+bs["z"], bz+bs["z"]+bs["d"])
        slab(mb,"Slabs","slab",MATS["slab"], ox, ox+fw, oz, oz+fd, y, st, hole)

    # ---- Trottoir (Gehsteig rund ums Haus auf Strassenniveau) ----
    mb.level = "Umgebung"
    if trott:
        tw = trott.get("width", 1.5)
        li = next((k for k, l in enumerate(levels) if l["name"] == trott.get("level", "EG")), min(1, n-1))
        tox, toz, tfw, tfd = offset(levels[li]); ty = base[li]
        slab(mb,"Site","trott",MATS["trott"], tox-tw, tox+tfw+tw, toz-tw, toz+tfd+tw, ty, 0.08,
             hole=(tox, tox+tfw, toz, toz+tfd))

    # ---- Dach ----
    mb.level = "Dach"
    top = levels[n-1]; tox, toz, tfw, tfd = offset(top)
    gable_roof(mb, tox, tox+tfw, toz, toz+tfd, roof_base, b["roof"]["height"], b["roof"]["overhang"])

    return mb, dict(b=b, levels=levels, base=base, roof_base=roof_base, Cx=Cx, Cz=Cz, df=df)


# ===========================================================================
# GLB schreiben
# ===========================================================================
def write_glb(mb, out_path):
    from pygltflib import (GLTF2, Scene, Node, Mesh, Primitive, Attributes,
                           Buffer, BufferView, Accessor, Material, PbrMetallicRoughness)
    ARRAY_BUFFER, FLOAT, VEC3 = 34962, 5126, "VEC3"
    mat_index, materials = {}, []
    for matkey, m in mb.materials.items():
        r, g, bl, a = m["rgba"]
        materials.append(Material(
            pbrMetallicRoughness=PbrMetallicRoughness(baseColorFactor=[r,g,bl,a],
                metallicFactor=0.0, roughnessFactor=0.85),
            alphaMode="BLEND" if m["blend"] else "OPAQUE",
            doubleSided=bool(m["double"]), name=matkey))
        mat_index[matkey] = len(materials)-1

    blob = bytearray(); bufferViews, accessors = [], []
    def add(flat):
        arr = np.asarray(flat, dtype=np.float32); off = len(blob)
        blob.extend(arr.tobytes())
        while len(blob) % 4: blob.append(0)
        bufferViews.append(BufferView(buffer=0, byteOffset=off, byteLength=int(arr.nbytes),
                                      target=ARRAY_BUFFER))
        return len(bufferViews)-1, arr

    groups = defaultdict(list)
    for (group, matkey), d in mb.prims.items(): groups[group].append((matkey, d))
    meshes, nodes, scene_nodes = [], [], []
    level_node = {}                     # "EG" -> Index des Stockwerk-Knotens
    for group, prim_list in groups.items():
        prims = []
        for matkey, d in prim_list:
            # Plan-Koordinaten (x rechts, z = Papier-oben = Norden) in die glTF-Welt (Y oben,
            # rechtshaendig): Norden liegt dort bei -Z. Ohne das waere das 3D ein Spiegelbild
            # der Plaene. Spiegeln dreht die Dreiecke um -> Ecken 1/2 tauschen.
            pos = np.asarray(d["pos"], dtype=np.float32).reshape(-1,3,3)[:, [0,2,1], :].reshape(-1,3)
            nrm = np.asarray(d["nrm"], dtype=np.float32).reshape(-1,3,3)[:, [0,2,1], :].reshape(-1,3)
            pos[:, 2] *= -1; nrm[:, 2] *= -1
            bv_p,_ = add(pos.reshape(-1)); a_p = len(accessors)
            accessors.append(Accessor(bufferView=bv_p, componentType=FLOAT, count=pos.shape[0],
                             type=VEC3, min=pos.min(axis=0).tolist(), max=pos.max(axis=0).tolist()))
            bv_n,_ = add(nrm.reshape(-1)); a_n = len(accessors)
            accessors.append(Accessor(bufferView=bv_n, componentType=FLOAT, count=nrm.shape[0], type=VEC3))
            prims.append(Primitive(attributes=Attributes(POSITION=a_p, NORMAL=a_n), material=mat_index[matkey]))
        meshes.append(Mesh(primitives=prims, name=group))
        nodes.append(Node(mesh=len(meshes)-1, name=group)); mesh_node = len(nodes)-1
        lvl = group.split("/")[0] if "/" in group else None
        if lvl is None:
            scene_nodes.append(mesh_node); continue
        if lvl not in level_node:
            nodes.append(Node(name=lvl, children=[])); level_node[lvl] = len(nodes)-1
            scene_nodes.append(level_node[lvl])
        nodes[level_node[lvl]].children.append(mesh_node)

    g = GLTF2(scene=0, scenes=[Scene(nodes=scene_nodes)], nodes=nodes, meshes=meshes,
              materials=materials, accessors=accessors, bufferViews=bufferViews,
              buffers=[Buffer(byteLength=len(blob))])
    g.set_binary_blob(bytes(blob)); g.save_binary(out_path)
    return len(blob), len(meshes), sum(len(m.primitives) for m in meshes)


# ===========================================================================
# Report + Vorschau
# ===========================================================================
def report(spec, dims):
    b = spec["building"]
    print("  Geschosse (unten -> oben):")
    for i, lv in enumerate(b["levels"]):
        fw, fd = footprint_of(b, lv)
        iw, idp = fw-2*b["wall_exterior_thickness"], fd-2*b["wall_exterior_thickness"]
        tag = " [Grundriss]" if "plan" in lv else ""
        print("    %-4s aussen %.2f x %.2f m  (innen %.2f x %.2f, %.1f m2)  h=%.2f%s"
              % (lv["name"], fw, fd, iw, idp, iw*idp, lv["floor_to_floor"], tag))
    print("  Gesamthoehe bis First:  %.1f m" % (dims["roof_base"] + b["roof"]["height"]))

def preview(mb, out_png, dims):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(9,9), facecolor="#101216")
    ax = fig.add_subplot(111, projection="3d"); ax.set_facecolor("#101216")
    order = {"Slabs":0,"Shell":1,"Roof":2,"Stairs":3,"Interior":4,"Features":5,"RoomPads":6}
    for (group, matkey), d in sorted(mb.prims.items(), key=lambda kv: order.get(kv[0][0].split("/")[-1].split("#")[0], 9)):
        pos = np.asarray(d["pos"], dtype=np.float32).reshape(-1,3,3)
        tris = pos[:, :, [0,2,1]]                       # Y-up -> matplotlib
        r,g,bl,a = mb.materials[matkey]["rgba"]
        ax.add_collection3d(Poly3DCollection(tris, facecolors=(r,g,bl,a),
            edgecolors=(1,1,1, 0.05 if a<0.5 else 0.15), linewidths=0.2))
    W = dims["df"]["width_x"]; D = dims["df"]["depth_z"]; top = dims["roof_base"]+2.4
    ax.set_xlim(-1, W+1); ax.set_ylim(-1, D+1); ax.set_zlim(0, top+1)
    ax.set_box_aspect((W+2, D+2, top+1)); ax.view_init(elev=28, azim=-58); ax.set_axis_off()
    fig.tight_layout(pad=0); fig.savefig(out_png, dpi=110, facecolor="#101216")
    print("  Vorschau:               %s" % out_png)

def plan_png(spec, level_name, out_png, rot180=False):
    """2D-Grundriss im Stil eines Architekturplans: geschnittene Waende schwarz,
    Tueren mit Aufschlag, Fenster, Raeume mit m2, Moebel/Sanitaer, Massstab, Plankopf."""
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Circle, Arc, Ellipse, FancyBboxPatch
    b = spec["building"]; te = b["wall_exterior_thickness"]; ti = b["wall_interior_thickness"]
    lv = next((l for l in b["levels"] if l["name"].lower() == level_name.lower()), None)
    if lv is None:
        print("  Kein Geschoss '%s'." % level_name); return
    fw, fd = footprint_of(b, lv); plan = lv.get("plan", {})
    INK, LINE, SOFT, DIMC, GLASS = "#202227", "#3a3e46", "#7d828c", "#b3261e", "#4f7fb3"
    rooms = plan.get("rooms", [])
    feats = [f for f in plan.get("features", []) if f.get("type") != "ceiling"]
    parts = plan.get("partitions", []) + derived_partitions(b, lv)
    open_ = plan.get("open_plan")
    lift = b.get("lift_shaft") if (open_ and plan.get("wc_in_shaft", True)) else None

    zmax = max([fd] + [r["z"]+r["d"] for r in rooms] + [f["z"]+f["d"] for f in feats]
               + [p["at"] for p in parts if p["axis"] == "x"] + [p["to"] for p in parts if p["axis"] == "z"])
    x_lo, x_hi, z_lo, z_hi = -1.0, fw + 1.0, -1.45, zmax + 0.45
    dw, dh = x_hi - x_lo, z_hi - z_lo
    FW = 7.0; ax_w, ax_h = 0.94, None
    fig_h = FW * ax_w * dh / dw / 0.86
    fig = plt.figure(figsize=(FW, fig_h), facecolor="white")
    ax = fig.add_axes([0.03, 0.02, ax_w, 0.86])
    ax.set_xlim(x_lo, x_hi); ax.set_ylim(z_lo, z_hi); ax.set_aspect("equal"); ax.axis("off")

    def P(axis, s, n):          # Laufkoordinate s + Normalkoordinate n -> (x, z)
        return (s, n) if axis == "x" else (n, s)

    # ---------- Raeume (Flaechen) ----------
    for r in rooms:
        c = r["color"]; rid = r["id"]
        hatch = "////" if rid.startswith("nachbar") else (".." if rid.startswith("outdoor") else None)
        ax.add_patch(Rectangle((r["x"], r["z"]), r["w"], r["d"], facecolor=(c[0], c[1], c[2], 0.42),
                     edgecolor=(0.3, 0.3, 0.35, 0.35) if hatch else "none", hatch=hatch, lw=0, zorder=1))
    if lift:
        c = lift.get("color", [0.40, 0.80, 0.86])
        ax.add_patch(Rectangle((lift["x"], lift["z"]), lift["w"], lift["d"], facecolor=(c[0], c[1], c[2], 0.42), lw=0, zorder=1))

    # ---------- Oeffnungen ----------
    def opening(axis, at, o0, o1, thick, o, swing):
        W = o1 - o0
        if o.get("kind") == "opening" or W < 0.3:
            return
        if o.get("y0", 0) <= 0.02:                                   # Tuer
            face = at + swing*thick/2
            for s_h, dsg, lw in ([(o0, 1, W)] if W <= 1.3 else [(o0, 1, W/2), (o1, -1, W/2)]):
                hx, hz = P(axis, s_h, face); tx, tz = P(axis, s_h, face + swing*lw)
                jx, jz = P(axis, s_h + dsg*lw, face)
                ax.plot([hx, tx], [hz, tz], color=LINE, lw=1.2, solid_capstyle="butt", zorder=6)
                a1 = math.degrees(math.atan2(tz-hz, tx-hx)) % 360; a2 = math.degrees(math.atan2(jz-hz, jx-hx)) % 360
                lo, hi = sorted((a1, a2))
                if hi - lo > 180: lo, hi = hi, lo + 360
                ax.add_patch(Arc((hx, hz), 2*lw, 2*lw, theta1=lo, theta2=hi, color=LINE, lw=0.6, ls=(0, (3, 2)), zorder=6))
        else:                                                        # Fenster
            x0, z0 = P(axis, o0, at - thick/2)
            ax.add_patch(Rectangle((x0, z0), *( (W, thick) if axis == "x" else (thick, W) ),
                         facecolor="white", edgecolor=INK, lw=0.7, zorder=5))
            for f_ in (-0.14, 0.14):
                (ax_, az_), (bx_, bz_) = P(axis, o0, at + f_*thick), P(axis, o1, at + f_*thick)
                ax.plot([ax_, bx_], [az_, bz_], color=GLASS, lw=0.8, zorder=6)

    def run(axis, at, s0, s1, thick, ops, swing):
        ops = sorted([o for o in (ops or []) if o["to"] > s0 and o["from"] < s1], key=lambda o: o["from"])
        def rect(a, c_):
            if c_ - a <= 1e-6: return
            x0, z0 = P(axis, a, at - thick/2)
            ax.add_patch(Rectangle((x0, z0), *((c_-a, thick) if axis == "x" else (thick, c_-a)),
                         facecolor=INK, edgecolor="none", zorder=5))
        cur = s0
        for o in ops:
            o0, o1 = max(s0, o["from"]), min(s1, o["to"])
            rect(cur, o0); opening(axis, at, o0, o1, thick, o, swing); cur = o1
        rect(cur, s1)

    if "plan" in lv:
        exo = defaultdict(list)
        for o in plan.get("ext_openings", []): exo[o["side"]].append(o)
    else:
        win = [{"from": fd*0.30, "to": fd*0.70, "y0": 0.9, "y1": 2.1}]; exo = {"E": win, "W": win}
    run("x", te/2,      0, fw, te, exo.get("S"),  1)
    run("x", fd - te/2, 0, fw, te, exo.get("N"), -1)
    run("z", te/2,      0, fd, te, exo.get("W"),  1)
    run("z", fw - te/2, 0, fd, te, exo.get("E"), -1)
    for p in parts:
        run(p["axis"], p["at"], p["from"], p["to"], ti, p.get("openings", []), p.get("swing", 1))

    # ---------- Moebel, Geraete, Stuetzen ----------
    def small(x, z, t, **kw):
        kw.setdefault("va", "center")
        ax.text(x, z, t, ha="center", fontsize=5.5, color=SOFT, zorder=7, **kw)
    for f in feats:
        x, z, w, d = f["x"], f["z"], f["w"], f["d"]
        if f.get("type") == "column":
            ax.add_patch(Rectangle((x, z), w, d, facecolor=INK, edgecolor="none", zorder=5))
        elif f.get("style") == "counter":
            ax.add_patch(Rectangle((x, z), w, d, facecolor="#dcc6a6", edgecolor="#6b4f33", lw=0.9, zorder=3))
            if f.get("label") not in {r["label"] for r in rooms}:      # kein Doppel-Label (z.B. DJ-Booth)
                small(x + w/2, z + d/2, f.get("label", ""), rotation=90 if d > w*1.6 else 0)
        else:
            ax.add_patch(Rectangle((x, z), w, d, facecolor="white", edgecolor=LINE, lw=0.8, zorder=3))
            if any(k in f.get("label", "") for k in ("Wasch", "Tumbler")):
                ax.add_patch(Circle((x + w/2, z + d/2), min(w, d)*0.32, facecolor="none", edgecolor=LINE, lw=0.7, zorder=4))
            small(x + w/2, z - 0.09, f.get("label", ""), va="top")
    if open_:
        for c in b.get("columns", []):
            ax.add_patch(Rectangle((c["x"], c["z"]), c.get("w", 0.30), c.get("d", 0.30), facecolor=INK, zorder=5))

    # ---------- Sanitaer-Symbole ----------
    def toilet(cx, z_wall, facing=1):
        ax.add_patch(Rectangle((cx-0.19, z_wall), 0.38, 0.16*facing, facecolor="white", edgecolor=LINE, lw=0.7, zorder=4))
        ax.add_patch(Ellipse((cx, z_wall + facing*0.40), 0.36, 0.48, facecolor="white", edgecolor=LINE, lw=0.7, zorder=4))
    for r in rooms:
        if r["id"].startswith("wc"):
            toilet(r["x"] + r["w"]/2, r["z"])
    if lift:
        x, z, w, d = lift["x"], lift["z"], lift["w"], lift["d"]
        ax.add_patch(FancyBboxPatch((x + w - 0.74, z + 0.06), 0.66, d - 0.12, boxstyle="round,pad=0,rounding_size=0.12",
                     facecolor="white", edgecolor=LINE, lw=0.7, zorder=4))                        # Wanne
        toilet(x + 0.38, z)
        ax.add_patch(Ellipse((x + 0.38, z + d - 0.18), 0.40, 0.26, facecolor="white", edgecolor=LINE, lw=0.7, zorder=4))  # Lavabo
        ax.text(x + w/2, z + d/2, "WC/Bad", ha="center", va="center", fontsize=6.5, color="#1d4b55",
                fontweight="bold", zorder=7)

    # ---------- Wendeltreppe ----------
    s = b.get("stair_core") if (open_ and b.get("stair_core")) else plan.get("stair")
    if s:
        cx, cz = s["x"] + s["w"]/2, s["z"] + s["d"]/2; rr = min(s["w"], s["d"])/2*0.96
        ax.add_patch(Circle((cx, cz), rr, facecolor="#f2f3f5", edgecolor=INK, lw=1.0, zorder=3))
        for k in range(14):
            a = 2*math.pi*k/14
            ax.plot([cx + rr*0.2*math.cos(a), cx + rr*math.cos(a)], [cz + rr*0.2*math.sin(a), cz + rr*math.sin(a)],
                    color=LINE, lw=0.5, zorder=4)
        ax.add_patch(Circle((cx, cz), rr*0.17, facecolor=INK, zorder=5))
        pts = [(cx + rr*0.62*math.cos(math.radians(t)), cz + rr*0.62*math.sin(math.radians(t))) for t in range(-60, 200, 10)]
        ax.plot([p_[0] for p_ in pts[:-1]], [p_[1] for p_ in pts[:-1]], color=DIMC, lw=0.9, zorder=6)
        ax.annotate("", pts[-1], pts[-2], arrowprops=dict(arrowstyle="-|>", color=DIMC, lw=0.9, mutation_scale=8), zorder=6)
        ax.text(cx, cz - rr*0.45, "auf", ha="center", va="center", fontsize=6, color=DIMC, zorder=7)

    # ---------- Raumbeschriftung mit Flaeche ----------
    for r in rooms:
        area = r["w"] * r["d"]; big = r["w"] > 1.4 and r["d"] > 0.9
        lx, lz = r.get("label_x", r["x"] + r["w"]/2), r.get("label_z", r["z"] + r["d"]/2)
        if r["id"].startswith("wc"): lz = r["z"] + r["d"] - 0.25
        ax.text(lx, lz + (0.11 if big else 0), r["label"], ha="center", va="center", fontsize=7.5 if big else 6.2,
                color="#1f2125", fontweight="bold", zorder=7)
        if big:
            ax.text(lx, lz - 0.14, "%.1f m²" % area, ha="center", va="center", fontsize=6.2, color=SOFT, zorder=7)

    # ---------- Masse (Architektenstil: Schraegstriche) ----------
    def dim(a, c_, pos, axis, text):
        if axis == "x":
            ax.plot([a, c_], [pos, pos], color=DIMC, lw=0.7)
            for x_ in (a, c_):
                ax.plot([x_ - 0.07, x_ + 0.07], [pos - 0.07, pos + 0.07], color=DIMC, lw=1.0)
                ax.plot([x_, x_], [pos - 0.12, te if pos < 0 else pos], color=DIMC, lw=0.35)
            ax.text((a + c_)/2, pos - 0.16, text, ha="center", va="top", fontsize=8, color=DIMC)
        else:
            ax.plot([pos, pos], [a, c_], color=DIMC, lw=0.7)
            for z_ in (a, c_):
                ax.plot([pos - 0.07, pos + 0.07], [z_ - 0.07, z_ + 0.07], color=DIMC, lw=1.0)
                ax.plot([pos - 0.12, te], [z_, z_], color=DIMC, lw=0.35)
            ax.text(pos - 0.16, (a + c_)/2, text, ha="right", va="center", fontsize=8, color=DIMC, rotation=90)
    iw, idp = fw - 2*te, fd - 2*te
    dim(te, fw - te, -0.42, "x", "%.0f" % (iw*100))
    dim(te, fd - te, -0.42, "z", "%.0f" % (idp*100))

    # ---------- Massstab + Nordpfeil ----------
    sx, sz = fw - 3.0 + 0.0, -1.18
    for k in range(3):
        ax.add_patch(Rectangle((sx + k, sz), 1.0, 0.09, facecolor=INK if k % 2 == 0 else "white", edgecolor=INK, lw=0.6))
        ax.text(sx + k, sz - 0.06, str(k), ha="center", va="top", fontsize=6.5, color=LINE)
    ax.text(sx + 3, sz - 0.06, "3 m", ha="center", va="top", fontsize=6.5, color=LINE)
    nx, nz = fw + 0.55, zmax - 0.35
    ax.add_patch(Circle((nx, nz), 0.28, facecolor="white", edgecolor=INK, lw=0.8))
    ax.annotate("", (nx, nz + 0.26), (nx, nz - 0.26), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.0, mutation_scale=9))
    ax.text(nx, nz + 0.33, "N", ha="center", va="bottom", fontsize=8, fontweight="bold", color=INK)

    if rot180:
        ax.invert_xaxis(); ax.invert_yaxis()

    # ---------- Plankopf ----------
    meta = spec.get("meta", {})
    fig.text(0.035, 0.965, "%s  %s" % (lv["name"], lv.get("role", "")), fontsize=13, fontweight="bold",
             color="#1f2125", va="top")
    fig.text(0.035, 0.925, "Haus Arbeitsmodell · Rev %s · %s · innen %.2f × %.2f m · Masse in cm%s"
             % (meta.get("revision", "?"), meta.get("date", ""), iw, idp,
                " · 180° gedreht (wie deine Skizze)" if rot180 else ""), fontsize=7.5, color=SOFT, va="top")
    fig.savefig(out_png, dpi=150, facecolor="white")
    plt.close(fig)
    print("  Grundriss %-4s ->      %s" % (lv["name"], out_png))


def object_catalog(spec):
    """Alle Moebel/Gegenstaende mit Stockwerk, Bezeichnung und Massen - fuer das Objekt-Fenster im Viewer.
    IDs entsprechen den GLB-Teilen "<Stockwerk>/<Bauteil>#<id>"."""
    b = spec["building"]; levels = b["levels"]; n = len(levels); st = b["slab_thickness"]
    lift = b.get("lift_shaft"); out = []
    for i, lv in enumerate(levels):
        pl = lv.get("plan", {}); clear = lv["floor_to_floor"] - st; L = lv["name"]
        for f in pl.get("features", []):
            if f.get("type") == "ceiling":
                continue
            kind = "Stuetze" if f.get("type") == "column" else ("Theke" if f.get("style") == "counter" else "Geraet")
            h = clear if f.get("type") == "column" else f.get("h", 0.90 if f.get("style") == "counter" else 0.85)
            out.append({"level": L, "id": f["id"], "comp": "Features", "label": f.get("label", f["id"]), "kind": kind,
                        "w": f["w"], "d": f["d"], "h": round(h, 2)})
        if pl.get("open_plan"):
            if lift and pl.get("wc_in_shaft", True):
                out.append({"level": L, "id": "bad", "comp": "RoomPads", "label": "WC/Bad (Liftschacht)", "kind": "Sanitaer",
                            "w": lift["w"], "d": lift["d"], "h": round(clear, 2)})
            for k, c in enumerate(b.get("columns", [])):
                out.append({"level": L, "id": "stuetze%d" % (k+1), "comp": "Features", "label": "Stuetze %d" % (k+1),
                            "kind": "Stuetze", "w": c.get("w", 0.30), "d": c.get("d", 0.30), "h": round(clear, 2)})
        core = b.get("stair_core") if pl.get("open_plan") else pl.get("stair")
        if core and i < n - 1:
            out.append({"level": L, "id": "treppe", "comp": "Stairs", "label": "Wendeltreppe", "kind": "Treppe",
                        "w": core["w"], "d": core["d"], "h": lv["floor_to_floor"]})
    return out


def _bare(role):
    """'(offen)' -> 'offen', 'Office (Raedli)' bleibt unveraendert."""
    return role[1:-1] if role.startswith("(") and role.endswith(")") else role


def build_artifact(spec, glb_path, template_path, out_path):
    """Self-contained Viewer-HTML (GLB eingebettet) aus dem Template erzeugen."""
    import base64
    tpl = open(template_path, encoding="utf-8").read()
    b64 = base64.b64encode(open(glb_path, "rb").read()).decode()
    leg = []
    for lv in spec["building"]["levels"]:
        rooms = (lv.get("plan") or {}).get("rooms") or []
        if rooms:
            leg.append({"name": lv["name"], "role": lv.get("role", ""),
                        "rooms": [{"label": r["label"], "color": r["color"]} for r in rooms]})
    out = (tpl.replace("__REV__", str(spec["meta"]["revision"]))
              .replace("__DATE__", spec["meta"]["date"])
              .replace("/*__LEGEND__*/ []", json.dumps(leg, ensure_ascii=False))
              .replace("/*__OBJECTS__*/ []", json.dumps(object_catalog(spec), ensure_ascii=False))
              .replace("/*__LEVELS__*/ []", json.dumps(
                  [{"name": "Dach", "role": ""}] +
                  [{"name": lv["name"], "role": _bare(lv.get("role", ""))} for lv in reversed(spec["building"]["levels"])] +
                  [{"name": "Umgebung", "role": "Trottoir"}], ensure_ascii=False))
              .replace("__GLB_B64__", b64))
    open(out_path, "w", encoding="utf-8").write(out)
    print("  Artifact-HTML ->        %s (%d kB)" % (out_path, len(out)//1024))


def _overlap(a, c):
    return (a["x"] < c["x"]+c["w"] and a["x"]+a["w"] > c["x"] and
            a["z"] < c["z"]+c["d"] and a["z"]+a["d"] > c["z"])

def check_collisions(spec):
    """Warnt, wenn Bar/Geraete/Stuetzen in Treppe, Treppenhaus oder WC-Schacht ragen."""
    b = spec["building"]; warns = []
    for lv in b["levels"]:
        pl = lv.get("plan", {}); open_ = pl.get("open_plan")
        zones = []
        core = b.get("stair_core") if open_ else pl.get("stair")
        if core: zones.append(("Treppe", core))
        if open_ and b.get("stairwell"): zones.append(("Treppenhaus", b["stairwell"]))
        if open_ and b.get("lift_shaft") and pl.get("wc_in_shaft", True): zones.append(("WC/Liftschacht", b["lift_shaft"]))
        objs = [(f.get("label", f.get("id")), f) for f in pl.get("features", [])]
        if open_:
            objs += [("Stuetze", {"x": c["x"], "z": c["z"], "w": c.get("w", 0.30), "d": c.get("d", 0.30)}) for c in b.get("columns", [])]
        for oname, o in objs:
            for zname, z in zones:
                if _overlap(o, z):
                    warns.append("%-4s %s ragt in %s" % (lv["name"], oname, zname))
    if warns:
        print("  ! KOLLISIONEN:"); [print("    - " + w) for w in warns]
    else:
        print("  Kollisionen:            keine")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in",  dest="inp", default=os.path.join(HERE, "house.json"))
    ap.add_argument("--out", dest="out", default=os.path.join(HERE, "house.glb"))
    ap.add_argument("--preview", dest="preview", default=None)
    ap.add_argument("--plan", dest="plan", default=None, help="Geschossname, z.B. UG")
    ap.add_argument("--planout", dest="planout", default=None)
    ap.add_argument("--rot180", action="store_true", help="2D-Plan um 180 Grad gedreht (Skizzen-Orientierung)")
    ap.add_argument("--artifact", dest="artifact", default=None, help="Pfad fuer self-contained Viewer-HTML")
    ap.add_argument("--template", dest="template",
                    default=os.path.join(HERE, "viewer", "standalone.template.html"))
    args = ap.parse_args()
    with open(args.inp, encoding="utf-8") as f: spec = json.load(f)
    mb, dims = build(spec)
    nbytes, nmesh, nprim = write_glb(mb, args.out)
    print("Rev %d  ->  %s" % (spec["meta"]["revision"], args.out))
    print("  GLB: %d kB, %d Meshes, %d Primitives, %d Materialien"
          % (nbytes//1024, nmesh, nprim, len(mb.materials)))
    report(spec, dims)
    check_collisions(spec)
    if args.preview: preview(mb, args.preview, dims)
    if args.plan:
        plan_png(spec, args.plan, args.planout or os.path.join(HERE, "plan_%s.png" % args.plan), args.rot180)
    if args.artifact:
        build_artifact(spec, args.out, args.template, args.artifact)

if __name__ == "__main__":
    main()
