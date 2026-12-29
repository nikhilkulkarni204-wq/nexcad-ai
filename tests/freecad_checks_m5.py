"""Run inside the FreeCAD Python console."""
import math
import sys

PROJECT = r"C:\Projects\nexcad-ai"
if PROJECT not in sys.path:
    sys.path.append(PROJECT)
for name in list(sys.modules):
    if name == "nexcad" or name.startswith("nexcad."):
        del sys.modules[name]

import FreeCAD as App
from nexcad.executor import create_plate


def check(label, ok):
    print(("PASS  " if ok else "FAIL  ") + label)


def volume_ok(part, length, width, thickness, hole):
    expected = (length * width - math.pi * hole ** 2) * thickness
    return part.Shape.isValid() and abs(part.Shape.Volume - expected) < 0.01


doc = App.newDocument("NexcadPlateTest")
plate = create_plate(100, 60, 8, 8, 10)
check("plate volume with four holes", volume_ok(plate, 100, 60, 8, 8))

plate.Base.Length = 140
plate.Base.Height = 12
doc.recompute()
check("holes follow plate edits", volume_ok(plate, 140, 60, 12, 8))
check("holes moved with the edge", abs(plate.Tool.Links[1].Placement.Base.x - 130) < 0.001)

plate.Tool.Links[0].Radius = 5
doc.recompute()
check("one radius edit changes all holes", volume_ok(plate, 140, 60, 12, 10))

count = len(doc.Objects)
try:
    create_plate(100, 60, 8, 8, 3)
    rejected = False
except ValueError:
    rejected = True
check("bad edge distance rejected", rejected and len(doc.Objects) == count)
