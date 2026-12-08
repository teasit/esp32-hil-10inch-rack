#!/usr/bin/env python3
"""Derive a hand-solderable ESP32-S3-WROOM-1 footprint from KiCad's stock one.

* edge pads 1 mm longer, extended outwards (2.5 mm total) -> room for the iron tip
* EPAD (pad 41): the 0.2 mm thermal vias are replaced by one 1.4 mm plated hole with a
  3.9 mm pad on B.Cu -> solder the ground pad from the back with an iron (no reflow/hot air)
* courtyard grown to the new pads; 3D model unchanged

Writes libs/HIL_Rack.pretty/ESP32-S3-WROOM-1_HandSolder.kicad_mod
Usage: python3 kicad/libs/tools/gen_module_handsolder.py
"""
import re
import uuid
from pathlib import Path

SRC = Path("/usr/share/kicad/footprints/RF_Module.pretty/ESP32-S3-WROOM-1.kicad_mod")
DST = Path(__file__).resolve().parent.parent / "HIL_Rack.pretty/ESP32-S3-WROOM-1_HandSolder.kicad_mod"
EXT = 1.0                 # extra pad length (outwards)
SIDE_X, BOT_Y = 8.75, 12.5
EPAD = (-1.5, 2.46)
HOLE_D, HOLE_PAD = 1.4, 2.4
CRT_X, CRT_Y = 9.75 + EXT, 13.45 + EXT


def blocks(t):
    """top-level child spans of the footprint s-expression"""
    out, depth, s = [], 0, None
    for i, ch in enumerate(t):
        if ch == "(":
            depth += 1
            if depth == 2:
                s = i
        elif ch == ")":
            if depth == 2:
                out.append((s, i + 1))
            depth -= 1
    return out


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".")


def main():
    t = SRC.read_text()
    out, last = [], 0
    for s, e in blocks(t):
        b = t[s:e]
        if b.startswith('(pad "41" thru_hole'):            # thermal vias -> dropped
            out.append(t[last:s].rstrip(" \t"))
            last = e
            continue
        m = re.match(r'\(pad "(\d+)" smd rect\s*\(at ([-\d.]+) ([-\d.]+)( \d+)?\)\s*\(size 1.5 0.9\)', b)
        if m and m.group(1) != "41":
            x, y = float(m.group(2)), float(m.group(3))
            if abs(abs(x) - SIDE_X) < 1e-6:
                x += EXT / 2 * (1 if x > 0 else -1)
            elif abs(y - BOT_Y) < 1e-6:
                y += EXT / 2
            b = b.replace(m.group(0), f'(pad "{m.group(1)}" smd rect\n\t\t(at {fmt(x)} {fmt(y)}{m.group(4) or ""})\n'
                                      f'\t\t(size {fmt(1.5 + EXT)} 0.9)', 1)
        elif "F.CrtYd" in b:
            b = re.sub(r"\(start (-?)9\.75 ", lambda k: f"(start {k.group(1)}{fmt(CRT_X)} ", b)
            b = re.sub(r"\(end (-?)9\.75 ", lambda k: f"(end {k.group(1)}{fmt(CRT_X)} ", b)
            b = b.replace(" 13.45)", f" {fmt(CRT_Y)})")
        out.append(t[last:s] + b)
        last = e
    body = "".join(out) + t[last:]
    epad = (f'\t(pad "41" thru_hole circle\n\t\t(at {EPAD[0]} {EPAD[1]})\n\t\t(size {HOLE_PAD} {HOLE_PAD})\n'
            f'\t\t(drill {HOLE_D})\n\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n'
            f'\t\t(zone_connect 2)\n\t\t(uuid "{uuid.uuid4()}")\n\t)\n'
            f'\t(pad "41" smd rect\n\t\t(at {EPAD[0]} {EPAD[1]})\n\t\t(size 3.9 3.9)\n'
            f'\t\t(layers "B.Cu" "B.Mask")\n\t\t(zone_connect 2)\n\t\t(uuid "{uuid.uuid4()}")\n\t)\n')
    k = body.index("\t(embedded_fonts") if "\t(embedded_fonts" in body else body.rindex("\t(model")
    body = body[:k] + epad + body[k:]
    body = body.replace('(footprint "ESP32-S3-WROOM-1"', '(footprint "ESP32-S3-WROOM-1_HandSolder"', 1)
    body = re.sub(r'\(descr "([^"]*)"\)', r'(descr "Hand-solder variant (long pads, EPAD soldered from the back '
                  r'through a 1.4 mm hole) of \1")', body, count=1)
    DST.write_text(body)
    print("wrote", DST)


if __name__ == "__main__":
    main()
