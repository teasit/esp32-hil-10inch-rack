"""Shared mechanical parameters of the ESP32 HIL 10" rack unit (mm).

Rack frame used by all FreeCAD parts:
  X  across the rack, seen from the FRONT: 0 = left panel edge, 254 = right edge
  Y  depth: 0 = panel front face, +Y = into the rack (towards the back)
  Z  height: 0 = panel bottom edge

KiCad main-board frame (kicad/scripts/place_boards.py): x from the board's left
edge as drawn in KiCad, y from the front edge. Seen from the front of the rack the
KiCad drawing is rotated by 180 deg about Z (component side up):
  X_rack = MAIN_X1 - x_kicad        Y_rack = MAIN_Y0 + y_kicad
Keep the numbers below in sync with place_boards.py.
"""

# ---- front panel (EIA 10" 1U)
PANEL_W = 254.0
PANEL_H = 43.65           # 1U = 44.45 mm minus 0.8 mm clearance
PANEL_T = 4.0
PANEL_R = 5.0             # corner radius of the front panel (front view)
RACK_HOLE_SX = 236.5      # 10" rack hole spacing, centre-centre
RACK_HOLE_SZ = 31.75      # outer holes of a 1U space (1.25 in)
RACK_HOLE_D = 6.4         # M6 clearance
RACK_OPENING = 222.0      # free width between the rack rails (check your rack!)

# ---- tray (printed together with the panel)
FLOOR_T = 3.0
TRAY_X0, TRAY_X1 = 18.0, 236.0
TRAY_Y1 = 192.0
BOSS_D = 7.0
INSERT_D = 4.0            # hole for M3 heat-set insert (M3 x 5 x 4.0)
INSERT_DEPTH = 5.5
RIB_W = 2.0

# ---- main PCB (KiCad)
MAIN_W, MAIN_H = 214.0, 95.0
PCB_T = 1.6
MAIN_X0 = (PANEL_W - MAIN_W) / 2          # 20.0  (rack X of the board edge)
MAIN_X1 = MAIN_X0 + MAIN_W                # 234.0
MAIN_Y0 = PANEL_T + 2.0                   # 6.0   (2 mm gap to the panel)
MAIN_Z0 = FLOOR_T + 4.0                   # 7.0   PCB bottom (4 mm bosses: room for low M3 screw heads, max 2.5 mm)
N_SLOTS = 4
SLOT_PITCH = 53.5                         # 47 mm carriers + 6.5 mm gap (keep in sync with place_boards.py)
SLOT_CX_KICAD = [MAIN_W / 2 + (i - (N_SLOTS - 1) / 2) * SLOT_PITCH for i in range(N_SLOTS)]  # slot N..1
GAP_X_KICAD = [(a + b) / 2 for a, b in zip(SLOT_CX_KICAD, SLOT_CX_KICAD[1:])]
LED_Y_KICAD = 6.0
CLIP_Y_KICAD = 9.5
CLIP_X_KICAD = [SLOT_CX_KICAD[0] - 10.4] + [cx + 10.4 for cx in SLOT_CX_KICAD]
CLIP_SLOT = (4.4, 2.4)                    # PCB cut-out (x, y)
TRAY_HOLES_KICAD = [(4, 4), (MAIN_W - 4, 14), (4, MAIN_H - 4), (MAIN_W - 4, MAIN_H - 4),   # (210,14): DC jack
                    (150.0, MAIN_H - 4)] + [(x, 46.0) for x in GAP_X_KICAD]
# ---- DC input jack (CUI PJ-102AH, 5.5x2.1 mm) on the main board, front-left seen from the front.
# Keep in sync with J9 in kicad/scripts/place_boards.py (DCJ_X, mouth 5.1 mm in front of the board edge).
# Jack: SparkFun PRT-00119 (3D model in main_board.step).
DCJ_X_KICAD = MAIN_W - 8.5                # 205.5 -> rack X 28.5
DCJ_FRONT_Y = 0.9                         # rack Y of the jack mouth (0.9 mm behind the panel front face)
DCJ_W, DCJ_H, DCJ_L = 9.0, 11.0, 14.5      # body width (X), height (Z), length (Y) - datasheet values
DCJ_AXIS_H = 6.5                          # barrel axis above the PCB top
DCJ_CLR = 0.3                             # panel cut-out clearance per side
RIB_END_KICAD = 80.0                      # ribs end before the rear strip (SWD/UART header pins)
RIB_X_KICAD = GAP_X_KICAD
# ---- aux bosses behind the main PCB: 4 M3 heat-set-insert bosses on a 5 mm grid (210 x 35 mm rectangle) at the
# tray side walls for one large bracket that carries auxiliary PCBs / sensor brackets (wired to the carrier
# breakouts). Outer corners only: the middle stays free for the DevKit USB cables.
AUX_BOSS_SPAN_X = 210.0                   # centred on the panel -> X 22 / 232 (bosses merge into the side walls)
AUX_BOSS_Y = (112.0, 147.0)               # rack Y: behind the cross rib (103..105); 35 mm apart

# ---- carrier PCB stack
STANDOFF_H = 11.0          # female socket 8.5 + male header plastic 2.5
LED_H = 1.6                # WS2812B 5050 body height


def rack_x(x_kicad):
    return MAIN_X1 - x_kicad


def rack_y(y_kicad):
    return MAIN_Y0 + y_kicad


LED_X = sorted(rack_x(cx) for cx in SLOT_CX_KICAD)           # slot 1..N from the left (front view)
LED_Y = rack_y(LED_Y_KICAD)                                 # 12.0
LED_TOP_Z = MAIN_Z0 + PCB_T + LED_H                         # 10.2

# ---- light guide (transparent PETG / clear resin)
LG_W = 5.0                 # light pipe cross-section
LG_Y_FRONT = PANEL_T + 0.3 # square pipe ends 0.3 mm behind the panel (shoulder = assembly stop)
LG_NOSE_D = LG_W           # round nose from there through the panel, flush with the front face (Y=0)
LG_Z0 = 14.0               # horizontal pipe bottom
LG_Z1 = 19.0               # pipe top (carrier bottom is at 19.6)
LG_GAP = 0.2               # air gap above the LED
LG_BAR_T = 2.0             # bridge bar (Y) behind the columns
LG_LEG = (4.0, 2.0)        # snap leg cross-section (x, y)
LG_HOOK = 0.5              # snap hook overhang below the PCB

# ---- panel openings
GUSSET_H = PANEL_H - 4.0                               # side gussets panel <-> tray
LED_HOLE = LG_NOSE_D + 0.4                             # round light window per slot (diameter)

# ---- USB power hub / PSU (UGREEN, 102 x 30 x 10, ports on a long thin face)
PSU_L, PSU_D, PSU_H = 102.0, 30.0, 10.0
PSU_PORTS = 4              # unknown -> dummy shows 4 ports
PSU_GAP = 55.0             # free space between main PCB back edge and the PSU ports (USB plugs + cable bend)
BRK_BASE_T = 2.0
BRK_WALL_T = 2.6
BRK_CLEAR = 0.3
BRK_CLEAR_L = BRK_CLEAR + 0.5   # per end wall on the long (102 mm) side: +1 mm total, the PSU did not fit with 0.3
PSU_X0 = PANEL_W / 2 - PSU_L / 2
PSU_Y0 = MAIN_Y0 + MAIN_H + PSU_GAP                    # 156.0 front face (ports, facing the DevKits)
PSU_Z0 = FLOOR_T + BRK_BASE_T                          # 5.0
BRK_TAB_X = 13.0           # screw tab length beyond the end walls
BRK_TAB_T = 5.0
BRK_TAB_DY = 11.0          # tab centre behind the PSU centre line (cable exit, strain relief r=3)            # tab thickness (heat-set insert from below)
