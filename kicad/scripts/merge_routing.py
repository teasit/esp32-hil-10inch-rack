#!/usr/bin/env python3
"""Copy tracks/vias of the per-board routing files (route/*.kicad_pcb) back into the
multi-board layout. Freerouting only handles one outline, so each board is routed on
its own: split (export_boards.split into route/) -> autoroute -> merge_routing.py.
Net references in KiCad 10 files are by name, so items can be moved verbatim.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_boards import top_nodes  # noqa: E402
from place_boards_lib import strip_board_file  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
MASTER = HERE / "esp32-hil-10inch-rack.kicad_pcb"
TAGS = ("segment", "via", "arc")

items = []
for f in sorted((HERE / "route").glob("*.kicad_pcb")):
    txt = f.read_text()
    n = [txt[s:e] for s, e, tag in top_nodes(txt) if tag in TAGS]
    print(f.name, len(n), "items")
    items += n

strip_board_file(MASTER, tags=TAGS, board_only=False)
txt = MASTER.read_text().rstrip()
assert txt.endswith(")")
MASTER.write_text(txt[:-1] + "".join("\t" + i + "\n" for i in items) + ")\n")
print("merged", len(items), "items into", MASTER.name)
