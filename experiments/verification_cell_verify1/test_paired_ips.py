import copy
import math
import unittest
from fractions import Fraction

from . import paired_ips as ips
from .model_protocol import canonical as native_canonical


def panel(n, baseline=0, candidate=ips.Q):
    entries = [{
        "decision_id": f"decision-{i}", "candidate_ids": ["left", "right"],
        "public_request_sha256": ips.digest({"public": i}),
        "predecision_evidence_sha256": ips.digest({"before": i}),
        "behavior_probabilities_q32": [ips.Q // 2, ips.Q // 2],
        "baseline_probabilities_q32": [baseline, ips.Q - baseline],
        "candidate_probabilities_q32": [candidate, ips.Q - candidate],
    } for i in range(n)]
    return ips.freeze_plan(
        entries, look_sizes=[n], family_alpha_ppm=50000, simultaneous_metrics=1,
        assumptions_sha256=ips.digest("explicit numerical test assumptions"),
        policy_artifact_sha256={"baseline": ips.digest("baseline"),
                                "candidate": ips.digest("candidate")})


def rows(plan, actions, rewards):
    return [{
        "decision_id": entry["decision_id"], "chosen_index": action,
        "reward_q32": reward, "behavior_probability_q32": ips.Q // 2,
        "predecision_evidence_sha256": entry["predecision_evidence_sha256"],
        "outcome_evidence_sha256": ips.digest({"observation": i, "action": action,
                                             "reward": reward}),
    } for i, (entry, action, reward) in enumerate(
        zip(plan["entries"], actions, rewards))]


def point(result):
    value = result["point"]
    return Fraction(value["numerator"], value["denominator"])


class PairedIpsTests(unittest.TestCase):
    def test_unicode_wire_matches_existing_native_sdk_convention(self):
        value = {"候选": ["\u03b1", "\U0001f9e0"], "count": ips.Q}
        self.assertEqual(ips.canonical(value), native_canonical(value).encode("utf-8"))

    def test_exact_conditional_mean_from_two_potential_outcomes(self):
        # Enumerate actual action observations, not an unchosen-label input.
        for b in range(5):
            for c in range(5):
                p = panel(1, b * ips.Q // 4, c * ips.Q // 4)
                for y0, y1 in ((0, 0), (0, ips.Q), (ips.Q, 0), (ips.Q, ips.Q)):
                    observed = [point(ips.estimate(p, rows(p, [a], [y])))
                                for a, y in enumerate((y0, y1))]
                    expected = Fraction((c - b) * (y0 - y1), 4 * ips.Q)
                    self.assertEqual(sum(observed, Fraction()) / 2, expected)

    def test_exact_binomial_coverage_without_random_sampling(self):
        for n in (16, 64):
            for delta in (ips.Q // 4, ips.Q):
                p = panel(n, 0, delta)
                for y0, y1 in ((0, 0), (0, ips.Q), (ips.Q, 0), (ips.Q, ips.Q)):
                    truth = Fraction(delta * (y0 - y1), ips.Q)
                    excluded = 0
                    for k in range(n + 1):
                        actions = [0] * k + [1] * (n - k)
                        result = ips.estimate(p, rows(p, actions,
                                                     [y0] * k + [y1] * (n - k)))
                        lower, upper = result["interval_q32"]
                        if not lower <= truth <= upper:
                            excluded += math.comb(n, k)
                    self.assertLessEqual(Fraction(excluded, 2 ** n), Fraction(1, 20))

    def test_identical_policy_exact_zero_and_swap_negation(self):
        p = panel(4, ips.Q // 4, ips.Q // 4)
        observed = rows(p, [0, 1, 1, 0], [ips.Q, 0, ips.Q, ips.Q // 2])
        result = ips.estimate(p, observed)
        self.assertEqual(point(result), 0)
        self.assertEqual(result["interval_q32"], [0, 0])
        self.assertFalse(result["strictly_positive"])
        self.assertFalse(result["native_qualification"])
        p = panel(4, 0, ips.Q)
        q = panel(4, ips.Q, 0)
        rp = ips.estimate(p, rows(p, [0, 1, 1, 0], [ips.Q, 0, ips.Q, ips.Q // 2]))
        rq = ips.estimate(q, rows(q, [0, 1, 1, 0], [ips.Q, 0, ips.Q, ips.Q // 2]))
        self.assertEqual(point(rp), -point(rq))
        self.assertEqual(rp["interval_q32"],
                         [-rq["interval_q32"][1], -rq["interval_q32"][0]])

    def test_fail_closed_sources_order_probability_and_plan(self):
        p = panel(2)
        original = rows(p, [0, 1], [ips.Q, 0])
        for field, value in (
                ("predecision_evidence_sha256", ips.digest("different")),
                ("behavior_probability_q32", ips.Q),
                ("reward_q32", True), ("chosen_index", False),
                ("outcome_evidence_sha256", "not-a-digest")):
            malformed = copy.deepcopy(original)
            malformed[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                ips.estimate(p, malformed)
        for malformed in (original[::-1], original[:1], original + original):
            with self.assertRaises(ValueError):
                ips.estimate(p, malformed)
        mutated = copy.deepcopy(p)
        mutated["entries"][0]["candidate_probabilities_q32"] = [0, ips.Q]
        with self.assertRaises(ValueError):
            ips.estimate(mutated, original)
        for key, value in (("family_alpha_ppm", True), ("simultaneous_metrics", 0),
                           ("implementation_sha256", ips.digest("other implementation"))):
            mutated = copy.deepcopy(p)
            mutated[key] = value
            mutated["plan_sha256"] = ips.digest(
                {k: v for k, v in mutated.items() if k != "plan_sha256"})
            with self.subTest(key=key), self.assertRaises(ValueError):
                ips.estimate(mutated, original)

    def test_pending_is_not_zero_imputed(self):
        p = panel(2)
        result = ips.estimate(p, rows(p, [0, 1], [ips.Q, None]))
        self.assertEqual(result["status"], "HOLD_PENDING_OUTCOME")
        self.assertEqual(result["missing_decisions"], ["decision-1"])
        self.assertIsNone(result["point"])
        self.assertIsNone(result["interval_q32"])
        self.assertEqual(result["adoption_status"], "NO_ADOPTION")


if __name__ == "__main__":
    unittest.main()
