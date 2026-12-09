#!/usr/bin/env python3
"""Generate kicad/main_board.kicad_sch (bench controller = ESP32-S3-WROOM-1-N8).

Rewrites the whole sheet (same file/sheet UUID, so the root sheet block stays valid).
LCSC numbers of the previous sheet are kept where value + footprint did not change.
KiCad must have the schematic closed. Usage: python3 kicad/scripts/gen_main_sheet.py

Bench MCU: ESP32-S3-WROOM-1-N8 (no octal PSRAM -> IO35..37 free), hand-solder footprint
HIL_Rack:ESP32-S3-WROOM-1_HandSolder (long pads, EPAD soldered through a hole from the back).
Flashing over native USB (USB-C J6, IO19/20, data only - VBUS unused), UART0 header as fallback,
BOOT/EN buttons.
Power: DC jack J9 on the front panel (5.5x2.1 mm, centre +, 12 V nominal, 9..24 V) -> polyfuse ->
reverse-polarity Schottky -> TVS -> TRACO TSR3-2450N (5 V / 3 A SIP module) -> +5V rail.
The DevKits are powered from the main board: per slot an AP2171W current-limited switch (on by
default via EN pull-up, bench can switch it off = power-cycle, shared open-drain fault line).
USB cables from the hub must not carry VBUS (data-only cables), see README.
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
GPIO_PWR = ["IO39", "IO40", "IO41", "IO42"]   # slot power switch EN (high = on, pulled up)
GPIO_FAULT = "IO35"                           # shared ~FLG of the 4 switches (low = over-current)
GPIO_VSENSE = "IO3"                           # ADC1_CH2: input voltage / 11
GPIO_NC = ["IO45", "IO46", "IO36", "IO37"]

# hand-solder variants (longer pads) everywhere - the board is assembled with an iron
R0805 = "Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder"
C0805 = "Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder"
C1206 = "Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"
SMA = "Diode_SMD:D_SMA_Handsoldering"
F1812 = "Fuse:Fuse_1812_4532Metric_Pad1.30x3.40mm_HandSolder"
SOT235 = "Package_TO_SOT_SMD:SOT-23-5_HandSoldering"
CP63 = "Capacitor_SMD:CP_Elec_6.3x7.7"


def fp_key(fp):
    """footprint name without the hand-solder suffix (LCSC part is the same)"""
    fp = re.sub(r"_Pad[\d.]+x[\d.]+mm_HandSolder$", "", fp or "")
    return re.sub(r"_Hand[Ss]oldering$", "", fp)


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
            out[(g.get("Value"), fp_key(g.get("Footprint")))] = g["LCSC"]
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
        if (value, fp_key(fp)) in lcsc:
            props["LCSC"] = lcsc[(value, fp_key(fp))]
        sh.place(lib_id, ref, value, fp, x, y, nets, props=props, **kw)

    # ------------------------------------------------------------ slots (top row)
    for n in range(1, N + 1):
        bx = 20.32 + (n - 1) * 96.52
        P("Connector:Conn_01x06_Socket", f"J{n}", f"Slot {n} (B2B 1x06 socket)",
          "Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical", bx + 12.7, 53.34,
          {"1": f"V5_S{n}", "2": "GND", "3": f"HB_S{n}", "4": f"AUX_S{n}", "5": f"EN_S{n}", "6": f"BOOT_S{n}"})
        # slot power switch: +5V -> V5_Sn, on by default (EN pull-up), bench can switch it off
        P("Power_Management:AP2171W", f"U{n + 3}", "AP2171W", SOT235, bx + 38.1, 33.02,
          {"1": f"V5_S{n}", "2": "GND", "3": "PWR_FAULT", "4": f"PWR_EN{n}", "5": "+5V"})
        P("Device:R", f"R{n + 30}", "100k", R0805, bx + 22.86, 22.86, {"1": "+3V3", "2": f"PWR_EN{n}"})
        P("Device:C", f"C{n + 12}", "10uF", C0805, bx + 58.42, 38.1, {"1": f"V5_S{n}", "2": "GND"})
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

    # ------------------------------------------------------------ USB-C (data only, VBUS unused)
    P("Connector:USB_C_Receptacle_USB2.0_16P", "J6", "USB-C (flash/debug, data only)",
      "Connector_USB:USB_C_Receptacle_GCT_USB4085", 33.02, 167.64,
      {"A1": "GND", "A4": None, "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP",
       "A7": "USB_DN", "B7": "USB_DN", "A8": None, "B8": None, "SH": "GND"})
    P("Device:R", "R17", "5.1k", R0805, 60.96, 190.5, {"1": "CC1", "2": "GND"})
    P("Device:R", "R18", "5.1k", R0805, 68.58, 190.5, {"1": "CC2", "2": "GND"})

    # ------------------------------------------------------------ DC input (front-panel jack) -> 5 V
    P("Connector:Barrel_Jack_Switch", "J9", "DC in 9-24V (5.5x2.1, centre +)",
      "Connector_BarrelJack:BarrelJack_CUI_PJ-102AH_Horizontal", 401.32, 40.64,
      {"1": "VIN_RAW", "2": "GND", "3": None})
    P("Device:Polyfuse", "F1", "PTC 2A hold 30V (1812)", F1812, 416.56, 33.02,
      {"1": "VIN_RAW", "2": "VIN_F"})
    P("Device:D_Schottky", "D1", "SS34 (reverse polarity)", SMA, 429.26, 25.4, {"1": "VIN", "2": "VIN_F"})
    P("Device:D_TVS", "D2", "SMAJ24CA", SMA, 444.5, 40.64, {"1": "VIN", "2": "GND"})
    P("Device:C_Polarized", "C18", "47uF 35V", CP63, 454.66, 40.64, {"1": "VIN", "2": "GND"})
    P("Device:C", "C19", "10uF 50V", C1206, 464.82, 40.64, {"1": "VIN", "2": "GND"})
    P("Converter_DCDC:TSR3-2450N", "U8", "TSR3-2450N (5V 3A)", "Converter_DCDC:Converter_DCDC_TRACO_TSR2-24xxN_TSR2-24xxxN_THT",
      485.14, 25.4, {"1": "VIN", "2": "GND", "3": "+5V"})
    P("Device:C", "C20", "22uF", C1206, 505.46, 40.64, {"1": "+5V", "2": "GND"})
    P("Device:C", "C21", "22uF", C1206, 515.62, 40.64, {"1": "+5V", "2": "GND"})
    # input voltage sense (IO3 = ADC1_CH2): 24 V -> 2.2 V
    P("Device:R", "R36", "100k", R0805, 434.34, 63.5, {"1": "VIN", "2": "VSENSE"})
    P("Device:R", "R37", "10k", R0805, 441.96, 63.5, {"1": "VSENSE", "2": "GND"})
    P("Device:C", "C17", "100nF", C0805, 449.58, 63.5, {"1": "VSENSE", "2": "GND"})
    # shared over-current flag of the slot switches
    P("Device:R", "R35", "10k", R0805, 459.74, 63.5, {"1": "+3V3", "2": "PWR_FAULT"})

    # ------------------------------------------------------------ 3V3 regulator
    P("Regulator_Linear:AP2112K-3.3", "U2", "AP2112K-3.3", SOT235, 203.2, 152.4,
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
        nets[GPIO_PWR[n]] = f"PWR_EN{n + 1}"
    nets[GPIO_FAULT], nets[GPIO_VSENSE] = "PWR_FAULT", "VSENSE"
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
    P("74xGxx:74AHCT1G125", "U3", "74AHCT1G125", SOT235, 289.56, 152.4,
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
    for i, net in enumerate(("GND", "VIN")):
        P("power:PWR_FLAG", f"#FLG0{7 + i}", "PWR_FLAG", "", 360.68 + 12.7 * i, 152.4, {"1": net},
          ref_hidden=True)

    gmap = "\n".join(f"  slot {n + 1}: HB {GPIO_HB[n]}  AUX {GPIO_AUX[n]}  EN {GPIO_EN[n]}  BOOT {GPIO_BOOT[n]}"
                     f"  POWER {GPIO_PWR[n]}" for n in range(N))
    sh.body += text(
        "Main board: bench controller ESP32-S3-WROOM-1-N8 (ESPHome / own firmware)\n"
        "Power: DC jack (front panel, 9-24 V, 12 V nominal) -> TSR3-2450N -> +5V for bench, LEDs and all slots.\n"
        "Slot socket 1x06: 1 5V (main board -> DevKit via AP2171W switch), 2 GND, 3 HB, 4 AUX, 5 EN, 6 BOOT\n"
        "DevKit USB = data only (VBUS must not be connected, or DevKit 5V and hub VBUS fight).\n"
        "HB/AUX: inputs (pulse_meter / edge capture). EN/BOOT: open-drain outputs, never drive high.\n"
        f"GPIO map:\n{gmap}\n"
        f"  slot power fault (shared, low active) {GPIO_FAULT}, input voltage sense {GPIO_VSENSE} (VIN/11)\n"
        f"  WS2812 data {GPIO_LED} (-> 74AHCT1G125 -> 5V), I2C SDA {GPIO_SDA} SCL {GPIO_SCL}, "
        f"spare {GPIO_EXP[0]}/{GPIO_EXP[1]} on J7\n"
        "  USB IO19/IO20 (native USB-Serial/JTAG on J6), UART0 TXD0/RXD0 on J8, strapping IO0/IO45/IO46 unused\n"
        "Module N8 only (IO35 is used: no octal-PSRAM N8R8). Hand-solder footprint: EPAD soldered from the back.",
        20.32, 236.22)
    SHEET.write_text(sh.render(file_uuid, paper="A2"))
    print("wrote", SHEET, "symbols", len(sh.libs))


if __name__ == "__main__":
    main()
