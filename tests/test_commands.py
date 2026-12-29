import unittest

from nexcad.commands import validate_shaft


class ShaftInputTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_shaft(20, 100), (20.0, 100.0))

    def test_invalid(self):
        for bad in (0, -1, "20", None, True, float("nan"), float("inf"), 20000):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    validate_shaft(bad, 100)
                with self.assertRaises(ValueError):
                    validate_shaft(20, bad)


if __name__ == "__main__":
    unittest.main()
