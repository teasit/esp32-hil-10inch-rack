"""Carrier boards of the HIL rack: one table for placement, zones, export and sheets.

key        short name, used for files: carrier_<key>.kicad_sch, export/carrier_<key>.*
sheet      hierarchical sheet name (nets are "/<sheet>/<label>")
ref        reference number: U<ref>01 (DevKit + sockets), J<ref>01 (B2B header), H<ref>01..04
symbol     lib_id of the DevKit symbol; footprint = HIL_Rack:DevKitCarrier_<fp>
hb, aux    symbol pin numbers wired to the B2B header (heartbeat GPIO, spare GPIO)
boot_gpio  strapping pin for download mode (GPIO0 on ESP32/S3, GPIO9 on C2/C3/C6/H2) -> B2B pin 6
boot_tp    boot signal is not on the DevKit headers (Raspberry Pi Pico: BOOTSEL = test pad TP6 on the
           Pico's bottom side) -> net boot_gpio goes to a THT solder pad TP<ref>01 at the carrier's rear
           edge for a short wire to that test pad
origin     carrier frame origin in the KiCad board (mm) = footprint origin
fits       DevKits this carrier takes

B2B header (1x06, bottom side): 1 +5V, 2 GND, 3 HB, 4 AUX, 5 EN, 6 BOOT (= boot_gpio).
The carrier frame is identical for all carriers (outline, holes, B2B header):
see place_boards.py. DevKit geometry lives in libs/tools/gen_hil_footprints.py.
"""

CARRIERS = [
    dict(key="s3", boot_gpio="GPIO0", sheet="Carrier S3", ref=1, symbol="Espressif_DevKits:ESP32-S3-DevKitC",
         fp="ESP32-S3-DevKitC-1", hb="27", aux="28", hb_gpio="GPIO21", aux_gpio="GPIO47",
         fits="ESP32-S3-DevKitC-1"),
    dict(key="c6", boot_gpio="GPIO9", sheet="Carrier C6", ref=2, symbol="Espressif_DevKits:ESP32-C6-DevKitC-1",
         fp="ESP32-C6-DevKitC-1", hb="23", aux="24", hb_gpio="GPIO18", aux_gpio="GPIO19",
         fits="ESP32-C6-DevKitC-1"),
    dict(key="c3", boot_gpio="GPIO9", sheet="Carrier C3", ref=3, symbol="Espressif_DevKits:ESP32-C3-DevKitM-1",
         fp="ESP32-C3-DevKitM-1", hb="11", aux="5", hb_gpio="GPIO10", aux_gpio="GPIO3",
         fits="ESP32-C3-DevKitM-1, ESP8684-DevKitM-1"),
    dict(key="esp32", boot_gpio="GPIO0", sheet="Carrier ESP32", ref=4, symbol="Espressif_DevKits:ESP32-DevKitC",
         fp="ESP32-DevKitC", hb="37", aux="36", hb_gpio="GPIO23", aux_gpio="GPIO22",
         fits="ESP32-DevKitC V4"),
    dict(key="pico", boot_gpio="GPIO0", sheet="Carrier PICO", ref=5, symbol="HIL_DevKits:ESP32-PICO-DevKitM-2",
         fp="ESP32-PICO-DevKitM-2", hb="36", aux="33", hb_gpio="GPIO20", aux_gpio="GPIO19",
         fits="ESP32-PICO-DevKitM-2"),
    dict(key="h2", boot_gpio="GPIO9", sheet="Carrier H2", ref=6, symbol="HIL_DevKits:ESP32-H2-DevKitM-1",
         fp="ESP32-H2-DevKitM-1", hb="24", aux="22", hb_gpio="GPIO12", aux_gpio="GPIO22",
         fits="ESP32-H2-DevKitM-1"),
    dict(key="c2", boot_gpio="GPIO9", sheet="Carrier C2", ref=7, symbol="HIL_DevKits:ESP8684-DevKitC-02",
         fp="ESP8684-DevKitC-02", hb="24", aux="26", hb_gpio="GPIO10", aux_gpio="GPIO3",
         fits="ESP8684-DevKitC-02"),
    # Raspberry Pi Pico 2 W (RP2350): 5V -> VSYS (pin 39, VBUS->VSYS Schottky on the Pico blocks backfeed),
    # EN -> RUN (pin 30), HB = GP22 (pin 29), AUX = GP28/ADC2 (pin 34), BOOT -> wire to TP6 (BOOTSEL)
    dict(key="pico2w", boot_gpio="BOOTSEL", boot_tp=True, sheet="Carrier PICO2W", ref=8,
         symbol="HIL_DevKits:RPi-Pico-2-W", fp="RPi-Pico-2-W", hb="29", aux="34", hb_gpio="GP22",
         aux_gpio="GP28", fits="Raspberry Pi Pico 2 W, also Pico 2 / W / 1"),
]

# carriers sit in one row below the main board in the KiCad file, 60 mm apart
for i, c in enumerate(CARRIERS):
    c["origin"] = (60.0 + 60.0 * i, 170.0)
    c["uref"], c["jref"] = f"U{c['ref']}01", f"J{c['ref']}01"
    c["name"] = f"carrier_{c['key']}"

# carrier outline in the carrier frame (DevKit pin-1 row of the S3/C6 at y = 0)
# 47 mm wide (centred on the DevKit rows, x = 11.43): room for readable breakout labels
CAR_X0, CAR_X1, CAR_Y0, CAR_Y1 = 11.43 - 23.5, 11.43 + 23.5, -3.0, 66.0


def by_key(key):
    return next(c for c in CARRIERS if c["key"] == key)
