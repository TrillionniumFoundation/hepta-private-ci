import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from transfer_domain.freeze import empty_audit
from .policy import panel, split
from .selector import K, N, RIDGE, assignments, decode, encode, joint, solve
from .study import run


class SelectionTests(TestCase):
    def test_stays_visible_and_current_label_is_not_input(self):
        def make(calls):
            stream = [{"role": "user", "tool_calls": [{"name": "internal"}]},
                      {"role": "tool", "requestor": "user"},
                      {"role": "user"}, {"role": "assistant", "tool_calls": calls}]
            audit = empty_audit()
            result = panel([dict(messages=stream)], audit)
            self.assertEqual(audit["user_invocations"], 0)
            return result
        no, yes = make([]), make([{"name": "lookup"}])
        self.assertEqual(no.inputs.raw, yes.inputs.raw)
        self.assertNotEqual(no.y[0], yes.y[0])
        self.assertEqual(no.inputs.raw[0][0], 0)

    def test_split_disjoint(self):
        for n in (50, 114):
            order = list(range(n))
            a, b, c = split(order)
            self.assertEqual(a + b + c, order)
            self.assertFalse((set(a) | set(b)) & set(c))
            self.assertEqual(len(a), n // 3)
        with self.assertRaises(ValueError):
            split([1, 1, 2])

    def test_all_perfect_matchings_and_uniform_marginal(self):
        groups = assignments([bytes([i]) for i in range(N)])
        self.assertEqual(len({tuple(x) for x in groups}), 10395)
        for i in range(N):
            self.assertTrue((groups[:, i] != i).all())
            self.assertTrue((groups[np.arange(len(groups)), groups[:, i]] == i).all())
            self.assertTrue((np.delete(np.bincount(groups[:, i], minlength=N), i) == 945).all())

    def test_simplex_full_beats_single_columns_on_validation_objective(self):
        rng = np.random.default_rng(784)
        p = rng.random((N, K))
        moments = (rng.random((N, K)) - .5) / K
        b = rng.random((N, K)) / K
        s = solve([encode(p[i], moments[i], b[i]) for i in range(N)])
        for i in range(N):
            d = s["p"] - s["p"][i]
            full = s["full"][i]
            shift = full @ d
            value = 2 * moments[i] @ shift - b[i] @ (shift**2) - RIDGE * (full @ full)
            self.assertGreaterEqual(value + 1e-11, s["gain"][i].max())
        a, gap, _ = joint(np.array([2., 3.]), np.eye(2))
        np.testing.assert_allclose(a, [0, 1])
        self.assertLess(gap, 1e-11)

    def test_reject_bad_messages(self):
        packet = encode(np.zeros(K), np.zeros(K), np.zeros(K))
        for invalid in (packet[:-1], packet + b"x", bytearray(packet),
                        encode(np.zeros(K), np.full(K, np.nan), np.zeros(K))):
            with self.assertRaises(ValueError):
                decode(invalid)
        with self.assertRaises(ValueError):
            solve([packet] * N)


class ArchiveTests(TestCase):
    def test_published_coverage(self):
        result = json.loads(Path(__file__).with_name("results.json").read_bytes())
        p = json.loads(Path(__file__).with_name("precision.json").read_bytes())
        cohorts = list(result["coverage"].values())
        for key, count in (("fit", 92), ("validation", 93), ("score", 93)):
            self.assertEqual(sum(x[key]["tasks"] for x in cohorts), count)
        self.assertEqual(sum(x["score"]["rows"] for x in cohorts), 6506)
        self.assertLess(result["selection"]["max_moment_error"], 1e-12)
        self.assertLess(result["selection"]["maximum_gap"], 1e-11)
        costs = result["selection"]["costs"]
        self.assertEqual(costs["pair"], costs["random"])
        self.assertLess(p["cost"]["total"], costs["pair"]["total"])
        for domain in p["domains"].values():
            self.assertLessEqual(domain["max_probability_error"], 1 / 131070 + 1e-12)
            self.assertLessEqual(abs(domain["brier_change"]), 1 / 65535 + 1e-12)

    @skipUnless(os.getenv("MINI_TREE"), "public pinned tau2 clone required")
    def test_rebuild(self):
        actual = run(Path(os.environ["MINI_TREE"]))
        self.assertEqual(actual, json.loads(Path(__file__).with_name("results.json").read_bytes()))
