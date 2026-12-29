"""Run inside the FreeCAD Python console."""
import math
import os
import sys
import tempfile

PROJECT = r"C:\Projects\nexcad-ai"
if PROJECT not in sys.path:
    sys.path.append(PROJECT)

import FreeCAD as App
import Part
from nexcad.executor import create_shaft


def check(label, ok):
    print(("PASS  " if ok else "FAIL  ") + label)


def size_ok(shape, length):
    box = shape.optimalBoundingBox(False)
    got = (box.XLength, box.YLength, box.ZLength); print("      measured", got)
    return all(abs(a - b) < 0.001 for a, b in zip(got, (20, 20, length)))


def volume_ok(shape, length):
    return abs(shape.Volume - math.pi * 10 ** 2 * length) < 0.01


doc = App.newDocument("NexcadTest")
shaft = create_shaft(20, 100)
check("size 20 x 20 x 100", size_ok(shaft.Shape, 100))
check("volume", volume_ok(shaft.Shape, 100))

shaft.Height = 120
doc.recompute()
check("length edit to 120", size_ok(shaft.Shape, 120) and volume_ok(shaft.Shape, 120))

count = len(doc.Objects)
for bad in (0, -5):
    try:
        create_shaft(bad, 100)
        rejected = False
    except ValueError:
        rejected = True
    check(f"diameter {bad} rejected", rejected and len(doc.Objects) == count)

path = os.path.join(tempfile.gettempdir(), "nexcad_shaft.step")
shaft.Shape.exportStep(path)
loaded = Part.read(path)
check("STEP round trip", size_ok(loaded, 120) and volume_ok(loaded, 120))
