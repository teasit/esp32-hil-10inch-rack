# CLAUDE.md – notes for agents working on this repo

ESP32 HIL test bench: 10" rack, **1U**, **4 slots**. Design overview, BOM and protocols are in
`README.md`. This file holds what is *not* obvious from the files.

## Tooling (this machine)
- KiCad **10.0.8** native (`kicad-cli`, python `pcbnew` on Python 3.15), FreeCAD **1.1.4** as flatpak
  (`flatpak run --command=FreeCADCmd org.freecad.FreeCAD script.py`).
- MCP servers: `kicad` (schematic/PCB/autoroute), `freecad` (needs the RPC server started in the
  FreeCAD GUI: MCP Addon workbench → "Start RPC Server"; after a FreeCAD restart it must be started again).
- Freerouting 2.6.0 jar at `~/.kicad-mcp/freerouting.jar`, runs via Docker (`eclipse-temurin:25-jre`).
- JLCPCB parts DB of the kicad MCP was **not** downloaded (400 MB). LCSC numbers in the schematic were
  set from memory – verify before ordering; U3 (74AHCT1G125) and J6 (USB-C 6P) have none.

## Single sources of truth – keep in sync
| Value | Where |
|---|---|
| Slot count/pitch, LED/clip/tray-hole positions, board origins | `kicad/scripts/place_boards.py` **and** `freecad/hil_params.py` (duplicated! change both) |
| Mechanical dims (panel, tray, heights, light guide, PSU) | `freecad/hil_params.py` |
| Carrier footprints (sockets + breakout + labels), clip slot | `kicad/libs/tools/gen_hil_footprints.py` → regenerates `libs/HIL_Rack.pretty` |
| Which carrier sits in which slot (assembly only) | `SLOT_BOARDS` in `freecad/hil_rack.py` |
| Colours of printed parts | `COLORS` in `freecad/hil_rack.py` |

## Coordinate frames
- KiCad board file holds **three boards** (separate Edge.Cuts): main origin (50,50), carrier S3
  origin = DevKit pin 1 at (60,170), carrier C6 at (120,170). `export_boards.py` selects boards by region.
- Rack frame (FreeCAD): X across seen from the front, Y into the rack (panel front face Y=0), Z up
  (panel bottom Z=0). KiCad main board maps with a **180° rotation**: `X = 234 - x_kicad`, `Y = 6 + y_kicad`.
  Hence slot 1 is the **rightmost** slot in KiCad = leftmost seen from the rack front.
- Carrier local frame: pin 1 at (0,0), antenna towards −y (front panel). Carrier pin 1 sits at main
  (cx − 11.43, 15). STEP exports use these origins (`--user-origin`).
- Stack heights (Z): main PCB bottom 7.0, carrier bottom 19.6 (11 mm standoffs = 8.5 socket + 2.5 header),
  DevKit top 37.0. 1U unit top ≈ 44.05 → straight Dupont jumpers on the breakout barely fit.

## Workflow (order matters)
1. Schematic edits: **KiCad must have the schematic closed** – the MCP refuses to edit open files.
   Root sheet → `main_board`, `carrier_s3`, `carrier_c6`. Nets are sheet-local on purpose (no global
   power symbols) so the three boards never share nets.
2. `sync_schematic_to_board` (MCP) with `deleteUnusedFootprints`.
3. `python3 kicad/scripts/place_boards.py` – re-places everything, redraws outlines, re-adds
   board-only footprints (holes, clip slots). **Strips all tracks and zones.**
4. Split into `kicad/route/` (see README), autoroute each `route/*.kicad_pcb` separately (MCP `autoroute`).
5. `python3 kicad/scripts/merge_routing.py && python3 kicad/scripts/add_zones.py`
6. DRC: `kicad-cli pcb drc --format json ...` – expected leftovers: silk overlaps, `text_height`,
   4× courtyard overlap / NPTH-in-courtyard (carrier M3 holes inside the DevKit footprint – intended).
7. `python3 kicad/scripts/export_boards.py` → `kicad/export/*.step`, `*-gerbers.zip` (one per board for JLCPCB).
8. FreeCAD: run `freecad/hil_rack.py` **inside the GUI** (MCP `execute_code` with
   `exec(open(...).read(), {"__file__": ..., "__name__": "hil"})`), then `doc.save()`.
9. `freecad/check_collisions.py` **headless** (FreeCADCmd) – interference + 1U height check.

## Pitfalls hit so far
- **pcbnew SWIG (KiCad 10 / Py 3.15) breaks after `BOARD.Remove()`**: afterwards containers return raw
  `SwigPyObject` ("not iterable"), then segfault in GC. Never remove via the API – strip items from the
  file text (`scripts/place_boards_lib.strip_board_file`). Also `pcbnew.FootprintLoad` is broken – use
  `pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP).FootprintLoad(lib, name)`.
  Scripts end with `os._exit(0)` and `gc.disable()` to avoid teardown crashes; the abrt excepthook hides
  real tracebacks (`sys.excepthook = sys.__excepthook__`).
- **Freerouting handles only one board outline** – routing the multi-board file gives garbage. Always
  route per board in `kicad/route/`. It also ignores Edge.Cuts inside footprints → the clip-slot
  footprint carries a keepout zone.
- **Stopping an MCP `autoroute` task does not stop the Docker run**: it later wrote a stale result over
  the board (all footprints stacked at one point). Don't stop it; if you did, re-run `place_boards.py`.
- **FreeCAD GUI boolean ops on the full PCB assembly (~4000 solids) lock the GUI thread** (MCP reports
  GUI_DISPATCH_STUCK; FreeCAD needs a restart). Do heavy checks headless.
- **Headless FreeCAD saves no colours/visibility**, and PCB STEPs imported headless don't display.
  Always build/save `hil_rack.FCStd` from the GUI.
- MCP `delete_schematic_component(deleteAttachedLabels)` keeps labels that sit on wire stubs – clean
  up stubs/labels/no-connects afterwards (ERC shows them).
- Expected ERC: main sheet clean; carriers show `isolated_pin_label` warnings (breakout pads live in the
  footprint, not the schematic) and 1× `pin_not_driven` on EN/CHIP_PU.

## Open items / decisions not made yet
- CH32V003 firmware (heartbeat rate → LED state, UART status) does not exist yet.
- UGREEN device: only dims known (102×30×10, ports on a long thin face, cable exits left). Port count
  (4) and port type in the dummy are guesses.
- Rack rail opening assumed 222 mm (tray 218 mm wide).
- Old Nov-2026 gerbers in `kicad/` and `freecad/rack_cover_2u.*` are obsolete leftovers (user decides).
- Heartbeat GPIOs: S3 GPIO21 (AUX GPIO47), C6 GPIO18 (AUX GPIO19).
