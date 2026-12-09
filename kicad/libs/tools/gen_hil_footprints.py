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
BRK_DX = 2 * PITCH      # breakout row offset from DevKit row (1 free pitch -> jumper housing clears DevKit PCB)
LABEL_SIZE = 1.0        # breakout GPIO labels (mm text height)
LABEL_DX = 2.0          # label distance from the pad centre: clears the socket body (+-1.27) and its silk
SOCKET_H = 8.5          # female socket height (DevKit model Z offset)
M3D_SOCK = "${KICAD10_3DMODEL_DIR}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x%02d_P2.54mm_Vertical.step"
M3D_DEVKIT = "${KIPRJMOD}/libs/3dmodels/Espressif_DevKits.3dshapes/%s.step"
M3D_HEADER = "${KICAD10_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x%02d_P2.54mm_Vertical.step"
HDR_H = 2.5             # plastic of the male header soldered to the DevKit (DevKit PCB bottom = SOCKET_H + HDR_H)

# Footprint origin = carrier frame origin (same for every carrier, so all carriers
# share outline, mounting holes and board-to-board header). The DevKit is placed
# with its pin 1 at (dx, dy): rows centred on x = 11.43, antenna towards -y.
#   row  = header row spacing, n = pins per row
#   outline = DevKit PCB outline relative to its pin 1 (F.Fab only)
#   left/right = breakout silkscreen labels top->bottom (left row = pads 1..n,
#                right row = pads 2n..n+1, Espressif numbering)
#   rot180 = board sits turned by 180 deg (pin 1 is NOT at the antenna end, e.g. Raspberry Pi Pico):
#                left row = pads n+1..2n, right row = pads n..1 (top->bottom), see pad_numbers()
#   step = (path, x, y, z, rot_z) instead of the Espressif_DevKits model: vendor model, offset
#          relative to (dx, dy) / socket top, plus male header models (the vendor model has none)
# Sources: Espressif user guides / dimension drawings (docs.espressif.com, esp-dev-kits),
# Raspberry Pi Pico 2 W datasheet for the Pico.
BOARDS = {
    "ESP32-S3-DevKitC-1": dict(
        model="ESP32-S3-DevKitC", n=22, row=22.86, outline=(-1.5, -7.01, 24.36, 62.80),
        left="3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V GND".split(),
        right="GND TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND".split(),
    ),
    "ESP32-C6-DevKitC-1": dict(
        model="ESP32-C6-DevKitC-1", n=16, row=22.86, outline=(-1.5, -7.95, 24.36, 50.70),
        left="3V3 RST 4 5 6 7 0 1 8 10 11 2 3 5V GND NC".split(),
        right="GND TX RX 15 23 22 21 20 19 18 9 GND 13 12 GND NC".split(),
    ),
    # also fits ESP8684-DevKitM-1 (same header layout; only right pin 14 differs: GPIO19 vs GND)
    "ESP32-C3-DevKitM-1": dict(
        model="ESP32-C3-DevKitM-1", n=15, row=22.86, outline=(-1.27, -2.06, 24.13, 36.85),
        left="GND 3V3 3V3 2 3 GND RST GND 0 1 10 GND 5V 5V GND".split(),
        right="GND TX RX GND 9 8 GND 7 6 5 4 GND 18 19/G GND".split(),
    ),
    "ESP32-DevKitC": dict(
        model="ESP32-DevKitC", n=19, row=25.4, dx=-1.27, outline=(-1.25, -6.6, 26.65, 47.8),
        left="3V3 EN VP VN 34 35 32 33 25 26 27 14 12 GND 13 D2 D3 CMD 5V".split(),
        right="GND 23 22 TX RX 21 GND 19 18 5 17 16 4 0 2 15 D1 D0 CLK".split(),
    ),
    # 0.7" rows; moved 2 pitches back so the M3 screw heads clear the sockets
    "ESP32-PICO-DevKitM-2": dict(
        model="ESP32-PICO-DevKitM-2", n=18, row=17.78, dx=2.54, dy=5.08, outline=(-1.27, -1.7, 19.05, 45.3),
        left="GND VP VN 25 26 32 33 27 14 12 13 15 2 4 0 3V3 GND 5V".split(),
        right="20 21 22 19 8 7 5 NC NC RX TX 35 34 38 37 EN GND 3V3".split(),
    ),
    "ESP32-H2-DevKitM-1": dict(
        model="ESP32-H2-DevKitM-1", n=15, row=22.86, outline=(-1.27, -1.575, 24.13, 46.685),
        left="3V3 RST 0 1 2 3 13 14 4 5 NC VBAT GND 5V GND".split(),
        right="GND TX RX 10 11 25 12 8 22 GND 9 GND 27 26 GND".split(),
    ),
    "ESP8684-DevKitC-02": dict(
        model="ESP8684-DevKitC-02", n=15, row=22.86, outline=(-1.27, -2.06, 24.13, 36.85),
        left="GND 3V3 3V3 RST GND 4 5 6 7 GND 8 9 5V 5V GND".split(),
        right="GND 0 1 2 3 GND 10 GND RX TX GND 18 NC GND GND".split(),
    ),
    # Raspberry Pi Pico 2 W (also Pico 2 / Pico W / Pico: same pinout and outline). Pin 1 is at the USB end,
    # the antenna at the pin 20/21 end -> turned by 180 deg so the antenna faces the front panel like
    # the ESP antennas. Same 0.7" rows and position as the ESP32-PICO carrier (M3 heads clear the sockets).
    # Top-left pad in the carrier = Pico pin 21; board corner 1.61 / 1.37 mm from it.
    # 3D: official Raspberry Pi Pico 2 model (MIT, no RM2 can), centred, USB towards +y -> turned 180 deg.
    "RPi-Pico-2-W": dict(
        n=20, row=17.78, dx=2.54, dy=5.08, rot180=True, outline=(-1.61, -1.37, 19.39, 49.63),
        step=("${KIPRJMOD}/libs/3dmodels/RaspberryPi.3dshapes/rpi_pico2.step", 8.89, 24.13, HDR_H, 180),
        left="16 17 GND 18 19 20 21 GND 22 RUN 26 27 AGND 28 VREF 3V3 3V3EN GND VSYS VBUS".split(),
        right="15 14 GND 13 12 11 10 GND 9 8 7 6 GND 5 4 3 2 GND 1 0".split(),
    ),
}


def pad_numbers(b):
    """pad numbers of the left / right DevKit row, top -> bottom (carrier frame)"""
    n = b["n"]
    if b.get("rot180"):
        return [str(n + 1 + i) for i in range(n)], [str(n - i) for i in range(n)]
    return [str(i + 1) for i in range(n)], [str(2 * n - i) for i in range(n)]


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


def model(path, x=0.0, y=0.0, z=0.0, rx=0, rz=0):
    # KiCad 3D offset Y axis points up (opposite to footprint Y)
    return (f'\t(model "{path}"\n\t\t(offset (xyz {x:.3f} {-y:.3f} {z:.3f}))\n'
            f'\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz {rx} 0 {rz})))\n')


def carrier(name, b):
    n, rdx = b["n"], b["row"]
    dx, dy = b.get("dx", 0.0), b.get("dy", 0.0)
    ls = b.get("label", LABEL_SIZE)
    ylast = dy + (n - 1) * PITCH
    xa, xb = dx, dx + rdx                 # DevKit rows
    xl, xr = xa - BRK_DX, xb + BRK_DX     # breakout rows
    cx = dx + rdx / 2
    s = (f'(footprint "DevKitCarrier_{name}"\n\t(version 20260206)\n\t(generator "gen_hil_footprints")\n'
         f'\t(layer "F.Cu")\n'
         f'\t(descr "Female sockets for {name} (2x1x{n}, rows {rdx} mm) plus 1:1 breakout sockets '
         f'{BRK_DX} mm further out. Duplicate pad numbers = same net. Origin = HIL carrier frame, '
         f'DevKit pin 1 at ({dx}, {dy}).")\n'
         f'\t(tags "ESP32 DevKit socket breakout HIL")\n'
         f'\t(duplicate_pad_numbers_are_jumpers no)\n'
         f'\t(attr through_hole)\n')
    s += text("Reference", "REF**", cx, ylast + 3.5, "F.SilkS")
    s += text("Value", f"DevKitCarrier_{name}", cx, (dy + ylast) / 2, "F.Fab", size=0.8, thick=0.12)
    # pads: DevKit rows and breakout rows share numbers
    lnum, rnum = pad_numbers(b)
    for i in range(n):
        y = dy + i * PITCH
        left, right = lnum[i], rnum[i]
        s += pad(left, xa, y) + pad(left, xl, y)
        s += pad(right, xb, y) + pad(right, xr, y)
        s += text("user", b["left"][i], xl - LABEL_DX, y, "F.SilkS", size=ls, thick=0.15, justify="right")
        s += text("user", b["right"][i], xr + LABEL_DX, y, "F.SilkS", size=ls, thick=0.15, justify="left")
    # socket body outlines (silk) and courtyard
    for x in (xl, xa, xb, xr):
        s += rect(x - 1.33, dy - 1.33, x + 1.33, ylast + 1.33, "F.SilkS")
    if b.get("rot180"):     # pin-1 marks (pin 1 bottom right)
        s += line(xb + 0.6, ylast + 1.6, xb + 1.6, ylast + 1.6, "F.SilkS")
        s += line(xr + 0.6, ylast + 1.6, xr + 1.6, ylast + 1.6, "F.SilkS")
    else:
        s += line(xl - 1.6, dy - 1.6, xl - 0.6, dy - 1.6, "F.SilkS")
        s += line(xa - 1.6, dy - 1.6, xa - 0.6, dy - 1.6, "F.SilkS")
    # (no texts above pin 1: that is the board edge for most carriers)
    x1, y1, x2, y2 = b["outline"]
    s += rect(dx + x1, dy + y1, dx + x2, dy + y2, "F.Fab", 0.1)    # DevKit PCB outline
    s += rect(xl - 1.8, dy - 1.8, xr + 1.8, ylast + 1.8, "F.CrtYd", 0.05)
    s += text("user", "${REFERENCE}", cx, (dy + ylast) / 2 + 2, "F.Fab", size=1.0)
    for x in (xl, xa, xb, xr):
        s += model(M3D_SOCK % n, x, dy)
    if "step" in b:
        path, mx, my, mz, mrot = b["step"]
        s += model(path, dx + mx, dy + my, SOCKET_H + mz, rz=mrot)
        for x in (xa, xb):  # male headers under the DevKit, turned over: plastic on the socket, long pins down
            s += model(M3D_HEADER % n, x, ylast, SOCKET_H + HDR_H, rx=180)
    else:
        s += model(M3D_DEVKIT % b["model"], dx, dy, SOCKET_H)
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
