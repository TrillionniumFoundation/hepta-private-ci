import math
import unittest

from theory_anytime_entropic import AnytimeMoment, FrozenTarget, JointRace


class AnytimeTests(unittest.TestCase):
    def test_joint_pairing_changes_value_with_identical_marginals(self):
        target = FrozenTarget("pairing", "fixed", 1.0, (("low", -0.5), ("high", 0.5)))
        race = JointRace(target=target, bounds={"aligned": (-1, 1), "opposed": (-1, 1)},
                         known={"emit": -0.2}, alpha=0.05, decision_index=1)
        for action, pairs in (("aligned", ((-0.5, "low"), (0.5, "high"))),
                              ("opposed", ((-0.5, "high"), (0.5, "low")))):
            for reward, successor in pairs:
                race.observe(target=target, action=action, reward=reward, successor=successor)
        result = race.intervals()
        self.assertAlmostEqual(result["aligned"].point, -math.log(math.cosh(1)))
        self.assertAlmostEqual(result["opposed"].point, 0)
        self.assertFalse(race.choose().resolved)

    def test_shift_and_risk_scale_covariance(self):
        base = AnytimeMoment(lower=-1, upper=2, eta=0.7, alpha=0.05,
                             decision_index=11, action_count=4)
        scaled = AnytimeMoment(lower=3, upper=4.5, eta=1.4, alpha=0.05,
                               decision_index=11, action_count=4)
        for value in (-1, 0, 2, 0.4) * 32:
            base.observe(value)
            scaled.observe((value + 7) / 2)
        a, b = base.interval(), scaled.interval()
        for first, second in ((a.lower, b.lower), (a.upper, b.upper), (a.point, b.point)):
            self.assertAlmostEqual((first + 7) / 2, second)

    def test_changed_target_or_missing_successor_does_not_consume_sample(self):
        target = FrozenTarget("same-label", "fixed", 1.0, (("next", 0.0),))
        changed = FrozenTarget("same-label", "fixed", 1.0, (("next", 0.1),))
        race = JointRace(target=target, bounds={"refine": (-1, 1)}, known={"emit": 0},
                         alpha=0.05, decision_index=1)
        for supplied, successor in ((changed, "next"), (target, "absent")):
            with self.assertRaises(ValueError):
                race.observe(target=supplied, action="refine", reward=0, successor=successor)
        self.assertEqual(race.intervals()["refine"].samples, 0)

    def test_population_support_preserves_unseen_tail_uncertainty(self):
        moment = AnytimeMoment(lower=-8, upper=1, eta=1, alpha=0.05,
                               decision_index=1, action_count=1)
        for _ in range(64):
            moment.observe(1)
        interval = moment.interval()
        true_value = -math.log(0.001 * math.exp(8) + 0.999 * math.exp(-1))
        self.assertLessEqual(interval.lower, true_value)
        self.assertGreaterEqual(interval.upper, true_value)
        self.assertAlmostEqual(interval.point, 1)
        before = moment.interval()
        with self.assertRaises(ValueError):
            moment.observe(-9)
        self.assertEqual(moment.interval(), before)

    def test_tiny_risk_spread_remains_stable(self):
        moment = AnytimeMoment(lower=-1, upper=1, eta=1e-10, alpha=0.05,
                               decision_index=1, action_count=1)
        for value in (-0.5, 0.5) * 500:
            moment.observe(value)
        self.assertAlmostEqual(moment.interval().point, 0, places=8)

    def test_best_action_can_resolve_without_zero_width_of_its_own_interval(self):
        target = FrozenTarget("separation", "fixed", 1.0, (("next", 0.0),))
        race = JointRace(target=target, bounds={"refine": (0.5, 1.0)},
                         known={"emit": 0.0}, alpha=0.05, decision_index=1)
        choice = race.choose()
        self.assertTrue(choice.resolved)
        self.assertEqual(choice.action, "refine")
        self.assertEqual(choice.regret_upper_bound, 0.0)


if __name__ == "__main__":
    unittest.main()
