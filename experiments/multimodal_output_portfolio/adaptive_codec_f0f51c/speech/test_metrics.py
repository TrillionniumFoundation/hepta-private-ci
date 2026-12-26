import unittest
from itertools import product

import numpy as np
from metrics import bootstrap_table, comparisons, signs, summarize


class MetricTests(unittest.TestCase):
    def test_signs_and_holm(self):
        self.assertEqual(signs(np.ones(8)), 1 / 256)
        self.assertEqual(signs(np.zeros(8)), 1)
        self.assertEqual(signs(np.array([1, 0, 0, 0])), 0.5)
        group = {"A": np.ones(8), "B": np.ones(8) * 2, "C": np.ones(8)}
        results = comparisons(group, "A", ("B", "C"))
        self.assertEqual(results["B"]["p_holm"], 2 / 256)
        self.assertEqual(results["C"]["p_holm"], 1)
        np.testing.assert_allclose(results["B"]["bootstrap_95"], np.log(2) / 4)
        self.assertEqual(results["C"]["ties"], 8)

    def test_exact_cluster_bootstrap(self):
        x = np.arange(4) + 1
        counts, w = bootstrap_table(4)
        brute = [sum(t) for t in product(x, repeat=4)]
        self.assertEqual(sorted(np.repeat(counts @ x, w)), sorted(brute))

    def test_seed_and_task_hierarchy(self):
        r = np.random.default_rng(14)
        q = r.random((960, 4, 4))
        routes = r.integers(0, 5, (3, 960))
        row, cluster = summarize(q, routes, 8)
        self.assertEqual(len(cluster), 8)
        self.assertEqual(row["tasks"], 2880)
        self.assertAlmostEqual(-np.log(cluster.mean()) / 4, row["ce"])
        self.assertAlmostEqual(row["mean"] + row["mean_cost"], row["gross_mean"])
        self.assertAlmostEqual(
            row["ce"], summarize(q, np.tile(routes, (2, 1)), 8)[0]["ce"]
        )
        with self.assertRaises(ValueError):
            summarize(q, routes, 4)


if __name__ == "__main__":
    unittest.main()
