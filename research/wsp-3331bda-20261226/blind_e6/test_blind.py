"""Checks exercise the experiment locally without altering any evidence."""
import itertools
import json
import math
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from planner import (KIND, np, aliases, greedy, collapse, plan, nearest,
                     silent_directions, BUDGETS, METHODS, store, forward)
from experiment_blind import (GROUPS, N, digest, prepare, case_input, inverse, replace,
                              weights, hide_pair)


class BlindAudit(unittest.TestCase):
    def test_signed_aliases(self):
        t = np.array([[1., .5, -1., 0., .5], [-1., -.5, 1., 0., 0.]], dtype=np.float32)
        self.assertEqual(set(aliases(t)), {(0, 1, .5), (0, 2, -1.), (1, 2, -2.)})
        self.assertEqual(aliases(np.zeros((2, 3))), [])
        broken = t.copy()
        broken[0, 1] = np.nextafter(broken[0, 1], np.float32(1))
        self.assertEqual(aliases(broken), [(0, 2, -1.)])

    def test_greedy_bound_and_ties(self):
        rng = np.random.default_rng(17279)
        for _ in range(25):
            blocks = [collapse(rng.random((n, 8)) < .35) for n in (6, 8, 10)]
            order = rng.permutation(8)
            for b in (1, 2, 3, 4):
                ids = greedy(blocks, order, b)
                def mass(ix):
                    return sum((a[:, list(ix)].any(1)).mean() for a in blocks if len(a))
                best = max(mass(c) for c in itertools.combinations(range(8), b))
                self.assertGreaterEqual(mass(ids)+1e-12, (1-(1-1/b)**b)*best)
            np.testing.assert_array_equal(greedy([], order, 5), order[:5])
            np.testing.assert_array_equal(greedy([np.ones((1, 8), dtype=bool)], order, 5),
                                          order[:5])

    def test_edge_bounds(self):
        rng = np.random.default_rng(18188)
        r = store(rng.uniform(-.6, .6, 20000), KIND)
        signs = rng.choice([-1, 1], len(r))
        d = signs*rng.integers(inverse.A, inverse.B+1, len(r))
        q = inverse.corrupt(r, d, KIND)
        edge = nearest(q, signs)
        self.assertTrue(np.all((q-edge)*signs > 0))
        self.assertTrue(np.all((edge-r)*signs >= 0))

    def test_calibration_only(self):
        seed = 441233126
        p, _, _, _, x, _ = case_input(seed, "clean")
        c = weights(p, KIND)
        x = store(x, KIND)
        class Restricted:
            def __getitem__(self, key):
                if key not in (slice(96, None), slice(None, 16), slice(None, 32)):
                    raise AssertionError("unexpected held-out read during planning")
                return x[key]
        result = prepare(seed, c, Restricted())
        self.assertTrue(result["clean"][0] == "silent" and result["single"][0] == "unique")
        for label in ("clean", "single"):
            for selected in result[label][1][1].values():
                self.assertEqual(len(set(selected)), 8)
                self.assertTrue(np.all((selected >= 0) & (selected < 128)))
        for name in METHODS:
            np.testing.assert_array_equal(result["clean"][1][1][name],
                                          result["single"][1][1][name])
        with self.assertRaises(ValueError):
            plan(c, x[:32], x[96:], np.zeros(128, dtype=int))

    def test_direct_replay(self):
        seed = 441233128
        p, _, _, _, x, _ = case_input(seed, "clean")
        c = weights(p, KIND)
        x = store(x, KIND)
        y = forward(c, x[:32], KIND)[0]
        u, j, words, signs = silent_directions(c, x[:32])
        self.assertGreater(len(u), 0)
        for a, b, r in zip(u, j, words):
            q = replace(c, ("w1", (a, b), r), KIND)
            np.testing.assert_array_equal(forward(q, x[:32], KIND)[0], y)
        pair = hide_pair(c, x[:16], np.random.default_rng(17))
        self.assertIsNotNone(pair)
        q, ((a, i), di, (b, j), dj) = pair
        self.assertTrue(a == b and i != j)
        self.assertTrue(np.all(di*x[:16, i] + dj*x[:16, j] == 0))
        np.testing.assert_array_equal(forward(q, x[:16], KIND)[0], y[:16])

    def test_two_compatible_parents(self):
        report = json.loads((HERE/"counterexample.json").read_text())
        for f, sha in report["hashes"].items():
            self.assertEqual(digest(HERE/f), sha)
        for name in ("flat", "mixed_alias"):
            row = report["witnesses"][name]
            self.assertEqual(len(set(row["parents_sha256"])), 2)
            for source in ("calibration", "candidate_pool"):
                stage = row["stages"][source]
                self.assertGreater(stage["excited"], 0)
                self.assertGreater(stage["fp32_preactivation_different"], 0)
                self.assertEqual(stage["stored_hidden_different"], 0)
                self.assertEqual(stage["raw_different"], 0)
            self.assertGreater(row["stages"]["held"]["raw_different"], 0)

    def test_archived_counts(self):
        meta = json.loads((HERE/"results.json").read_text())
        cases = json.loads((HERE/"cases.json").read_text())
        for f, sha in meta["hashes"].items():
            self.assertEqual(digest(HERE/f), sha)
        for group in GROUPS:
            ref = meta["results"][group]
            rows = cases[group]
            self.assertEqual(len(rows["status"]), N)
            self.assertEqual(set(ref["budgets"]), {str(b) for b in BUDGETS})
            if group in ("clean", "single"):
                for name in METHODS:
                    self.assertEqual(set(rows["first_hit"][name]), {"0"})
                continue
            self.assertEqual(sum(n == 0 for n in rows["pool_hits"]), ref["pool_blind"])
            self.assertEqual(sum(n >= 0 for n in rows["pool_hits"]), ref["wrong_before_probe"])
            for b in BUDGETS:
                info = ref["budgets"][str(b)]
                expected = sum(math.comb(128-h, b)/math.comb(128, b)
                               for h in rows["pool_hits"] if h >= 0)
                self.assertAlmostEqual(info["random_expected_miss"], expected, delta=5.1e-6)
                for name in METHODS:
                    missed = [i for i, k in enumerate(rows["first_hit"][name])
                              if k != "-" and (int(k) == 0 or int(k) > b)]
                    m = info["methods"][name]
                    self.assertEqual(len(missed), m["miss"])
                    self.assertEqual(sum(rows["held_drift"][i] for i in missed),
                                     m["test_drift_rows"])
                    self.assertEqual(sum(rows["held_actions"][i] for i in missed),
                                     m["test_action_miss"])
                    self.assertGreaterEqual(m["miss"], ref["pool_blind"])


if __name__ == "__main__":
    unittest.main()
