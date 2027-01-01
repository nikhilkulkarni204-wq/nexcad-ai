import unittest

from nexcad.interpreter import check_reply, interpret, name_diameter, normalize


def reply(d, l, op="shaft"):
    return {"op": op, "diameter_mm": d, "length_mm": l}


class ReplyCheckTests(unittest.TestCase):
    def test_accepts(self):
        for text, d, l in (("100 mm shaft, 20 mm diameter", 20, 100),
                           ("rod radius 10 length 5 cm", 20, 50),
                           ("pin 1 inch dia, 2 inches long", 25.4, 50.8)):
            self.assertEqual(check_reply(text, reply(d, l)), (d, l))

    def test_rejects(self):
        for text, r in (("a shaft 20 mm thick", reply(20, 100)),
                        ("a shaft 20 mm thick", reply(20, 20)),
                        ("shaft 100 long", reply(None, 100)),
                        ("a box 10 by 20", reply(10, 20, "unsupported")),
                        ("shaft 2 cm dia 100 long", reply(2, 100))):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_reply(text, r)

    def test_modify(self):
        self.assertEqual(check_reply("make it 12 cm long", reply(None, 120, "modify")),
                         ("set", None, 120))
        for text, r in (("make it 10 mm longer", reply(None, 10, "modify")),
                        ("increase length by 5", reply(None, 5, "modify")),
                        ("make it long", reply(None, None, "modify")),
                        ("change diameter to 25", reply(30, None, "modify"))):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_reply(text, r)

    def test_never_drops_requirements(self):
        with self.assertRaisesRegex(ValueError, "threads"):
            interpret("threaded Design me a shaft of 300mm long 28 diemer on one end put 6 spindles of 80mm length 3 mm thickness and 4mm depth")  # refused before the model is asked
        with self.assertRaisesRegex(ValueError, "could not use"):
            check_reply("shaft 28 dia 300 long with 6 things", reply(28, 300))

    def test_everyday_wording(self):
        self.assertEqual(normalize("Rod half a metre long"), "rod 500 mm long")
        self.assertEqual(normalize("100 by 60 by 8"), "100 x 60 x 8")
        self.assertEqual(normalize("two shafts at one end"), "2 shafts at one end")
        self.assertEqual(normalize("2 cm thick, 1 inch dia"), "20 mm thick, 25.4 mm dia")
        self.assertEqual(normalize("10 x 6 x 0.8 cm"), "100 mm x 60 mm x 8 mm")
        with self.assertRaisesRegex(ValueError, "holes"):
            interpret("shaft 30 dia 100 long with a hole")

    def test_thick_means_diameter_only_on_round_parts(self):
        self.assertEqual(name_diameter("rod 20 mm thick", False), "rod 20 mm diameter")
        for text, selected in (("plate 8 mm thick", False), ("make it 12 mm thick", True)):
            self.assertEqual(name_diameter(text, selected), text)


if __name__ == "__main__":
    unittest.main()
