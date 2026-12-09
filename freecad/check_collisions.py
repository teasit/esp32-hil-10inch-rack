"""Headless interference check of the HIL rack assembly.

Checks every printed/mechanical part (RackFrame, LightGuide, PSUBracket, PSU dummy,
standoffs) against every solid of the placed PCB STEP models, with a per-solid
bounding-box prefilter. PCB-vs-PCB contacts (header pins in sockets) are intended
and not checked.

Run: flatpak run --command=FreeCADCmd org.freecad.FreeCAD check_collisions.py
"""
import math
import os
import sys

import FreeCAD as App
import Part

# FreeCADCmd sets no __file__: fall back to sys.argv (the script path given on the command line)
HERE = os.path.dirname(os.path.abspath(globals().get("__file__") or
                                       next(a for a in sys.argv if a.endswith("check_collisions.py"))))
sys.path.insert(0, HERE)
import hil_params as P  # noqa: E402

ns = {"__file__": os.path.join(HERE, "hil_rack.py"), "__name__": "lib"}
src = open(os.path.join(HERE, "hil_rack.py")).read().replace("if True:  # FreeCADCmd", "if False:  # FreeCADCmd")
exec(src, ns)

V = App.Vector
STEP = os.path.join(HERE, "..", "kicad", "export")
rot = App.Rotation(V(0, 0, 1), 180)


def placed(path, base):
    s = Part.read(path)
    s.Placement = App.Placement(base, rot)
    return [x for x in s.Solids]


pcb = {"main": placed(os.path.join(STEP, "main_board.step"), V(P.MAIN_X1, P.MAIN_Y0, P.MAIN_Z0))}
zc = P.MAIN_Z0 + P.PCB_T + P.STANDOFF_H
# every carrier type in every slot (the assembly shows one per slot, all must fit)
for name in ns["CARRIER_BOARDS"]:
    shape = Part.read(os.path.join(STEP, f"{name}.step"))
    for n in range(P.N_SLOTS):
        cx = P.SLOT_CX_KICAD[P.N_SLOTS - 1 - n]
        sh = shape.copy()
        sh.Placement = App.Placement(V(P.MAIN_X1 - cx + 11.43, P.MAIN_Y0 + 15.0, zc), rot)
        pcb[f"slot{n + 1}_{name}"] = list(sh.Solids)

mech = {"RackFrame": ns["rack_frame"](), "LightGuide": ns["light_guide"](),
        "PSUBracket": ns["psu_bracket"](), "PSU_dummy": ns["psu_dummy"]()}
# the DC jack is checked as its real model (SparkFun PRT-00119 STEP inside main_board.step)
# standoffs as cylinders (hex across corners)
so = []
for n in range(P.N_SLOTS):
    cx = P.SLOT_CX_KICAD[P.N_SLOTS - 1 - n]
    for hx, hy in ((5.08, 0.5), (17.78, 0.5), (5.08, 62.5), (17.78, 62.5)):   # CAR_HOLES in place_boards.py
        x = P.MAIN_X1 - (cx - 11.43 + hx)
        y = P.MAIN_Y0 + 15.0 + hy
        so.append(Part.makeCylinder(3.175 / math.cos(math.pi / 6), P.STANDOFF_H - 0.02,
                                    V(x, y, P.MAIN_Z0 + P.PCB_T + 0.01)))
mech["Standoffs"] = Part.makeCompound(so)

hits = []
for mname, m in mech.items():
    mb = m.BoundBox
    for pname, solids in pcb.items():
        for i, s in enumerate(solids):
            if not mb.intersect(s.BoundBox):
                continue
            try:
                c = m.common(s)
            except Exception as e:  # noqa
                hits.append((mname, pname, i, "error", str(e)[:50]))
                continue
            if c.Volume > 0.01:
                hits.append((mname, pname, i, round(c.Volume, 2), c.BoundBox))
# printed parts among themselves
names = list(mech)
for i, a in enumerate(names):
    for b in names[i + 1:]:
        c = mech[a].common(mech[b])
        if c.Volume > 0.01:
            hits.append((a, b, "-", round(c.Volume, 2), c.BoundBox))
# height: everything must stay inside the 1U envelope (rack unit = panel height + 0.8 mm)
unit_h = P.PANEL_H + 0.8
for pname, solids in pcb.items():
    if not pname.startswith(("main", "slot1_")):
        continue      # same height in every slot
    ztop = max(x.BoundBox.ZMax for x in solids)
    flag = "OK" if ztop <= unit_h else "TOO HIGH"
    print(f"height {pname.replace('slot1_', '')}: top Z {ztop:.2f} mm (1U limit {unit_h:.2f}) {flag}")
print("COLLISIONS:", len(hits))
for h in hits:
    print("  ", h)
