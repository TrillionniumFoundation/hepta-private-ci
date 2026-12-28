import itertools
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..projection.assignment import assign as hard_assign
from ..scaling.optimize import fit_weights
from .schema import (BUDGET, D, N, SCHEDULE, SEEDS, SETTINGS, assign, broadcast, charges,
                     contribution, count_bytes, decode, design, encode, histogram,
                     histogram_bytes, merge, replay, without_self)
from .solve import basis, constrained, fit
from .study import run


class Frames(TestCase):
    def test_weak_composition_codec_is_bijective(self):
        for bins in range(2, 5):
            for total in range(6):
                codes = []
                for xs in itertools.product(range(total+1), repeat=bins):
                    if sum(xs) != total:
                        continue
                    values = np.array(xs, dtype=np.int64)
                    raw = histogram_bytes(values)
                    self.assertEqual(len(raw), count_bytes(total, bins))
                    np.testing.assert_array_equal(histogram(raw, total, bins), values)
                    codes.append(int.from_bytes(raw, "little"))
                self.assertEqual(sorted(codes), list(range(len(codes))))
        with self.assertRaises(ValueError):
            histogram(b"\xff", 1, 16)

    def test_identical_and_extreme_occupancies_fill_the_same_budget(self):
        p = np.ones((N, D))
        for index in (0, 3):
            r = SCHEDULE[index][1]
            for labels in (np.zeros(N, dtype=int), np.arange(N) % (1 << r)):
                actual = replay(p, labels, index)
                added = [contribution(row, r, k) for row, k in zip(p, labels, strict=True)]
                total = added[0]
                for partial in added[1:]:
                    total = merge(total, partial)
                expected = broadcast(total, r)
                for x, y in zip(actual, expected, strict=True):
                    np.testing.assert_array_equal(x, y)
            budget = charges(r)[1]
            self.assertEqual(budget["total"], budget["up"] + budget["down"])
            self.assertEqual(budget["total"], BUDGET)
            self.assertEqual(budget["frames"], 2 * (N-1))

    def test_headers_padding_and_missing_self(self):
        token = b"session1"
        item = contribution(np.ones(D), 4, 0)
        packet = encode(token, 0, N-1, False, item)
        for value in (packet[:-1], packet+b"x", packet[:-1]+b"x"):
            with self.assertRaises(ValueError):
                decode(token, 0, N-1, False, value)
        with self.assertRaises(ValueError):
            decode(token, 1, N-1, False, packet)
        with self.assertRaises(ValueError):
            without_self(contribution(np.ones(D), 4, 1), item, 4)

    def test_shared_planes_match_prior_controls(self):
        p = np.random.default_rng(678).random(D)
        for seed in SEEDS:
            for rule in ("folded", "plain"):
                for r in SETTINGS:
                    self.assertEqual(assign(rule, r, seed, 0, p) % 8,
                                     hard_assign(rule, seed, 0, p))


class Solver(TestCase):
    def test_duplicates_and_dependent_constraints(self):
        g = np.array([2., .25, -1.])
        h = np.eye(3)
        c = np.vstack((-np.eye(3), -np.eye(3), np.ones(3)))
        d = np.array([0.]*6 + [1.])
        v, gap, _ = constrained(g, h, c, d)
        np.testing.assert_allclose(v, np.array([1., 0., 0.]), atol=1e-12)
        self.assertLess(gap, 1e-9)

    def test_rank_one_duplicate_prior_equals_single_group(self):
        rng = np.random.default_rng(77)
        row = (rng.random(D), rng.uniform(-1, 1, D)/D, rng.random(D)/D)
        labels = np.full(N-1, 5, dtype=int)
        counts = np.bincount(labels, minlength=16)
        z = basis(4, counts)
        p = rng.random((N-1, D))
        result, _ = fit(row, z, design(4)[labels].T @ p)
        direct = fit_weights(row, np.array([N-1]), p.mean(axis=0, keepdims=True))
        self.assertEqual(z.u.shape[1], 1)
        np.testing.assert_allclose(result.prior, direct.prior, atol=1e-10)

    def test_saturated_patterns_recover_full_when_priors_repeat(self):
        rng = np.random.default_rng(5641)
        labels = np.resize(np.array([0, 1, 2, 4, 8]), N-1)
        z = basis(4, np.bincount(labels, minlength=16))
        prototypes = rng.random((16, D))
        peers = prototypes[labels]
        for _ in range(5):
            item = (rng.random(D), rng.uniform(-1, 1, D)/D, rng.random(D)/D)
            result, _ = fit(item, z, design(4)[labels].T @ peers)
            exact = fit_weights(item, np.ones(N-1), peers)
            self.assertLess(abs(result.value - exact.value), 1e-9)
            self.assertLessEqual(result.mass, 1+1e-10)
            self.assertLessEqual(result.negative, 1e-10)

    def test_signed_can_fit_a_direction_forbidden_to_convex_readout(self):
        labels = np.zeros(N-1, dtype=int)
        p = np.full((N-1, D), .75)
        item = (np.full(D, .5), np.full(D, -.25/D), np.full(D, 1/D))
        z = basis(4, np.bincount(labels, minlength=16))
        yes, no = fit(item, z, design(4)[labels].T @ p)
        self.assertLess(abs(yes.value), 1e-12)
        self.assertGreater(no.negative, .9)
        self.assertGreater(no.value, .06)

    def test_random_active_sets_and_direct_expansion(self):
        rng = np.random.default_rng(9917)
        for r in SETTINGS:
            for _ in range(80):
                labels = rng.integers(1 << r, size=N-1)
                hist = np.bincount(labels, minlength=1 << r)
                z = basis(r, hist)
                p = rng.random((N-1, D))
                item = (rng.random(D), rng.uniform(-1, 1, D)/D, rng.random(D)/D)
                convex, signed = fit(item, z, design(r)[labels].T @ p)
                for result in (convex, signed):
                    direct = item[0] + result.weights[labels] @ (p - item[0])
                    np.testing.assert_allclose(result.raw, direct, atol=1e-11)
                self.assertLessEqual(convex.negative, 1e-10)
                self.assertLessEqual(convex.mass, 1 + 1e-10)
                self.assertLessEqual(convex.gap, 1e-9)


class Published(TestCase):
    def test_live_all_trials(self):
        result = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(result["pipe"]["frames"], len(SCHEDULE)*2*(N-1))
        self.assertEqual(result["pipe"]["bytes"], len(SCHEDULE)*BUDGET)
        self.assertEqual(result["pipe"]["processes"], N)
        self.assertLess(result["pipe"]["max_difference"], 1e-12)

    @skipUnless(os.environ.get("MINI_TREE"), "public pinned archive clone required")
    def test_rebuild(self):
        expected = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(run(os.environ["MINI_TREE"]), expected)
