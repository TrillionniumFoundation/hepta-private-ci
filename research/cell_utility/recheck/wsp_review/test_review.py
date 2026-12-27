"""Pure synthetic cases by default. Pass the pinned data directory for the full comparison."""
from copy import deepcopy
from fractions import Fraction as Q
import json
from pathlib import Path
import sys
from unittest import TestCase

if __package__:
    from . import review
else:
    sys.path.insert(0, str(Path(__file__).parent))
    import review


def saved():
    return json.loads((review.BASE/"report.json").read_bytes())


class Endpoint(TestCase):
    def test_boundary(self):
        row = dict(coordinate="b17", count=32768, precision=80, rounding="Decimal ROUND_FLOOR",
                   bet_fractions=review.MENUS["mean"], alpha="1/10000", threshold="10000",
                   target="1/10000", component_cap="70000", component_lower=["69994"]+["1"]*6,
                   mixture_lower="10000", passed=True)
        self.assertEqual(review.mixture(row), [0, 1, 1])
        for field, other in (("passed", False), ("threshold", "9999"), ("mixture_lower", "10001"),
                             ("bet_fractions", list(reversed(row["bet_fractions"]))),
                             ("component_lower", ["70001"]+["1"]*6)):
            with self.assertRaises(ValueError):
                review.mixture(dict(row, **{field: other}))

    def test_order_matters(self):
        def terminal(values):
            prod = Q(1)
            for x in values:
                prod = min(Q(2), prod*(1+Q(x, 2)))
            return prod
        items = [1]*4+[-1]
        self.assertEqual(terminal(items), 1)
        self.assertEqual(terminal(reversed(items)), 2)

    def test_report(self):
        data = saved()
        self.assertEqual(Q(data["combined"])+Q(data["room"]), Q(1, 20))
        self.assertGreater(Q(data["room"]), 0)
        self.assertEqual(data["passing"], list(review.MODELS[1:]))
        self.assertEqual(len(data["coordinate_checks"]), 10)
        self.assertEqual(sum(v[2] for v in data["coordinate_checks"].values()), 822)
        self.assertEqual([k for k, v in data["coordinate_checks"].items() if v[1] == 0],
                         ["b17/independent", "b17/learned"])
        self.assertEqual(min(Q(x) for x in data["child_root_fractions"].values()),
                         Q(44725059492936604155, 147573952589676412928))


def audit_inputs(folder):
    data = review.load(folder)
    if review.evaluate(data) != saved():
        raise ValueError("saved report differs")
    # Work on temporary copies, never rewrite an input.
    edits = [
        ("STATISTICS.public.json", ("coordinates", 1, "mixture_lower"), "10001"),
        ("STATISTICS.public.json", ("coordinates", 1, "passed"), False),
        ("ROOT_TERMINAL_SUMMARY.public.json", ("rows", 1, "candidate_OOD_root_tail_exact"), "1/9"),
        ("PRE_FROZEN_BUDGET.public.json", ("error_ledger", "old_exact_upper"), "1/100"),
        ("RESULT.public.json", ("Actor_counts", "ball_adam_predict_returns"), 0),
        ("PROCESS_COST.public.json", ("returncode",), 1),
        ("independent_raw_review/RESULT.public.json", ("side_changes", "ball_direct"), 0),
        ("independent_statistics_review/REVIEW.public.json", ("checks", "directed_component_updates"), 0),
        ("AUXILIARY_COST.public.json", ("rows", 1, "child_predict_CPU_per_OOD_world_exact"), "1/100"),
    ]
    for file, path, change in edits:
        altered = {**data, file: deepcopy(data[file])}
        target = altered[file]
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = change
        try:
            review.evaluate(altered)
        except ValueError:
            continue
        raise AssertionError("unexpected acceptance: "+file)
    print("Exact report matched, rejected", len(edits), "changed aggregates")


if __name__ == "__main__":
    import unittest
    if len(sys.argv) == 2:
        audit_inputs(Path(sys.argv.pop()))
    unittest.main(
        testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
