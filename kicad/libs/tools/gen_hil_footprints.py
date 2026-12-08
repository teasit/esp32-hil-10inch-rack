#!/usr/bin/env python3
"""Generate the project footprints of HIL_Rack.pretty.

* DevKitCarrier_<board>: female sockets for an Espressif DevKit plus, one pitch
  further out, a second set of sockets ("breakout") wired 1:1 to the DevKit pins.
  The breakout pads reuse the DevKit pad numbers, so KiCad puts them on the same
  net automatically; the symbol is the plain Espressif DevKit symbol.
  Silkscreen labels next to each breakout socket name the GPIO.
* LightGuide_ClipSlot: rectangular board cut-out that takes one snap leg of the
  3D-printed light guide (see freecad/).

Footprint origin == DevKit pin 1 (same as the Espressif footprint), so the
DevKit 3D model can be attached unchanged with a Z offset of the socket height.

Usage: gen_hil_footprints.py   (writes ../HIL_Rack.pretty next to this tools/ folder)
"""
import uuid
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "HIL_Rack.pretty"
PITCH = 2.54
ROW_DX = 22.86          # DevKit header row spacing (both S3 and C6 DevKitC-1)
BRK_DX = 2 * PITCH      # breakout row offset from DevKit row (1 free pitch -> jumper housing clears DevKit PCB)
SOCKET_H = 8.5          # female socket height (DevKit model Z offset)
M3D_SOCK = "${KICAD10_3DMODEL_DIR}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x%02d_P2.54mm_Vertical.step"
M3D_DEVKIT = "${KIPRJMOD}/libs/3dmodels/Espressif_DevKits.3dshapes/%s.step"

# Breakout silkscreen labels in pad order. Left row: pads 1..n (top->bottom).
# Right row: pads 2n..n+1 (top->bottom).
BOARDS = {
    "ESP32-S3-DevKitC-1": dict(
        model="ESP32-S3-DevKitC", n=22, outline=(-1.5, -7.01, 24.36, 62.80),
        left="3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V GND".split(),
        right="GND TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND".split(),
    ),
    "ESP32-C6-DevKitC-1": dict(
        model="ESP32-C6-DevKitC-1", n=16, outline=(-1.5, -7.95, 24.36, 50.70),
        left="3V3 RST 4 5 6 7 0 1 8 10 11 2 3 5V GND NC".split(),
        right="GND TX RX 15 23 22 21 20 19 18 9 GND 13 12 GND NC".split(),
    ),
}


def u():
    return str(uuid.uuid4())


def line(x1, y1, x2, y2, layer, w=0.12):
    return (f'\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f})\n'
            f'\t\t(stroke (width {w}) (type solid)) (layer "{layer}") (uuid "{u()}"))\n')


def rect(x1, y1, x2, y2, layer, w=0.12):
    return (f'\t(fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f})\n'
            f'\t\t(stroke (width {w}) (type solid)) (fill no) (layer "{layer}") (uuid "{u()}"))\n')


def text(kind, txt, x, y, layer, size=1.0, thick=0.15, justify=None, hide=False):
    j = f" (justify {justify})" if justify else ""
    h = " (hide yes)" if hide else ""
    head = f'\t(property "{kind}" "{txt}"' if kind in ("Reference", "Value") else f'\t(fp_text user "{txt}"'
    return (f'{head} (at {x:.3f} {y:.3f} 0) (layer "{layer}"){h} (uuid "{u()}")\n'
            f'\t\t(effects (font (size {size} {size}) (thickness {thick})){j}))\n')


def pad(num, x, y):
    shape = "rect" if num == "1" else "oval"
    return (f'\t(pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size 1.7 1.7) (drill 1.0)\n'
            f'\t\t(layers "*.Cu" "*.Mask") (remove_unused_layers no) (uuid "{u()}"))\n')


def model(path, x=0.0, y=0.0, z=0.0):
    # KiCad 3D offset Y axis points up (opposite to footprint Y)
    return (f'\t(model "{path}"\n\t\t(offset (xyz {x:.3f} {-y:.3f} {z:.3f}))\n'
            f'\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz 0 0 0)))\n')


def carrier(name, b):
    n = b["n"]
    ylast = (n - 1) * PITCH
    xl, xr = -BRK_DX, ROW_DX + BRK_DX
    s = (f'(footprint "DevKitCarrier_{name}"\n\t(version 20260206)\n\t(generator "gen_hil_footprints")\n'
         f'\t(layer "F.Cu")\n'
         f'\t(descr "Female sockets for {name} (2x1x{n}, rows {ROW_DX} mm) plus 1:1 breakout sockets '
         f'{BRK_DX} mm further out. Duplicate pad numbers = same net.")\n'
         f'\t(tags "ESP32 DevKit socket breakout HIL")\n'
         f'\t(duplicate_pad_numbers_are_jumpers no)\n'
         f'\t(attr through_hole)\n')
    s += text("Reference", "REF**", ROW_DX / 2, ylast + 3.5, "F.SilkS")
    s += text("Value", f"DevKitCarrier_{name}", ROW_DX / 2, ylast / 2, "F.Fab", size=0.8, thick=0.12)
    # pads: DevKit rows and breakout rows share numbers
    for i in range(n):
        y = i * PITCH
        left, right = str(i + 1), str(2 * n - i)
        s += pad(left, 0, y) + pad(left, xl, y)
        s += pad(right, ROW_DX, y) + pad(right, xr, y)
        s += text("user", b["left"][i], xl - 1.15, y, "F.SilkS", size=0.8, thick=0.13, justify="right")
        s += text("user", b["right"][i], xr + 1.15, y, "F.SilkS", size=0.8, thick=0.13, justify="left")
    # socket body outlines (silk) and courtyard
    for x in (xl, 0, ROW_DX, xr):
        s += rect(x - 1.33, -1.33, x + 1.33, ylast + 1.33, "F.SilkS")
    s += line(xl - 1.6, -1.6, xl - 0.6, -1.6, "F.SilkS")  # pin-1 marks
    s += line(-1.6, -1.6, -0.6, -1.6, "F.SilkS")
    s += text("user", "DevKit", ROW_DX / 2, -2.6, "F.SilkS", size=0.8, thick=0.13)
    s += text("user", "breakout", xl, -2.6, "F.SilkS", size=0.7, thick=0.12)
    s += text("user", "breakout", xr, -2.6, "F.SilkS", size=0.7, thick=0.12)
    s += text("user", "ANT ^", ROW_DX / 2, -4.2, "F.SilkS", size=0.8, thick=0.13)
    x1, y1, x2, y2 = b["outline"]
    s += rect(x1, y1, x2, y2, "F.Fab", 0.1)                       # DevKit PCB outline
    s += rect(xl - 1.8, -1.8, xr + 1.8, ylast + 1.8, "F.CrtYd", 0.05)
    s += text("user", "${REFERENCE}", ROW_DX / 2, ylast / 2 + 2, "F.Fab", size=1.0)
    for x in (xl, 0, ROW_DX, xr):
        s += model(M3D_SOCK % n, x, 0)
    s += model(M3D_DEVKIT % b["model"], 0, 0, SOCKET_H)
    s += ")\n"
    return s


def clip_slot():
    w, h = 4.4, 2.4  # slot for a 4.0 x 2.0 mm snap leg
    s = ('(footprint "LightGuide_ClipSlot"\n\t(version 20260206)\n\t(generator "gen_hil_footprints")\n'
         '\t(layer "F.Cu")\n\t(descr "Board cut-out for one snap leg of the 3D printed LED light guide (leg 4.0 x 2.0 mm)")\n'
         '\t(tags "light guide slot cutout")\n\t(attr board_only exclude_from_pos_files exclude_from_bom)\n')
    s += text("Reference", "REF**", 0, -2.5, "F.Fab", size=0.8, thick=0.12, hide=True)
    s += text("Value", "LightGuide_ClipSlot", 0, 2.5, "F.Fab", size=0.8, thick=0.12, hide=True)
    s += rect(-w / 2, -h / 2, w / 2, h / 2, "Edge.Cuts", 0.05)
    s += rect(-w / 2 - 0.5, -h / 2 - 0.5, w / 2 + 0.5, h / 2 + 0.5, "F.CrtYd", 0.05)
    s += rect(-w / 2 - 0.3, -h / 2 - 0.3, w / 2 + 0.3, h / 2 + 0.3, "F.SilkS", 0.12)
    k = 0.8  # keep tracks/vias/pours away from the cut-out (the autorouter does not see footprint Edge.Cuts)
    s += (f'\t(zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") (uuid "{u()}") (name "LG_keepout")\n'
          f'\t\t(hatch edge 0.5) (connect_pads (clearance 0))\n\t\t(min_thickness 0.25)\n'
          f'\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))\n'
          f'\t\t(fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
          f'\t\t(polygon (pts (xy {-w/2-k} {-h/2-k}) (xy {w/2+k} {-h/2-k}) (xy {w/2+k} {h/2+k}) (xy {-w/2-k} {h/2+k}))))\n')
    s += ")\n"
    return s


def main():
    OUT.mkdir(exist_ok=True)
    for name, b in BOARDS.items():
        assert len(b["left"]) == len(b["right"]) == b["n"], name
        (OUT / f"DevKitCarrier_{name}.kicad_mod").write_text(carrier(name, b))
    (OUT / "LightGuide_ClipSlot.kicad_mod").write_text(clip_slot())
    print("written to", OUT)


if __name__ == "__main__":
    main()
