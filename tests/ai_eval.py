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
