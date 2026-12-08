#!/usr/bin/env python3
"""Place all footprints and draw the three board outlines of the HIL rack project.

One .kicad_pcb holds separate boards (separate Edge.Cuts outlines):
  * Main board  214 x 95 mm  (origin MAIN_O)
  * one 47 x 69 mm carrier per DevKit type (scripts/carriers.py), all with the same
    outline, holes and B2B header; origin = carrier frame (S3/C6: DevKit pin 1)

Main-board coordinate frame (mm, relative to MAIN_O): x across the rack, y from
the front edge (towards the rack panel) to the back. Carrier frame: DevKit pin 1
at (0, 0), antenna towards -y (= front panel).

Mechanical numbers are shared with freecad/hil_params.py -- keep in sync.
Run with KiCad's python:  python3 scripts/place_boards.py
"""
import sys
import gc, traceback
gc.disable()
sys.excepthook = sys.__excepthook__
from pathlib import Path

import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM

HERE = Path(__file__).resolve().parent.parent
BOARD = HERE / "esp32-hil-10inch-rack.kicad_pcb"
KICAD_FP = Path("/usr/share/kicad/footprints")

# ---------------------------------------------------------------- parameters
MAIN_O = (50.0, 50.0)
MAIN_W, MAIN_H = 214.0, 95.0
N_SLOTS = 4
SLOT_PITCH = 53.5                    # 47 mm carriers + 6.5 mm gap for handling
SLOT_CX = [MAIN_W / 2 + (i - (N_SLOTS - 1) / 2) * SLOT_PITCH for i in range(N_SLOTS)]
GAP_X = [(a + b) / 2 for a, b in zip(SLOT_CX, SLOT_CX[1:])]   # between carriers
CARRIER_Y0 = 15.0                    # main y of carrier local y=0 (DevKit pin-1 row)
CAR_CX = 11.43                       # carrier centre x (local) = middle of the DevKit rows
CAR_HOLES = [(5.08, 0.0), (17.78, 0.0), (5.08, 63.0), (17.78, 63.0)]
B2B_Y = 57.0                         # local y of the 1x04 board-to-board header
B2B_X1 = CAR_CX - 3 * 2.54 / 2       # local x of pin 1
LED_Y = 6.0
CLIP_Y = 9.5
CLIP_X = [SLOT_CX[0] - 10.4] + [cx + 10.4 for cx in SLOT_CX]
TRAY_HOLES = [(4, 4), (MAIN_W - 4, 4), (4, MAIN_H - 4), (MAIN_W - 4, MAIN_H - 4),
              (150.0, MAIN_H - 4)] + [(x, 46.0) for x in GAP_X]
CORNER_R = 1.0



sys.path.insert(0, str(Path(__file__).resolve().parent))
from place_boards_lib import strip_board_file  # noqa: E402
from carriers import CARRIERS, CAR_X0, CAR_X1, CAR_Y0, CAR_Y1  # noqa: E402

strip_board_file(BOARD)
board = pcbnew.LoadBoard(str(BOARD))
FP_IO = pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP)
fps = {f.GetReference(): f for f in board.GetFootprints()}


def mm(x, y):
    return VECTOR2I(FromMM(x), FromMM(y))


def M(x, y):
    """main-board frame -> board coordinates"""
    return mm(MAIN_O[0] + x, MAIN_O[1] + y)


def place(ref, pos, rot=0.0, back=False):
    f = fps[ref]
    if back != f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    f.SetOrientationDegrees(rot)
    f.SetPosition(pos)
    return f


def place_pad(ref, padnum, target, rot=0.0, back=False):
    """place footprint so that pad <padnum> lands on target"""
    f = place(ref, target, rot, back)
    p = next(p for p in f.Pads() if p.GetNumber() == padnum)
    d = target - p.GetPosition()
    f.SetPosition(f.GetPosition() + d)
    return f


def pad_pos(ref, num):
    return next(p for p in fps[ref].Pads() if p.GetNumber() == num).GetPosition()


def new_fp(lib, name, ref, pos, value=None):
    f = FP_IO.FootprintLoad(str(lib), name)
    f.SetReference(ref)
    f.SetValue(value or name)
    f.SetPosition(pos)
    f.SetBoardOnly(True)
    f.SetExcludedFromBOM(True)
    f.SetExcludedFromPosFiles(True)
    board.Add(f)
    fps[ref] = f
    return f


def outline(x0, y0, x1, y1, r=CORNER_R):
    """rounded rectangle on Edge.Cuts (board coordinates)"""
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(*a)); s.SetEnd(mm(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1)); board.Add(s)

    def arc(c, start, mid, end):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(mm(*start), mm(*mid), mm(*end))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1)); board.Add(s)
    k = r * (1 - 0.70710678)
    seg((x0 + r, y0), (x1 - r, y0)); seg((x1, y0 + r), (x1, y1 - r))
    seg((x1 - r, y1), (x0 + r, y1)); seg((x0, y1 - r), (x0, y0 + r))
    arc(None, (x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r))
    arc(None, (x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1))
    arc(None, (x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r))
    arc(None, (x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0))


def text(s, pos, size=1.2, layer=pcbnew.F_SilkS, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(pos); t.SetLayer(layer)
    t.SetTextSize(mm(size, size)); t.SetTextThickness(FromMM(size * 0.15))
    t.SetBold(bold)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


# ---------------------------------------------------------------- carriers
for c in CARRIERS:
    o, uref, jref, label = c["origin"], c["uref"], c["jref"], c["fits"]
    def C(x, y, o=o):
        return mm(o[0] + x, o[1] + y)
    place(uref, C(0, 0))
    # B2B male header on the bottom, pins along +x: pin1 at B2B_X1
    place_pad(jref, "1", C(B2B_X1, B2B_Y), rot=90, back=True)
    p4 = ToMM(pad_pos(jref, "4"))
    if abs(p4[0] - (o[0] + B2B_X1 + 3 * 2.54)) > 0.01:
        place_pad(jref, "1", C(B2B_X1, B2B_Y), rot=-90, back=True)
    outline(o[0] + CAR_X0, o[1] + CAR_Y0, o[0] + CAR_X1, o[1] + CAR_Y1)
    pre = c["ref"]
    for i, (hx, hy) in enumerate(CAR_HOLES):
        new_fp(KICAD_FP / "MountingHole.pretty", "MountingHole_3.2mm_M3", f"H{pre}0{i + 1}", C(hx, hy))
    text(f"HIL carrier {c['key'].upper()}", C(CAR_CX, 60.6), 1.0)
    for k, line in enumerate(label.split(", ")):     # under the DevKit, between the socket rows
        text(line, C(CAR_CX, 28.0 + 1.6 * k), 0.8)
    text("HB  AUX  5V  GND", C(CAR_CX, 59.3), 0.8, pcbnew.B_SilkS)
    text("5V GND HB AUX", C(CAR_CX, 54.6), 0.7)

# ---------------------------------------------------------------- main board
outline(MAIN_O[0], MAIN_O[1], MAIN_O[0] + MAIN_W, MAIN_O[1] + MAIN_H)

# carrier pad -> main coordinates of slot n
def S(cx, lx, ly):
    return M(cx - CAR_CX + lx, CARRIER_Y0 + ly)

j101_rot = fps["J101"].GetOrientationDegrees()
hole_i = 1
for n in range(N_SLOTS):
    cx = SLOT_CX[N_SLOTS - 1 - n]   # slot 1 = rightmost in KiCad = leftmost seen from the rack front
    # B2B socket: same pin positions as the carrier header (looked at from the top)
    place_pad(f"J{n + 1}", "1", S(cx, B2B_X1, B2B_Y), rot=90)
    if abs(ToMM(pad_pos(f"J{n + 1}", "4"))[0] - ToMM(S(cx, B2B_X1 + 3 * 2.54, 0))[0]) > 0.01:
        place_pad(f"J{n + 1}", "1", S(cx, B2B_X1, B2B_Y), rot=-90)
    for hx, hy in CAR_HOLES:
        new_fp(KICAD_FP / "MountingHole.pretty", "MountingHole_3.2mm_M3", f"H{hole_i}", S(cx, hx, hy),
               "M3 standoff 11 mm")
        hole_i += 1
    # status LED + decoupling at the front edge, DIN on the right (chain runs -x in KiCad)
    place(f"LED{n + 1}", M(cx, LED_Y), rot=0)
    place(f"C{n + 1}", M(cx + 5.6, LED_Y), rot=90)
    # slot input parts, under the carrier just in front of the B2B socket
    yb = CARRIER_Y0 + B2B_Y - 6.0
    place(f"D{n + 1}", M(cx - 4.5, yb), rot=0)
    place(f"R{n + 1}", M(cx + 2.0, yb - 1.0), rot=0)
    place(f"R{n + 6}", M(cx + 2.0, yb + 1.0), rot=0)
    place(f"R{n + 11}", M(cx + 6.0, yb), rot=0)
    text(f"SLOT {n + 1}", M(cx, CARRIER_Y0 + 30.0), 1.5, bold=True)

for i, x in enumerate(CLIP_X):
    new_fp(HERE / "libs/HIL_Rack.pretty", "LightGuide_ClipSlot", f"LG{i + 1}", M(x, CLIP_Y))
for i, (x, y) in enumerate(TRAY_HOLES):
    new_fp(KICAD_FP / "MountingHole.pretty", "MountingHole_3.2mm_M3", f"H{hole_i}", M(x, y), "M3 to tray")
    hole_i += 1

# rear strip (y 82..95): MCU, LDO, level shifter, programming + UART headers, USB-C power
ry = 88.0
place("U1", M(100.0, ry), rot=90)
place("C6", M(95.0, ry - 3.0), rot=90)
place("C7", M(95.0, ry + 2.5), rot=90)
place("U2", M(84.0, ry), rot=0)
place("C8", M(79.5, ry), rot=90)
place("C9", M(88.5, ry), rot=90)
place("U3", M(116.0, ry), rot=0)
place("C10", M(116.0, ry - 3.5), rot=0)
place("R16", M(116.0, ry + 3.5), rot=0)
place_pad("J7", "1", M(124.0, 91.0), rot=90)      # SWD: 3V3 SWIO GND
place_pad("J8", "1", M(135.0, 91.0), rot=90)      # UART: TX RX GND
place("J6", M(40.0, MAIN_H - 3.6), rot=0)          # USB-C, opening to the back edge
place("R17", M(33.0, ry - 2.0), rot=90)
place("R18", M(47.0, ry - 2.0), rot=90)
place("D6", M(55.0, ry), rot=0)
place("C11", M(62.0, ry), rot=90)

text("ESP32 HIL rack - main board", M(170.0, 86.5), 1.2, bold=True)
text("SWD", M(126.5, 87.0), 0.9)
text("UART", M(137.5, 87.0), 0.9)
text("5V IN (opt.)", M(40.0, 86.0), 0.9)
text("3V3 SWIO GND", M(126.5, 93.6), 0.7)
text("TX RX GND", M(137.5, 93.6), 0.7)


# ---------------------------------------------------------------- tidy fields
for ref, f in fps.items():
    if f.IsBoardOnly():
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
for ref, dy in (("U1", -5.2), ("U2", -2.6), ("U3", 2.6)):
    f = fps[ref]
    f.Reference().SetPosition(f.GetPosition() + mm(0, dy))
    f.Reference().SetTextAngleDegrees(0)
    f.Value().SetPosition(f.GetPosition() + mm(0, -dy))
    f.Value().SetLayer(pcbnew.F_Fab)
    f.Value().SetTextAngleDegrees(0)

# ---------------------------------------------------------------- carrier breakout tracks
# DevKit socket pad <-> breakout pad (same number) : straight track on F.Cu
for uref in (c["uref"] for c in CARRIERS):
    pads = {}
    for p in fps[uref].Pads():
        pads.setdefault(p.GetNumber(), []).append(p)
    for num, (a, b) in pads.items():
        if a.GetNetname().startswith("unconnected"):
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(a.GetPosition()); t.SetEnd(b.GetPosition())
        t.SetWidth(FromMM(0.5)); t.SetLayer(pcbnew.F_Cu); t.SetNet(a.GetNet())
        board.Add(t)

board.Save(str(BOARD))
print("placed; main board", MAIN_W, "x", MAIN_H)
for r in ("J101", "J1"):
    print(r, [(p.GetNumber(), [round(v, 3) for v in ToMM(p.GetPosition())]) for p in fps[r].Pads()])
sys.stdout.flush()
import os
os._exit(0)  # skip SWIG teardown (KiCad 10 python can segfault in GC at exit)
