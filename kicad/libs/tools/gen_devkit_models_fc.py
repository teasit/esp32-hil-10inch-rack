"""Envelope STEP models for DevKits without a footprint in Espressif's KiCad library.

Same modelling rules as gen_devkit_models.py (CadQuery version, used for the Espressif
footprints): origin = DevKit pin 1, PCB 1.6 mm on a 2.5 mm header spacer, RF module
(module PCB + shield, antenna area bare), USB connector blocks, 2.54 mm male headers.
Dimensions from the Espressif user guides / dimension drawings (esp-dev-kits docs).

Run inside the FreeCAD GUI (colours are only written by ImportGui), e.g. via the
macro console: exec(open(".../gen_devkit_models_fc.py").read(), {"__file__": ".../gen_devkit_models_fc.py"})
Headless (FreeCADCmd) works too, but the STEP files then have no colours.
Writes ../3dmodels/Espressif_DevKits.3dshapes/<board>.step
"""
import os

import FreeCAD as App
import Import
import Part

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "3dmodels", "Espressif_DevKits.3dshapes")
PCB_T, HDR, PIN_UP, PIN_DOWN, PIN_W, P = 1.6, 2.5, 0.5, 3.0, 0.64, 2.54

# footprint coordinates (mm, y down, pin 1 = origin). board = PCB outline,
# module = (x centre, y top incl. overhang, width, length, height, antenna length)
# usb = [(x centre, width, depth, height)] at the far (+y) board edge, 0.8 mm overhang
BOARDS = {
    "ESP32-PICO-DevKitM-2": dict(n=18, row=17.78, board=(-1.27, -1.7, 19.05, 45.3),
                                 module=(8.89, -7.5, 13.2, 16.6, 2.4, 6.0), usb=[(8.89, 7.8, 5.6, 2.9)]),
    "ESP32-H2-DevKitM-1": dict(n=15, row=22.86, board=(-1.27, -1.575, 24.13, 46.685),
                               module=(11.43, -6.975, 13.2, 16.6, 2.4, 6.0),
                               usb=[(5.9, 9.0, 7.4, 3.2), (17.9, 9.0, 7.4, 3.2)]),
    "ESP8684-DevKitC-02": dict(n=15, row=22.86, board=(-1.27, -2.06, 24.13, 36.85),
                               module=(11.43, -7.76, 18.0, 20.0, 3.2, 6.5), usb=[(11.43, 7.8, 5.6, 2.9)]),
}
COL = {"pcb": (0.05, 0.05, 0.05), "module_pcb": (0.1, 0.35, 0.15), "shield": (0.75, 0.75, 0.78),
       "hdr": (0.1, 0.1, 0.1), "pins": (0.85, 0.7, 0.3), "usb": (0.8, 0.8, 0.82)}


def box(x0, y0, x1, y1, z0, z1):
    # footprint y down -> model y up
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, -y1, z0))


def build(doc, name, b):
    parts = {k: [] for k in COL}
    bx0, by0, bx1, by1 = b["board"]
    zb, zt = HDR, HDR + PCB_T
    parts["pcb"].append(box(bx0, by0, bx1, by1, zb, zt))
    mx, my, mw, ml, mh, ant = b["module"]
    parts["module_pcb"].append(box(mx - mw / 2, my, mx + mw / 2, my + ml, zt, zt + 0.8))
    parts["shield"].append(box(mx - mw / 2 + 0.5, my + ant, mx + mw / 2 - 0.5, my + ml - 0.4, zt + 0.8, zt + mh))
    ylast = (b["n"] - 1) * P
    for x in (0.0, b["row"]):
        parts["hdr"].append(box(x - 1.27, -1.27, x + 1.27, ylast + 1.27, 0, HDR))
        for i in range(b["n"]):
            y = i * P
            parts["pins"].append(box(x - PIN_W / 2, y - PIN_W / 2, x + PIN_W / 2, y + PIN_W / 2, -PIN_DOWN, zt + PIN_UP))
    for cx, w, d, h in b["usb"]:
        parts["usb"].append(box(cx - w / 2, by1 + 0.8 - d, cx + w / 2, by1 + 0.8, zt, zt + h))
    objs = []
    for k, shapes in parts.items():
        o = doc.addObject("Part::Feature", f"{name}_{k}".replace("-", "_"))
        o.Shape = Part.makeCompound(shapes)
        if App.GuiUp:
            o.ViewObject.ShapeColor = COL[k]
        objs.append(o)
    return objs


doc = App.newDocument("devkits")
for name, b in BOARDS.items():
    objs = build(doc, name, b)
    path = os.path.normpath(os.path.join(OUT, f"{name}.step"))
    if App.GuiUp:
        import ImportGui
        ImportGui.export(objs, path)
    else:
        Import.export(objs, path)
    print("written", path)
App.closeDocument(doc.Name)
