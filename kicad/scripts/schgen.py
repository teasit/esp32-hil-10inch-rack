"""Small helpers to write KiCad 10 schematics as text (used by gen_main_sheet.py / gen_carrier_sheets.py).

Style: every symbol pin gets a 2.54 mm wire stub with a local label (no global power symbols:
nets stay sheet-local, see CLAUDE.md). Library symbols are embedded flattened ("extends" resolved),
hidden power_in pins are turned passive so they do not create implicit global nets.
"""
import re
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # kicad/
SYS_SYM = Path("/usr/share/kicad/symbols")
LOCAL_LIBS = {"HIL_DevKits": HERE / "libs/HIL_DevKits.kicad_sym",
              "Espressif_DevKits": HERE / "libs/Espressif_DevKits.kicad_sym"}
PROJECT = "esp32-hil-10inch-rack"


def u():
    return str(uuid.uuid4())


def font(size=1.27):
    return f"(effects (font (size {size} {size})))"


def children(text, start, end):
    """spans (s, e, tag) of the direct child lists of the s-expression text[start:end]"""
    out, depth, i, s = [], 0, start, None
    in_str = False
    while i < end:
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
            if depth == 2:
                s = i
        elif ch == ")":
            if depth == 2:
                tag = re.match(r"\(([\w_]+)", text[s:s + 40]).group(1)
                out.append((s, i + 1, tag))
            depth -= 1
        i += 1
    return out


def top_nodes(text):
    return children(text, 0, len(text))


def _lib_block(libfile, name):
    t = Path(libfile).read_text()
    for s, e, tag in top_nodes(t):
        if tag == "symbol" and t[s:e].startswith(f'(symbol "{name}"'):
            return t[s:e]
    raise KeyError(f"{name} not in {libfile}")


def load_symbol(lib_id):
    """flattened symbol block named lib_id, ready for a schematic's lib_symbols"""
    lib, name = lib_id.split(":")
    libfile = LOCAL_LIBS.get(lib, SYS_SYM / f"{lib}.kicad_sym")
    blk = _lib_block(libfile, name)
    m = re.search(r'\(extends "([^"]+)"\)', blk)
    if m:
        parent = m.group(1)
        pblk = _lib_block(libfile, parent)
        # child properties override the parent's
        cprops = {re.match(r'\(property "([^"]+)"', blk[s:e]).group(1): blk[s:e]
                  for s, e, tag in children(blk, 0, len(blk)) if tag == "property"}
        out, last = "", 0
        for s, e, tag in children(pblk, 0, len(pblk)):
            if tag == "property":
                key = re.match(r'\(property "([^"]+)"', pblk[s:e]).group(1)
                if key in cprops:
                    out += pblk[last:s] + cprops.pop(key)
                    last = e
        out += pblk[last:]
        if cprops:                                   # properties only the child has
            k = out.index("(property")
            out = out[:k] + "\n\t\t".join(cprops.values()) + "\n\t\t" + out[k:]
        blk = out.replace(f'(symbol "{parent}_', f'(symbol "{name}_')
        blk = blk.replace(f'(symbol "{parent}"', f'(symbol "{name}"', 1)
    blk = blk.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
    return re.sub(r'\(pin power_in (line\s*\(at [-\d. ]+\)\s*\(length [\d.]+\)\s*\(hide yes\))',
                  r'(pin passive \1', blk)


PIN_RE = re.compile(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*\(length ([\d.]+)\)\s*'
                    r'(\(hide yes\)\s*)?\(name "([^"]*)".*?\(number "([^"]*)"', re.S)


def pins_of(symtext):
    return [dict(type=m[1], x=float(m[2]), y=float(m[3]), a=int(m[4]), hidden=bool(m[6]), name=m[7], num=m[8])
            for m in PIN_RE.finditer(symtext)]


def instance(lib_id, ref, value, fp, x, y, pins, path, ref_hidden=False, props=None):
    h = " (hide yes)" if ref_hidden else ""
    s = (f'\t(symbol (lib_id "{lib_id}") (at {x} {y} 0) (unit 1)\n'
         f'\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{u()}")\n'
         f'\t\t(property "Reference" "{ref}" (at {x} {round(y - 3.81, 2)} 0){h} {font()})\n'
         f'\t\t(property "Value" "{value}" (at {x} {round(y + 3.81, 2)} 0) {font()})\n'
         f'\t\t(property "Footprint" "{fp}" (at {x} {y} 0) (hide yes) {font()})\n'
         f'\t\t(property "Datasheet" "" (at {x} {y} 0) (hide yes) {font()})\n')
    for k, v in (props or {}).items():
        s += f'\t\t(property "{k}" "{v}" (at {x} {y} 0) (hide yes) {font()})\n'
    for num in sorted({p["num"] for p in pins}, key=lambda v: (len(v), v)):
        s += f'\t\t(pin "{num}" (uuid "{u()}"))\n'
    s += f'\t\t(instances (project "{PROJECT}" (path "{path}" (reference "{ref}") (unit 1))))\n\t)\n'
    return s


def stub_label(px, py, a, net):
    """wire 2.54 mm away from the pin end, label at its outer end. a = lib pin angle"""
    d = {0: (-2.54, 0, 180, "right"), 180: (2.54, 0, 0, "left"),
         90: (0, 2.54, 270, "right"), 270: (0, -2.54, 90, "left")}[a]
    lx, ly = round(px + d[0], 2), round(py + d[1], 2)
    return (f'\t(wire (pts (xy {px} {py}) (xy {lx} {ly})) (stroke (width 0) (type default)) (uuid "{u()}"))\n'
            f'\t(label "{net}" (at {lx} {ly} {d[2]}) (effects (font (size 1.27 1.27)) (justify {d[3]} bottom)) '
            f'(uuid "{u()}"))\n')


def no_connect(px, py):
    return f'\t(no_connect (at {px} {py}) (uuid "{u()}"))\n'


def text(s, x, y, size=1.27):
    s = s.replace('"', "'").replace("\n", "\\n")
    return (f'\t(text "{s}" (at {x} {y} 0) (effects (font (size {size} {size})) (justify left top)) '
            f'(uuid "{u()}"))\n')


class Sheet:
    """collects lib symbols + body; place() wires every pin to the net given in `nets`"""

    def __init__(self, path):
        self.path, self.libs, self.body = path, {}, ""

    def place(self, lib_id, ref, value, fp, x, y, nets, ref_hidden=False, props=None):
        """nets: {pin number or pin name: net | None (= no-connect)}; unlisted visible pins -> error"""
        if lib_id not in self.libs:
            self.libs[lib_id] = load_symbol(lib_id)
        pins = pins_of(self.libs[lib_id])
        self.body += instance(lib_id, ref, value, fp, x, y, pins, self.path, ref_hidden, props)
        seen = set()
        for p in pins:
            key = (p["x"], p["y"])
            if key in seen:
                continue
            seen.add(key)
            net = nets.get(p["num"], nets.get(p["name"], "?"))
            if net == "?":
                if p["type"] == "no_connect":
                    continue
                raise KeyError(f"{ref}: pin {p['num']} ({p['name']}) not assigned")
            px, py = round(x + p["x"], 2), round(y - p["y"], 2)
            self.body += no_connect(px, py) if net is None else stub_label(px, py, p["a"], net)

    def render(self, sheet_uuid, paper="A3"):
        libs = "\n".join(self.libs.values())
        return (f'(kicad_sch\n\t(version 20260101)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
                f'\t(uuid "{sheet_uuid}")\n\t(paper "{paper}")\n\t(lib_symbols\n{libs}\n\t)\n{self.body}'
                f'\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n')
