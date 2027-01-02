"""Behavioral checks against independent finite-law and ODE calculations."""
from decimal import Decimal, localcontext
from itertools import product
import math
import unittest

from .model import Action, Event, Model, Profile, action_value, continuous_rhs
from .model import fixed_policy_sensitivity_rhs, joint_law, moments, solve


class MarkedNduTests(unittest.TestCase):
    def test_second_fee_moment_changes_domain_admission(self):
        p = Profile(2, .535, 0, .1)
        marks = Action("marked", 0, (Event(0, .5, 0), Event(0, .5, 2)))
        with self.assertRaisesRegex(ValueError, "second moment"):
            Model(p, ((marks,),))
        merged = Model(p, ((Action("merged", 0, (Event(0, 1, 1),)),),))
        self.assertGreater(continuous_rhs(merged, (-2,))[0], 0)

    def test_same_state_paid_events_survive(self):
        p = Profile(4, 1, 0, .1)
        action = Action("retry", 0, (Event(0, .5, 0), Event(0, .5, 2)))
        m = Model(p, ((action,),))
        law = joint_law(0, action, (-1,), .25)
        self.assertEqual(law, ((.75, .125, .125), (-1, -1, -3)))
        self.assertEqual(moments(*law), (-1.25, .4375))
        expected = (-1.25 - .1 * (math.sqrt(1.4375) - 1)) / 1.25
        self.assertAlmostEqual(solve(m, (-1,), .25, 1)["value"][0], expected, places=14)

    def test_fee_successor_pairing_matters(self):
        p = Profile(4, 1, 0, .1)
        paired = Action("paired", 0, (Event(0, .5, 0), Event(1, .5, 1)))
        reversed_fee = Action("reversed", 0, (Event(0, .5, 1), Event(1, .5, 0)))
        v = (-1.5, -.5)
        self.assertEqual(moments(*joint_law(0, paired, v, 1)), (-1.5, 0))
        self.assertEqual(moments(*joint_law(0, reversed_fee, v, 1)), (-1.5, 1))
        self.assertGreater(action_value(0, paired, v, 1, p), action_value(0, reversed_fee, v, 1, p))

    def test_marked_fee_risk_reverses_mean_only_action(self):
        p = Profile(4, 1, .1, .1)
        risky = Action("risky", 0, (Event(0, .1, 4),))
        safe = Action("safe", .44, ())
        m = Model(p, ((risky, safe),))
        result = solve(m, (0,), 1, 64)
        self.assertTrue(all(row == (1,) for row in result["policy_by_steps_remaining"]))
        mean_model = Model(p, ((Action("mean_only", .4, ()), safe),))
        mean_result = solve(mean_model, (0,), 1, 64)
        self.assertTrue(all(row == (0,) for row in mean_result["policy_by_steps_remaining"]))

    def test_discrete_gate_is_stricter_than_continuous_gate(self):
        m = Model(Profile(2, 3, 0, .4), ((Action("large mark", 0, (Event(0, .1, 2),)),),))
        self.assertTrue(math.isfinite(continuous_rhs(m, (-1,))[0]))
        with self.assertRaisesRegex(ValueError, "joint-law monotonicity"):
            solve(m, (-1,), 1, 16)

    def test_exhaustive_markov_policies_with_decimal_laws(self):
        m = Model(Profile(3, .6, 0, .1), (
            (Action("observe", .02, (Event(1, .5, .2),)), Action("wait", .07, ())),
            (Action("advance", .03, (Event(0, .25, .1),)), Action("wait", .01, ())),
        ))
        terminal, h, steps = (-1.5, -.5), .25, 3
        with localcontext() as ctx:
            ctx.prec = 70
            d = Decimal.from_float
            best = [Decimal("-Infinity"), Decimal("-Infinity")]
            for choices in product(range(2), repeat=steps * 2):
                values = list(map(d, terminal))
                for n in range(steps):
                    updated = []
                    for i in range(2):
                        a = m.rows[i][choices[2*n+i]]
                        law = [(d(h)*d(e.rate), values[e.destination]-d(e.fee)) for e in a.events]
                        law.append((1-sum(p for p, _ in law), values[i]))
                        mean = sum(p*y for p, y in law)
                        var = sum(p*(y-mean)**2 for p, y in law)
                        updated.append((mean-d(m.profile.beta)*((1+var).sqrt()-1)-d(h)*d(a.running_cost))
                                       / (1+d(h)*d(m.profile.rho)))
                    values = updated
                best = [max(a, b) for a, b in zip(best, values)]
        actual = solve(m, terminal, h*steps, steps)["value"]
        self.assertLess(max(abs(a-float(b)) for a, b in zip(actual, best)), 2e-14)

    def test_rate_fee_and_initial_state_direction(self):
        m = Model(Profile(3, .8, .1, .1), (
            (Action("a", .05, (Event(1, .4, .3),)),),
            (Action("b", .02, (Event(0, .2, .1),)),),
        ))
        values, tangent = (-1.2, -.4), (.2, -.3)
        directions = ((.02, ((.1, .07),)), (-.01, ((-.03, .04),)))
        actual = fixed_policy_sensitivity_rhs(m, values, tangent, (0, 0), directions)
        outputs = []
        eps = 1e-5
        for sign in (-1, 1):
            delta = sign * eps
            rows = []
            for i, row in enumerate(m.rows):
                a, (dc, ds) = row[0], directions[i]
                events = tuple(Event(e.destination, e.rate+delta*dq, e.fee+delta*dk)
                               for e, (dq, dk) in zip(a.events, ds))
                rows.append((Action(a.name, a.running_cost+delta*dc, events),))
            changed = Model(m.profile, tuple(rows))
            outputs.append(continuous_rhs(changed, tuple(v+delta*z for v, z in zip(values, tangent)), (0, 0)))
        expected = tuple((b-a)/(2*eps) for a, b in zip(*outputs))
        self.assertLess(max(abs(a-b) for a, b in zip(actual, expected)), 5e-10)

    def test_zero_time_excess_work_and_nonfinite_tangent_rejected(self):
        m = Model(Profile(2, 1, 0, .1), ((Action("idle", 0, ()),),))
        for duration in (0, -1, math.nan):
            with self.assertRaises(ValueError):
                solve(m, (-1,), duration, 2)
        with self.assertRaisesRegex(ValueError, "work limit"):
            solve(m, (-1,), 1, 3, maximum_backups=2)
        with self.assertRaises(ValueError):
            fixed_policy_sensitivity_rhs(m, (-1,), (math.nan,), (0,), ((0, ()),))

    def test_continuous_domain_and_derived_overflow_rejected(self):
        m = Model(Profile(2, 1, 0, .1), ((Action("idle", 0, ()),),))
        for value in (1, -3, True):
            with self.assertRaises(ValueError):
                continuous_rhs(m, (value,))
        with self.assertRaises(ArithmeticError):
            fixed_policy_sensitivity_rhs(m, (-1,), (1e308,), (0,), ((1e308, ()),))
        fast = Model(m.profile, (
            (Action("fast", 0, (Event(1, 1e308, 0),)),),
            (Action("idle", 0, ()),),
        ))
        with self.assertRaises(ArithmeticError):
            continuous_rhs(fast, (-2, 0))

    def test_zero_rate_extreme_mark_does_not_create_nan(self):
        m = Model(Profile(2, 1, 0, .25), ((Action("absent", 0, (Event(0, 0, 1e308),)),),))
        self.assertEqual(continuous_rhs(m, (-1,)), (1,))
        self.assertEqual(fixed_policy_sensitivity_rhs(m, (-1,), (0,), (0,), ((0, ((0, 0),)),)), (0,))
        with self.assertRaises(ArithmeticError):
            fixed_policy_sensitivity_rhs(m, (-1,), (0,), (0,), ((0, ((1, 0),)),))


if __name__ == "__main__":
    unittest.main()
