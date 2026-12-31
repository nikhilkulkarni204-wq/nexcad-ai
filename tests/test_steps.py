import unittest

from nexcad.commands import parse_steps
from nexcad.interpreter import check_steps


def reply(*pairs):
    return {"op": "steps",
            "sections": [{"diameter_mm": d, "length_mm": l} for d, l in pairs]}


class StepTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_steps("steps 28x200 22x100"), [(28, 200), (22, 100)])
        for bad in ("steps 28x200", "steps 28x200 0x10", "steps 28 200"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_steps(bad)

    def test_reply(self):
        text = "2 steps: 28 dia 200 long then 22 dia 100 long"
        self.assertEqual(check_steps(text, reply((28, 200), (22, 100))),
                         ("steps", [(28, 200), (22, 100)]))
        for bad_text, r in (("28 then 22 diameter", reply((28, 200), (22, 100))),
                            (text + " and 5 more", reply((28, 200), (22, 100))),
                            (text, reply((28, None), (22, 100)))):
            with self.subTest(text=bad_text):
                with self.assertRaises(ValueError):
                    check_steps(bad_text, r)


if __name__ == "__main__":
    unittest.main()
