import unittest

from nexcad.commands import parse_keyway
from nexcad.interpreter import check_keyway

GOOD = {"op": "keyshaft", "diameter_mm": 28, "length_mm": 300,
        "keyway_width_mm": 8, "keyway_depth_mm": 4, "keyway_length_mm": 50}
TEXT = "shaft 28 dia 300 long, keyway 8 wide 4 deep 50 long"


class KeywayTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_keyway("shaft d=28 l=300 kw=8 kd=4 kl=50"),
                         (28, 300, 8, 4, 50))
        for bad in ("kd=14 kw=8 kl=50", "kd=0.1 kw=8 kl=50", "kd=4 kw=8 kl=400",
                    "kd=4 kw=8"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_keyway("shaft d=28 l=300 " + bad)

    def test_reply(self):
        self.assertEqual(check_keyway(TEXT, GOOD), ("keyshaft", 28, 300, 8, 4, 50))
        for text in (TEXT + " and 6 other things", TEXT + " on both ends"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_keyway(text, GOOD)


if __name__ == "__main__":
    unittest.main()
