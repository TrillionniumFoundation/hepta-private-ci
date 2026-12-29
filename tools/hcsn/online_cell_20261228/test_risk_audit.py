import unittest

import numpy as np

from .risk_audit import (analyze, classification, exact_confusion, fixed_boundaries,
                         omission, rank, weights)


class RiskAuditTests(unittest.TestCase):
    def test_failure_is_positive_tie_is_success(self):
        fail = np.array([True, True, False, False])
        probabilities = np.array([.49, .50, .49, .50])
        actual = classification(fail, probabilities)
        np.testing.assert_array_equal(actual, np.eye(4, dtype=bool)[[0, 2, 1, 3]])
        self.assertEqual(classification(fail, probabilities, .5).sum(axis=1).tolist(), [2, 2, 0, 0])
        self.assertEqual(classification(fail, probabilities, 2.).sum(axis=1).tolist(), [0, 0, 2, 2])
        for bad in (0, -1, np.inf, np.nan):
            with self.assertRaises(ValueError):
                classification(fail, probabilities, bad)

    def test_ties_and_one_class(self):
        fail = np.array([True, False, True, False])
        self.assertEqual(rank(fail, np.full(4, .7), 1), (.5, .5, .5))
        self.assertEqual(rank(fail, np.array([.1, .8, .2, .9]), 2), (1., 1., 2.))
        self.assertEqual(rank(~fail, np.array([.1, .8, .2, .9]), 2)[0], 0.)
        self.assertEqual(rank(np.ones(4, bool), np.arange(4), 3), (None, None, 3.))
        with self.assertRaises(ValueError):
            rank(fail, np.ones(4), 5)

    def test_pairwise_ranking_oracle(self):
        rng = np.random.default_rng(173)
        for _ in range(30):
            y = rng.integers(0, 2, 40).astype(bool)
            score = rng.integers(0, 7, 40)/6
            pos, neg = score[y], score[~y]
            auc, ap, hits = rank(y, score, 9)
            direct_auc = np.mean([1. if p < q else .5 if p == q else 0. for p in pos for q in neg])
            direct_ap = np.mean([y[score <= p].mean() for p in pos])
            threshold = sorted(score)[8]
            before, tied = score < threshold, score == threshold
            expected_hits = y[before].sum() + (9-before.sum())*y[tied].mean()
            self.assertAlmostEqual(auc, direct_auc)
            self.assertAlmostEqual(ap, direct_ap)
            self.assertAlmostEqual(hits, expected_hits)

    def test_distinct_averaging_and_omission(self):
        streams = [{"n": 2, "repo": "a"}, {"n": 4, "repo": "a"}, {"n": 2, "repo": "b"}]
        block = [[0, 2, 0, 0], [0, 0, 1, 3], [2, 0, 0, 0]]
        per_event, per_workflow, per_repository = exact_confusion(streams, block)
        self.assertEqual(float(per_event[1]), .25)
        self.assertEqual(float(per_workflow[1]), 1/3)
        self.assertEqual(float(per_repository[1]), .25)
        self.assertEqual(float(per_repository[0]), .5)
        self.assertEqual(float(per_event[0]), .25)
        np.testing.assert_allclose(weights(streams).sum(axis=1), 1.)
        self.assertEqual(omission(streams, block)[0], [2, 0, 0, 0, -1., -1., -1.])

    def test_interval_includes_ties(self):
        methods = {"no": (0, 0, 10, 20), "yes": (10, 20, 0, 0), "inside": (6, 2, 4, 18),
                   "weak": (3, 4, 7, 16)}
        limits = fixed_boundaries(methods)
        self.assertEqual(limits["inside"]["strictly_beats_both"], [4/18, 3.])
        self.assertEqual(limits["inside"]["minimum_including_ties"], [4/18, 3.])
        self.assertIsNone(limits["weak"]["minimum_including_ties"])
        self.assertIsNone(limits["no"]["strictly_beats_both"])
        self.assertEqual(limits["no"]["minimum_including_ties"], [3., None])

    def test_equal_budget(self):
        groups = [dict(repo="a", n=4), dict(repo="b", n=4)]
        y = np.array([True, False, True, False, False, True, True, False])
        scores = {"inside": np.array([.1, .9, .8, .4, .95, .2, .8, .5]),
                  "always_success": np.ones(8)}
        result = analyze(groups, y, scores)
        self.assertEqual(result["inside"]["counts"], [2, 1, 2, 3])
        self.assertEqual(result["inside"]["matched_alert_budget"]["alarms"], 3)
        self.assertEqual(result["always_success"]["matched_alert_budget"]["pooled_hits"], 1.5)
        self.assertIsNone(result["always_success"]["fixed_05"]["event"]["precision"])
