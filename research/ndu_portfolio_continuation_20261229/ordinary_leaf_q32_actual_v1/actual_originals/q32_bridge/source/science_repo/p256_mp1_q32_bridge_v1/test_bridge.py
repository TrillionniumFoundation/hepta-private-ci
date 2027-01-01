"""Ordinary arithmetic/binding tests; no NDU/model/native evaluation or runner."""
import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction
from unittest.mock import patch

from categorical256_ndu_interval_v1 import interval_fixed as f
from fixed_law_multimodal_optimizer_v2 import control
from .bridge import ConvertedCatalog, convert_catalog

S, D, Q = 1 << 256, 1 << 224, 1 << 32
SCOPE = b"opaque-original-scope: Rust validation still required"


class BridgeTests(unittest.TestCase):
    def setUp(self):
        clock = patch.object(control, "monotonic_ns", return_value=0)
        self.clock = clock.start()
        self.addCleanup(clock.stop)

    @staticmethod
    def work(limit=16):
        return control.Work(limit, 1_000_000_000)

    @staticmethod
    def table(*values):
        return values + (None,) * (5 - len(values))

    @staticmethod
    def forged(lo, hi):
        value = object.__new__(f.Interval)
        object.__setattr__(value, "lo", lo)
        object.__setattr__(value, "hi", hi)
        return value

    def test_exact_grid_and_whole_result(self):
        values = (f.Interval(-9*S, -9*S), f.Interval(0, 0),
                  f.Interval(-S//2, -S//2), f.Interval(-2*D, -D),
                  f.Interval(-9*S, 0))
        work, observed = self.work(), dict(f.WORK)
        result = convert_catalog(values, source_scope=SCOPE, work=work)
        expected = ((-9*Q, -9*Q), (0, 0), (-Q//2, -Q//2),
                    (-2, -1), (-9*Q, 0))
        self.assertEqual(result, ConvertedCatalog(SCOPE, values, expected))
        self.assertIs(result.source_intervals, values)
        self.assertIs(result.source_scope, SCOPE)
        self.assertEqual((work.units, work.attempted_units, work.calls), (16, 16, 11))
        self.assertEqual(work.by_kind, {"mp1_q32_catalog": 1,
            "mp1_q32_slot": 5, "mp1_q32_endpoints": 10})
        self.assertEqual(f.WORK, observed)
        with self.assertRaises(FrozenInstanceError):
            result.raw_bounds = ()

    def test_negative_endpoints_round_outward(self):
        values = (f.Interval(-D-1, -D-1), f.Interval(-D+1, -1),
                  f.Interval(-9*S+1, -9*S+D-1), f.Interval(-D, -D),
                  f.Interval(-2*D+1, -D-1))
        result = convert_catalog(values, source_scope=b"x"*4096, work=self.work())
        self.assertEqual(result.raw_bounds,
            ((-2, -1), (-1, 0), (-9*Q, -9*Q+1), (-1, -1), (-2, -1)))

    def test_fraction_containment_gap_and_coarsening_tie(self):
        cases = (self.table(f.Interval(-D-1, -D+1)),
                 self.table(f.Interval(-2*D+1, -D-1), f.Interval(-2*D+2, -D+1)),
                 self.table(f.Interval(-9*S, 0), f.Interval(-S, -S)))
        for index, values in enumerate(cases):
            with self.subTest(index=index):
                result = convert_catalog(values, source_scope=SCOPE, work=self.work())
                active = tuple((v, r) for v, r in zip(values, result.raw_bounds)
                               if v is not None)
                for value, raw in active:
                    self.assertLessEqual(Fraction(raw[0], Q), Fraction(value.lo, S))
                    self.assertGreaterEqual(Fraction(raw[1], Q), Fraction(value.hi, S))
                original = Fraction(max(v.hi for v, _ in active)
                                    - max(v.lo for v, _ in active), S)
                converted = Fraction(max(r[1] for _, r in active)
                                     - max(r[0] for _, r in active), Q)
                self.assertGreaterEqual(converted-original, 0)
                self.assertLess(converted-original, Fraction(2, Q))
                self.assertEqual(tuple(v is None for v in values),
                                 tuple(r is None for r in result.raw_bounds))
                if index == 0:
                    self.assertEqual(converted-original, Fraction(2, Q)-Fraction(2, S))
                if index == 1:
                    self.assertGreater(values[1].lo, values[0].lo)
                    self.assertEqual(result.raw_bounds[0][0], result.raw_bounds[1][0])

    def test_catalog_and_scope_rejections_retain_originals(self):
        good = self.table(f.Interval(-D, 0))
        invalid = ((list(good), SCOPE), (good[:4], SCOPE),
                   (good+(None,), SCOPE), ((None,)*5, SCOPE),
                   (good, b""), (good, b"x"*4097),
                   (good, "scope"), (good, bytearray(b"scope")))
        for values, scope in invalid:
            with self.subTest(kind=type(values).__name__, scope_type=type(scope).__name__):
                work = self.work()
                with self.assertRaises(ValueError) as caught:
                    convert_catalog(values, source_scope=scope, work=work)
                error = caught.exception
                self.assertIs(error.mp1_q32_input[0], values)
                self.assertIs(error.mp1_q32_input[1], scope)
                self.assertIs(error.mp1_q32_work, work)
                self.assertEqual((error.mp1_q32_partial, work.units), ((), 1))

    def test_nominal_work_and_original_grid_required(self):
        class OtherWork(control.Work):
            pass
        values = self.table(f.Interval(-D, 0))
        for work in (object(), OtherWork(16, 1_000_000_000)):
            with self.assertRaises(TypeError) as caught:
                convert_catalog(values, source_scope=SCOPE, work=work)
            self.assertIs(caught.exception.mp1_q32_work, work)
        for name, value in (("BITS", 255), ("SCALE", False)):
            work = self.work()
            with patch.object(f, name, value), self.assertRaises(ValueError):
                convert_catalog(values, source_scope=SCOPE, work=work)
            self.assertEqual(work.units, 1)

    def test_original_interval_and_integer_fields_required(self):
        class OtherInterval(f.Interval):
            pass
        invalid = (object(), OtherInterval(-D, 0), self.forged(False, 0),
                   self.forged(-1.0, 0), self.forged(-(1 << 4096), 0),
                   self.forged(-D, -2*D), self.forged(-9*S-1, 0), self.forged(-D, 1))
        for value in invalid:
            values, work = self.table(value), self.work()
            with self.assertRaises((TypeError, ValueError)) as caught:
                convert_catalog(values, source_scope=SCOPE, work=work)
            self.assertIs(caught.exception.mp1_q32_input[0], values)
            self.assertEqual((caught.exception.mp1_q32_partial, work.units), ((), 2))

    def test_late_invalid_row_preserves_completed_prefix(self):
        values = (f.Interval(-D, -D), None, self.forged(-D, -2*D), None, None)
        work = self.work()
        with self.assertRaises(ValueError) as caught:
            convert_catalog(values, source_scope=SCOPE, work=work)
        self.assertIs(caught.exception.mp1_q32_input[0], values)
        self.assertEqual(caught.exception.mp1_q32_partial, ((-1, -1), None))
        self.assertEqual((work.units, work.attempted_units, work.calls), (6, 6, 5))

    def test_shared_budget_accumulates_and_zero_budget_rejects(self):
        values, work = self.table(f.Interval(-D, 0)), self.work()
        first = convert_catalog(values, source_scope=SCOPE, work=work)
        second = convert_catalog(values, source_scope=SCOPE, work=work)
        self.assertEqual(first, second)
        with self.assertRaises(control.BudgetStop) as caught:
            convert_catalog(values, source_scope=SCOPE, work=work)
        self.assertEqual((work.units, work.attempted_units, work.calls), (16, 17, 15))
        self.assertEqual(caught.exception.mp1_q32_partial, ())
        empty = self.work(0)
        with self.assertRaises(control.BudgetStop):
            convert_catalog(values, source_scope=SCOPE, work=empty)
        self.assertEqual((empty.units, empty.attempted_units, empty.calls), (0, 1, 1))

    def test_final_existing_deadline_blocks_delivery(self):
        values, work = (f.Interval(-D, -D),)*5, self.work()
        self.clock.side_effect = [0]*11 + [1_000_000_000]
        with self.assertRaises(control.OptimizationDeadline) as caught:
            convert_catalog(values, source_scope=SCOPE, work=work)
        self.assertTrue(work.expired)
        self.assertEqual(work.units, 16)
        self.assertEqual(caught.exception.mp1_q32_partial, ((-1, -1),)*5)
        self.assertIs(caught.exception.mp1_q32_input[0], values)

    def test_primary_exception_is_not_wrapped(self):
        values, work = self.table(f.Interval(-D, 0)), self.work()
        primary = RuntimeError("original entry failure")
        with patch.object(work, "take", side_effect=primary):
            with self.assertRaises(RuntimeError) as caught:
                convert_catalog(values, source_scope=SCOPE, work=work)
        self.assertIs(caught.exception, primary)
        self.assertIs(primary.mp1_q32_input[0], values)
        self.assertEqual(primary.mp1_q32_partial, ())
