import unittest

from nexcad.commands import parse_command, validate_shaft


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

    def test_parse(self):
        for text in ("shaft d=20 l=100", " Shaft L = 100mm D=20 "):
            self.assertEqual(parse_command(text), (20.0, 100.0))

    def test_parse_rejects(self):
        for text in ("", "box d=1 l=1", "shaft d=20", "shaft d=20 l=abc",
                     "shaft d=20 d=30 l=5", "shaft d=-2 l=10", "shaft d=20 l=100 x=1"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_command(text)


if __name__ == "__main__":
    unittest.main()
