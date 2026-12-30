import json
import unittest
import numpy as np

import morph_cell as m
import morph_eval as e


class Morph(unittest.TestCase):
    def test_usps_parser(self):
        raw = b" ".join(str(i).encode()+b":"+v for i, v in enumerate(
            [b"1",b"0"]+[b"-1"]*254, 1))
        t = e.usps_image(b"hidden "+raw)
        np.testing.assert_array_equal(t, e.usps_image(b"10 "+raw))
        self.assertEqual(t[0, 0], 255)
        self.assertEqual(t[0, 1], 127)
        self.assertEqual(t[1, 0], 0)
        with self.assertRaises(ValueError):
            e.usps_image(b"1 "+raw.replace(b"4:", b"5:"))

    def test_component_and_shear(self):
        x = np.zeros((28, 28), "u1")
        x[8:16, 10:15] = 255
        noisy = x.copy()
        noisy[0, 0] = 32
        np.testing.assert_array_equal(m.remove_dust(noisy), x)
        np.testing.assert_array_equal(m.shear(x), x)
        np.testing.assert_array_equal(m.frame28(np.full_like(x, 255)), 16)
        a = m.old.additions()[0][3]
        np.testing.assert_array_equal(m.prepare(m.ink8(a))[0], a)

    def test_loops(self):
        x = np.zeros((16, 16), "u1")
        x[1:15, 5] = 255
        x[1:7, 5:11] = 255
        x[2:6, 6:10] = 0
        a = m.features(x)
        self.assertEqual(a[m.TYPES.index("upper")], 3)
        x[9:15, 5:11] = 255
        x[10:14, 6:10] = 0
        b = m.features(x)
        self.assertEqual(b[m.TYPES.index("double")], 3)
        f = m.factors(np.stack([a, b]))
        self.assertLess(f[0, 9], f[0, 7])
        self.assertLess(f[1, 8], f[1, 9])

    def test_readout(self):
        z = np.array([[0, 0]+[50]*8,[2**32-1]*9+[2**32-2]], dtype="i8")
        self.assertEqual(m.verify(z, [-1, 9])["calls"], 2)
        with self.assertRaises(ArithmeticError):
            m.verify(z+1, [-1, 9])

    def test_constant(self):
        x = np.zeros((2, 16, 16), dtype="u1")
        x[1] = 255
        pred, _, _ = m.run(x)
        np.testing.assert_array_equal(pred[m.MAIN], -1)
        np.testing.assert_array_equal(pred["cautious"], -1)

    def test_summaries_if_available(self):
        for name, n in e.COUNT.items():
            src = e.HERE/f"morph_{name}_results.json"
            if not src.exists():
                continue
            report = json.loads(src.read_bytes())
            self.assertEqual(report["meta"]["hia_calls"], n)
            self.assertEqual(report["meta"]["responses"]["disagreed_with_logical"], 0)
            arms = report["arms"]
            self.assertEqual(set(arms), set(m.KEYS))
            base = arms[e.BASE]["correct"]
            for key, r in arms.items():
                matrix = np.array(r["true_by_pred_then_reject"])
                self.assertEqual(r["n"], n)
                self.assertEqual(int(matrix.trace()), r["correct"])
                self.assertEqual(r["wrong"]+r["correct"]+r["abstained"], n)
                self.assertEqual(r["correct"]-base, r["gained_vs_base"]-r["lost_vs_base"])
                self.assertEqual(r["correct"]-base, sum(r["delta_by_class"]))
                self.assertEqual(arms[e.MAIN]["correct"]-r["correct"],
                                 r["primary_only_right"]-r["comparator_only_right"])


if __name__ == "__main__":
    unittest.main()
