import unittest

from nexcad import features
from nexcad.interpreter import check_feature


class FeatureTests(unittest.TestCase):
    def test_parse(self):
        for text in ("spline d=28 l=300 n=6 w=3 t=4 sl=80", "bush od=40 id=25 l=60",
                     "chamfer d=20 l=100 c=1", "flange d=120 t=10 n=6 h=10 pcd=90 b=0"):
            self.assertEqual(features.command(*features.parse(text)), text)
        for bad in ("bush od=20 id=25 l=60", "chamfer d=20 l=100 c=10",
                    "spline d=28 l=300 n=6 w=12 t=4 sl=80",
                    "flange d=100 t=10 n=6 h=10 pcd=95", "bush od=40 l=60"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    features.parse(bad)

    def test_reply(self):
        reply = {"op": "bush", "outer_diameter_mm": 40, "inner_diameter_mm": 25,
                 "length_mm": 60}
        self.assertEqual(check_feature("bush", "bush 40 outer 25 inner 60 long", reply)[1], "bush")
        for text in ("bush 40 outer 60 long", "bush 40 outer 25 inner 60 long, 3 off"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_feature("bush", text, reply)


if __name__ == "__main__":
    unittest.main()
