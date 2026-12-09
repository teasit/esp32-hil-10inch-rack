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
  set from memory – verify before ordering; U1 (ESP32-S3-WROOM-1-N8), U3 (74AHCT1G125), J6 (GCT USB4085)
  and the slot sockets have none.

## Single sources of truth – keep in sync
| Value | Where |
|---|---|
| Slot count/pitch, LED/clip/tray-hole positions, DC jack J9 position | `kicad/scripts/place_boards.py` **and** `freecad/hil_params.py` (duplicated! change both) |
| Carrier list: sheet, refs, HB/AUX pins, layout origin | `kicad/scripts/carriers.py` (place/zones/export/sheet scripts) **and** `CARRIER_BOARDS` in `freecad/hil_rack.py` |
| DevKit geometry per carrier (rows, pin count, offset, labels) | `BOARDS` in `kicad/libs/tools/gen_hil_footprints.py` (also feeds the generated symbols) |
| Mechanical dims (panel, tray, heights, light guide, PSU) | `freecad/hil_params.py` |
| Carrier footprints (sockets + breakout + labels), clip slot | `kicad/libs/tools/gen_hil_footprints.py` → regenerates `libs/HIL_Rack.pretty` |
| Which carrier sits in which slot (assembly only) | `SLOT_BOARDS` in `freecad/hil_rack.py` |
| Colours of printed parts | `COLORS` in `freecad/hil_rack.py` |

## Coordinate frames
- KiCad board file holds **9 boards** (separate Edge.Cuts): main origin (50,50), carriers in a row at
  y=170, x = 60, 120, … (order of `carriers.py`). `export_boards.py` selects boards by region.
- Carrier frame = footprint origin, identical for all carriers (outline, holes, B2B header). S3/C6/C3/H2/C2:
  DevKit pin 1 at (0,0); ESP32-DevKitC at (-1.27,0) (25.4 mm rows); PICO at (2.54,5.08) – moved back so
  the M3 screw heads at (5.08,0) clear its socket. Raspberry Pi Pico 2 W (`pico2w`): same rows/position, but
  turned 180° (`rot180` in `gen_hil_footprints.py`) – top-left pad (2.54,5.08) is Pico pin **21**, pin 1 is
  bottom right; the symbol keeps Pico numbering. Its BOOT line has no header pin: `boot_tp` in `carriers.py`
  adds solder pad TP801 (wire to the Pico's TP6/BOOTSEL), placed by `place_boards.py` (`BOOT_TP_Y`).
- Rack frame (FreeCAD): X across seen from the front, Y into the rack (panel front face Y=0), Z up
  (panel bottom Z=0). KiCad main board maps with a **180° rotation**: `X = 234 - x_kicad`, `Y = 6 + y_kicad`.
  Hence slot 1 is the **rightmost** slot in KiCad = leftmost seen from the rack front.
- Carrier local frame: origin as above, antenna towards −y (front panel). Carrier origin sits at main
  (cx − 11.43, 15). STEP exports use these origins (`--user-origin`).
- Stack heights (Z): main PCB bottom 7.0, carrier bottom 19.6 (11 mm standoffs = 8.5 socket + 2.5 header),
  DevKit top 37.0. 1U unit top ≈ 44.05 → straight Dupont jumpers on the breakout barely fit.

## Workflow (order matters)
1. Schematic edits: **KiCad must have the schematic closed** – the MCP refuses to edit open files.
   Root sheet → `main_board` + `carrier_<key>` sheets. Nets are sheet-local on purpose (no global
   power symbols) so the boards never share nets. S3/C6 sheets were drawn with the MCP; the other
   carrier sheets and `libs/HIL_DevKits.kicad_sym` come from `scripts/gen_carrier_sheets.py`
   (only creates sheets that are missing; `--force` rewrites all, keeping the root-block UUIDs).
   **`main_board.kicad_sch` is generated** by `scripts/gen_main_sheet.py` (parts, nets and GPIO map are
   Python data; helper module `scripts/schgen.py` = symbol loading + label-stub placement). Edit the
   script, not the sheet – re-running overwrites manual changes. LCSC fields are carried over by (value, footprint).
2. `sync_schematic_to_board` (MCP) with `deleteUnusedFootprints`.
3. `python3 kicad/scripts/place_boards.py` – re-places everything, redraws outlines, re-adds
   board-only footprints (holes, clip slots). **Strips all tracks and zones.**
4. Split into `kicad/route/` (see README), autoroute each `route/*.kicad_pcb` separately (MCP `autoroute`)
   **with `excludeNets: ["*/GND"]`** – GND is carried by the pours only (otherwise ~30 % of all tracks are
   redundant GND tracks that chop up the pours). Freerouting's `ignore_net_classes` does **not** do this (it still
   lays thin GND tracks). **Route with larger clearances than the final rules**, set in `route/*.kicad_pro` only
   (the split copies the master project): carriers 0.5 mm, main board 0.4 mm (Default/Power). Excluded GND pads
   only get the class clearance (local pad clearance is ignored for excluded nets), so this is what keeps tracks
   off GND pads and leaves room for thermal spokes. The master rules stay 0.2 mm. Check with a gap measurement
   (non-GND track ↔ GND pad) before merging. Then, on `route/main_board.kicad_pcb` only (`open_board` first –
   the MCP session otherwise works on a stale in-memory copy!): `add_gnd_stitching_vias` with
   `gndNet "/Main board/GND"`, grid + around_refs, spacing 8, then `save_board`. Remove vias it drops under U1
   (no pour there → `via_dangling`).
5. `python3 kicad/scripts/merge_routing.py && python3 kicad/scripts/add_zones.py` – `add_zones.py` also stitches
   pour islands that tracks cut off (union-find over islands, via into a connected island of the other layer).
   Fixed GND escapes that must exist before routing (pin 2 stubs of the AP2171W switches and the U2 LDO – boxed in by pins 1/3, otherwise starved thermal / cut-off pour island) come from `place_boards.py`.
6. DRC: `kicad-cli pcb drc --format json ...` – expected leftovers: courtyard overlap / NPTH-in-courtyard
   (carrier M3 holes inside the DevKit footprint – intended), `silk_edge_clearance` of U1/J6/J9 (overhang the
   board edge on purpose).
7. `python3 kicad/scripts/export_boards.py` → `kicad/export/*.step`, `*-gerbers.zip` (one per board for JLCPCB).
8. FreeCAD: run `freecad/hil_rack.py` **inside the GUI** (MCP `execute_code` with
   `exec(open(...).read(), {"__file__": ..., "__name__": "hil"})`), then `doc.save()`.
9. `freecad/check_collisions.py` **headless** (FreeCADCmd) – interference + 1U height check.

- **Adding a board without re-routing the others**: `place_boards.py` strips every track. When only a new
  carrier is added, snapshot the master's segment/via/arc items first, re-place (positions of existing
  footprints are deterministic – compare them), route only the new board in `kicad/route/`, then write
  saved items + the new route items back (what `merge_routing.py` does for route/ files only), then `add_zones.py`.
  The footprint generator rewrites every `.kicad_mod` with new UUIDs – revert the untouched ones.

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
  footprint, not the schematic) and `pin_not_driven` on EN/CHIP_PU and input-only GPIOs (34–39).
- **Hidden `power_in` pins in Espressif symbols** (e.g. C3-DevKitM-1) create implicit global nets
  ("5V", "3V3") that override sheet labels; `gen_carrier_sheets.py` turns them passive in the embedded copy.
- Power netclass clearance is 0.2 mm (= Default; ≤ 24 V). It was 0.25 mm, which GND-excluded routing violated.
- Silk: minimum text height 0.8 mm (board rule). Reference texts of main-board parts are auto-placed by
  `place_boards.py` (free spot next to the courtyard: no pad, no other courtyard, no text); SW1/SW2 references
  sit in the switch centre; DevKit socket references on the carriers are hidden.
- All passives/diodes/fuse/SOT-23-5 use the KiCad `..._HandSolder`/`_HandSoldering` footprints
  (`gen_main_sheet.py`; LCSC carry-over ignores the suffix).
- Breakout labels: 1.0 mm text, 2.0 mm from the pad centre (`LABEL_DX`) – closer and the plugged
  socket body (±1.27 mm) covers them. Carriers are 47 mm wide for that (6.5 mm gap at 53.5 mm pitch).
- Footprint changes with the same lib ID are **not** pulled in by `sync_schematic_to_board`: strip the
  footprints (e.g. `U[1-7]01`) from the .kicad_pcb text first, then sync (re-adds them with nets).
- **Git LFS in worktrees**: a fresh worktree has only LFS pointer files (STEP models, FCStd, out/*).
  `kicad-cli` then fails on DevKit models ("Cannot identify actual file type") – run `git lfs pull` first.
- `kicad/route/` is not in git; `mkdir -p kicad/route` before splitting.
- **`freecad/check_collisions.py` used a hard-coded HERE pointing at the main checkout** until 2026-12-09
  – checks run in a worktree silently tested the main repo. Now derived from the script path.
- J9 (SparkFun PRT-00119) and U8 (TRACO TSR 3-2450N) use `HIL_Rack:BarrelJack_SparkFun_PRT-00119` /
  `HIL_Rack:TRACO_TSR3_THT` from `libs/tools/gen_vendor_footprints.py` (stock KiCad pads + vendor STEP).
  The vendor STEPs (SamacSys/Mouser `LIB_*.zip`) live in `libs/3dmodels/Vendor.3dshapes/`, which is
  **gitignored** (licence: no redistribution as library parts) → after a fresh clone run the script with the
  zips in `~/Downloads`, otherwise the board STEP export lacks both models. Transforms were verified via a
  STEP export (KiCad applies the model z rotation clockwise for positive values).
  `DCJack_dummy` in FreeCAD is only the collision proxy now; U8 (≈10.8 mm tall, 14 × 7.6 mm) sits in the
  rear-right corner outside the carriers.
- Slot standoff holes (main board + carriers) are **plated GND pads** (`MountingHole_3.2mm_M3_ISO14580_Pad`,
  5.5 mm) so the metal standoffs tie carrier GND to main GND. They sit at carrier y 0.5 / 62.5
  (`CAR_HOLES`, also hard-coded in `freecad/hil_rack.py`) to keep 0.75 mm copper-to-edge on the carriers.
  `pth_inside_courtyard` is ignored in the project (these holes are inside the DevKit footprint on purpose).
- F1 = Bourns SF-1206S250-2 (2.5 A slow-blow chip fuse, 63 V, from the user's Part-DB stock), not a PPTC.
- Bench MCU footprint `HIL_Rack:ESP32-S3-WROOM-1_HandSolder` is generated from the stock KiCad one by
  `libs/tools/gen_module_handsolder.py` (longer pads, EPAD via a 1.4 mm hole for soldering from the bottom).
  J6 (USB4085) has a 0.12 mm local clearance (set in `place_boards.py`) – its contacts are 0.15 mm apart.
- Main-board part placement for U1/LDO/buttons/headers is hard-coded in the "rear strip" block of
  `place_boards.py`. U1 overhangs the back edge with its antenna on purpose (keepout in the footprint).
- **Never reuse `name` inside `main()` of `hil_rack.py`** – it is the save filename (a loop variable once
  saved the assembly as `carrier_c2.FCStd`). After a GUI build check `doc.FileName`.
- DevKit models with colours: run `libs/tools/gen_devkit_models_fc.py` in the **GUI** (ImportGui);
  headless export drops colours. The CadQuery generator `gen_devkit_models.py` needs `cadquery` (not installed).
- docs.espressif.com is blocked for WebFetch, but `curl` works (pinout PNGs, dimension PDFs;
  `pdftotext -bbox` on PCB-layout PDFs gives pad positions).

## Open items / decisions not made yet
- Bench firmware: ESPHome draft in `firmware/bench-esphome/` (compiles with ESPHome 2026.11.2, never
  flashed). Heartbeat thresholds still open. **Decided:** EN/BOOT/slot power are coordinator-only
  (internal entities + native-API actions); HA is read-only and logs actions via "Bench last action".
- **Power architecture (decided 2026-12-09):** power and data are split. Front DC jack J9 (9–24 V) →
  TSR3-2450N → +5V → per-slot AP2171W → DevKit 5V pin. USB hub = data only; DevKit cables must not
  carry VBUS (data-only cables/blockers – not yet chosen/tested). Main-board USB-C VBUS is unconnected.
  Concept slides: option A (now), option B (later), option C dropped.
  ESPHome is not installed system-wide; a venv with `uv pip install esphome` (Python 3.13) works.
- UGREEN hub: 5 V / 2 A total (user info, to be measured), cannot switch ports. No longer powers anything
  but the DevKits' USB bridges (if VBUS is not cut).
  Only dims known (102×30×10, ports on a long thin face, cable exits left). Port count
  (4) and port type in the dummy are guesses.
- Rack rail opening assumed 222 mm (tray 218 mm wide).
- Old Nov-2026 gerbers in `kicad/` and `freecad/rack_cover_2u.*` are obsolete leftovers (user decides).
- Heartbeat/AUX GPIOs per carrier: see table in README (chosen to avoid strapping/USB/UART/flash pins).
- Unverified carrier geometry: H2 pin-1 offset/USB positions and PICO outline are read from drawings
  (affects only 3D model / F.Fab, not the pads). Header pitch/row spacing are confirmed.
- Each carrier is a separate JLCPCB design (9 orders). Panelising carriers would be cheaper – not done.
