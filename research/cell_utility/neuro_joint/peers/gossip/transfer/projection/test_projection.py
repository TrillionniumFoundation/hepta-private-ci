import itertools
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..compact.fields import mean_table
from .assignment import BITS, D, G, MAXIMUM, N, SCHEDULE, SEEDS, assign, neighbors, own_row
from .equal import SIZES, cost, decode, encode, max_width, replay, size
from .study import partition, run, spectrum


class AssignmentTests(TestCase):
    def test_balanced_uniform_and_fixed_thresholds(self):
        for seed in SEEDS:
            for rule in ("balanced", "iid"):
                direct = [assign(rule, seed, i, np.zeros(D)) for i in range(N)]
                changed = [assign(rule, seed, i, np.ones(D)) for i in range(N)]
                self.assertEqual(changed, direct)
                if rule == "balanced":
                    np.testing.assert_array_equal(np.bincount(direct), np.full(G, 6))
                else:
                    np.testing.assert_array_equal(direct, np.random.default_rng(seed).integers(G, size=N))
        self.assertEqual(assign("fixed", 0, 0, np.zeros(D)), 0)
        self.assertEqual(assign("fixed", 0, 0, np.ones(D)), 7)

    def test_projections_ignore_tree_position(self):
        p = np.linspace(0, 1, D)
        for mode in ("folded", "plain", "fixed"):
            for seed in SEEDS[:4]:
                self.assertEqual(len({assign(mode, seed, i, p) for i in range(N)}), 1)

    def test_folded_bit_overlap_for_fixed_separation(self):
        offsets = (np.arange(1024) + .5) * 2/1024
        for shift in (-6.5, -3., -.5, 0., .25, 1.5, 2., 2.5, 4.):
            bits = np.floor((offsets+shift)/2).astype(int) % 2
            self.assertEqual(float(bits.mean()), min(shift % 4, (-shift) % 4) / 2)

    def test_rank_bound_and_duplicates(self):
        rng = np.random.default_rng(1234)
        labels = np.arange(N) % G
        p = rng.random((G, D))[labels]
        total, floor = spectrum(p)
        self.assertLess(floor, 1e-28)
        _, _, info = partition(p, labels, total)
        self.assertLess(info["residual"], 1e-28)
        p = rng.random((N, D))
        total, floor = spectrum(p)
        _, _, info = partition(p, labels, total)
        self.assertLessEqual(floor, info["residual"] + 1e-12)
        self.assertEqual(info["effective"], 8)


class EnvelopeTests(TestCase):
    def test_maximum_serialized_envelope_against_exhaustive_small_tree(self):
        for n in range(6):
            for groups in range(1, 5):
                possible = [sum((MAXIMUM*x).bit_length() for x in allocation)
                            for allocation in itertools.product(range(n+1), repeat=groups)
                            if sum(allocation) == n]
                self.assertEqual(max_width(n, groups), max(possible))
        self.assertEqual(SIZES[0], N)
        self.assertEqual(sum(size(i, down) for i in range(1, N) for down in (False, True)),
                         cost()["total"])

    def test_serialize_extreme_occupancies_and_subtract_self(self):
        high = np.ones((N, D))
        for labels in (np.zeros(N, dtype=int), np.arange(N) % G):
            table, padding = replay(high, labels, 1)
            self.assertGreater(padding, 0)
            for i, p in enumerate(high):
                counts, means = neighbors(own_row(p, labels[i]), table)
                self.assertEqual(sum(counts), N-1)
                np.testing.assert_array_equal(means, np.ones_like(means))

    def test_wrong_sizes_stage_and_padding_rejected(self):
        key = b"session1"
        aggregate = own_row(np.full(D, .5), 0) * N
        table = mean_table(aggregate, BITS)
        frame, extra = encode(key, 2, 1, True, table)
        self.assertGreater(extra, 0)
        np.testing.assert_array_equal(decode(key, 2, 1, True, frame), table)
        for seq, value in [(3, frame), (2, frame+b"x"), (2, frame[:-1]), (2, frame[:-1]+b"x")]:
            with self.assertRaises(ValueError):
                decode(key, seq, 1, True, value)
        with self.assertRaises(ValueError):
            decode(b"session2", 2, 1, True, frame)
        row = own_row(np.zeros(D), 3)
        bad, _ = encode(key, 2, 1, False, row)
        with self.assertRaises(ValueError):
            decode(key, 2, 1, False, bad)


class PublishedTests(TestCase):
    def test_all_receipts(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(data["per_draw"], cost())
        self.assertEqual(data["pipe"]["runs"], len(SCHEDULE))
        self.assertEqual(data["pipe"]["bytes"], cost()["total"]*len(SCHEDULE))
        self.assertEqual(data["pipe"]["frames"], cost()["frames"]*len(SCHEDULE))
        self.assertLess(data["pipe"]["max_difference"], 1e-12)

    @skipUnless(os.environ.get("MINI_TREE"), "requires pinned public archives")
    def test_rebuild(self):
        expected = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(run(os.environ["MINI_TREE"]), expected)
