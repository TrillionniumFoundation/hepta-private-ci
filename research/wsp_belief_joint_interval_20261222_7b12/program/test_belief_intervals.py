import math
import random
import unittest
from fractions import Fraction as F
from belief_intervals import Interval, action_interval, robust_brier_interval, guard


class IntervalTests(unittest.TestCase):
    def test_robust_interval_exact_equivalence(self):
        values = [F(i, 8) for i in range(9)]
        for parent in values:
            for lower in values:
                for upper in [q for q in values if q >= lower]:
                    feasible = robust_brier_interval(parent, lower, upper)
                    for p in values:
                        expected = max((p-parent)*(p+parent-2*q) for q in (lower, upper)) <= 0
                        self.assertEqual(expected, feasible.lower <= p <= feasible.upper)

    def test_action_equivalence_with_ties(self):
        rng = random.Random(712)
        for _ in range(200):
            fixed = [F(rng.randrange(-8, 9), 8) for _ in range(4)]
            legal = [bool(rng.randrange(2)) for _ in range(6)]; legal[0] = True
            for p in [F(i, 16) for i in range(17)]:
                q = fixed + [1-2*p, 2*p-1]
                winner = max((i for i in range(6) if legal[i]), key=lambda i:q[i])
                for a in range(6):
                    if not legal[a]:
                        continue
                    iv = action_interval(fixed, legal, a)
                    inside = (p > iv.lower if iv.lower_open else p >= iv.lower) and (p < iv.upper if iv.upper_open else p <= iv.upper)
                    self.assertEqual(inside, winner == a)

    def test_representable_empty_and_strict_endpoint(self):
        x = .5; y = math.nextafter(x, math.inf)
        self.assertIsNone(Interval(F(x), F(y), True, True).project(x))
        self.assertEqual(Interval(F(x), F(y), True, False).project(x), y)
        self.assertIsNone(Interval(F(1), F(0)).project(.5))

    def test_case415_mechanism(self):
        fixed = [0., .094230, -.2, -.3]; legal = [True] * 6
        only = guard(.435226, .458416, fixed, legal, .46, .47, "brier_only")
        joint = guard(.435226, .458416, fixed, legal, .46, .47, "joint")
        self.assertEqual(only['action'], 1)
        self.assertEqual(joint['action'], 4)
        self.assertGreater(joint['probability'], .435226)

    def test_bad_uncertainty_and_unchanged(self):
        with self.assertRaises(ValueError):
            robust_brier_interval(.5, .8, .2)
        self.assertEqual(robust_brier_interval(.5, .4, .6), Interval(F(1,2), F(1,2)))

    def test_brier_improvement_can_reverse_terminal_payoff(self):
        q, legal = [0., -1., -1., -1.], [True]*6
        old = guard(.4, .55, q, legal, .48, .48, "joint_no_sign")
        new = guard(.4, .55, q, legal, .48, .48, "joint")
        self.assertEqual(old['action'], 5)
        self.assertEqual(new['action'], 4)
        self.assertLess((.55-.48)**2, (.4-.48)**2)
        self.assertLess(2*.48-1, 1-2*.48)

    def test_robust_terminal_switch(self):
        q, legal = [0., -1., -1., -1.], [True]*6
        self.assertEqual(guard(.4, .6, q, legal, .55, .65)['action'], 5)
        self.assertEqual(guard(.6, .4, q, legal, .35, .45)['action'], 4)
        self.assertEqual(guard(.4, .6, q, legal, .49, .65)['action'], 4)


if __name__ == '__main__':
    unittest.main()
