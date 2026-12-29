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

passed = 0
for text, expected in CASES:
    start = time.time()
    try:
        got, note = interpret(text), ""
    except ValueError as error:
        got, note = None, str(error)
    ok = got == expected
    passed += ok
    print("PASS" if ok else "FAIL", f"{time.time() - start:5.1f}s", text, "->", got, note)
print(f"{passed}/{len(CASES)} passed")
