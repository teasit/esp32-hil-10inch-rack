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
# plated 5.5 mm GND pads -> 0.5 mm inside the old NPTH positions (copper 0.75 mm from the carrier edge)
CAR_HOLES = [(5.08, 0.5), (17.78, 0.5), (5.08, 62.5), (17.78, 62.5)]   # also in freecad/hil_rack.py (standoffs)
B2B_Y = 57.0                         # local y of the 1x06 board-to-board header
B2B_N = 6                            # 5V GND HB AUX EN BOOT
B2B_X1 = CAR_CX - (B2B_N - 1) * 2.54 / 2   # local x of pin 1
B2B_LAST = str(B2B_N)
BOOT_TP_Y = 63.5                     # local y of the BOOTSEL solder pad (carriers with boot_tp, carriers.py)
LED_Y = 6.0
CLIP_Y = 9.5
CLIP_X = [SLOT_CX[0] - 10.4] + [cx + 10.4 for cx in SLOT_CX]
TRAY_HOLES = [(4, 4), (MAIN_W - 4, 14), (4, MAIN_H - 4), (MAIN_W - 4, MAIN_H - 4),   # (210,14): DC jack in front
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


# standoff holes: plated, on GND -> the metal M3 standoffs tie carrier GND to main-board GND.
# ISO14580 pad = 5.5 mm (hex standoff face / pan head), smallest plated M3 variant.
STANDOFF_FP = "MountingHole_3.2mm_M3_ISO14580_Pad"


def gnd_net_of(ref):
    return next(p.GetNet() for p in fps[ref].Pads() if p.GetNetname().endswith("/GND"))


def new_fp(lib, name, ref, pos, value=None, net=None):
    f = FP_IO.FootprintLoad(str(lib), name)
    f.SetReference(ref)
    f.SetValue(value or name)
    f.SetPosition(pos)
    f.SetBoardOnly(True)
    f.SetExcludedFromBOM(True)
    f.SetExcludedFromPosFiles(True)
    board.Add(f)
    if net is not None:
        for p in f.Pads():
            p.SetNet(net)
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
    p4 = ToMM(pad_pos(jref, B2B_LAST))
    if abs(p4[0] - (o[0] + B2B_X1 + (B2B_N - 1) * 2.54)) > 0.01:
        place_pad(jref, "1", C(B2B_X1, B2B_Y), rot=-90, back=True)
    outline(o[0] + CAR_X0, o[1] + CAR_Y0, o[0] + CAR_X1, o[1] + CAR_Y1)
    pre = c["ref"]
    for i, (hx, hy) in enumerate(CAR_HOLES):
        new_fp(KICAD_FP / "MountingHole.pretty", STANDOFF_FP, f"H{pre}0{i + 1}", C(hx, hy), net=gnd_net_of(uref))
    if c.get("boot_tp"):   # boot pad for a wire to the DevKit's test pad (Pico TP6), rear edge between the standoffs
        place(f"TP{pre}01", C(CAR_CX, BOOT_TP_Y)).Reference().SetVisible(False)
        text(c["boot_gpio"], C(CAR_CX, BOOT_TP_Y - 2.3), 0.8)
    text(f"HIL carrier {c['key'].upper()}", C(CAR_CX, 58.8), 1.0)   # between B2B header and standoff pads
    for k, line in enumerate(label.split(", ")):     # under the DevKit, between the socket rows
        text(line, C(CAR_CX, 28.0 + 1.6 * k), 0.8)
    text("BT EN AUX HB GND 5V", C(CAR_CX, 59.3), 0.8, pcbnew.B_SilkS)   # seen from the bottom: pin 1 right
    text("5V GND HB AUX EN BT", C(CAR_CX, 54.6), 0.8)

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
    if abs(ToMM(pad_pos(f"J{n + 1}", B2B_LAST))[0] - ToMM(S(cx, B2B_X1 + (B2B_N - 1) * 2.54, 0))[0]) > 0.01:
        place_pad(f"J{n + 1}", "1", S(cx, B2B_X1, B2B_Y), rot=-90)
    for hx, hy in CAR_HOLES:
        new_fp(KICAD_FP / "MountingHole.pretty", STANDOFF_FP, f"H{hole_i}", S(cx, hx, hy),
               "M3 standoff 11 mm", net=gnd_net_of(f"J{n + 1}"))
        hole_i += 1
    # status LED + decoupling at the front edge, DIN on the right (chain runs -x in KiCad)
    place(f"LED{n + 1}", M(cx, LED_Y), rot=0)
    place(f"C{n + 1}", M(cx + 5.6, LED_Y), rot=90)
    # slot parts under the carrier, each in front of its socket pin (pins at cx-6.35 .. cx+6.35)
    yb = CARRIER_Y0 + B2B_Y - 5.5                   # 66.5
    px = lambda k: cx - CAR_CX + B2B_X1 + (k - 1) * 2.54   # noqa: E731  main x of socket pin k
    place(f"U{n + 4}", M(px(1) + 1.27, yb), rot=0)            # AP2171W slot power switch -> pin 1 5V
    place(f"C{n + 13}", M(px(1) + 1.27, yb - 4.5), rot=0)     # switch output cap
    place(f"R{n + 31}", M(px(1) + 1.27, yb - 8.0), rot=0)     # switch EN pull-up (on by default)
    place(f"R{n + 1}", M(px(3), yb), rot=90)                  # HB series
    place(f"R{n + 6}", M(px(3), yb - 4.5), rot=90)            # HB pull-down
    place(f"R{n + 11}", M(px(4), yb), rot=90)                 # AUX series
    place(f"R{n + 21}", M(px(5), yb), rot=90)                 # EN series
    place(f"R{n + 25}", M(px(6), yb), rot=90)                 # BOOT series
    text(f"SLOT {n + 1}", M(cx, CARRIER_Y0 + 30.0), 1.5, bold=True)

for i, x in enumerate(CLIP_X):
    new_fp(HERE / "libs/HIL_Rack.pretty", "LightGuide_ClipSlot", f"LG{i + 1}", M(x, CLIP_Y))
for i, (x, y) in enumerate(TRAY_HOLES):
    new_fp(KICAD_FP / "MountingHole.pretty", "MountingHole_3.2mm_M3", f"H{hole_i}", M(x, y), "M3 to tray")
    hole_i += 1

# rear strip (y 81..95) + gap between slot 2 and 3: bench MCU, power, USB-C, headers, buttons.
# Keep THT parts away from the frame: cross rib at y 97..99 (under the overhang only), tray boss
# at (150, 91) D7, longitudinal ribs at GAP_X for y < 80 (freecad/hil_params.py).
ry = 88.0
# ESP32-S3-WROOM-1 between carrier 2 and 3, rotated 180 deg: antenna (footprint y -12.75..-6.75)
# overhangs the back edge, nothing but air below/above it. Module top Z 11.7 < carrier bottom 19.6.
MCU_X = GAP_X[1]                                   # 107.0
MCU_Y = MAIN_H - 6.75                              # antenna keep-out line on the board edge
place("U1", M(MCU_X, MCU_Y), rot=180)
place("C6", M(MCU_X + 13.5, ry + 4.2), rot=90)     # 3V3 pin 2 is at the right edge, y ~92
place("C7", M(MCU_X + 16.5, ry + 4.2), rot=90)
place("R19", M(MCU_X + 13.5, ry - 0.5), rot=90)    # EN RC next to pin 3
place("C12", M(MCU_X + 16.5, ry - 0.5), rot=90)
place("R20", M(MCU_X - 13.5, 79.0), rot=90)        # IO0 pull-up next to pin 27 (y ~77)
place("U2", M(131.0, ry), rot=0)                   # AP2112K-3.3
place("C8", M(126.5, ry), rot=90)                 # 0.5 mm left: room for the U2 GND via
place("C9", M(135.0, ry), rot=90)
place("U3", M(141.0, ry - 2.0), rot=0)             # 74AHCT1G125 (WS2812 data 3V3 -> 5V)
place("C10", M(141.0, ry - 5.5), rot=0)
place("R16", M(141.0, ry + 1.5), rot=0)
place("SW1", M(156.5, 86.0), rot=0)                # EN / RESET
place("SW2", M(168.0, 86.0), rot=0)                # BOOT (IO0)
place_pad("J8", "1", M(66.0, 91.0), rot=90)        # UART0: TX RX GND
place_pad("J7", "1", M(76.0, 91.0), rot=90)        # expansion: 3V3 GND SDA SCL IO47 IO48
place("R29", M(76.0, 86.0), rot=90)                # I2C pull-ups
place("R30", M(79.0, 86.0), rot=90)
place("J6", M(37.0, MAIN_H - 6.1), rot=0)          # USB4085, mating face flush with the back edge
fps["J6"].SetLocalClearance(FromMM(0.12))          # THT contacts 0.85 mm staggered pitch, 0.15 mm pad gap by design
place("R17", M(47.5, ry - 1.5), rot=90)            # CC pull-downs
place("R18", M(50.5, ry - 1.5), rot=90)
place("R35", M(MCU_X - 13.5, 74.8), rot=90)        # slot power fault pull-up (IO35)

# DC input: jack J9 in the front corner outside the light guide (rack X 24..33), mouth 0.5 mm behind
# the panel front face (board edge is 6 mm behind it -> the jack overhangs the edge by 5.5 mm and
# sits in a panel cut-out that takes the plug forces). Footprint: pads along -x of pad 1, mouth 13.2 mm from pad 1.
DCJ_X = MAIN_W - 8.5                               # 205.5
place("J9", M(DCJ_X, 8.1), rot=-90)                # SparkFun PRT-00119: pad 1 (rear), mouth 13.2 mm in front
#                                                    -> main y -5.1; sleeve pad 2 keeps 0.5 mm to the edge
# protection under the carrier-1 edge (flat SMD only), right of its breakout row (x 201.2)
place("F1", M(208.0, 62.0), rot=90)                # Bourns SF-1206S250-2 chip fuse (Part-DB stock)
place("D1", M(208.0, 70.0), rot=90)                # SS34 reverse polarity
place("D2", M(204.5, 70.0), rot=90)                # SMAJ24CA TVS
place("C19", M(204.5, 63.0), rot=90)               # 10uF 50V 1206
place("R36", M(204.0, 57.5), rot=0)                # VIN sense divider -> IO3
place("R37", M(204.0, 55.0), rot=0)
place("C17", M(208.5, 55.0), rot=0)
# 5 V module + bulk caps in the free rear-right corner (no carrier above)
place("C18", M(201.5, 86.0), rot=0)                # 47uF 35V electrolytic, 7.7 mm tall
place("U8", M(186.0, 87.3), rot=90)                # TSR3-2450N SIP-3, ~10 mm tall
place("C20", M(178.3, 88.0), rot=90)
place("C21", M(200.5, 92.5), rot=0)

text("ESP32 HIL rack - main board", M(163.0, 93.4), 1.2, bold=True)          # strip below SW1/SW2
text("bench MCU: ESP32-S3-WROOM-1-N8", M(163.0, 93.4), 1.0, pcbnew.B_SilkS)
text("DC IN 9-24V", M(DCJ_X, 11.0), 1.0, bold=True)
text("centre +", M(DCJ_X, 12.6), 0.8)
text("solder EPAD from the back", M(MCU_X, 75.6), 0.8, pcbnew.B_SilkS)
text("EN", M(159.75, 83.6), 0.9)
text("BOOT", M(171.25, 83.6), 0.9)
text("UART", M(68.5, 87.0), 0.9)
text("TX RX GND", M(68.5, 93.6), 0.8)
text("3V3 GND SDA SCL 47 48", M(82.35, 93.6), 0.8)
text("USB-C (flash / debug)", M(38.5, 85.6), 0.8)


# ---------------------------------------------------------------- tidy fields
for ref, f in fps.items():
    if f.IsBoardOnly():
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
for ref, dy in (("U1", -11.0), ("U2", -2.6), ("U3", 2.6)):
    f = fps[ref]
    f.Reference().SetPosition(f.GetPosition() + mm(0, dy))
    f.Reference().SetTextAngleDegrees(0)
    f.Value().SetPosition(f.GetPosition() + mm(0, -dy))
    f.Value().SetLayer(pcbnew.F_Fab)
    f.Value().SetTextAngleDegrees(0)

# carriers: the DevKit socket reference sits on the B2B header pins - the board has its own title
for c in CARRIERS:
    fps[c["uref"]].Reference().SetVisible(False)

# switches: reference in the middle of the footprint (EN / BOOT texts sit above it)
for ref in ("SW1", "SW2"):
    f = fps[ref]
    pads = list(f.Pads())
    cx = sum(p.GetPosition().x for p in pads) // len(pads)
    cy = sum(p.GetPosition().y for p in pads) // len(pads)
    f.Reference().SetPosition(pcbnew.VECTOR2I(cx, cy))
    f.Reference().SetTextAngleDegrees(0)

# small parts: reference next to the part where it covers no pad, no other part and no text
REF_SIZE = 0.8
MAIN_BOX = pcbnew.BOX2I(mm(MAIN_O[0] + 0.5, MAIN_O[1] + 0.5), mm(MAIN_W - 1.0, MAIN_H - 1.0))
FIXED_REFS = {"U1", "SW1", "SW2"}


def bbox_of(item, grow=0.0):
    b = item.GetBoundingBox()
    b.Inflate(FromMM(grow))
    return b


main_fps = [f for f in fps.values() if MAIN_BOX.Contains(f.GetPosition()) and not f.IsBoardOnly()]
pad_boxes = [bbox_of(p, 0.2) for f in fps.values() if MAIN_BOX.Contains(f.GetPosition()) for p in f.Pads()]
crt, crt_poly = {}, {}
for f in main_fps:
    f.BuildCourtyardCaches()
    poly = f.GetCourtyard(pcbnew.F_CrtYd)
    if poly.OutlineCount():
        crt[f.GetReference()], crt_poly[f.GetReference()] = poly.BBox(), poly
    else:
        crt[f.GetReference()] = bbox_of(f)


def hits_courtyard(box, ref):
    """box overlaps the real courtyard polygon (bbox is far too big for U1 with its antenna wings)"""
    if not box.Intersects(crt[ref]):
        return False
    poly = crt_poly.get(ref)
    if poly is None:
        return True
    corners = [box.GetOrigin(), box.GetEnd(), box.Centre(),
               pcbnew.VECTOR2I(box.GetRight(), box.GetTop()), pcbnew.VECTOR2I(box.GetLeft(), box.GetBottom())]
    if any(poly.Contains(c) for c in corners):
        return True
    for i in range(poly.OutlineCount()):
        o = poly.Outline(i)
        if any(box.Contains(o.CPoint(k)) for k in range(o.PointCount())):
            return True
    return False


taken = [bbox_of(t, 0.15) for t in board.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT)
         and t.GetLayer() == pcbnew.F_SilkS]
taken += [bbox_of(fps[r].Reference(), 0.15) for r in FIXED_REFS]


def free(box, own):
    if not MAIN_BOX.Contains(box.GetOrigin()) or not MAIN_BOX.Contains(box.GetEnd()):
        return False
    if any(box.Intersects(b) for b in pad_boxes) or any(box.Intersects(b) for b in taken):
        return False
    return not any(hits_courtyard(box, r) for r in crt if r != own)


unplaced = []
for f in sorted(main_fps, key=lambda f: f.GetReference()):
    ref = f.GetReference()
    if ref in FIXED_REFS or not f.Reference().IsVisible() or f.IsFlipped():
        continue
    t = f.Reference()
    t.SetTextSize(mm(REF_SIZE, REF_SIZE)); t.SetTextThickness(FromMM(REF_SIZE * 0.15))
    t.SetKeepUpright(True)
    cb = crt[ref]
    c = cb.Centre()
    t.SetTextAngleDegrees(0)
    t.SetPosition(c)
    hb = bbox_of(t)                       # text box incl. line spacing (~1.7 x font size)
    half_h = hb.GetHeight() // 2
    g = FromMM(0.15)
    cands = []
    for shift in (0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4):
        sh = FromMM(shift)
        cands += [(pcbnew.VECTOR2I(c.x + sh, cb.GetTop() - g - half_h), 0),       # above
                  (pcbnew.VECTOR2I(c.x + sh, cb.GetBottom() + g + half_h), 0),    # below
                  (pcbnew.VECTOR2I(cb.GetLeft() - g - half_h, c.y + sh), 90),     # left (rotated)
                  (pcbnew.VECTOR2I(cb.GetRight() + g + half_h, c.y + sh), 90)]    # right (rotated)
    for pos, ang in cands:
        t.SetTextAngleDegrees(ang)
        t.SetPosition(pos)
        if free(bbox_of(t, 0.05), ref):
            taken.append(bbox_of(t, 0.15))
            break
    else:
        unplaced.append(ref)
print("reference texts without a free spot:", unplaced)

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

# ---------------------------------------------------------------- GND escape of the slot switches
# GND is not autorouted (pours only). Pin 2 (GND) of the SOT-23-5 AP2171W switches and the AP2112K LDO
# sits between pins 1 and 3, whose tracks box it in (starved thermal / pour island) -> fixed stub + via
# to the B.Cu pour before routing.
for ref in [f"U{n + 4}" for n in range(N_SLOTS)] + ["U2"]:
    pad = next(p for p in fps[ref].Pads() if p.GetNumber() == "2")
    vpos = pad.GetPosition() + mm(-(ToMM(pad.GetSize().x) / 2 + 0.75), 0)   # via 0.45 mm off the pad edge
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pad.GetPosition()); t.SetEnd(vpos)
    t.SetWidth(FromMM(0.4)); t.SetLayer(pcbnew.F_Cu); t.SetNet(pad.GetNet())
    board.Add(t)
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(vpos); v.SetWidth(FromMM(0.6)); v.SetDrill(FromMM(0.3)); v.SetNet(pad.GetNet())
    board.Add(v)

board.Save(str(BOARD))
print("placed; main board", MAIN_W, "x", MAIN_H)
for r in ("J101", "J1"):
    print(r, [(p.GetNumber(), [round(v, 3) for v in ToMM(p.GetPosition())]) for p in fps[r].Pads()])
for r in ("J9", "U8", "C18", "U4", "F1"):          # main-frame bounding boxes (incl. courtyard)
    bb = fps[r].GetBoundingBox(False)
    print(r, "x %.2f..%.2f y %.2f..%.2f" % (ToMM(bb.GetX()) - MAIN_O[0], ToMM(bb.GetRight()) - MAIN_O[0],
                                          ToMM(bb.GetY()) - MAIN_O[1], ToMM(bb.GetBottom()) - MAIN_O[1]),
          "pads", [(p.GetNumber(), [round(ToMM(p.GetPosition())[0] - MAIN_O[0], 2),
                                    round(ToMM(p.GetPosition())[1] - MAIN_O[1], 2)]) for p in fps[r].Pads()])
sys.stdout.flush()
import os
os._exit(0)  # skip SWIG teardown (KiCad 10 python can segfault in GC at exit)
