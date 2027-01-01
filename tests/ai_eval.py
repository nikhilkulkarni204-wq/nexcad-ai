"""Tries the real local model. Run: python tests/ai_eval.py"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nexcad.interpreter import interpret

CASES = [
    ("Create a cylindrical shaft with 100 mm length and 20 mm diameter.", (20, 100)),
    ("make a 20 mm dia rod, 150 mm long", (20, 150)),
    ("I need a pin of radius 4 and length 30", (8, 30)),
    ("shaft 3 cm diameter and 12 cm long", (30, 120)),
    ("make a shaft 50 mm long", None),
    ("create a bracket with four holes", None),
    ("hollow tube 30 mm outer diameter, 100 mm long", None),
    ("make it 120 mm long", ("set", None, 120)),
    ("change the diameter to 25", ("set", 25, None)),
    ("make it 10 mm longer", None),
    ("make a 100 x 60 x 8 mm plate with four 8 mm holes, 10 mm from the edges",
     ("plate", 100, 60, 8, 8, 10)),
    ("plate 120 mm long, 80 mm wide, 6 mm thick, 4 holes of 10 mm diameter, "
     "15 mm from each edge", ("plate", 120, 80, 6, 10, 15)),
    ("make a plate 100 x 60 mm with four 8 mm holes", None),
]
CASES.append(("Design me a shaft of 300mm long 28 diemer on one end put 6 spindles of 80mm length 3 mm thickness and 4mm depth",
              ("feature", "spline", dict(d=28, l=300, n=6, w=3, t=4, sl=80))))
CASES += [
    ("make a shaft 28 mm diameter, 300 mm long, with a keyway 8 mm wide, 4 mm deep "
     "and 50 mm long at one end", ("keyshaft", 28, 300, 8, 4, 50)),
    ("120 mm long shaft of 20 dia with a 6 wide 3.5 deep keyway, keyway length 30",
     ("keyshaft", 20, 120, 6, 3.5, 30)),
    ("shaft 28 mm dia 300 long with a keyway", None),
]
CASES += [
    ("stepped shaft: 28 mm diameter for 200 mm, then 22 mm diameter for 100 mm",
     ("steps", [(28, 200), (22, 100)])),
    ("make a stepped shaft with 3 steps: 20 dia 40 long, 30 dia 100 long, 20 dia 40 long",
     ("steps", [(20, 40), (30, 100), (20, 40)])),
    ("stepped shaft 28 mm and 22 mm diameter", None),
]
CASES += [
    ("30 mm thick rod 200 mm long", (30, 200)),
    ("i want a rod 2 cm thick and half a metre long", (20, 500)),
    ("shaft 300mm long 28 diemer", (28, 300)),
    ("two shafts of 20 dia 100 long", None),
    ("shaft 30 dia 100 long with a hole through it", None),
    ("plate 100 by 60 by 8 with four holes of 8 at 10 from edges",
     ("plate", 100, 60, 8, 8, 10)),
]
CASES += [
    ("bush 40 outer dia, 25 inner dia, 60 long", ("feature", "bush", dict(od=40, id=25, l=60))),
    ("hollow shaft 50 mm outside 30 mm inside and 200 mm long",
     ("feature", "bush", dict(od=50, id=30, l=200))),
    ("shaft 20 dia 100 long with 1 mm chamfer", ("feature", "chamfer", dict(d=20, l=100, c=1))),
    ("flange 120 dia, 10 thick, 6 holes of 10 on 90 pcd",
     ("feature", "flange", dict(d=120, t=10, n=6, h=10, pcd=90, b=0))),
    ("flange of 150 mm diameter 12 mm thick with 40 mm bore and 4 holes of 12 mm on 110 mm bolt circle",
     ("feature", "flange", dict(d=150, t=12, n=4, h=12, pcd=110, b=40))),
    ("shaft 28 dia 300 long with 6 splines, 3 wide, 4 deep, 80 long",
     ("feature", "spline", dict(d=28, l=300, n=6, w=3, t=4, sl=80))),
]
PLATE_EDITS = [
    ("make it 140 mm long", ("edit", {"l": 140})),
    ("change the holes to 10 mm", ("edit", {"h": 10})),
    ("make the plate 12 mm thick and 80 mm wide", ("edit", {"t": 12, "w": 80})),
]
CASES = [(t, e, False) for t, e in CASES] + [(t, e, True) for t, e in PLATE_EDITS]

passed = 0
for text, expected, plate_selected in CASES:
    start = time.time()
    try:
        got, note = interpret(text, plate_selected), ""
    except ValueError as error:
        got, note = None, str(error)
    ok = got == expected
    passed += ok
    print("PASS" if ok else "FAIL", f"{time.time() - start:5.1f}s", text, "->", got, note)
print(f"{passed}/{len(CASES)} passed")
