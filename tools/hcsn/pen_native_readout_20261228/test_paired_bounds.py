"""Synthetic endpoint, accounting and planning checks."""

from fractions import Fraction as F
from itertools import product
import unittest

if __package__:
    from . import paired_bounds as pb
else:
    import paired_bounds as pb


class PairedBoundsTests(unittest.TestCase):
    def test_exhaustive_endpoint_completion(self):
        # The first cluster has two pairs. Every other cluster has one.
        roster = [("x", 0, 2), ("y", 0, 1), ("z", 1, 1)]
        schedule = [("x", 0), ("x", 1), ("y", 0), ("z", 0)]
        keys = [(c, i, arm) for c, i in schedule for arm in ("baseline", "candidate")]
        # Scale losses by 3 and effects by 18 for a separate integer oracle.
        for pattern in product((None, 1, 2), repeat=8):
            reports = []
            for j, (key, value) in enumerate(zip(keys, pattern)):
                if value is not None:
                    reports.append((*key, F(value, 3)))
                elif j % 3 == 0:
                    reports.append((*key, None))
            actual = pb.identify(["2/3", "1/3"], roster, reports, margin="1/6")
            choices = [(0, 3) if v is None else (v,) for v in pattern]
            values = []
            for a, b, c, d, e, f, g, h in product(*choices):
                values.append(a - b + c - d + 2 * (e - f) + 2 * (g - h))
            expected = [str(F(z, 18)) for z in (min(values), max(values))]
            outcomes = {v > 3 for v in values}
            label = "unresolved" if len(outcomes) == 2 else (
                "all_above" if True in outcomes else "none_above")
            self.assertEqual((actual["effect"], actual["margin_relation"]), (expected, label))

    def test_timeout_and_missing_cluster(self):
        roster = [("a", 0, 1), ("b", 0, 1), ("c", 1, 1)]
        rows = [("a", 0, "baseline", "1/2"), ("a", 0, "candidate", None),
                ("b", 0, "candidate", "1/4")]
        actual = pb.identify(["1/2", "1/2"], roster, rows)
        self.assertEqual(actual, {
            "weights": ["1/2", "1/2"], "counts": [2, 1], "margin": "0",
            "pairs": 3, "both": 0, "baseline_only": 1, "candidate_only": 1, "neither": 1,
            "clusters_without_observations": 1, "clusters_without_reports": 1,
            "arms": {
                "baseline": {"observed": 1, "timeout": 0, "absent": 2, "low": "1/8", "high": "7/8"},
                "candidate": {"observed": 1, "timeout": 1, "absent": 1, "low": "1/16", "high": "13/16"},
            },
            "effect": ["-11/16", "13/16"], "unknown_arm_mass": "3/2",
            "margin_relation": "unresolved",
        })
        self.assertEqual(actual, pb.identify(["1/2", "1/2"], reversed(roster), reversed(rows)))

    def test_zero_is_observed(self):
        roster = [("a", 0, 2)]
        rows = [("a", 0, "baseline", 0), ("a", 1, "baseline", None)]
        out = pb.identify([1], roster, rows)
        self.assertEqual((out["effect"], out["unknown_arm_mass"]), (["-1", "1/2"], "3/2"))
        empty = pb.identify([1], roster, [])
        self.assertEqual((empty["effect"], empty["neither"]), (["-1", "1"], 2))

    def test_planned_width_and_first_strict_cutoff(self):
        design = pb.plan([1], ["1/10000"], "1/4", width_cap="1/5", alpha="1/5", beta="1/10")
        roster = [("a", 0, 5)]
        rows = [("a", i, "baseline", 1) for i in range(5)]
        rows += [("a", i, "candidate", 0) for i in range(4)]
        out = pb.assess(design, roster, rows)
        self.assertEqual((out["effect"], out["within_width_cap"], out["cutoff_relation"]),
                         (["4/5", "1"], True, "all_above"))
        partial = pb.assess(design, roster, rows[:-1])
        self.assertFalse(partial["within_width_cap"])
        tie = [("a", i, "baseline", "1/50") for i in range(5)]
        tie += [("a", i, "candidate", 0) for i in range(5)]
        equal = pb.assess(design, roster, tie)
        self.assertEqual((equal["margin_relation"], equal["cutoff_relation"]),
                         ("all_above", "none_above"))

    def test_roster_and_domain(self):
        roster = [("a", 0, 1)]
        row = ("a", 0, "candidate", 1)
        for reports in ([row, row], [("b", 0, "baseline", 0)], [("a", 1, "candidate", 0)],
                        [("a", 0, "x", 0)], [("a", 0, "candidate", "3/2")]):
            with self.assertRaises(ValueError):
                pb.identify([1], roster, reports)
        for bad in ([], roster * 2, [("a", 0, 0)], [("a", 1, 1)]):
            with self.assertRaises(ValueError):
                pb.identify([1], bad, [])

    def test_budget_mismatch(self):
        with self.assertRaises(ValueError):
            pb.plan([1], ["1/4"], "1/8", width_cap="1/8")
        design = pb.plan([1], None, "1/4", mode="separate", width_cap="1/16")
        with self.assertRaises(ValueError):
            pb.assess(design, [("a", 0, 1)], [])
        design["budget"]["counts"] = [1]
        with self.assertRaises(ValueError):
            pb.assess(design, [("a", 0, 1)], [])


if __name__ == "__main__":
    unittest.main()
