#!/usr/bin/env python3
"""Split the multi-board PCB into one .kicad_pcb per board and export STEP + fab files.

The project keeps all boards in esp32-hil-10inch-rack.kicad_pcb (one schematic, one
layout, separate Edge.Cuts outlines). JLCPCB charges a multi-design panel extra, so
for ordering each board gets its own file and its own Gerber/drill zip:

  export/<board>.kicad_pcb       (generated, do not edit -- edit the main board file)
  export/<board>.step            3D model, origin = board origin used by freecad/hil_rack.py
  export/<board>-gerbers.zip     Gerbers + Excellon drill for JLCPCB

Boards are selected by region (KiCad board coordinates, mm). Every top-level item
whose anchor lies inside the region is kept.

Usage: python3 scripts/export_boards.py [--no-fab]
"""
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SRC = HERE / "esp32-hil-10inch-rack.kicad_pcb"
OUT = HERE / "export"

# name: (x0, y0, x1, y1) region, STEP user origin (x, y)
BOARDS = {
    "main_board": ((45, 45, 270, 150), (50.0, 50.0)),
}
sys.path.insert(0, str(Path(__file__).resolve().parent))
from carriers import CARRIERS  # noqa: E402
for _c in CARRIERS:   # origin = carrier frame (S3/C6: DevKit pin 1)
    _x, _y = _c["origin"]
    BOARDS[_c["name"]] = ((_x - 14, _y - 10, _x + 37, _y + 70), (_x, _y))
ANCHOR = {
    "footprint": r"\(at ([-\d.]+) ([-\d.]+)",
    "segment": r"\(start ([-\d.]+) ([-\d.]+)",
    "arc": r"\(start ([-\d.]+) ([-\d.]+)",
    "via": r"\(at ([-\d.]+) ([-\d.]+)",
    "gr_line": r"\(start ([-\d.]+) ([-\d.]+)",
    "gr_arc": r"\(start ([-\d.]+) ([-\d.]+)",
    "gr_rect": r"\(start ([-\d.]+) ([-\d.]+)",
    "gr_circle": r"\(center ([-\d.]+) ([-\d.]+)",
    "gr_poly": r"\(xy ([-\d.]+) ([-\d.]+)",
    "gr_text": r"\(at ([-\d.]+) ([-\d.]+)",
    "zone": r"\(xy ([-\d.]+) ([-\d.]+)",
    "dimension": r"\(xy ([-\d.]+) ([-\d.]+)",
    "group": None,   # groups would reference removed items -> drop
}


def top_nodes(txt):
    """yield (start, end, tag) of the children of the root s-expression"""
    i = txt.index("\n") + 1
    depth, start = 0, None
    while i < len(txt):
        c = txt[i]
        if c == '"':
            i += 1
            while txt[i] != '"':
                i += 2 if txt[i] == "\\" else 1
        elif c == "(":
            if depth == 0:
                start = i
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0 and start is not None:
                tag = re.match(r"\(([\w_]+)", txt[start:start + 40]).group(1)
                yield start, i + 1, tag
                start = None
            if depth < 0:
                return
        i += 1


def split(name, region):
    x0, y0, x1, y1 = region
    txt = SRC.read_text()
    out, keep_from = [], 0
    for s, e, tag in top_nodes(txt):
        if tag not in ANCHOR:
            continue
        node = txt[s:e]
        pat = ANCHOR[tag]
        m = re.search(pat, node) if pat else None
        inside = bool(m) and x0 <= float(m.group(1)) <= x1 and y0 <= float(m.group(2)) <= y1
        if not inside:
            out.append(txt[keep_from:s].rstrip(" \t"))
            keep_from = e
    out.append(txt[keep_from:])
    dst = OUT / f"{name}.kicad_pcb"
    dst.write_text("".join(out))
    pro = OUT / f"{name}.kicad_pro"
    shutil.copy(HERE / "esp32-hil-10inch-rack.kicad_pro", pro)
    for t in ("fp-lib-table", "sym-lib-table"):
        shutil.copy(HERE / t, OUT / t)
    libs = OUT / "libs"          # ${KIPRJMOD}/libs/... (3D models) resolves via this link
    if not libs.exists():
        libs.symlink_to("../libs")
    return dst


def cli(*args):
    r = subprocess.run(["kicad-cli", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout, r.stderr)
        raise SystemExit(f"kicad-cli failed: {args[:3]}")
    return r.stdout


def main():
    fab = "--no-fab" not in sys.argv
    OUT.mkdir(exist_ok=True)
    for name, (region, origin) in BOARDS.items():
        pcb = split(name, region)
        step = OUT / f"{name}.step"
        cli("pcb", "export", "step", "--force", "--subst-models", "--include-silkscreen",
            "--include-soldermask",
            "--user-origin", f"{origin[0]}x{origin[1]}mm", "-o", step, pcb)
        print("STEP  ", step.relative_to(HERE))
        if fab:
            gdir = OUT / f"{name}-gerbers"
            shutil.rmtree(gdir, ignore_errors=True)
            gdir.mkdir()
            cli("pcb", "export", "gerbers", "--board-plot-params", "-o", f"{gdir}/", pcb)
            cli("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
                "--generate-map", "--map-format", "gerberx2", "-o", f"{gdir}/", pcb)
            zp = OUT / f"{name}-gerbers.zip"
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                for f in sorted(gdir.iterdir()):
                    z.write(f, f.name)
            print("GERBER", zp.relative_to(HERE))


if __name__ == "__main__":
    main()
