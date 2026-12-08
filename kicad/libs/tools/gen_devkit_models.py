#!/usr/bin/env python3
"""Generate simplified mechanical STEP models for the Espressif DevKit footprints.

Espressif's KiCad library ships footprints/symbols for DevKits but no 3D models.
This script derives the geometry from each footprint (pin rows, board outline and
module/antenna outline on the silkscreen) and builds an envelope model:

  * DevKit PCB (1.6 mm) with the RF module (PCB + shield can, antenna area bare)
  * 2.54 mm male pin headers (plastic spacer + pins) on the bottom side
  * USB connector block(s) at the end opposite the antenna

Model origin == footprint origin (pin 1). The DevKit is modelled as plugged
straight into the carrier PCB (header spacer resting on the carrier top surface).
If you mount it in female sockets, add the socket height as Z offset in the
footprint's 3D model settings (typ. 8.5 mm).

Requires CadQuery:  pip install cadquery
Usage: gen_devkit_models.py <footprints.pretty> <out.3dshapes>
"""
import re, sys, json
from pathlib import Path
import cadquery as cq

# Module length (mm) along the board axis per footprint; width comes from silkscreen.
MODULE = {
    "ESP32-C3-DevKitC-02": dict(len=20.0, h=3.2, ant=6.5),   # ESP32-C3-WROOM-02 18x20
    "ESP32-C3-DevKitM-1":  dict(len=16.6, h=2.5, ant=6.0),   # ESP32-C3-MINI-1 13.2x16.6
    "ESP32-C5-DevKitC-1":  dict(len=25.5, h=3.2, ant=6.5),   # ESP32-C5-WROOM-1 18x25.5
    "ESP32-C6-DevKitC-1":  dict(len=25.5, h=3.2, ant=6.5),   # ESP32-C6-WROOM-1 18x25.5
    "ESP32-C6-DevKitM-1":  dict(len=16.6, h=2.5, ant=6.0),   # ESP32-C6-MINI-1 13.2x16.6
    "ESP32-DevKitC":       dict(len=25.5, h=3.1, ant=6.5),   # ESP32-WROOM-32E 18x25.5
    "ESP32-DevKitM-1":     dict(len=16.6, h=2.5, ant=6.0),   # ESP32-MINI-1 13.2x16.6
    "ESP32-S2-DevKitC-1":  dict(len=25.5, h=3.1, ant=6.5),   # ESP32-S2-SOLO 18x25.5
    "ESP32-S2-DevKitM":    dict(len=20.5, h=2.5, ant=6.0),   # ESP32-S2-MINI-1 15.4x20.5
    "ESP32-S3-DevKitC":    dict(len=25.5, h=3.1, ant=6.5),   # ESP32-S3-WROOM-1 18x25.5
}
# Fallback USB count for footprints that do not draw the connectors on silkscreen
USB_COUNT = {"ESP32-S2-DevKitC-1": 2, "ESP32-S3-DevKitC": 2}

PCB_T, HDR_SPACER, PIN_UP, PIN_DOWN, PIN_W = 1.6, 2.5, 0.5, 3.0, 0.64

def sexp(text):
    tok = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', text)
    stack = [[]]
    for t in tok:
        if t == "(": stack.append([])
        elif t == ")": n = stack.pop(); stack[-1].append(n)
        else: stack[-1].append(t.strip('"') if t.startswith('"') else t)
    return stack[0][0]

def find(node, key):
    return next((c for c in node[1:] if isinstance(c, list) and c and c[0] == key), None)

def geometry(path):
    fp = sexp(path.read_text())
    pads, segs, rects = [], [], []
    for c in fp[1:]:
        if not isinstance(c, list): continue
        if c[0] == "pad":
            at = find(c, "at"); pads.append((float(at[1]), float(at[2])))
        elif c[0] in ("fp_line", "fp_rect") and find(c, "layer")[1] in ("F.SilkS", "F.Silkscreen"):
            s, e = find(c, "start"), find(c, "end")
            x0, y0, x1, y1 = float(s[1]), float(s[2]), float(e[1]), float(e[2])
            if c[0] == "fp_line":
                segs.append((x0, y0, x1, y1))
            else:
                rects.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    # board outline = the silkscreen rectangle around the pin rows
    rows_h = max(p[1] for p in pads) - min(p[1] for p in pads)
    big = [r for r in rects if r[3] - r[1] > rows_h]
    if big:
        board = big[0]
        rects.remove(board)
    else:
        vert = [s for s in segs if abs(s[0] - s[2]) < 0.1 and abs(s[1] - s[3]) > rows_h]
        xs = [s[0] for s in vert]; ys = [v for s in vert for v in (s[1], s[3])]
        board = (min(xs), min(ys), max(xs), max(ys))
    bx0, by0, bx1, by1 = board
    # antenna keep-out box drawn above the board edge -> module width / top
    above = [r for r in rects if r[3] <= by0 + 0.2]
    above += [(min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3]))
              for s in segs if max(s[1], s[3]) <= by0 + 0.2 and min(s[1], s[3]) < by0 - 1]
    if above:
        module = (min(r[0] for r in above), min(r[1] for r in above), max(r[2] for r in above))
    else:
        c = (bx0 + bx1) / 2; module = (c - 9, by0, c + 9)
    # USB connectors drawn as rectangles crossing the far board edge
    usb = [r for r in rects if r[1] < by1 < r[3]]
    return dict(pads=pads, board=board, module=module, usb=usb)

def box(x0, y0, x1, y1, z0, z1):
    # footprint coords are Y-down, 3D model coords are Y-up
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, -y1, z0))

def build(name, g):
    m = MODULE[name]
    bx0, by0, bx1, by1 = g["board"]; mx0, my0, mx1 = g["module"]
    zb = HDR_SPACER; zt = zb + PCB_T
    a = cq.Assembly(name=name)
    a.add(box(bx0, by0, bx1, by1, zb, zt), name="pcb", color=cq.Color(0.05, 0.05, 0.05))
    mod_pcb = 0.8
    a.add(box(mx0, my0, mx1, my0 + m["len"], zt, zt + mod_pcb), name="module_pcb",
          color=cq.Color(0.1, 0.35, 0.15))
    a.add(box(mx0 + 0.5, my0 + m["ant"], mx1 - 0.5, my0 + m["len"] - 0.4, zt + mod_pcb, zt + m["h"]),
          name="module_shield", color=cq.Color(0.75, 0.75, 0.78))
    # headers: one spacer per pin column, pins through
    for col in sorted({round(p[0], 2) for p in g["pads"]}):
        ys = [p[1] for p in g["pads"] if abs(p[0] - col) < 0.05]
        a.add(box(col - 1.27, min(ys) - 1.27, col + 1.27, max(ys) + 1.27, 0, HDR_SPACER),
              name=f"hdr_{col}", color=cq.Color(0.1, 0.1, 0.1))
    pins = None
    for x, y in g["pads"]:
        p = box(x - PIN_W / 2, y - PIN_W / 2, x + PIN_W / 2, y + PIN_W / 2, -PIN_DOWN, zt + PIN_UP)
        pins = p if pins is None else pins.union(p)
    a.add(pins, name="pins", color=cq.Color(0.85, 0.7, 0.3))
    # USB connector(s): from footprint silkscreen if drawn, else 9 x 7.4 envelope(s)
    #   overhanging the far board edge by 0.8 mm
    usb = list(g["usb"])
    if not usb:
        n = USB_COUNT.get(name, 1); cx = (bx0 + bx1) / 2
        usb = [(c - 4.5, by1 - 6.6, c + 4.5, by1 + 0.8)
               for c in ([cx] if n == 1 else [cx - 6.5, cx + 6.5])]
    for i, (x0, y0, x1, y1) in enumerate(usb):
        a.add(box(x0, y0, x1, y1, zt, zt + 3.2), name=f"usb{i}", color=cq.Color(0.8, 0.8, 0.82))
    return a

def main(src, dst):
    dst = Path(dst); dst.mkdir(parents=True, exist_ok=True)
    report = {}
    for name in MODULE:
        g = geometry(Path(src) / f"{name}.kicad_mod")
        build(name, g).save(str(dst / f"{name}.step"))
        report[name] = {k: g[k] for k in ("board", "module", "usb")}
    for k, v in report.items(): print(k, json.dumps(v))

if __name__ == "__main__":
    main(*sys.argv[1:3])
