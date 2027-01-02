"""Independent finite-grid controls for the interval sign-search selector."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import struct
import unittest
from unittest.mock import patch

from .endpoint_counts import Interval
from .kl_minimax_f32 import minimax_f32


def value(bits):
    return F.from_float(struct.unpack("<f", struct.pack("<I", bits))[0])


def decimal(q):
    return Decimal(q.numerator)/Decimal(q.denominator)


def reference(p, q, kind):
    p, q = decimal(p), decimal(q)
    if kind == "rate":
        return p*(p/q).ln()-p+q
    return p*(p/q).ln()+(1-p)*((1-p)/(1-q)).ln()


class MinimaxF32Tests(unittest.TestCase):
    def test_small_grid_global_optimum_against_decimal_enumeration(self):
        for kind, center in (("rate", .75), ("rate", 1.), ("rate", 1.25),
                             ("emission", .5), ("emission", .625), ("emission", .875)):
            with self.subTest(kind=kind, center=center), localcontext() as context:
                context.prec = 100
                bits = struct.unpack("<I", struct.pack("<f", center))[0]
                candidates = range(bits-17, bits+18)
                box = Interval(value(candidates.start), value(candidates.stop-1))
                expected = min((max(reference(p, value(q), kind) for p in (box.lower, box.upper)), q)
                               for q in candidates)[1]
                actual = minimax_f32(box, kind=kind)
                self.assertEqual(actual["status"], "verified_minimax_f32")
                self.assertEqual(actual["bits"], expected)

    def test_exact_symmetric_center_and_singleton(self):
        self.assertEqual(minimax_f32(Interval(F(1, 4), F(3, 4)), kind="emission")["candidate"], F(1, 2))
        self.assertEqual(minimax_f32(Interval(F(1), F(1)), kind="rate")["candidate"], F(1))

    def test_no_representable_value_is_not_rounded_outside(self):
        box = Interval(F(1)+F(1, 2**26), F(1)+F(2, 2**26))
        actual = minimax_f32(box, kind="rate")
        self.assertEqual(actual["status"], "no_f32_in_interval")
        self.assertIsNone(actual["candidate"])

    def test_invalid_domain_is_rejected(self):
        for box, kind in ((Interval(F(0), F(1)), "rate"),
                          (Interval(F(1, 2), F(1)), "emission"),
                          (Interval(F(1), F(2)), "unrecognized")):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                minimax_f32(box, kind=kind)

    def test_unresolved_sign_never_reports_optimal_candidate(self):
        with patch("tools.parameter_field.kl_minimax_f32.log_interval",
                   return_value=Interval(F(-100), F(100))):
            actual = minimax_f32(Interval(F(1, 2), F(3, 2)), kind="rate")
        self.assertEqual(actual["status"], "unresolved_endpoint_sign")
        self.assertIsNone(actual["candidate"])

    def test_real_near_symmetry_respects_logarithm_precision_limit(self):
        actual = minimax_f32(Interval(F(1, 4), F(3, 4)+F(1, 10**100)), kind="emission")
        self.assertEqual(actual["status"], "unresolved_interior_sign")
        self.assertIsNone(actual["candidate"])


if __name__ == "__main__":
    unittest.main()
