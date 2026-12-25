from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import matched
import moments
from prefix import Q, Step


def source(teacher, keys):
    rng = np.random.default_rng(1 if teacher == "gpt" else 2)
    records = []
    for task in keys:
        for role in (0, 1):
            for i in range(7):
                x = (role, *rng.integers(0, 2, size=63).tolist())
                records.append(Step(task, f"{task}-{teacher}-{role}-{i}", teacher,
                                    True, x, i%3, False))
    return records


class MatchedTests(unittest.TestCase):
    def setUp(self):
        self.gpt = source("gpt", "abcd")
        self.claude = source("claude", "bcde")

    def test_task_order_quotas_and_nested_samples(self):
        trials = matched.sample(self.gpt, self.claude, 3)
        self.assertEqual(trials, matched.sample(self.gpt, self.claude, 3))
        self.assertNotEqual(trials, matched.sample(self.gpt, self.claude, 7))
        self.assertEqual(trials["mixed"], trials["routed"])
        support = [batch[0].source for batch in trials["mixed"]]
        self.assertEqual(sorted(support), list("bcd"))
        for arm, blocks in trials.items():
            self.assertEqual(len(blocks), 3)
            for key, rows in zip(support, blocks, strict=True):
                self.assertEqual(len({r.sample for r in rows}), 8)
                self.assertEqual(Counter((r.source, r.x[0]) for r in rows),
                                 {(key, 0): 4, (key, 1): 4})
                if arm == "mixed":
                    self.assertEqual(Counter((r.teacher, r.x[0]) for r in rows),
                                     {(t, k): 2 for t in ("gpt", "claude") for k in [0, 1]})
                    for r in rows:
                        self.assertIn(r, trials[r.teacher][support.index(key)])

    def test_bad_training_source_refused(self):
        for wrong in [self.gpt + [self.gpt[0]], self.gpt[:1],
                      [replace(r, success=False) for r in self.gpt],
                      [r for r in self.gpt if r.source != "c" or r.x[0]]]:
            with self.assertRaises(ValueError):
                matched.sample(wrong, self.claude, 2)

    def test_exact_pooled_and_gradient_gap(self):
        rows = matched.sample(self.gpt, self.claude, 7)["mixed"]
        x, y = moments.matrix(sum(rows, []), 3)
        direct = moments.quantize(moments.solve(x.T @ x, x.T @ y))
        blocks = matched.design(rows, 3, False)
        a = np.vstack((x, 2*np.eye(x.shape[1])))
        b = np.vstack((y, np.zeros((x.shape[1], y.shape[1]))))
        optimum = np.linalg.lstsq(a, b, rcond=None)[0]
        for method in matched.METHODS:
            q, report = matched.sequence(blocks, method)
            if method == "direct":
                self.assertEqual(q[0].T.tolist(), direct)
            gap = .5 * np.sum((a @ (q[0]/Q-optimum))**2)
            self.assertLessEqual(gap, report["max_gap"]+1e-12)
            self.assertFalse(report["failed_prefixes"])

    def test_cap_hits_are_retained(self):
        rows = matched.sample(self.gpt, self.claude, 7)["mixed"]
        with patch.object(matched, "CAP", 0):
            _, report = matched.sequence(matched.design(rows, 3, True), "agd")
        self.assertEqual(report["failed_prefixes"], [0, 1, 2])

    def test_route_selection_and_tie_abstention(self):
        heads = [np.array([[1, 0], [0, 1]]), np.array([[0, 1], [0, 1]])]
        x = np.array([[0, 1], [1, 0], [0, 0]])
        np.testing.assert_array_equal(matched.predict(heads, x), [1, 1, -1])
        np.testing.assert_array_equal(matched.predict(heads[:1], x), [1, 0, -1])

    def test_macro_gives_tasks_equal_weight(self):
        a, b = self.gpt[0], self.gpt[-1]
        rows = [replace(a, y=0)]*9 + [replace(b, y=1)]
        head = np.zeros((65, len(matched.prefix.ACTIONS["airline"])), dtype=int)
        head[-1, 0] = Q
        models = {method: [head] for method in matched.METHODS}
        metrics = {method: {} for method in matched.METHODS}
        result = matched.evaluate("airline", rows, {11: (1, {"test": (models, metrics)})})
        self.assertEqual(result["trials"][0]["arms"]["test"]["direct"]["task_macro"], .5)


def check_native(archive, binary):
    """Independently replay all final direct heads through the original Rust scorer."""
    saved = json.loads(Path(__file__).with_name("matched_results.json").read_bytes())
    for domain in matched.prefix.DOMAINS:
        _, gpt = matched.prefix.rows(archive, domain, "gpt", True)
        _, claude = matched.prefix.rows(archive, domain, "claude", True)
        _, evaluation = matched.prefix.rows(archive, domain, "o4", False)
        calls, errors = 0, []
        for item in saved["domains"][domain]["trials"]:
            for arm, blocks in matched.sample(gpt, claude, item["seed"]).items():
                scores = defaultdict(list)
                for route in ((0, 1) if arm == "routed" else (None,)):
                    rows = [r for batch in blocks for r in batch if route is None or r.x[0] == route]
                    test = [r for r in evaluation if route is None or r.x[0] == route]
                    x, y = moments.matrix(rows, len(matched.prefix.ACTIONS[domain]))
                    weights = moments.quantize(moments.solve(x.T @ x, x.T @ y))
                    predictions, _ = moments.score(binary, domain, weights, test)
                    calls += 1
                    for r, y in zip(test, predictions, strict=True):
                        scores[r.source].append(y == r.y)
                observed = np.mean([np.mean(v) for v in scores.values()])
                errors.append(abs(observed - item["arms"][arm]["direct"]["task_macro"]))
        if max(errors) >= 1e-14:
            raise ArithmeticError("native score mismatch")
        print(domain, "heads", calls, "comparisons", len(errors), "max error", max(errors))


if __name__ == "__main__":
    unittest.main()
