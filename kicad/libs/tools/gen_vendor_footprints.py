#!/usr/bin/env python3
"""Footprints with vendor 3D models (SamacSys / Mouser "LIB_*.zip" downloads).

The pads come from KiCad's stock footprints (same pin pattern), only the 3D model - and for the
TSR3 the body outline - is replaced. The vendor STEP files are copied from the downloaded zips to
libs/3dmodels/Vendor.3dshapes/, which is NOT in git: the SamacSys licence forbids distributing the
models as library parts. Re-run this script after a fresh clone (zips in ~/Downloads or pass a dir).

* TRACO_TSR3_THT                <- Converter_DCDC_TRACO_TSR2-24xxN_TSR2-24xxxN_THT
                                   (TSR 3-2450N body 14 x 7.6 x 10.2 mm)
* BarrelJack_SparkFun_PRT-00119 <- BarrelJack_Horizontal (identical pads: 1 centre +, 2 sleeve, 3 switch)

Model transforms were checked by exporting a STEP and comparing body/pin bounding boxes with the pads
(note: KiCad applies the model z rotation clockwise for positive values). Jack mouth at -x (pad 1 = rear
centre contact), TSR body z 0..10.8 above the board, pins below.

Usage: python3 kicad/libs/tools/gen_vendor_footprints.py [download_dir]
"""
import re
import sys
import uuid
import zipfile
from pathlib import Path

LIBS = Path(__file__).resolve().parent.parent
PRETTY = LIBS / "HIL_Rack.pretty"
SHAPES = LIBS / "3dmodels/Vendor.3dshapes"
STOCK = Path("/usr/share/kicad/footprints")
DL = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Downloads"
M3D = "${KIPRJMOD}/libs/3dmodels/Vendor.3dshapes/%s"

PARTS = [
    dict(name="TRACO_TSR3_THT", zip="LIB_TSR_3-2450N.zip", member="TSR_3-2450N/3D/TSR_3-2450N.stp",
         step="TSR_3-2450N.step",
         src=STOCK / "Converter_DCDC.pretty/Converter_DCDC_TRACO_TSR2-24xxN_TSR2-24xxxN_THT.kicad_mod",
         descr="TRACO TSR 3 (3 A) step-down module, SIP-3 2.54 mm, body 14 x 7.6 x 10.2 mm",
         # vendor body x -4.46..9.54, y -1.44..6.16 (pads along +x) -> stock frame (pads along +y)
         body=(-6.16, -4.46, 1.44, 9.54),
         offset=(1.44, 4.46, 10.78), rotate=(-180, 0, 90)),
    dict(name="BarrelJack_SparkFun_PRT-00119", zip="LIB_PRT-00119.zip", member="PRT-00119/3D/PRT-00119.stp",
         step="PRT-00119.step",
         src=STOCK / "Connector_BarrelJack.pretty/BarrelJack_Horizontal.kicad_mod",
         descr="DC barrel jack SparkFun PRT-00119 (horizontal THT), pads of BarrelJack_Horizontal",
         body=None,
         offset=(0, 0, 6.65), rotate=(0, 0, 0)),
]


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


def rect(layer, x0, y0, x1, y1, w):
    return (f'\t(fp_rect\n\t\t(start {x0:g} {y0:g})\n\t\t(end {x1:g} {y1:g})\n'
            f'\t\t(stroke\n\t\t\t(width {w:g})\n\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n'
            f'\t\t(layer "{layer}")\n\t\t(uuid "{uuid.uuid4()}")\n\t)\n')


def build(p):
    t = p["src"].read_text()
    keep = []
    for s, e in blocks(t):
        b = t[s:e]
        tag = b[1:].split(None, 1)[0]
        if tag == "model":
            continue
        if p["body"] and tag in ("fp_line", "fp_rect", "fp_poly", "fp_arc", "fp_circle") and \
                re.search(r'\(layer "(F\.Fab|F\.SilkS|F\.CrtYd)"\)', b):
            continue
        if tag == "descr":
            b = f'(descr "{p["descr"]}")'
        keep.append(b)
    head = t[:blocks(t)[0][0]]
    head = re.sub(r'\(footprint "[^"]+"', f'(footprint "{p["name"]}"', head)
    body = "".join("\t" + b + "\n" for b in keep)
    if p["body"]:
        x0, y0, x1, y1 = p["body"]
        body += rect("F.Fab", x0, y0, x1, y1, 0.1)
        body += rect("F.SilkS", x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12, 0.12)
        body += rect("F.CrtYd", x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5, 0.05)
    o, r = p["offset"], p["rotate"]
    body += (f'\t(model "{M3D % p["step"]}"\n\t\t(offset\n\t\t\t(xyz {o[0]:g} {o[1]:g} {o[2]:g})\n\t\t)\n'
             f'\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n\t\t(rotate\n\t\t\t(xyz {r[0]:g} {r[1]:g} {r[2]:g})\n\t\t)\n\t)\n')
    (PRETTY / f'{p["name"]}.kicad_mod').write_text(head + body + ")\n")
    print("footprint", p["name"])


def copy_step(p):
    dst = SHAPES / p["step"]
    z = DL / p["zip"]
    if not z.exists():
        print("missing", z, "- 3D model not copied" + (" (already present)" if dst.exists() else ""))
        return
    SHAPES.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        dst.write_bytes(zf.read(p["member"]))
    print("model", dst.relative_to(LIBS.parent))


for p in PARTS:
    copy_step(p)
    build(p)
