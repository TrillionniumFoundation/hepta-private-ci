"""Ordinary bounded unit tests; this source has not been imported or executed."""
from dataclasses import FrozenInstanceError, replace
import unittest
from categorical256_ndu_interval_v1.interval_fixed import Interval, SCALE
from tv104_p256_adapter_v1 import CommonDenominatorLaw, LawScope, Progress, enclose


class BudgetStop(RuntimeError):
    pass


class TestWork:
    """Test-only take/check protocol; not an actual timer or physical fee."""
    def __init__(self, limit=8192, trip=None):
        self.limit, self.trip = limit, trip
        self.units = self.attempted = 0
        self.by_kind = {}

    def check(self):
        if self.trip is not None:
            self.trip()

    def take(self, kind, units=1):
        self.check()
        self.attempted += units
        if self.units + units > self.limit:
            raise BudgetStop("BUDGET")
        self.units += units
        self.by_kind[kind] = self.by_kind.get(kind, 0) + units


def scope(ids=(0, 1)):
    return LawScope("row", "model-v1", "objective-v1", "joint-axis-v1", 7, ids)


def base():
    return CommonDenominatorLaw(scope(), (1, 1), 2, 1, 4, 8, (6, 2))


def call(law, work=None, progress=None, expected=None):
    return enclose(law, expected_scope=law.scope if expected is None else expected,
        work=TestWork() if work is None else work,
        progress=Progress() if progress is None else progress)


class AdapterTests(unittest.TestCase):
    def test_zero_axis_and_thirds(self):
        law = CommonDenominatorLaw(scope((9, 4, 2)), (1, 0, 2), 3, 0, 1, 3, (1, 0, 2))
        out = call(law)
        self.assertEqual(out.law.scope.child_ids, (9, 4, 2))
        self.assertEqual(out.intervals, (Interval((SCALE-1)//3, (SCALE+2)//3),
            Interval(0, 0), Interval((2*SCALE-2)//3, (2*SCALE+1)//3)))
        self.assertEqual((out.lower_sum_units, out.upper_sum_units), (SCALE-1, SCALE+1))
        with self.assertRaises(FrozenInstanceError):
            out.law.denominator = 1

    def test_maximum_common_denominator_and_256_axis(self):
        n, b = 1 << 40, (1 << 64) - 1
        c = n * b
        law = CommonDenominatorLaw(scope(tuple(range(256))), (n-1, 1) + (0,)*254,
            n, b-1, b, c, (1, c-1) + (0,)*254)
        p, w = Progress(), TestWork()
        out = call(law, w, p)
        self.assertEqual((c.bit_length(), (c*SCALE).bit_length()), (104, 360))
        self.assertEqual(out.tv_l1_numerator, 2*(c-b-1))
        self.assertEqual(out.tv_l1_numerator.bit_length(), 105)
        self.assertEqual(len(out.intervals), 256)
        self.assertTrue(all(x == Interval(0, 0) for x in out.intervals[2:]))
        for numerator, value in zip(law.numerators, out.intervals):
            self.assertLessEqual(value.lo*c, numerator*SCALE)
            self.assertLessEqual(numerator*SCALE, value.hi*c)
            self.assertLessEqual(value.hi-value.lo, 1)
        self.assertEqual((p.attempted_steps, p.completed_steps, w.units), (1560, 1560, 6174))
        self.assertEqual((p.rational_attempts, p.rational_returns), (256, 256))

    def test_singleton_one_has_257_bit_endpoint(self):
        out = call(CommonDenominatorLaw(scope((0,)), (1,), 1, 0, 1, 1, (1,)))
        self.assertEqual(out.intervals, (Interval(SCALE, SCALE),))
        self.assertEqual(out.intervals[0].hi.bit_length(), 257)

    def test_exact_tv_boundary_and_outside(self):
        out = call(base())
        self.assertEqual((out.tv_l1_numerator, out.tv_l1_limit), (4, 4))
        p = Progress()
        with self.assertRaisesRegex(ValueError, "^OUTSIDE_DECLARED_TV_BALL$"):
            call(replace(base(), numerators=(7, 1)), progress=p)
        self.assertEqual(p.tv_prefix[-1][2], 6)
        self.assertEqual((p.rational_attempts, p.returned), (0, False))

    def test_strict_input_rejections(self):
        bad = (
            ({"sample_count": True}, TypeError, "SAMPLE_COUNT_INTEGER"),
            ({"sample_count": (1 << 40) + 1}, ValueError, "SAMPLE_COUNT"),
            ({"radius_denominator": 0}, ValueError, "RADIUS_DENOMINATOR"),
            ({"radius_denominator": 1 << 64}, ValueError, "RADIUS_DENOMINATOR"),
            ({"radius_numerator": True}, TypeError, "RADIUS_NUMERATOR_INTEGER"),
            ({"denominator": True}, TypeError, "COMMON_DENOMINATOR_INTEGER"),
            ({"denominator": 9}, ValueError, "COMMON_DENOMINATOR_PRODUCT"),
            ({"counts": (True, 1), "numerators": (1 << 104, 0)},
                TypeError, "OBSERVED_COUNT_INTEGER"),
            ({"numerators": (-1, 9)}, ValueError, "MASS_NUMERATOR"),
            ({"numerators": (6, 1)}, ValueError, "MASS_SUM"))
        for fields, kind, code in bad:
            p = Progress()
            with self.subTest(code=code), self.assertRaisesRegex(kind, "^"+code+"$"):
                call(replace(base(), **fields), progress=p)
            self.assertEqual((p.rational_attempts, p.returned), (0, False))

    def test_scope_and_complete_axis(self):
        with self.assertRaisesRegex(ValueError, "^SCOPE_MISMATCH$"):
            call(base(), expected=replace(scope(), epoch=8))
        with self.assertRaisesRegex(ValueError, "^DUPLICATE_CHILD_ID$"):
            call(replace(base(), scope=scope((0, 0))))
        with self.assertRaisesRegex(ValueError, "^NUMERATOR_AXIS$"):
            call(replace(base(), numerators=(8,)))

    def test_shared_budget_is_not_reset_between_rows(self):
        w, first, second = TestWork(80), Progress(), Progress()
        out = call(base(), w, first)
        self.assertEqual(w.units, 78)
        with self.assertRaisesRegex(BudgetStop, "^BUDGET$"):
            call(base(), w, second)
        self.assertEqual((w.units, w.attempted), (80, 81))
        self.assertTrue(first.returned)
        self.assertIs(first.provisional, out)
        self.assertFalse(second.returned)

    def test_final_checkpoint_preserves_original_exception_and_result(self):
        p, error = Progress(), TimeoutError("declared final checkpoint")
        def trip():
            if p.phase == "return" and p.completed_steps == p.attempted_steps:
                raise error
        with self.assertRaises(TimeoutError) as caught:
            call(base(), TestWork(trip=trip), p)
        self.assertIs(caught.exception, error)
        self.assertEqual(len(p.intervals), 2)
        self.assertIsNotNone(p.provisional)
        self.assertFalse(p.returned)


if __name__ == "__main__":
    unittest.main()
