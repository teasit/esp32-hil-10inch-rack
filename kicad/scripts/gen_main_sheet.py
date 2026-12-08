#!/usr/bin/env python3
"""Generate kicad/main_board.kicad_sch (bench controller = ESP32-S3-WROOM-1-N8).

Rewrites the whole sheet (same file/sheet UUID, so the root sheet block stays valid).
LCSC numbers of the previous sheet are kept where value + footprint did not change.
KiCad must have the schematic closed. Usage: python3 kicad/scripts/gen_main_sheet.py

Bench MCU: ESP32-S3-WROOM-1-N8 (no octal PSRAM -> IO35..37 free), hand-solder footprint
HIL_Rack:ESP32-S3-WROOM-1_HandSolder (long pads, EPAD soldered through a hole from the back).
Flashing over native USB (USB-C J6, IO19/20), UART0 header as fallback, BOOT/EN buttons.
Per slot: 1x06 socket (5V GND HB AUX EN BOOT), HB/AUX inputs (1k series, HB 100k pull-down),
EN/BOOT outputs (1k series, driven open-drain by the firmware, DevKit pull-ups keep them high).
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schgen import HERE, Sheet, text, top_nodes  # noqa: E402

SHEET = HERE / "main_board.kicad_sch"
ROOT = HERE / "esp32-hil-10inch-rack.kicad_sch"

N = 4
# slot n (1-based) -> bench MCU pins (symbol pin names of RF_Module:ESP32-S3-WROOM-1)
GPIO_HB = ["IO4", "IO5", "IO6", "IO7"]
GPIO_AUX = ["IO15", "IO16", "IO17", "IO18"]
GPIO_EN = ["IO8", "IO9", "IO10", "IO11"]
GPIO_BOOT = ["IO12", "IO13", "IO14", "IO21"]
GPIO_LED = "IO38"
GPIO_SDA, GPIO_SCL = "IO1", "IO2"
GPIO_EXP = ["IO47", "IO48"]
GPIO_NC = ["IO3", "IO45", "IO46", "IO35", "IO36", "IO37", "IO39", "IO40", "IO41", "IO42"]

R0805, C0805 = "Resistor_SMD:R_0805_2012Metric", "Capacitor_SMD:C_0805_2012Metric"
SOD123 = "Diode_SMD:D_SOD-123"


def old_lcsc():
    """(value, footprint) -> LCSC of the current sheet"""
    t = SHEET.read_text()
    out = {}
    for s, e, tag in top_nodes(t):
        if tag != "symbol":
            continue
        b = t[s:e]
        g = {k: v for k, v in re.findall(r'\(property "(Value|Footprint|LCSC)" "([^"]*)"', b)}
        if g.get("LCSC"):
            out[(g.get("Value"), g.get("Footprint"))] = g["LCSC"]
    return out


def sheet_ids():
    t = ROOT.read_text()
    root_uuid = re.search(r'\(uuid "?([0-9a-f-]+)"?\)', t).group(1)
    for s, e, tag in top_nodes(t):
        b = t[s:e]
        if tag == "sheet" and '"main_board.kicad_sch"' in b:
            blk = re.search(r'\(uuid "?([0-9a-f-]+)"?\)', b).group(1)
            break
    file_uuid = re.search(r'\(uuid "?([0-9a-f-]+)"?\)', SHEET.read_text()).group(1)
    return root_uuid, blk, file_uuid


def main():
    lcsc = old_lcsc()
    root_uuid, blk_uuid, file_uuid = sheet_ids()
    sh = Sheet(f"/{root_uuid}/{blk_uuid}")

    def P(lib_id, ref, value, fp, x, y, nets, **kw):
        props = {}
        if (value, fp) in lcsc:
            props["LCSC"] = lcsc[(value, fp)]
        sh.place(lib_id, ref, value, fp, x, y, nets, props=props, **kw)

    # ------------------------------------------------------------ slots (top row)
    for n in range(1, N + 1):
        bx = 20.32 + (n - 1) * 96.52
        P("Connector:Conn_01x06_Socket", f"J{n}", f"Slot {n} (B2B 1x06 socket)",
          "Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical", bx + 12.7, 53.34,
          {"1": f"V5_S{n}", "2": "GND", "3": f"HB_S{n}", "4": f"AUX_S{n}", "5": f"EN_S{n}", "6": f"BOOT_S{n}"})
        P("Device:D_Schottky", f"D{n}", "B5819W", SOD123, bx + 30.48, 40.64, {"1": "+5V", "2": f"V5_S{n}"})
        rx, ry = bx + 30.48, 60.96
        for k, (ref, val, a, b) in enumerate([
                (f"R{n}", "1k", f"HB_S{n}", f"HB{n}"),
                (f"R{n + 5}", "100k", f"HB{n}", "GND"),
                (f"R{n + 10}", "1k", f"AUX_S{n}", f"AUX{n}"),
                (f"R{n + 20}", "1k", f"EN_S{n}", f"EN{n}"),
                (f"R{n + 24}", "1k", f"BOOT_S{n}", f"BOOT{n}")]):
            P("Device:R", ref, val, R0805, rx + 7.62 * k, ry, {"1": a, "2": b})
        P("LED:WS2812B", f"LED{n}", f"WS2812B (slot {n})", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm",
          bx + 22.86, 91.44, {"VDD": "+5V", "VSS": "GND", "DIN": f"LED_DIN{n}",
                              "DOUT": f"LED_DIN{n + 1}" if n < N else None})
        P("Device:C", f"C{n}", "100nF", C0805, bx + 50.8, 91.44, {"1": "+5V", "2": "GND"})

    # ------------------------------------------------------------ USB-C, 5V diode-OR input
    P("Connector:USB_C_Receptacle_USB2.0_16P", "J6", "USB-C (flash/debug, 5V in)",
      "Connector_USB:USB_C_Receptacle_GCT_USB4085", 33.02, 167.64,
      {"A1": "GND", "A4": "V5_USB", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP",
       "A7": "USB_DN", "B7": "USB_DN", "A8": None, "B8": None, "SH": "GND"})
    P("Device:R", "R17", "5.1k", R0805, 60.96, 190.5, {"1": "CC1", "2": "GND"})
    P("Device:R", "R18", "5.1k", R0805, 68.58, 190.5, {"1": "CC2", "2": "GND"})
    P("Device:D_Schottky", "D6", "B5819W", SOD123, 63.5, 152.4, {"1": "+5V", "2": "V5_USB"})
    P("Device:C", "C11", "10uF", C0805, 81.28, 152.4, {"1": "+5V", "2": "GND"})

    # ------------------------------------------------------------ 3V3 regulator
    P("Regulator_Linear:AP2112K-3.3", "U2", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", 203.2, 152.4,
      {"VIN": "+5V", "EN": "+5V", "GND": "GND", "VOUT": "+3V3"})
    P("Device:C", "C8", "10uF", C0805, 185.42, 162.56, {"1": "+5V", "2": "GND"})
    P("Device:C", "C9", "10uF", C0805, 220.98, 162.56, {"1": "+3V3", "2": "GND"})
    P("Device:C", "C7", "22uF", C0805, 231.14, 162.56, {"1": "+3V3", "2": "GND"})
    P("Device:C", "C6", "100nF", C0805, 241.3, 162.56, {"1": "+3V3", "2": "GND"})

    # ------------------------------------------------------------ bench MCU
    nets = {"GND": "GND", "3V3": "+3V3", "EN": "ESP_EN", "IO0": "ESP_IO0",
            "USB_D-": "USB_DN", "USB_D+": "USB_DP", "TXD0": "UART_TX", "RXD0": "UART_RX",
            GPIO_LED: "LED_DATA_3V3", GPIO_SDA: "I2C_SDA", GPIO_SCL: "I2C_SCL",
            GPIO_EXP[0]: "EXP_IO47", GPIO_EXP[1]: "EXP_IO48"}
    for n in range(N):
        nets[GPIO_HB[n]], nets[GPIO_AUX[n]] = f"HB{n + 1}", f"AUX{n + 1}"
        nets[GPIO_EN[n]], nets[GPIO_BOOT[n]] = f"EN{n + 1}", f"BOOT{n + 1}"
    for g in GPIO_NC:
        nets[g] = None
    P("RF_Module:ESP32-S3-WROOM-1", "U1", "ESP32-S3-WROOM-1-N8", "HIL_Rack:ESP32-S3-WROOM-1_HandSolder",
      132.08, 190.5, nets)
    # reset / boot
    P("Device:R", "R19", "10k", R0805, 190.5, 205.74, {"1": "+3V3", "2": "ESP_EN"})
    P("Device:C", "C12", "1uF", C0805, 198.12, 215.9, {"1": "ESP_EN", "2": "GND"})
    P("Switch:SW_Push", "SW1", "EN / RESET", "Button_Switch_THT:SW_PUSH_6mm", 213.36, 215.9,
      {"1": "ESP_EN", "2": "GND"})
    P("Device:R", "R20", "10k", R0805, 233.68, 205.74, {"1": "+3V3", "2": "ESP_IO0"})
    P("Switch:SW_Push", "SW2", "BOOT (IO0)", "Button_Switch_THT:SW_PUSH_6mm", 251.46, 215.9,
      {"1": "ESP_IO0", "2": "GND"})

    # ------------------------------------------------------------ LED level shifter
    P("74xGxx:74AHCT1G125", "U3", "74AHCT1G125", "Package_TO_SOT_SMD:SOT-23-5", 289.56, 152.4,
      {"1": "GND", "2": "LED_DATA_3V3", "3": "GND", "4": "LED_DATA_5V", "5": "+5V"})   # 1 /OE 2 A 4 Y
    P("Device:C", "C10", "100nF", C0805, 309.88, 162.56, {"1": "+5V", "2": "GND"})
    P("Device:R", "R16", "33R", R0805, 320.04, 162.56, {"1": "LED_DATA_5V", "2": "LED_DIN1"})

    # ------------------------------------------------------------ headers
    P("Connector:Conn_01x03_Pin", "J8", "UART0 (3V3, fallback)",
      "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", 284.48, 205.74,
      {"1": "UART_TX", "2": "UART_RX", "3": "GND"})
    P("Connector:Conn_01x06_Pin", "J7", "Expansion (I2C, 2 GPIO)",
      "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", 309.88, 208.28,
      {"1": "+3V3", "2": "GND", "3": "I2C_SDA", "4": "I2C_SCL", "5": "EXP_IO47", "6": "EXP_IO48"})
    P("Device:R", "R29", "4.7k", R0805, 330.2, 200.66, {"1": "+3V3", "2": "I2C_SDA"})
    P("Device:R", "R30", "4.7k", R0805, 337.82, 200.66, {"1": "+3V3", "2": "I2C_SCL"})

    # ------------------------------------------------------------ power flags
    for i, net in enumerate(("+5V", "GND", "V5_USB")):
        P("power:PWR_FLAG", f"#FLG0{7 + i}", "PWR_FLAG", "", 360.68 + 12.7 * i, 152.4, {"1": net},
          ref_hidden=True)

    gmap = "\n".join(f"  slot {n + 1}: HB {GPIO_HB[n]}  AUX {GPIO_AUX[n]}  EN {GPIO_EN[n]}  BOOT {GPIO_BOOT[n]}"
                     for n in range(N))
    sh.body += text(
        "Main board: bench controller ESP32-S3-WROOM-1-N8 (ESPHome / own firmware)\n"
        "Slot socket 1x06: 1 5V (DevKit -> diode-OR), 2 GND, 3 HB, 4 AUX, 5 EN, 6 BOOT\n"
        "HB/AUX: inputs (pulse_meter / edge capture). EN/BOOT: open-drain outputs, never drive high.\n"
        f"GPIO map:\n{gmap}\n"
        f"  WS2812 data {GPIO_LED} (-> 74AHCT1G125 -> 5V), I2C SDA {GPIO_SDA} SCL {GPIO_SCL}, "
        f"spare {GPIO_EXP[0]}/{GPIO_EXP[1]} on J7\n"
        "  USB IO19/IO20 (native USB-Serial/JTAG on J6), UART0 TXD0/RXD0 on J8, strapping IO0/IO3/IO45/IO46 unused\n"
        "Module N8 (no octal PSRAM). Hand-solder footprint: EPAD soldered from the back through the centre hole.",
        20.32, 236.22)
    SHEET.write_text(sh.render(file_uuid))
    print("wrote", SHEET, "symbols", len(sh.libs))


if __name__ == "__main__":
    main()
