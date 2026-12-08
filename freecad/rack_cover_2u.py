"""Generate a 10" rack 2U blank cover panel (FreeCAD).

Run headless:
    flatpak run --command=FreeCADCmd org.freecad.FreeCAD rack_cover_2u.py

Produces rack_cover_2u.FCStd (parametric, driven by the "Params" spreadsheet)
plus rack_cover_2u.step and rack_cover_2u.stl next to this script.

Coordinates: X = panel width, Z = panel height, Y = thickness (front face at Y=0).
"""
import os

import FreeCAD as App
import Mesh
import Part

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "rack_cover_2u"

# --- Parameters (mm) --------------------------------------------------------
PARAMS = [
    # name, value, comment
    ("PanelWidth", 254.0, '10" rack panel width'),
    ("PanelHeight", 88.1, "2U = 88.9 mm minus 0.8 mm clearance"),
    ("Thickness", 4.0, "Panel thickness"),
    ("HoleSpacingX", 236.5, '10" rack mounting hole spacing (centre-centre)'),
    ("HoleSpacingZ", 76.2, "Outer holes of a 2U space (3 in)"),
    ("HoleDia", 6.4, "M6 clearance"),
    ("CutWidth", 200.0, "Centre cut-out width"),
    ("CutHeight", 60.0, "Centre cut-out height"),
]

doc = App.newDocument(NAME)

ss = doc.addObject("Spreadsheet::Sheet", "Params")
for row, (name, value, comment) in enumerate(PARAMS, start=1):
    ss.set(f"A{row}", name)
    ss.set(f"B{row}", f"={value} mm")
    ss.setAlias(f"B{row}", name)
    ss.set(f"C{row}", comment)
doc.recompute()

# Panel
panel = doc.addObject("Part::Box", "Panel")
panel.setExpression("Length", "Params.PanelWidth")
panel.setExpression("Width", "Params.Thickness")
panel.setExpression("Height", "Params.PanelHeight")

# Centre rectangular cut-out (made slightly thicker than the panel for a clean cut)
cut = doc.addObject("Part::Box", "CutOut")
cut.setExpression("Length", "Params.CutWidth")
cut.setExpression("Width", "Params.Thickness + 2 mm")
cut.setExpression("Height", "Params.CutHeight")
cut.setExpression(".Placement.Base.x", "(Params.PanelWidth - Params.CutWidth) / 2")
cut.setExpression(".Placement.Base.y", "-1 mm")
cut.setExpression(".Placement.Base.z", "(Params.PanelHeight - Params.CutHeight) / 2")

# Mounting holes: 2 per side
rot = App.Rotation(App.Vector(1, 0, 0), -90)  # cylinder axis along +Y
holes = []
for sx, side in ((-1, "L"), (1, "R")):
    for sz, pos in ((-1, "Bot"), (1, "Top")):
        h = doc.addObject("Part::Cylinder", f"Hole{side}{pos}")
        h.setExpression("Radius", "Params.HoleDia / 2")
        h.setExpression("Height", "Params.Thickness + 2 mm")
        h.Placement.Rotation = rot
        h.setExpression(".Placement.Base.x", f"Params.PanelWidth / 2 + ({sx}) * Params.HoleSpacingX / 2")
        h.setExpression(".Placement.Base.y", "-1 mm")
        h.setExpression(".Placement.Base.z", f"Params.PanelHeight / 2 + ({sz}) * Params.HoleSpacingZ / 2")
        holes.append(h)

tools = doc.addObject("Part::MultiFuse", "Tools")
tools.Shapes = [cut] + holes

cover = doc.addObject("Part::Cut", "RackCover2U")
cover.Base = panel
cover.Tool = tools

doc.recompute()

shape = cover.Shape
assert shape.isValid(), "resulting shape is invalid"
print(f"Volume: {shape.Volume:.1f} mm^3, faces: {len(shape.Faces)}")
print(f"BoundBox: {shape.BoundBox}")

doc.saveAs(os.path.join(HERE, f"{NAME}.FCStd"))
Part.export([cover], os.path.join(HERE, f"{NAME}.step"))
mesh = Mesh.Mesh(shape.tessellate(0.05))
mesh.write(os.path.join(HERE, f"{NAME}.stl"))
print("Saved", NAME)
