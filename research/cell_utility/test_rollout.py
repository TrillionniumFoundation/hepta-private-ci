import itertools
import math
import unittest

import rollout as r


class RolloutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = r.study()

    def test_separate_serials_and_clean_expert(self):
        tasks = [c for p in ("fit", "collect", "new", "old") for c in r.panel(p)]
        self.assertEqual(len(set(c.serial for c in tasks)), 512)
        for c in tasks:
            won, history = r.episode(c, r.teacher)
            self.assertTrue(won)
            self.assertEqual([o[0] for o, _ in history], ["query", "read", "verify", "answer"])

    def test_visible_recovery_only_after_wrong_action(self):
        a = r.Session(r.Case(1, 1, 0, 2, 0))
        b = r.Session(r.Case(2, 1, 0, 3, 1))
        self.assertEqual(a.observation(), b.observation())
        a.step("query_A")
        b.step("query_A")
        self.assertNotEqual(a.observation(), b.observation())
        a.step(r.teacher(b.observation()))
        self.assertFalse(a.complete)
        with self.assertRaises(ValueError):
            a.step("read")

    def test_labels_and_equal_error_counterexample(self):
        data = self.data
        self.assertEqual(sorted(map(tuple, data["additional_labels"])), [("repair", i) for i in range(4)])
        arms = data["arms"]["new"]
        self.assertEqual(arms["baseline"]["clean_error"], arms["targeted"]["clean_error"])
        self.assertEqual(arms["targeted"]["clean_error"], 1 / 8)
        self.assertEqual([v["student"]["success"] for v in data["learning_curve"]],
                         [1 / 2, 5 / 8, 3 / 4, 7 / 8, 1])
        self.assertGreater(arms["interaction"]["utility"], arms["targeted"]["utility"])

    def test_exact_random_sampling_against_direct_enumeration(self):
        pool = [(("repair", i), None) for i in (0, 0, 1, 2)] + [(("read",), None)]
        outcomes = {subset: {k: len(subset) for k in ("success", "decisions", "utility", "clean_error")}
                    for n in range(5) for subset in itertools.combinations(range(4), n)}
        for n in range(5):
            mean = sum(len({obs[1] for obs, _ in chosen if obs[0] == "repair"})
                       for chosen in itertools.combinations(pool, n)) / math.comb(len(pool), n)
            self.assertAlmostEqual(r.expected(pool, n, outcomes)["success"], mean)

    def test_order_expectation_against_tail_probabilities(self):
        for n in (32, 128):
            tail = sum((-1) ** (j + 1) * math.comb(4, j) * math.comb(n - j * 8, k)
                       / math.comb(n, k) for k in range(n) for j in range(1, 5))
            self.assertAlmostEqual(r.collection_mean(n), tail)

    def test_expired_repair_loses_utility(self):
        arms = self.data["arms"]["deadline"]
        self.assertEqual(arms["guarded"], arms["baseline"])
        self.assertLess(arms["targeted"]["utility"], arms["baseline"]["utility"])

    def test_retention_rejects_changed_action(self):
        cases = tuple(r.panel("old"))
        self.assertTrue(self.data["old_identical"])
        self.assertFalse(r.retained(r.teacher, lambda _: "query_B", cases))


if __name__ == "__main__":
    unittest.main()
