"""ESP32 HIL 10" 1U rack unit: printable parts + assembly (FreeCAD).

Builds, in the rack frame of hil_params.py:
  RackFrame   front panel + tray (one print), 4 round LED light windows,
              bosses with heat-set-insert holes for the main PCB and (behind it, 4 at the
              side walls) for an auxiliary-PCB / sensor bracket, ribs, gussets,
              countersunk holes for the PSU bracket
  LightGuide  transparent light pipes, LED -> 45 deg mirror -> round nose flush with the panel front, snap legs
              into the main PCB slots (one part for all LEDs)
  PSUBracket  cradle for the UGREEN USB hub/PSU (102 x 30 x 10), screwed to the tray
  PSU_dummy   envelope of the UGREEN device (visualisation only)
  PCBs        kicad/export/{main_board,carrier_s3,carrier_c6}.step, if present
              (carriers linked onto the slots, see SLOT_BOARDS)

Run headless:  flatpak run --command=FreeCADCmd org.freecad.FreeCAD hil_rack.py
or inside the FreeCAD GUI (exec), which also colours the parts.
Writes hil_rack.FCStd plus STEP/STL of every printable part to freecad/out/.
"""
import importlib
import math
import os
import sys

import FreeCAD as App
import Mesh
import Part

V = App.Vector
HERE = os.path.dirname(os.path.abspath(globals().get("__file__") or
                                       next(a for a in sys.argv if a.endswith("hil_rack.py"))))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hil_params as P  # noqa: E402
importlib.reload(P)

OUT = os.path.join(HERE, "out")
STEP_DIR = os.path.join(HERE, "..", "kicad", "export")
# which carrier sits in which slot (slot 1 = leftmost seen from the front)
# every carrier exported by kicad/scripts/export_boards.py (kicad/scripts/carriers.py)
CARRIER_BOARDS = {
    "carrier_s3": "ESP32-S3-DevKitC-1",
    "carrier_c6": "ESP32-C6-DevKitC-1",
    "carrier_c3": "ESP32-C3-DevKitM-1 / ESP8684-DevKitM-1",
    "carrier_esp32": "ESP32-DevKitC V4",
    "carrier_pico": "ESP32-PICO-DevKitM-2",
    "carrier_h2": "ESP32-H2-DevKitM-1",
    "carrier_c2": "ESP8684-DevKitC-02",
    "carrier_pico2w": "Raspberry Pi Pico 2 W",
}
# carrier shown in slot 1..4 (left to right, front view). Every slot also holds hidden
# links to all other carriers: toggle visibility (space bar) in the tree to try them.
SLOT_BOARDS = ["carrier_s3", "carrier_c6", "carrier_c3", "carrier_pico"]
os.makedirs(OUT, exist_ok=True)


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl_z(x, y, z0, z1, d):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0), V(0, 0, 1))


def cyl_y(x, z, y0, y1, d):
    return Part.makeCylinder(d / 2, y1 - y0, V(x, y0, z), V(0, 1, 0))


def fuse(shapes):
    s = shapes[0]
    for o in shapes[1:]:
        s = s.fuse(o)
    return s.removeSplitter()


def prism_yz(x0, x1, pts):
    """extrude a polygon given in (y, z) along X"""
    w = Part.makePolygon([V(x0, y, z) for y, z in pts] + [V(x0, *pts[0])])
    return Part.Face(w).extrude(V(x1 - x0, 0, 0))


# colours (GUI only -- a headless build stores no view data: build/save in the GUI for colours)
COLORS = {
    "frame": (0.10, 0.10, 0.11),        # black PETG
    "bracket": (0.30, 0.30, 0.33),      # dark grey
    "light_guide": (0.70, 0.90, 1.00),  # clear PETG, shown 50 % transparent
    "psu": (0.93, 0.93, 0.93),
    "dcjack": (0.15, 0.15, 0.15),          # UGREEN white/silver
    "standoff": (0.80, 0.65, 0.30),     # brass
}


# --------------------------------------------------------------- rack frame
def rack_frame():
    W, H, T = P.PANEL_W, P.PANEL_H, P.PANEL_T
    panel = box(0, 0, 0, W, T, H)
    # round the four corners seen from the front (edges running in Y)
    panel = panel.makeFillet(P.PANEL_R, [e for e in panel.Edges
                                         if abs(e.BoundBox.XLength) < 1e-6 and abs(e.BoundBox.ZLength) < 1e-6])
    floor = box(P.TRAY_X0, T - 0.01, 0, P.TRAY_X1, P.TRAY_Y1, P.FLOOR_T)
    parts = [panel, floor]
    zb = P.MAIN_Z0 - 0.5                                  # ribs/walls stop 0.5 mm below the PCB
    # side walls along the tray + tall gussets outside the PCB footprint
    for x0, x1 in ((P.TRAY_X0, P.MAIN_X0), (P.MAIN_X1, P.TRAY_X1)):
        parts.append(box(x0, T - 0.01, P.FLOOR_T - 0.01, x1, P.TRAY_Y1, zb))
        parts.append(prism_yz(x0, x1, [(T - 0.01, P.FLOOR_T), (T - 0.01, P.GUSSET_H), (P.GUSSET_H, P.FLOOR_T)]))
    # longitudinal ribs under the main PCB (between the slots)
    for xk in P.RIB_X_KICAD:
        x = P.rack_x(xk)
        parts.append(box(x - P.RIB_W / 2, T - 0.01, P.FLOOR_T - 0.01, x + P.RIB_W / 2,
                         P.rack_y(P.RIB_END_KICAD), zb))   # stop before the rear strip (THT pins of J7/J8)
    # cross rib at the back edge of the main PCB area
    parts.append(box(P.TRAY_X0, P.rack_y(P.MAIN_H) + 2, P.FLOOR_T - 0.01, P.TRAY_X1,
                     P.rack_y(P.MAIN_H) + 2 + P.RIB_W, zb))
    # bosses for the main PCB
    bosses = [(P.rack_x(x), P.rack_y(y)) for x, y in P.TRAY_HOLES_KICAD]
    bosses += aux_bosses()
    for x, y in bosses:
        parts.append(cyl_z(x, y, P.FLOOR_T - 0.01, P.MAIN_Z0, P.BOSS_D))
    frame = fuse(parts)

    cuts = []
    for sx in (-1, 1):                                    # rack screw holes
        for sz in (-1, 1):
            cuts.append(cyl_y(W / 2 + sx * P.RACK_HOLE_SX / 2, H / 2 + sz * P.RACK_HOLE_SZ / 2,
                              -1, T + 1, P.RACK_HOLE_D))
    zc = (P.LG_Z0 + P.LG_Z1) / 2
    for x in P.LED_X:                                     # light windows
        cuts.append(cyl_y(x, zc, -1, T + 1, P.LED_HOLE))
    jx, jz = rack_x_dcj(), P.MAIN_Z0 + P.PCB_T                 # DC jack cut-out (body + clearance)
    c = P.DCJ_CLR
    cuts.append(box(jx - P.DCJ_W / 2 - c, -1, jz - c, jx + P.DCJ_W / 2 + c, T + 1, jz + P.DCJ_H + c))
    for x, y in bosses:                                   # heat-set insert holes
        cuts.append(cyl_z(x, y, P.MAIN_Z0 - P.INSERT_DEPTH, P.MAIN_Z0 + 1, P.INSERT_D))
    for x, y in bracket_holes():                          # PSU bracket: countersunk M3 from below
        cuts.append(cyl_z(x, y, -1, P.FLOOR_T + 1, 3.4))
        cuts.append(Part.makeCone(3.2, 1.7, 1.5, V(x, y, -0.01), V(0, 0, 1)))
    # small chamfer-free cable-tie slots next to the PSU (2 per side)
    for x in (P.PSU_X0 - 22, P.PSU_X0 + P.PSU_L + 22):
        for y in (P.PSU_Y0 - 20, P.PSU_Y0 - 8):
            cuts.append(box(x - 2, y - 1.5, -1, x + 2, y + 1.5, P.FLOOR_T + 1))
    return frame.cut(fuse(cuts)).removeSplitter()


def aux_bosses():
    """4 bosses (5 mm grid rectangle) at the side walls between the main PCB and the USB hub"""
    return [(P.PANEL_W / 2 + s * P.AUX_BOSS_SPAN_X / 2, y) for s in (-1, 1) for y in P.AUX_BOSS_Y]


# --------------------------------------------------------------- light guide
def light_guide():
    w = P.LG_W
    y_led = P.LED_Y
    ys0, ys1 = y_led - w / 2, y_led + w / 2               # column (above the LED)
    z_bot = P.LED_TOP_Z + P.LG_GAP
    bar_y0, bar_y1 = ys1, ys1 + P.LG_BAR_T
    clip_y = P.rack_y(P.CLIP_Y_KICAD)
    parts = []
    for x in P.LED_X:
        col = box(x - w / 2, ys0, z_bot, x + w / 2, ys1, P.LG_Z1)
        rod = box(x - w / 2, P.LG_Y_FRONT, P.LG_Z0, x + w / 2, ys1, P.LG_Z1)
        nose = cyl_y(x, (P.LG_Z0 + P.LG_Z1) / 2, 0, P.LG_Y_FRONT + 0.01, P.LG_NOSE_D)   # through the panel
        pipe = col.fuse(rod).fuse(nose)
        # 45 deg TIR mirror: remove the back-top corner above the plane through
        # (y=ys1, z=LG_Z0) and (y=ys0, z=LG_Z1)
        wedge = prism_yz(x - w, x + w, [(ys1 + 0.01, P.LG_Z0), (ys1 + 0.01, P.LG_Z1 + 1),
                                        (ys0 - 1, P.LG_Z1 + 1), (ys0, P.LG_Z1)])
        parts.append(pipe.cut(wedge))
    # bridge bar behind the columns (below the mirrors) connecting all pipes + legs
    xs = [P.rack_x(x) for x in P.CLIP_X_KICAD]
    bar_z0, bar_z1 = z_bot, P.LG_Z0
    parts.append(box(min(xs) - P.LG_LEG[0] / 2, bar_y0 - 0.01, bar_z0,
                     max(xs) + P.LG_LEG[0] / 2, bar_y1, bar_z1))
    pcb_bot = P.MAIN_Z0
    lx, ly = P.LG_LEG
    for x in xs:
        assert abs(clip_y - (bar_y0 + bar_y1) / 2) < 0.6, "legs must sit under the bar"
        leg = box(x - lx / 2, clip_y - ly / 2, pcb_bot - 1.2, x + lx / 2, clip_y + ly / 2, bar_z0 + 0.01)
        hook = prism_yz(x - lx / 2, x + lx / 2, [(clip_y + ly / 2 - 0.01, pcb_bot - 1.2),
                                                 (clip_y + ly / 2 + P.LG_HOOK, pcb_bot - 0.6),
                                                 (clip_y + ly / 2 + P.LG_HOOK, pcb_bot - 0.15),
                                                 (clip_y + ly / 2 - 0.01, pcb_bot - 0.15)])
        # split the leg (0.8 mm slot) so the hook can flex
        slit = box(x - 0.4, clip_y - ly / 2 - 1, pcb_bot - 1.3, x + 0.4, clip_y + ly / 2 + 1, pcb_bot + 1.2)
        parts.append(leg.fuse(hook).cut(slit))
    return fuse(parts)


# --------------------------------------------------------------- PSU + bracket
def bracket_holes():
    yc = P.PSU_Y0 + P.PSU_D / 2
    t = P.BRK_WALL_T + P.BRK_CLEAR
    y = yc + P.BRK_TAB_DY          # behind the PSU cable exit (centre of the left face)
    return [(P.PSU_X0 - t - P.BRK_TAB_X / 2, y), (P.PSU_X0 + P.PSU_L + t + P.BRK_TAB_X / 2, y)]


def psu_bracket():
    c, t = P.BRK_CLEAR, P.BRK_WALL_T
    cl = P.BRK_CLEAR_L                     # extra clearance along the long side; screw holes stay put
    x0, x1 = P.PSU_X0 - cl - t, P.PSU_X0 + P.PSU_L + cl + t
    y0, y1 = P.PSU_Y0 - c - t, P.PSU_Y0 + P.PSU_D + c + t
    zf, zp = P.FLOOR_T, P.PSU_Z0
    ztop = zp + P.PSU_H + c
    yc = P.PSU_Y0 + P.PSU_D / 2
    parts = [box(x0, y0, zf, x1, y1, zp)]                                   # base
    parts.append(box(x0, y1 - t, zf, x1, y1, ztop + 1.6))                  # rear wall
    parts.append(box(x0, y1 - t - 2.0, ztop, x1, y1, ztop + 1.6))          # rear lip
    for xa, xb in ((x0, x0 + t), (x1 - t, x1)):                            # end walls
        parts.append(box(xa, y0, zf, xb, y1, zp + 7.0))
    for xa, xb in ((x0, x0 + 8), (x1 - 8, x1)):                            # front snap stops
        parts.append(box(xa, y0, zf, xb, y0 + t, ztop + 1.6))
        parts.append(box(xa, y0, ztop, xb, y0 + t + 1.4, ztop + 1.6))
    for xa, xb in ((x0 - P.BRK_TAB_X, x0 + 0.01), (x1 - 0.01, x1 + P.BRK_TAB_X)):   # screw tabs
        parts.append(box(xa, yc + P.BRK_TAB_DY - 7, zf, xb, y1, zf + P.BRK_TAB_T))
    b = fuse(parts)
    cuts = [box(x0 - 1, yc - 6, zp, x0 + t + 1, yc + 6, zp + 20)]          # cable notch (left end)
    for x, y in bracket_holes():
        cuts.append(cyl_z(x, y, zf - 1, zf + 4.5, P.INSERT_D))             # heat-set insert from below
    return b.cut(fuse(cuts)).removeSplitter()


def rack_x_dcj():
    return P.rack_x(P.DCJ_X_KICAD)


def dcjack_dummy():
    """Envelope of the DC jack J9 (no KiCad 3D model for the PJ-102AH): body + barrel opening."""
    jx, jz = rack_x_dcj(), P.MAIN_Z0 + P.PCB_T
    return box(jx - P.DCJ_W / 2, P.DCJ_FRONT_Y, jz, jx + P.DCJ_W / 2, P.DCJ_FRONT_Y + P.DCJ_L, jz + P.DCJ_H)


def psu_dummy():
    x0, y0, z0 = P.PSU_X0, P.PSU_Y0, P.PSU_Z0
    body = box(x0, y0, z0, x0 + P.PSU_L, y0 + P.PSU_D, z0 + P.PSU_H)
    body = body.makeFillet(1.5, [e for e in body.Edges
                                 if abs(e.BoundBox.XLength - P.PSU_D) < 1e-3 or abs(e.BoundBox.YLength - P.PSU_D) < 1e-3])
    ports = []
    n = P.PSU_PORTS
    for i in range(n):
        x = x0 + P.PSU_L * (i + 0.5) / n
        ports.append(box(x - 4.5, y0 - 0.01, z0 + P.PSU_H / 2 - 1.6, x + 4.5, y0 + 7, z0 + P.PSU_H / 2 + 1.6))
    body = body.cut(fuse(ports))
    cable = Part.makeCylinder(2.0, 40, V(x0 + 0.5, y0 + P.PSU_D / 2, z0 + P.PSU_H / 2), V(-1, 0, 0))
    strain = Part.makeCylinder(3.0, 10, V(x0 + 0.5, y0 + P.PSU_D / 2, z0 + P.PSU_H / 2), V(-1, 0, 0))
    return body.fuse([cable, strain])


# --------------------------------------------------------------- PCBs (KiCad STEP)
def _import_step(doc, path, label):
    """import a STEP with colours into an App::Part and return it"""
    before = set(o.Name for o in doc.Objects)
    if App.GuiUp:
        import ImportGui
        ImportGui.insert(path, doc.Name)
    else:
        import Import
        Import.insert(path, doc.Name)
    new = [o for o in doc.Objects if o.Name not in before]
    tops = [o for o in new if not any(o in p.OutList for p in new if p is not o)]
    part = doc.addObject("App::Part", label)
    for o in tops:
        part.addObject(o)
    return part


def assemble_pcbs(doc):
    """main board + carriers from kicad/export/*.step (see kicad/scripts/export_boards.py)"""
    rot180 = App.Rotation(V(0, 0, 1), 180)
    main_step = os.path.join(STEP_DIR, "main_board.step")
    if not os.path.exists(main_step):
        print("no PCB STEP files in", STEP_DIR)
        return
    grp = doc.addObject("App::DocumentObjectGroup", "PCBs")
    main = _import_step(doc, main_step, "MainBoard")
    main.Placement = App.Placement(V(P.MAIN_X1, P.MAIN_Y0, P.MAIN_Z0), rot180)
    grp.addObject(main)
    masters = {}
    for name in CARRIER_BOARDS:
        path = os.path.join(STEP_DIR, f"{name}.step")
        if os.path.exists(path):
            m = _import_step(doc, path, f"{name}_master")
            m.Visibility = False
            masters[name] = m
            grp.addObject(m)
    zc = P.MAIN_Z0 + P.PCB_T + P.STANDOFF_H
    for n, shown in enumerate(SLOT_BOARDS):          # n = 0 -> slot 1 (left, front view)
        cx = P.SLOT_CX_KICAD[P.N_SLOTS - 1 - n]
        sg = doc.addObject("App::DocumentObjectGroup", f"Slot{n + 1}")
        grp.addObject(sg)
        for name, m in masters.items():
            lnk = doc.addObject("App::Link", f"S{n + 1}_{name}")
            lnk.Label = f"S{n + 1}_{name} ({CARRIER_BOARDS[name]})"
            lnk.LinkedObject = m
            lnk.Placement = App.Placement(V(P.MAIN_X1 - cx + 11.43, P.MAIN_Y0 + 15.0, zc), rot180)
            lnk.Visibility = name == shown
            sg.addObject(lnk)
    # M3 x 11 standoffs (dummy) under every carrier
    for n in range(P.N_SLOTS):
        cx = P.SLOT_CX_KICAD[P.N_SLOTS - 1 - n]
        for hx, hy in ((5.08, 0.5), (17.78, 0.5), (5.08, 62.5), (17.78, 62.5)):   # = CAR_HOLES in place_boards.py
            x = P.MAIN_X1 - (cx - 11.43 + hx)
            y = P.MAIN_Y0 + 15.0 + hy
            hexs = Part.makePolygon([V(x + 3.175 / math.cos(math.pi / 6) * math.cos(a), y +
                                       3.175 / math.cos(math.pi / 6) * math.sin(a), 0)
                                     for a in [i * math.pi / 3 for i in range(7)]])
            so = Part.Face(hexs).extrude(V(0, 0, P.STANDOFF_H))
            so.translate(V(0, 0, P.MAIN_Z0 + P.PCB_T))
            o = doc.addObject("Part::Feature", f"Standoff_S{n + 1}")
            o.Shape = so
            if App.GuiUp:
                o.ViewObject.ShapeColor = COLORS["standoff"]
            grp.addObject(o)


# --------------------------------------------------------------- document
def export(obj, name):
    Part.export([obj], os.path.join(OUT, f"{name}.step"))
    Mesh.Mesh(obj.Shape.tessellate(0.05)).write(os.path.join(OUT, f"{name}.stl"))


def main():
    name = "hil_rack"
    if name in App.listDocuments():
        App.closeDocument(name)
    doc = App.newDocument(name)

    def add(label, shape, color=None, transparency=0):
        o = doc.addObject("Part::Feature", label)
        o.Shape = shape
        if App.GuiUp and color:
            o.ViewObject.ShapeColor = color
            o.ViewObject.Transparency = transparency
        return o

    frame = add("RackFrame", rack_frame(), COLORS["frame"])
    lg = add("LightGuide", light_guide(), COLORS["light_guide"], 50)
    brk = add("PSUBracket", psu_bracket(), COLORS["bracket"])
    psu = add("PSU_dummy", psu_dummy(), COLORS["psu"])
    # DC jack: real model (SparkFun PRT-00119) comes with main_board.step; dcjack_dummy() is only the
    # collision proxy for check_collisions.py
    for o in (frame, lg, brk, psu):
        assert o.Shape.isValid(), o.Label
        print(f"{o.Label}: volume {o.Shape.Volume:.0f} mm3, bbox {o.Shape.BoundBox}")
    for o in (frame, lg, brk):
        export(o, o.Label)

    assemble_pcbs(doc)
    doc.recompute()
    if App.GuiUp:
        import FreeCADGui as Gui
        for o in doc.Objects:          # top-level parts visible (imported STEP children keep their own state)
            if o.Name in ("RackFrame", "LightGuide", "PSUBracket", "PSU_dummy", "DCJack_dummy", "MainBoard") \
                    or o.Name.startswith("Standoff"):
                o.Visibility = True
            elif o.Name.endswith("_master"):
                o.Visibility = False
        for n, shown in enumerate(SLOT_BOARDS):   # exactly one carrier per slot
            for cname in CARRIER_BOARDS:
                lnk = doc.getObject(f"S{n + 1}_{cname}")
                if lnk:
                    lnk.Visibility = cname == shown
        Gui.activeDocument().activeView().viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    doc.saveAs(os.path.join(HERE, f"{name}.FCStd"))
    return doc


if True:  # FreeCADCmd does not set __name__ to "__main__"
    main()
