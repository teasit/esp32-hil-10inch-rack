#!/usr/bin/env python3
"""Add GND pours (F.Cu + B.Cu) to every board and fill them. Run after routing.

Idempotent: existing zones are stripped at file level first (see place_boards.py
for why items are not removed through the python API).
"""
import gc
import os
import sys
from pathlib import Path

gc.disable()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from place_boards_lib import strip_board_file  # noqa: E402

import pcbnew  # noqa: E402
from pcbnew import FromMM  # noqa: E402

BOARD = Path(__file__).resolve().parent.parent / "esp32-hil-10inch-rack.kicad_pcb"
INSET = 0.4
# (net, polygon in board mm)
MAIN = (50.0, 50.0, 264.0, 145.0)
from carriers import CARRIERS as _C  # noqa: E402
CARRIERS = {f"/{c['sheet']}/GND": c["origin"] for c in _C}
from carriers import CAR_X0, CAR_X1, CAR_Y1  # noqa: E402
CAR = (CAR_X0, -1.2, CAR_X1, CAR_Y1)   # carrier pour starts behind pin row 1 (no copper below the antenna overhang)

strip_board_file(BOARD, tags=("zone",), board_only=False)
board = pcbnew.LoadBoard(str(BOARD))


def zone(netname, x0, y0, x1, y1):
    net = board.FindNet(netname)
    assert net, netname
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetNet(net)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(FromMM(x), FromMM(y))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetLocalClearance(FromMM(0.3))
    z.SetMinThickness(FromMM(0.25))
    z.SetThermalReliefGap(FromMM(0.3))
    z.SetThermalReliefSpokeWidth(FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z


zone("/Main board/GND", MAIN[0] + INSET, MAIN[1] + INSET, MAIN[2] - INSET, MAIN[3] - INSET)
for net, (ox, oy) in CARRIERS.items():
    zone(net, ox + CAR[0] + INSET, oy + CAR[1], ox + CAR[2] - INSET, oy + CAR[3] - INSET)

filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())

# ---------------------------------------------------------------- stitch pour islands
# GND is routed by the pours only (autorouter runs with GND excluded), so tracks can cut a
# pour into islands. Every island that is not the main pour of its layer gets a via at a point
# that lies well inside it AND inside the main pour of the other layer.
VIA_D, VIA_DRILL = 0.6, 0.3
INSIDE = FromMM(VIA_D / 2)                 # via copper inside both fills; the fills keep 0.3 mm to other nets
STEP = FromMM(0.1)


def deflated(ps):
    d = ps.CloneDropTriangulation()
    d.Deflate(INSIDE, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, FromMM(0.005))
    return d


def clear_of_items(p, net):
    for v in board.GetTracks():
        if v.Type() == pcbnew.PCB_VIA_T and (v.GetPosition() - p).EuclideanNorm() < FromMM(VIA_D + 0.25):
            return False
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.HasHole() and (pad.GetPosition() - p).EuclideanNorm() < \
                    pad.GetDrillSize().x / 2 + FromMM(VIA_DRILL / 2 + 0.3):
                return False
            bb = pad.GetBoundingBox()
            bb.Inflate(FromMM(VIA_D / 2 + 0.1))
            if bb.Contains(p):
                return False
    return True


def island_groups(z, fills, main):
    """Union-find over the islands of both layers; GND vias and plated GND holes join the
    islands they sit in. Returns the set of islands connected to the main pours."""
    parent = {(L, i): (L, i) for L, f in fills.items() for i in range(f.OutlineCount())}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    holes = [v.GetPosition() for v in board.GetTracks()
             if v.Type() == pcbnew.PCB_VIA_T and v.GetNetCode() == z.GetNetCode()]
    holes += [p.GetPosition() for fp in board.GetFootprints() for p in fp.Pads()
              if p.GetNetCode() == z.GetNetCode() and p.HasHole()
              and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    # a thermal-relief pad centre lies in a hole of its island -> not counted; such islands hang on
    # spokes only (DRC starved_thermal) and get their own stitching via
    for h in holes:
        hit = [(L, i) for L, f in fills.items() for i in range(f.OutlineCount())
               if f.Outline(i).PointInside(h, FromMM(0.1))]
        for a in hit[1:]:
            union(hit[0], a)
    union((pcbnew.F_Cu, main[pcbnew.F_Cu]), (pcbnew.B_Cu, main[pcbnew.B_Cu]))
    root = find((pcbnew.F_Cu, main[pcbnew.F_Cu]))
    return {k for k in parent if find(k) == root}


def stitch_once():
    added = 0
    for z in board.Zones():
        if z.GetIsRuleArea() or not z.GetNetname().endswith("/GND"):
            continue
        fills = {L: z.GetFilledPolysList(L) for L in (pcbnew.F_Cu, pcbnew.B_Cu)}
        if not all(f.OutlineCount() for f in fills.values()):
            continue
        main = {L: max(range(f.OutlineCount()), key=lambda i: abs(f.Outline(i).Area()))
                for L, f in fills.items()}
        connected = island_groups(z, fills, main)
        defl = {L: deflated(f) for L, f in fills.items()}
        for L, other in ((pcbnew.F_Cu, pcbnew.B_Cu), (pcbnew.B_Cu, pcbnew.F_Cu)):
            targets = [fills[other].Outline(j) for j in range(fills[other].OutlineCount())
                       if (other, j) in connected]
            for i in range(fills[L].OutlineCount()):
                if (L, i) in connected:
                    continue
                isl = fills[L].Outline(i)
                bb = isl.BBox()
                done = False
                y = bb.GetY()
                while y <= bb.GetBottom() and not done:
                    x = bb.GetX()
                    while x <= bb.GetRight() and not done:
                        p = pcbnew.VECTOR2I(int(x), int(y))
                        if isl.PointInside(p) and defl[L].Contains(p) and defl[other].Contains(p) \
                                and any(t.PointInside(p) for t in targets) and clear_of_items(p, z.GetNet()):
                            v = pcbnew.PCB_VIA(board)
                            v.SetPosition(p)
                            v.SetWidth(FromMM(VIA_D))
                            v.SetDrill(FromMM(VIA_DRILL))
                            v.SetNet(z.GetNet())
                            board.Add(v)
                            added += 1
                            connected.add((L, i))
                            done = True
                        x += STEP
                    y += STEP
                if not done:
                    c = bb.Centre()
                    print("  island not stitched: %s %s at (%.1f, %.1f), %.1f mm2" % (
                        z.GetNetname(), pcbnew.LayerName(L), pcbnew.ToMM(c.x), pcbnew.ToMM(c.y),
                        abs(isl.Area()) / 1e12))
    return added


for _ in range(3):
    n = stitch_once()
    print("island stitching vias added:", n)
    if not n:
        break
    filler.Fill(board.Zones())

board.Save(str(BOARD))
print("zones added and filled:", board.GetAreaCount())
sys.stdout.flush()
os._exit(0)
