import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..compact.fields import D, N, SLOTS
from ..policy import Inputs, Panel, fit as direct_fit
from ..scaling.optimize import fit_weights
from ..support.protocol import DEFAULT, KEEP, OMIT
from .local import fit
from .reduce import (GROUPS, HADAMARD, LIVE, METHODS, SEEDS, Frame, bisect, gather, own,
                     pooled, slots, ward)
from .study import run
from .wire import decode, encode, replay


def synthetic():
    rng = np.random.default_rng(456)
    priors = np.full((N, D), DEFAULT)
    priors[:, KEEP] = np.rint(rng.random((N, 16))*65535)/65535
    counts = np.zeros((N, 2, D), dtype=np.int64)
    counts[:, 0, KEEP] = 3
    counts[:, 1, KEEP] = 1
    return priors, counts


class ReducerTests(TestCase):
    def test_walsh_basis_and_repeated_directions(self):
        np.testing.assert_array_equal(HADAMARD.T @ HADAMARD, 16*np.eye(16))
        w = np.ones(33, dtype=np.int64)
        x = np.zeros((33, 16), dtype=np.int64)
        for method in (bisect, ward):
            assignment = method(x, w)
            self.assertEqual(len(np.unique(assignment)), GROUPS)
            np.testing.assert_array_equal(assignment, method(x, w))

    def test_ward_merges_nearest_pair_at_equal_weight(self):
        x = (10*np.arange(17, dtype=np.int64))[:, None]
        x[-1] = x[-2] + 1
        labels = ward(x, np.ones(17, dtype=int))
        self.assertEqual(labels[15], labels[16])
        self.assertEqual(len(set(labels[:16])), 16)

    def test_ownership_and_both_directions_are_in_budget(self):
        p, counts = synthetic()
        reference = None
        for rule in (*METHODS, "random"):
            table, group, charges = replay(p, counts, rule, SEEDS[0])
            np.testing.assert_array_equal(np.bincount(group), table.counts)
            self.assertEqual(charges["frames"], 2*(N-1))
            self.assertEqual(charges["total"], 14523)
            if reference is not None:
                self.assertEqual(charges, reference)
            reference = charges
        forced, groups, fallback = replay(p, counts, "fallback", 0)
        direct, labels, _ = replay(p, counts, "axis", 0)
        np.testing.assert_array_equal(groups, labels)
        np.testing.assert_array_equal(forced.values, direct.values)
        self.assertEqual(fallback["total"], 26235)

    def test_local_mismatch_propagates_in_counts_and_prior_protocols(self):
        p, counts = synthetic()
        j = np.flatnonzero(OMIT)[0]
        p[-1, j] = 0.
        counts[-1, :, j] = [1, 0]
        for rule in ("pool", "axis"):
            table, _, bill = replay(p, counts, rule, 0)
            self.assertTrue(table.wide)
            self.assertEqual(bill["wide_up"], 5)
            self.assertEqual(bill["wide_down"], 47)
            if rule == "pool":
                np.testing.assert_array_equal(table.values, counts.sum(axis=0))

    def test_malformed_mapping_or_modes_do_not_decode(self):
        p, counts = synthetic()
        table, _, _ = replay(p, counts, "axis", 0)
        outgoing = table._replace(route=np.array([3]))
        key = b"session1"
        raw = encode(key, 0, N-1, True, outgoing, False)
        wrong = raw[:-1] + bytes([raw[-1] + 16])
        for data in (wrong, raw[:-1], b"PW"+raw[2:], raw+b"x"):
            with self.assertRaises(ValueError):
                decode(key, 0, N-1, True, data, False)

    def test_counts_aggregate_to_direct_fit(self):
        keys = []
        for slot in SLOTS:
            bits = [0]*64
            for index, pos in enumerate((5, 4, 3, 2, 11, 0)):
                bits[pos] = int(slot >> index) & 1
            keys.append(bytes(bits))
        x = Inputs(tuple(keys), SLOTS, np.zeros(D, dtype=int), 1)
        rng = np.random.default_rng(882)
        panels = [Panel(x, rng.integers(2, size=D)) for _ in range(N)]
        initial = [direct_fit(panel) for panel in panels]
        counts = np.stack([slots(m) for m in initial])
        p = np.stack([m.prior[SLOTS] for m in initial])
        combined, _, cost = replay(p, counts, "pool", 0)
        np.testing.assert_array_equal(pooled(combined.values), direct_fit(*panels).prior[SLOTS])
        self.assertEqual(cost["total"], 13818)

    def test_counter_overflow_and_impossible_events(self):
        p, counts = synthetic()
        counts[0, 0, 0] = 65535
        top = own(p[0], counts[0], "pool")
        with self.assertRaises(ValueError):
            gather(0, top, [top, top], "pool", 0)
        bad = Frame(np.stack([np.zeros(D), np.ones(D)]), None, True)
        with self.assertRaises(ValueError):
            encode(b"session1", 0, N-1, False, bad, True)

    def test_local_solver_against_projected_gradient(self):
        rng = np.random.default_rng(6)
        for n in (1, 3, 15, 16):
            item = rng.random(D), rng.uniform(-1, 1, D)/D, rng.random(D)/D
            count = rng.integers(1, 5, n)
            means = rng.random((n, D))
            candidate = fit(item, count, means)
            previous = fit_weights(item, count, means)
            self.assertLess(abs(candidate.value-previous.value), 1e-10)
            self.assertLess(candidate.gap, 1e-9)


class PublishedTests(TestCase):
    def test_receipt_totals(self):
        report = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(report["pipe"]["bytes"], sum(report["budgets"][key]["total"] for key, _ in LIVE))
        self.assertLessEqual(report["pipe"]["max_difference"], 1e-12)
        self.assertTrue(report["pooled_exact"])

    @skipUnless(os.environ.get("MINI_TREE"), "requires public pinned archive")
    def test_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
