"""Ordinary exact anchors and refusal tests; source-only, no run recorded."""
from dataclasses import replace
from fractions import Fraction as F
from time import monotonic_ns
import unittest
from joint_bounded_score_v1 import Input, Progress, Scope, VERSION, evaluate
from joint_bounded_score_v1.inherited_work import Work, BudgetStop
from categorical256_ndu_interval_v1.interval_fixed import SCALE


def problem(tables, weights=None, gamma=F(1), eta=None):
    d, k = len(tables), len(tables[0])
    scope = Scope(VERSION, "task", "law", "objective", "fees", "point",
        "paired-scene", "reports-v1", 3, tuple("model"+str(i) for i in range(k)),
        tuple("mode"+str(m) for m in range(d)), ("context",)*d,
        tuple(tuple("label"+str(i) for i in range(len(t[0]))) for t in tables))
    return Input(scope, tables, (0,)*d,
        (F(1, k),)*k if weights is None else weights, gamma,
        (F(0),)*d if eta is None else eta, (1 << k)-1)


def base():
    return problem((((F(1), F(0)), (F(0), F(1))),),
                   (F(1, 4), F(3, 4)), F(0), (F(1),))


def work(limit=100000):
    return Work(limit, monotonic_ns()+60_000_000_000)


def call(value, w=None, p=None, expected=None):
    return evaluate(value, expected_scope=value.scope if expected is None else expected,
        work=work() if w is None else w, progress=Progress() if p is None else p)


class ScoreTests(unittest.TestCase):
    def test_signed_single_modality_anchor(self):
        out = call(base())
        self.assertEqual((out.a, out.gram), ((F(1), F(0)),
            ((F(1), F(0)), (F(0), F(1)))))
        self.assertEqual((out.value, out.gradient), (F(-9, 16), (F(3, 4), F(-3, 4))))
        self.assertEqual(out.value_interval.lo, -9*SCALE//16)
        self.assertEqual(out.gradient_intervals[1].hi, -3*SCALE//4)

    def test_boundary_zero_preferences_and_singleton(self):
        b = base()
        boundary = call(replace(b, weights=(F(1), F(0)), paid_mask=1))
        zero = call(replace(b, gamma=F(0), eta=(F(0),)))
        one = call(problem((((F(1),),),)))
        self.assertEqual((boundary.value, zero.value, one.value), (F(0),)*3)
        self.assertEqual(zero.gradient, (F(0), F(0)))
        self.assertEqual(zero.joint_gram, boundary.joint_gram)

    def test_joint_dependency_distinguishes_equal_marginals(self):
        z, o = (F(1), F(0)), (F(0), F(1))
        v = problem(((z, o, z, o), (z, o, o, z)), (F(1, 2), F(1, 2), F(0), F(0)))
        a = call(v)
        b = call(replace(v, weights=(F(0), F(0), F(1, 2), F(1, 2))))
        self.assertEqual((a.value, b.value), (F(-1, 4), F(-3, 4)))
        for weights in (v.weights, b.source.weights):
            for table in v.predictions:
                self.assertEqual(tuple(sum((w*row[l] for w, row in zip(weights, table)),
                    F(0)) for l in range(2)), (F(1, 2), F(1, 2)))

    def test_nondisjoint_product_gram(self):
        u, z = (F(1, 2), F(1, 2)), (F(1), F(0))
        out = call(problem(((u, z), (u, z))))
        self.assertEqual(out.joint_gram, ((F(1, 4), F(1, 4)), (F(1, 4), F(1))))
        self.assertEqual((out.value, out.gradient), (F(-3, 32), (F(0), F(3, 8))))

    def test_full_dimensions_and_fixed_work_bound(self):
        row = (F(1, 256),)*256
        value = problem(((row,)*4,)*4, gamma=F(1, 2), eta=(F(1, 8),)*4)
        p, w = Progress(), work()
        out = call(value, w, p)
        a = F(1, 2*256**4)+F(1, 512)
        self.assertEqual(out.a, (a,)*4)
        self.assertEqual((out.value, out.gradient), ((a-1)/2, (F(0),)*4))
        self.assertEqual((p.fraction_inputs, p.attempted_steps, p.completed_steps,
                          w.units, p.rational_returns), (4105, 43489, 43489, 43714, 25))

    def test_rare_probabilities_without_a_floor(self):
        denominator = 1 << 127
        row = (F(1, denominator), F(denominator-1, denominator))
        p = Progress()
        out = call(problem(((row,),)*4), p=p)
        self.assertEqual(out.common_denominator, denominator)
        self.assertEqual(out.joint_a, (F(1, denominator**4),))
        for exact, interval in zip((out.value,)+out.gradient,
                                   (out.value_interval,)+out.gradient_intervals):
            self.assertLessEqual(interval.lo*exact.denominator, exact.numerator*SCALE)
            self.assertLessEqual(exact.numerator*SCALE, interval.hi*exact.denominator)
        self.assertLessEqual(p.maximum_temporary_bound, 4096)

    def test_strict_inputs_axes_versions_and_common_denominator(self):
        b, z, u = base(), (F(1), F(0)), F(1, 1 << 127)
        cases = (
            (replace(b, weights=(True, F(0))), TypeError, "FRACTION_TYPE"),
            (replace(b, weights=(F(-1, 4), F(5, 4))), ValueError, "UNIT_FRACTION"),
            (replace(b, weights=(F(1, 2), F(1, 4))), ValueError, "WEIGHT_SUM"),
            (replace(b, gamma=F(3, 4), eta=(F(1, 2),)), ValueError, "UTILITY_TOTAL"),
            (replace(b, predictions=()), ValueError, "INPUT_SHAPE"),
            (replace(b, predictions=(((F(1),), z),)), ValueError, "COMPLETE_ROW"),
            (replace(b, predictions=(((F(1), F(1)), z),)), ValueError, "ROW_SUM"),
            (replace(b, outcomes=(True,)), ValueError, "PAIRED_TABLE"),
            (replace(b, scope=replace(b.scope, version="LOG")), ValueError, "SCORE_VERSION"),
            (replace(b, scope=replace(b.scope, label_axes=(("x", "x"),))),
                ValueError, "DUPLICATE_LABEL"),
            (replace(b, gamma=F(1, 1 << 128)), ValueError, "INPUT_BITS"),
            (replace(b, weights=(F(1, 3), F(2, 3)), predictions=(((u, 1-u), z),)),
                ValueError, "COMMON_DENOMINATOR_BITS"),
            (replace(b, paid_mask=1), ValueError, "UNPAID_WEIGHT"))
        for value, kind, code in cases:
            p = Progress()
            with self.subTest(code=code), self.assertRaisesRegex(kind, "^"+code+"$") as caught:
                call(value, p=p)
            self.assertIs(p.primary, caught.exception)
            self.assertFalse(p.returned)
            self.assertEqual(p.rational_attempts, 0)
        with self.assertRaisesRegex(ValueError, "^SCOPE_MISMATCH$"):
            call(b, expected=replace(b.scope, epoch=4))

    def test_shared_budget_preserves_first_call(self):
        w, first, second = work(232), Progress(), Progress()
        out = call(base(), w, first)
        with self.assertRaises(BudgetStop):
            call(base(), w, second)
        self.assertEqual((w.units, w.attempted_units), (232, 233))
        self.assertIs(first.provisional, out)
        self.assertIsInstance(second.primary, BudgetStop)

    def test_final_checkpoint_keeps_provisional_and_same_exception(self):
        p, w, error = Progress(), work(), TimeoutError("declared final interruption")
        original = w.check
        def check():
            original()
            if p.location == ("return",) and p.completed_steps == p.attempted_steps:
                raise error
        w.check = check
        with self.assertRaises(TimeoutError) as caught:
            call(base(), w, p)
        self.assertIs(caught.exception, error)
        self.assertIs(p.primary, error)
        self.assertIsNotNone(p.provisional)
        self.assertEqual(len(p.enclosures), 9)
        self.assertFalse(p.returned)


if __name__ == "__main__":
    unittest.main()
