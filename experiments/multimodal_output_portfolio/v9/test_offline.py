"""Offline checks for draft feedback, rank control and retained aggregate evidence.

The synthetic cases exercise the individual primitives, not a retraining of the
CREMA-D models. No original media, network connection or GPU is required.
"""

import itertools
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import media as m
import offline as o
import rank as r
import rank_live as live
import numpy as np
from scipy.optimize import linprog


def saved(name):
    return json.loads(Path(__file__).with_name(name + "_results.json").read_text())


ACTORS = np.repeat(np.r_[np.arange(12), 48, 49, 64, 65], 2)
WIDTHS = (4, 960, 100, 600)


class DraftTest(unittest.TestCase):
    def test_sampling_folds_and_hidden_targets(self):
        rng = np.random.default_rng(718)
        a = ACTORS
        x = rng.random((len(a), 424))
        labels = [rng.random((len(a), d)) for d in WIDTHS]
        change = [np.where((a >= 48)[:, None], 1 - t, t) for t in labels]
        seen = []

        def cheap_prediction(x, y, tr, ev, reg):
            self.assertGreater(len(ev), 0)
            self.assertTrue((a[tr] < 48).all())
            self.assertFalse(set(a[tr]) & set(a[ev]))
            seen.append(set(a[ev]))
            return np.broadcast_to(y[tr].mean(0), (len(ev), y.shape[1]))

        # Keep the production sampler, intercept only each large readout fit.
        with patch.object(m, "ridge", side_effect=cheap_prediction):
            base = list(o.sample_bank(a, x, labels))
            alt = list(o.sample_bank(a, x, change))
        self.assertEqual(len(seen), 2 * 5 * o.K)
        self.assertEqual(set.union(*seen[:5]), set(a))
        for first, second in zip(base, alt, strict=True):
            for j, v in enumerate(first):
                np.testing.assert_array_equal(v, second[j])
            np.testing.assert_allclose(first[0].sum(1), 1.)
            for v in first[1:]:
                self.assertTrue(((0 <= v) & (v <= 1)).all())
                np.testing.assert_array_equal(v * 255, np.rint(v * 255))

    def test_draft_actions_and_independent_draw(self):
        rng = np.random.default_rng(719)
        a, n = ACTORS, len(ACTORS)
        x = rng.random((n, 424))
        y = [rng.random((n, d)) for d in WIDTHS]
        changed = [np.where((a >= 64)[:, None], 1 - t, t) for t in y]
        full = [rng.random((n, d)) for d in WIDTHS]
        drafts = [[rng.random((n, d)) for d in WIDTHS] for _ in range(o.K)]
        scale = [1.] * 4

        def run(truth):
            bank = (a, [x], [full], truth, scale)
            with patch.object(m, "banks", return_value=bank), patch.object(
                o, "sample_bank", return_value=iter(drafts)
            ):
                return o.solve(None, False)

        _, decisions, outcomes, work, selection = run(y)
        _, changed_decisions, changed_outcomes, _, alt_selection = run(changed)
        self.assertEqual(selection, alt_selection)
        for key in ("fixed", "before", "after"):
            np.testing.assert_array_equal(decisions[key], changed_decisions[key])
        self.assertFalse(np.allclose(outcomes["after"], changed_outcomes["after"]))
        self.assertTrue((np.ptp(decisions["before"], axis=1) == 0).all())
        self.assertGreater(np.sum(np.ptp(decisions["after"], axis=1) > 0), 0)
        np.testing.assert_array_equal(work["after"], work["independent"])
        # Explicit all-pairs integration over independent draft/action seeds.
        table = np.stack([m.costs([d, full, full], y, scale)[0][:, [1, 6, 11, 16]]
                          for d in drafts], axis=1)
        for i in range(n):
            plans = decisions["after"][i]
            actual = sum(table[i, j, k] for j, k in enumerate(plans)) / o.K
            blind = sum(table[i, j, k] for j in range(o.K) for k in plans) / o.K**2
            self.assertAlmostEqual(actual, outcomes["after"][i])
            self.assertAlmostEqual(blind, outcomes["independent"][i])
            self.assertLessEqual(outcomes["oracle"][i], min(actual, blind) + 1.e-12)
            self.assertEqual(work["after"][i], sum(WIDTHS[k] for k in plans)/o.K)


class RankTest(unittest.TestCase):
    def test_menu_and_rank_increments(self):
        self.assertEqual(len(r.STATES), 35)
        self.assertEqual(sum(bool(r.children(s)) for s in r.STATES), 20)
        self.assertEqual(set(r.STATES), {s for s in itertools.product(range(5), repeat=3)
                                         if sum(s) <= 4})
        with self.assertRaises(ValueError):
            r.menu(424, .001)
        for d, f in itertools.product((424, 568), r.FRACTIONS):
            rr, price, limit = r.menu(d, f)
            self.assertEqual(limit, int(1664 * d * f))
            self.assertTrue(np.all(price + 32 * 35 <= limit))
            np.testing.assert_array_equal(rr[0], [4, 4, 4])
            rates = np.array(WIDTHS[1:]) + d
            for i, state in enumerate(r.STATES):
                self.assertEqual(price[i], 4 * d + rr[i] @ rates)
                self.assertTrue(np.all(rr[i] <= np.minimum(d, WIDTHS[1:])))
                for j, nxt in enumerate(r.children(state)):
                    step = np.array(r.STATES[nxt]) - state
                    np.testing.assert_array_equal(step, np.eye(3, dtype=int)[j])
                    delta = rr[nxt] - rr[i]
                    self.assertTrue(np.all(delta >= 0))
                    self.assertEqual(delta.sum(), delta[j])

    def test_full_factor_reconstruction(self):
        rng = np.random.default_rng(21)
        train = np.arange(32) < 24
        x, y, offset = [rng.normal(size=(32, k)) for k in (8, 13, 13)]
        z, a, b, base = r.rank_factors(x, y, train, offset)
        ref = m.ridge(x, y-offset, np.flatnonzero(train), np.arange(len(x)), .65)
        np.testing.assert_allclose(base + (z @ a) @ b, ref + offset, atol=1.e-12)
        y[~train] = np.nan
        _, a2, b2, base2 = r.rank_factors(x, y, train, offset)
        np.testing.assert_allclose(base2 + (z @ a2) @ b2, ref + offset, atol=1.e-12)

    def test_schedule_respects_visible_information(self):
        rng = np.random.default_rng(22)
        actor = ACTORS
        test = actor >= 64
        moments = 1 + rng.random((len(actor), 35))
        signals = [rng.normal(size=(len(actor), 32)) if sum(s) < 4 else None
                   for s in r.STATES]
        first = r.schedule(actor, moments, signals)
        changed = moments.copy()
        changed[test] = 10 - moments[test]
        second = r.schedule(actor, changed, signals)
        self.assertTrue(np.all(first["oracle"][test] != second["oracle"][test]))
        for key in ("initial", "feedback", "static"):
            np.testing.assert_array_equal(first[key], second[key])
        # Make immediate STOP strictly optimal across all training trajectories.
        # Mutating every downstream signal cannot change the root action.
        stop = np.broadcast_to(np.arange(35, dtype=float), moments.shape)
        for i in range(1, len(signals)):
            if signals[i] is not None:
                signals[i][test] = 1.e4
        np.testing.assert_array_equal(r.schedule(actor, stop, signals)["feedback"], 0)


class LiveTest(unittest.TestCase):
    def test_incremental_paths_costs_and_stop(self):
        rng = np.random.default_rng(392)
        d, frac = 424, .05
        rr, price, limit = r.menu(d, frac)
        x = rng.random((1, d))
        text = np.zeros(d), np.ones(d), np.zeros((d, 4)), np.zeros(4)
        factors = [(rng.normal(0, .02, size=(d, k)), rng.normal(0, .02, size=(k, width)),
                    np.full(width, .1)) for k, width in zip(rr.max(0), WIDTHS[1:], strict=True)]
        offsets = [0., x[:, 4:104], np.tile(x[:, 4:104], (1, 6))]

        # All 121 possible lane sequences of length zero through four.
        for depth in range(5):
            for sequence in itertools.product(range(3), repeat=depth):
                table, path, counts = {}, [0], [0, 0, 0]
                for j in sequence + (() if depth == 4 else (None,)):
                    bias = np.ones(3)
                    if j is not None:
                        bias[j] = -1
                    table[path[-1]] = np.zeros(32), np.ones(32), np.zeros((32, 3)), bias
                    if j is not None:
                        counts[j] += 1
                        path.append(r.STATES.index(tuple(counts)))
                # Missing controllers at all off-path nodes are intentional.
                out, node, paid, visited = live.execute((text, factors, {frac: table}), x, frac)
                self.assertEqual(visited, path)
                self.assertEqual(node, path[-1])
                self.assertEqual(paid, price[node] + min(depth + 1, 4) * 96)
                self.assertLessEqual(paid, limit)
                for lane, (a, b, base) in enumerate(factors):
                    k = rr[node, lane]
                    ref = base + offsets[lane] + (x @ a[:, :k]) @ b[:k]
                    np.testing.assert_array_equal(out[lane+1], np.rint(ref.clip(0, 1)*255)/255)
        with self.assertRaises(ValueError):
            live.execute(None, np.repeat(x, 2, axis=0), frac)
        with self.assertRaises(ValueError):
            live.fit([None] * 3, False)

    def test_lp_vs_independent_solver(self):
        rng = np.random.default_rng(333)
        for trial in range(20):
            cost = rng.integers(1, 16, size=13)
            mean = rng.random(len(cost)) + 1.
            limit = (float(cost.min()), float(cost.max()),
                     float(rng.uniform(cost.min(), cost.max())))[trial % 3]
            i, j, p = live.optimal_pair(cost, mean, limit)
            ref = linprog(mean, A_ub=cost[None], b_ub=[limit],
                          A_eq=np.ones((1, len(mean))), b_eq=[1.], method="highs")
            self.assertTrue(ref.success)
            self.assertTrue(0 <= p <= 1)
            self.assertLessEqual((1-p)*cost[i] + p*cost[j], limit + 1.e-10)
            self.assertAlmostEqual((1-p)*mean[i] + p*mean[j], ref.fun, places=10)
        with self.assertRaises(ValueError):
            live.optimal_pair(np.array([5, 6]), np.array([2., 1.]), 4)

    def test_development_and_retrospective_bound(self):
        # Test changes affect the hindsight LP but cannot retarget the dev LP.
        actors = np.array([48, 49, 64, 64, 65])
        test = np.array([2, 3, 4])
        cost = np.array([2., 5., 8.])
        paid = np.full(5, 5.)
        choices = np.ones(5, int)
        z = np.array([[3., 3., 1.], [3., 3., 1.], [2., 1., 4.],
                      [2., 1., 4.], [2., 1., 4.]])
        first = live.compare(actors, test, cost, paid, z, choices)
        z[test] = [1., 3., 4.]
        second = live.compare(actors, test, cost, paid, z, choices)
        self.assertEqual(first["dev"]["policy"], [0, 2, .5])
        self.assertEqual(first["dev"]["policy"], second["dev"]["policy"])
        self.assertNotEqual(first["test_bound"]["policy"], second["test_bound"]["policy"])
        for row in (first, second):
            self.assertLess(row["test_bound"]["ce"], row["dev"]["ce"])


class RetainedTest(unittest.TestCase):
    def test_offline_counts_and_costs(self):
        record = saved("offline")
        for variant in ("plain", "event"):
            for key, expected in (("reference", 646), ("two_phrases", 216)):
                entry = record[variant][key]
                self.assertEqual(entry["n"], expected)
                self.assertRegex(entry["transcript"], r"^[a-f0-9]{64}$")
                for policy, counts in entry["actions"].items():
                    self.assertEqual(sum(counts), expected * 8)
                    self.assertAlmostEqual(np.dot(counts, WIDTHS)/sum(counts),
                                           entry["extra_rows"][policy])
                    self.assertLessEqual(entry["ce"]["oracle"], entry["ce"][policy]+1.e-12)
                self.assertEqual(entry["extra_rows"]["after"], entry["extra_rows"]["independent"])
                for policy, comparison in entry["after_minus"].items():
                    self.assertAlmostEqual(comparison["delta"], entry["ce"]["after"]-entry["ce"][policy])
                    self.assertTrue(0 <= comparison["wins"] <= 27)

    def test_cross_report_caps_losses_and_mixture_budgets(self):
        offline, rank, actual = saved("offline"), saved("rank"), saved("rank_live")
        for variant, d in (("ordinary", 424), ("event", 568)):
            raw = offline["plain" if variant == "ordinary" else variant]
            for f in r.FRACTIONS:
                rr, cost, cap = r.menu(d, f)
                trace = actual[variant][str(f)]
                self.assertEqual(trace["matches"], 862)
                self.assertEqual(trace["cap"], cap)
                self.assertLessEqual(trace["max_paid"], cap)
                self.assertLess(trace["max_error"], 1.e-10)
                self.assertRegex(trace["path_digest"], r"^[a-f0-9]{64}$")
                for base, cell, live_case in zip(("reference", "two_phrases"),
                                                rank[variant][str(f)], trace["costs"], strict=True):
                    n = raw[base]["n"]
                    self.assertEqual(sum(cell["steps"]), n)
                    self.assertEqual(cell["cap"], cap)
                    self.assertLessEqual(cell["max_dynamic"], cap)
                    self.assertAlmostEqual(raw[base]["ce"]["full"], cell["ce"]["full"])
                    self.assertAlmostEqual(live_case["after"], cell["ce"]["feedback"])
                    for name in ("static", "initial", "feedback"):
                        self.assertLessEqual(cell["ce"]["oracle"], cell["ce"][name]+1.e-12)
                    # rank.measure reserves four controller calls. rank_live
                    # charges only those made, including a STOP at depth <4.
                    saved_macs = sum((4 - min(k + 1, 4))*96*freq
                                     for k, freq in enumerate(cell["steps"]))
                    predicted = cell["mean_linear_share_bound"]["feedback"] * (1664*d)
                    self.assertAlmostEqual(predicted-saved_macs/n, live_case["budget"], places=7)
                    self.assertLessEqual(live_case["test_bound"]["ce"],
                                         live_case["dev"]["ce"]+1.e-10)
                    for version in ("dev", "test_bound"):
                        rec = live_case[version]
                        i, j, p = rec["policy"]
                        self.assertTrue(0 <= p <= 1)
                        self.assertAlmostEqual((1-p)*cost[i]+p*cost[j], rec["mac"], places=7)
                        self.assertLessEqual(rec["mac"], live_case["budget"]+1.e-8)
                        self.assertAlmostEqual(rec["delta"], live_case["after"] - rec["ce"])


if __name__ == "__main__":
    unittest.main()
