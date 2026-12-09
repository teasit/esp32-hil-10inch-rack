#!/usr/bin/env python3
"""Generate the DevKit symbols missing from Espressif's library and the carrier sheets.

* libs/HIL_DevKits.kicad_sym: symbols for the DevKits that Espressif's KiCad library
  does not cover. Pin numbers follow the Espressif footprint convention: left header
  pads 1..n from the antenna end, right header pads 2n..n+1 from the antenna end.
  Pin names/order come from the breakout labels in libs/tools/gen_hil_footprints.py.
* carrier_<key>.kicad_sch for every carrier in carriers.py that has no sheet yet
  (the S3/C6 sheets were drawn with the MCP and are left alone), and the matching
  sheet blocks in the root schematic.

Each sheet: DevKit symbol (footprint HIL_Rack:DevKitCarrier_*), every pin on a short
wire with a local label (net = GPIO name, +5V, +3V3, GND, EN), the B2B header J<n>01
(1x06: +5V, GND, HB, AUX, EN, BOOT) and PWR_FLAGs. HB/AUX replace the GPIO label of the
chosen pins; pin 6 carries the label of the DevKit's boot strapping GPIO (carriers.py boot_gpio).

KiCad must have the schematics closed. Re-running only adds what is missing;
--force rewrites every carrier sheet (keeps sheet UUIDs and page numbers).
Usage: python3 scripts/gen_carrier_sheets.py [--force]
"""
import importlib.util
import re
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
from carriers import CARRIERS  # noqa: E402
from export_boards import top_nodes  # noqa: E402
from schgen import load_symbol  # noqa: E402

spec = importlib.util.spec_from_file_location("fpgen", HERE / "libs/tools/gen_hil_footprints.py")
fpgen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fpgen)

ROOT = HERE / "esp32-hil-10inch-rack.kicad_sch"
B2B_SYM = "Connector:Conn_01x06_Pin"
TP_SYM = "Connector:TestPoint"
TP_FP = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"
HIL_LIB = HERE / "libs/HIL_DevKits.kicad_sym"
ESP_LIB = HERE / "libs/Espressif_DevKits.kicad_sym"
PROJECT = "esp32-hil-10inch-rack"

# label text -> (pin name, electrical type) for the generated symbols; per-board UART names
UART = {"ESP32-PICO-DevKitM-2": ("GPIO1/U0TXD", "GPIO3/U0RXD"),
        "ESP32-H2-DevKitM-1": ("GPIO24/U0TXD", "GPIO23/U0RXD"),
        "ESP8684-DevKitC-02": ("GPIO20/U0TXD", "GPIO19/U0RXD")}
DATASHEET = {"RPi-Pico-2-W": "https://datasheets.raspberrypi.com/picow/pico-2-w-datasheet.pdf"}
DESCR = {"RPi-Pico-2-W": "Raspberry Pi Pico 2 W (RP2350, also Pico 2 / Pico W / Pico), 2x20 pins, rows 17.78 mm",
         "ESP32-PICO-DevKitM-2": "ESP32-PICO-DevKitM-2 (ESP32-PICO-MINI-02), 2x18 pins, rows 17.78 mm",
         "ESP32-H2-DevKitM-1": "ESP32-H2-DevKitM-1 (ESP32-H2-MINI-1), 2x15 pins, rows 22.86 mm",
         "ESP8684-DevKitC-02": "ESP8684-DevKitC-02 (ESP8684-WROOM-02C), 2x15 pins, rows 22.86 mm"}


def u():
    return str(uuid.uuid4())


def pin_def(label, board):
    tx, rx = UART.get(board, ("TX", "RX"))
    m = {"3V3": ("3V3", "power_in"), "5V": ("5V", "power_in"), "GND": ("GND", "power_in"),
         "G": ("GND", "power_in"), "RST": ("EN", "input"), "EN": ("EN", "input"),
         "NC": ("NC", "no_connect"), "VBAT": ("VBAT", "passive"),
         "TX": (tx, "bidirectional"), "RX": (rx, "bidirectional"),
         "VP": ("GPIO36/SENSOR_VP", "input"), "VN": ("GPIO39/SENSOR_VN", "input"),
         # Raspberry Pi Pico
         "RUN": ("RUN", "input"), "VSYS": ("VSYS", "power_in"), "VBUS": ("VBUS", "passive"),
         "AGND": ("AGND", "passive"), "VREF": ("ADC_VREF", "passive"), "3V3EN": ("3V3_EN", "passive")}
    if label in m:
        return m[label]
    if label.isdigit():
        return (f"GPIO{label}", "bidirectional")
    raise ValueError(label)


def font(size=1.27):
    return f"(effects (font (size {size} {size})))"


def make_symbol(board):
    b = fpgen.BOARDS[board]
    n = b["n"]
    lnum, rnum = fpgen.pad_numbers(b)
    label = dict(zip(lnum + rnum, b["left"] + b["right"]))
    top = (n - 1) // 2 * 2.54
    ys = [round(top - i * 2.54, 2) for i in range(n)]
    w = 15.24
    s = (f'\t(symbol "{board}"\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n'
         f'\t\t(property "Reference" "U" (at {-w + 2.54} {ys[0] + 3.81} 0) {font()})\n'
         f'\t\t(property "Value" "{board}" (at {w - 2.54} {ys[0] + 3.81} 0) {font()})\n'
         f'\t\t(property "Footprint" "HIL_Rack:DevKitCarrier_{board}" (at 0 0 0) (hide yes) {font()})\n'
         f'\t\t(property "Datasheet" "{DATASHEET.get(board, "https://docs.espressif.com/projects/esp-dev-kits/")}" '
         f'(at 0 0 0) (hide yes) {font()})\n'
         f'\t\t(property "Description" "{DESCR[board]}" (at 0 0 0) (hide yes) {font()})\n'
         f'\t\t(symbol "{board}_0_1"\n\t\t\t(rectangle (start {-w + 2.54} {ys[0] + 2.54}) (end {w - 2.54} {ys[-1] - 2.54})\n'
         f'\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background))))\n'
         f'\t\t(symbol "{board}_1_1"\n')
    pins = []
    for i in range(n):     # symbol: pins 1..n left, 2n..n+1 right (top->bottom), whatever the board orientation
        pins.append((str(i + 1), label[str(i + 1)], -w, ys[i], 0))
        pins.append((str(2 * n - i), label[str(2 * n - i)], w, ys[i], 180))
    for num, lab, x, y, a in sorted(pins, key=lambda p: int(p[0])):
        name, typ = pin_def(lab, board)
        s += (f'\t\t\t(pin {typ} line (at {x} {y} {a}) (length 2.54)\n'
              f'\t\t\t\t(name "{name}" {font()}) (number "{num}" {font()}))\n')
    s += "\t\t)\n\t\t(embedded_fonts no)\n\t)\n"
    return s


def write_hil_lib():
    boards = sorted({c["symbol"].split(":")[1] for c in CARRIERS if c["symbol"].startswith("HIL_DevKits:")})
    s = '(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "gen_carrier_sheets")\n\t(generator_version "10.0")\n'
    for bd in boards:
        s += make_symbol(bd)
    s += ")\n"
    HIL_LIB.write_text(s)
    return boards


def lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    t = (HIL_LIB if lib == "HIL_DevKits" else ESP_LIB).read_text()
    for s, e, tag in top_nodes(t):
        blk = t[s:e]
        if tag == "symbol" and blk.startswith(f'(symbol "{name}"'):
            blk = blk.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
            # hidden power-input pins would create implicit global nets ("5V", "3V3") that
            # override the sheet-local labels -> make them passive in the embedded copy
            return re.sub(r'\(pin power_in (line\s*\(at [-\d. ]+\)\s*\(length [\d.]+\)\s*\(hide yes\))',
                          r'(pin passive \1', blk)
    raise KeyError(lib_id)


PIN_RE = re.compile(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*\(length ([\d.]+)\)\s*'
                    r'(\(hide yes\)\s*)?\(name "([^"]*)".*?\(number "([^"]*)"', re.S)


def pins_of(symtext):
    return [dict(type=m[1], x=float(m[2]), y=float(m[3]), a=int(m[4]), hidden=bool(m[6]), name=m[7], num=m[8])
            for m in PIN_RE.finditer(symtext)]


def net_of(name):
    g = re.search(r"GPIO\d+", name)
    if g:
        return g.group(0)
    return {"3V3": "+3V3", "5V": "+5V", "GND": "GND", "EN": "EN", "CHIP_PU": "EN",
            "EN/RESET": "EN", "RST": "EN", "RUN": "EN", "VSYS": "+5V"}.get(name, name.split("/")[0])


def instance(lib_id, ref, value, fp, x, y, pins, path, ref_hidden=False, extra=""):
    h = " (hide yes)" if ref_hidden else ""
    s = (f'\t(symbol (lib_id "{lib_id}") (at {x} {y} 0) (unit 1)\n'
         f'\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{u()}")\n'
         f'\t\t(property "Reference" "{ref}" (at {x} {y - 3.81} 0){h} {font()})\n'
         f'\t\t(property "Value" "{value}" (at {x} {y + 3.81} 0) {font()})\n'
         f'\t\t(property "Footprint" "{fp}" (at {x} {y} 0) (hide yes) {font()})\n'
         f'\t\t(property "Datasheet" "" (at {x} {y} 0) (hide yes) {font()})\n{extra}')
    for num in sorted({p["num"] for p in pins}, key=lambda v: (len(v), v)):
        s += f'\t\t(pin "{num}" (uuid "{u()}"))\n'
    s += (f'\t\t(instances (project "{PROJECT}" (path "{path}" (reference "{ref}") (unit 1))))\n\t)\n')
    return s


def stub_label(px, py, a, net, shape="label"):
    """wire 2.54 mm away from the pin end, label at its outer end. a = lib pin angle"""
    d = {0: (-2.54, 0, 180, "right"), 180: (2.54, 0, 0, "left"),
         90: (0, 2.54, 270, "right"), 270: (0, -2.54, 90, "left")}[a]
    lx, ly = round(px + d[0], 2), round(py + d[1], 2)
    return (f'\t(wire (pts (xy {px} {py}) (xy {lx} {ly})) (stroke (width 0) (type default)) (uuid "{u()}"))\n'
            f'\t(label "{net}" (at {lx} {ly} {d[2]}) (effects (font (size 1.27 1.27)) (justify {d[3]} bottom)) '
            f'(uuid "{u()}"))\n')


def sheet(c, root_uuid, sheet_uuid):
    libs = {B2B_SYM: load_symbol(B2B_SYM), "power:PWR_FLAG": load_symbol("power:PWR_FLAG")}
    if c.get("boot_tp"):
        libs[TP_SYM] = load_symbol(TP_SYM)
    dev = lib_symbol(c["symbol"])
    path = f"/{root_uuid}/{sheet_uuid}"
    body = ""
    # DevKit
    sx, sy = 101.6, 101.6
    pins = pins_of(dev)
    body += instance(c["symbol"], c["uref"], c["symbol"].split(":")[1],
                     f"HIL_Rack:DevKitCarrier_{c['fp']}", sx, sy, pins, path)
    seen = {}
    for p in pins:
        key = (p["x"], p["y"])
        if key in seen:
            continue
        seen[key] = p
        px, py = round(sx + p["x"], 2), round(sy - p["y"], 2)
        if p["type"] == "no_connect" or p["name"] == "NC":
            body += f'\t(no_connect (at {px} {py}) (uuid "{u()}"))\n'
            continue
        net = "HB" if p["num"] == c["hb"] else "AUX" if p["num"] == c["aux"] else net_of(p["name"])
        body += stub_label(px, py, p["a"], net)
    # B2B header
    jx, jy = 180.34, 101.6
    jp = pins_of(libs[B2B_SYM])
    body += instance(B2B_SYM, c["jref"], "B2B 1x06 male (bottom)",
                     "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", jx, jy, jp, path)
    assert c.get("boot_tp") or c["boot_gpio"] in {net_of(p["name"]) for p in pins}, (c["key"], c["boot_gpio"])
    for p, net in zip(sorted(jp, key=lambda p: int(p["num"])), ("+5V", "GND", "HB", "AUX", "EN", c["boot_gpio"])):
        body += stub_label(round(jx + p["x"], 2), round(jy - p["y"], 2), p["a"], net)
    if c.get("boot_tp"):   # boot signal not on the headers: solder pad for a wire to the DevKit's test pad
        tx, ty = 205.74, 101.6
        tp = pins_of(libs[TP_SYM])
        body += instance(TP_SYM, f"TP{c['ref']}01", f"{c['boot_gpio']} (wire to Pico TP6)", TP_FP, tx, ty, tp, path)
        body += stub_label(round(tx + tp[0]["x"], 2), round(ty - tp[0]["y"], 2), tp[0]["a"], c["boot_gpio"])
    # power flags
    nets = {net_of(p["name"]) for p in pins}
    for i, net in enumerate(n for n in ("+5V", "GND", "+3V3") if n in nets):
        fx, fy = 180.34 + 15.24 * i, 132.08
        body += instance("power:PWR_FLAG", f"#FLG{c['ref']}{i + 1}", "PWR_FLAG", "", fx, fy,
                         pins_of(libs["power:PWR_FLAG"]), path, ref_hidden=True)
        body += stub_label(fx, fy, 90, net)
    note = (f"HIL carrier for: {c['fits']}\\nB2B header {c['jref']} (bottom side, to main board slot socket): "
            f"1 +5V, 2 GND, 3 HB = {c['hb_gpio']} (heartbeat), 4 AUX = {c['aux_gpio']}, 5 EN, 6 BOOT = {c['boot_gpio']}\\n"
            f"Breakout sockets next to the DevKit sockets are part of the footprint (same pad numbers).")
    if c.get("boot_tp"):
        note += (f"\\n{c['boot_gpio']} is not on the headers: solder a short wire from TP{c['ref']}01 "
                 f"(carrier rear edge) to test pad TP6 on the bottom of the Pico.")
    body += (f'\t(text "{note}" (at 30.48 30.48 0) (effects (font (size 1.27 1.27)) (justify left bottom)) '
             f'(uuid "{u()}"))\n')
    out = (f'(kicad_sch\n\t(version 20260101)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
           f'\t(uuid "{sheet_uuid}")\n\t(paper "A4")\n\t(lib_symbols\n{dev}\n{libs[B2B_SYM]}\n'
           f'{libs["power:PWR_FLAG"]}\n{libs.get(TP_SYM, "")}\t)\n{body}\t(sheet_instances (path "/" (page "1")))\n'
           f'\t(embedded_fonts no)\n)\n')
    return out


def main():
    boards = write_hil_lib()
    print("symbols:", ", ".join(boards))
    root = ROOT.read_text()
    root_uuid = re.search(r'\(uuid "?([0-9a-f-]+)"?\)', root).group(1)
    pages = [int(p) for p in re.findall(r'\(page "(\d+)"\)', root)]
    add = ""
    force = "--force" in sys.argv
    for i, c in enumerate(CARRIERS):
        f = f"{c['name']}.kicad_sch"
        if f'"Sheetfile" "{f}"' in root:
            if force:                       # rewrite in place, keep the root block (UUID, page)
                sid = next(re.search(r'\(uuid "?([0-9a-f-]+)"?\)', root[s:e]).group(1)
                           for s, e, tag in top_nodes(root) if tag == "sheet" and f'"Sheetfile" "{f}"' in root[s:e])
                (HERE / f).write_text(sheet(c, root_uuid, sid))
                print("rewrote", f)
            continue
        sid = u()
        (HERE / f).write_text(sheet(c, root_uuid, sid))
        page = max(pages) + 1
        pages.append(page)
        x, y = 30.0 + 80.0 * ((i + 1) % 3), 40.0 + 50.0 * ((i + 1) // 3)   # main board sheet is slot 0
        add += (f'\t(sheet (at {x} {y}) (size 60.0 30.0)\n'
                f'\t\t(stroke (width 0.0006) (type default)) (fill (color 0 0 0 0.0000))\n'
                f'\t\t(uuid "{sid}")\n'
                f'\t\t(property "Sheetname" "{c["sheet"]}" (at {x + 2.54} {y - 1.27} 0)\n'
                f'\t\t\t(effects (font (size 1.27 1.27)) (justify left bottom)))\n'
                f'\t\t(property "Sheetfile" "{f}" (at {x + 2.54} {y + 31.27} 0)\n'
                f'\t\t\t(effects (font (size 1.27 1.27)) (justify left top)))\n'
                f'\t\t(instances (project "{PROJECT}" (path "/{root_uuid}" (page "{page}"))))\n\t)\n')
        print("sheet", f, "page", page)
    if add:
        k = root.index("\t(sheet_instances")
        ROOT.write_text(root[:k] + add + root[k:])


if __name__ == "__main__":
    main()
