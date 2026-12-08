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
board.Save(str(BOARD))
print("zones added and filled:", board.GetAreaCount())
sys.stdout.flush()
os._exit(0)
