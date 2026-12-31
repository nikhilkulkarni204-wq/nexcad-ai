import unittest

from nexcad.commands import parse_plate
from nexcad.interpreter import check_edit, check_plate

GOOD = {"op": "plate", "hole_count": 4, "length_mm": 100, "width_mm": 60,
        "thickness_mm": 8, "hole_diameter_mm": 8, "edge_distance_mm": 10}


class PlateTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_plate("plate l=100 w=60 t=8 h=8 e=10"),
                         (100, 60, 8, 8, 10))
        for text in ("plate l=100 w=60 t=8 h=8", "plate l=100 w=60 t=8 h=8 e=4",
                     "plate l=30 w=30 t=5 h=10 e=10"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_plate(text)

    def test_reply(self):
        for text in ("100 x 60 x 8 mm plate with four 8 mm holes, 10 mm from edges",
                     "plate 10 x 6 x 0.8 cm, 4 holes 8 mm, 10 mm from edges"):
            self.assertEqual(check_plate(text, GOOD), ("plate", 100, 60, 8, 8, 10))
        # thickness was never typed, so a model that invents it is refused
        with self.assertRaises(ValueError):
            check_plate("plate 100 x 60 with four 8 mm holes 10 mm in", GOOD)
        with self.assertRaises(ValueError):
            check_plate("100 x 60 x 8 plate with four M8 holes 10 in", GOOD)

    def test_edit(self):
        reply = {"op": "edit", "length_mm": 140}
        self.assertEqual(check_edit("make it 140 mm long", reply), ("edit", {"l": 140}))
        for text in ("make it 140 mm longer", "make it long"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_edit(text, reply)


if __name__ == "__main__":
    unittest.main()
