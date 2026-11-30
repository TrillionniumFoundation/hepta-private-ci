"""Manufactured exact arithmetic, raw-word parser and failure-prefix controls."""
from fractions import Fraction
import hashlib
import struct
import unittest
import channel_attribution as C
import read_inputs as R


def fixture():
    a = [[0.0]*147 for _ in range(2)]
    a[0][0], a[0][49] = 1.0, -1.0
    a[1][98], a[1][49] = 1.0, -1.0
    ids = [{"world_index": 7, "node": i, "winner": w, "rival": r,
            "strict_tie_margin_required": w > r}
           for i, (w, r) in enumerate(((1, 2), (3, 2)))]
    return a, [4.0, 5.0], [2.0, 1.0], ids


class Controls(unittest.TestCase):
    def test_known_three_block_identity_and_exact_input_words(self):
        aggregate, private = C.attribute(*fixture())
        self.assertEqual([C.unpack(x["squared_norm"]) for x in aggregate["channels"]],
                         [Fraction(4), Fraction(9), Fraction(1)])
        self.assertEqual([C.unpack(private["g"][i]) for i in (0, 49, 98)],
                         [Fraction(2), Fraction(-3), Fraction(1)])
        self.assertEqual([C.unpack(aggregate[k]) for k in ("alpha", "beta", "dual_lower_bound")],
                         [Fraction(13), Fraction(14), Fraction(6)])
        C.same_old_certificate(aggregate, C.pair(Fraction(13)),
                               C.pair(Fraction(14)), C.pair(Fraction(6)))
        with self.assertRaises(ValueError):
            C.same_old_certificate(aggregate, C.pair(Fraction(13)),
                                   C.pair(Fraction(14)), C.pair(Fraction(7)))
        data = struct.pack("<2d", -0.0, 1.0)
        header = b"{'descr': '<f8', 'fortran_order': False, 'shape': (2,), }\n"
        raw = b"\x93NUMPY\x01\x00"+len(header).to_bytes(2, "little")+header+data
        expected = {"shape": [2], "sha256": hashlib.sha256(data).hexdigest()}
        self.assertEqual(R.npy(raw, expected), data)
        with self.assertRaises(ValueError):
            R.npy(raw[:-1]+bytes([raw[-1]^1]), expected)

    def test_nonnegative_finite_and_action_identity_gates(self):
        for bad in (-1.0, float("nan"), float("inf")):
            a, b, lam, ids = fixture(); lam[0] = bad
            with self.assertRaises(ValueError):
                C.attribute(a, b, lam, ids)
        a, b, lam, ids = fixture()
        ids[0]["strict_tie_margin_required"] = True
        with self.assertRaises(ValueError):
            C.attribute(a, b, lam, ids)

    def test_interrupt_retains_exact_completed_row_prefix(self):
        progress, calls = {}, [0]
        def budget():
            calls[0] += 1
            if calls[0] == 3:
                raise TimeoutError("manufactured stop after first row")
        with self.assertRaises(TimeoutError):
            C.attribute(*fixture(), budget=budget, progress=progress)
        self.assertEqual(progress["rows_completed"], 1)
        self.assertFalse(progress["all_positive_rows_completed"])
        self.assertEqual(progress["alpha_partial"], 8)
        self.assertEqual([progress["exact_g_partial"][i] for i in (0, 49, 98)], [2, -2, 0])


if __name__ == "__main__":
    unittest.main()
