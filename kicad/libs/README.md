# Project libraries

All paths are referenced via `${KIPRJMOD}` (see `../sym-lib-table`, `../fp-lib-table`),
so the project works on any machine without global KiCad library setup.

| Path | Content |
|---|---|
| `Espressif_DevKits.kicad_sym` | DevKit symbols, extracted from [espressif/kicad-libraries](https://github.com/espressif/kicad-libraries) @ `dd76561` |
| `Espressif_DevKits.pretty/` | DevKit footprints from the same source (upgraded to KiCad 10 format), with a 3D model attached |
| `3dmodels/Espressif_DevKits.3dshapes/` | Generated STEP models (see below) |
| `tools/gen_devkit_models.py` | Generator for the STEP models |

Boards: ESP32-DevKitC, ESP32-DevKitM-1, ESP32-S2-DevKitC-1, ESP32-S2-DevKitM, ESP32-S3-DevKitC,
ESP32-C3-DevKitC-02, ESP32-C3-DevKitM-1, ESP32-C5-DevKitC-1, ESP32-C6-DevKitC-1, ESP32-C6-DevKitM-1.

## 3D models

Espressif does not publish 3D models for DevKits, so these are **simplified envelope models**
generated from each footprint (pin rows, silkscreen board outline, antenna keep-out, USB outlines):
PCB, RF module (shield + bare antenna area), USB connector blocks, 2.54 mm male headers.
Good for collision/clearance checks and enclosure design. Assumptions: module length and height per board (from module datasheets);
USB connectors are taken from the footprint silkscreen where drawn, otherwise guessed (DevKitC/DevKitM = 1, S2/S3-DevKitC-1 = 2).
Buttons and small parts are not modelled.

The model assumes the DevKit's male headers are plugged **directly** into the carrier
(2.5 mm header spacer on the carrier surface). When using female sockets, set the
footprint's 3D model Z offset to the socket height (typically 8.5 mm).

Regenerate (requires CadQuery, `pip install cadquery`):

    python tools/gen_devkit_models.py Espressif_DevKits.pretty 3dmodels/Espressif_DevKits.3dshapes

## License

Symbols and footprints: CC-BY-SA 4.0 with design exception, see `LICENSE-espressif-kicad-libraries.md`.
