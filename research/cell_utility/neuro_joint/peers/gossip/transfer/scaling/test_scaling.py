import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..policy import Inputs, Panel
from ..selector import K, RIDGE, encode
from .bench import generated, minority
from .binary import execute
from .optimize import full, grouped, summary
from .sketch import (MAX_N, WIDTH, Codec, Replay, candidates, contributions,
                     dispersion, quantize, split)
from .study import array, central, run, shard


class ScalingTests(TestCase):
    def test_exact_integer_codec_at_extremes(self):
        for n in (1, 12, 255, 256, 768, MAX_N):
            for bits in (8, 16):
                codec = Codec(n, bits, b"session1")
                high = np.full((1, K), 2**bits - 1, dtype=np.int64)
                ceiling = contributions(high)[0] * n
                message = codec.pack(ceiling, b"U", 15)
                self.assertEqual(len(message), codec.frame)
                np.testing.assert_array_equal(codec.unpack(message, b"U", 15), ceiling)
                np.testing.assert_array_equal(dispersion(ceiling), np.zeros(K))
                blank = np.zeros(WIDTH, dtype=np.int64)
                np.testing.assert_array_equal(codec.unpack(codec.pack(blank, b"D", 0), b"D", 0), blank)
        with self.assertRaises(ValueError):
            Codec(MAX_N + 1, 16, b"session1")

    def test_wrong_round_cohort_token_or_impossible_totals(self):
        codec = Codec(7, 8, b"session1")
        q = np.full((7, K), 12, dtype=np.int64)
        row = contributions(q).sum(axis=0)
        message = codec.pack(row, b"D", 3)
        for raw, op, step in ((message[:-1], b"D", 3), (message, b"U", 3),
                              (message, b"D", 2), (message + b"x", b"D", 3)):
            with self.assertRaises(ValueError):
                codec.unpack(raw, op, step)
        for another in (Codec(8, 8, b"session1"), Codec(7, 8, b"session2")):
            with self.assertRaises(ValueError):
                another.unpack(message, b"D", 3)
        row[-1] -= 1
        with self.assertRaises(ValueError):
            codec.pack(row, b"D", 3)

    def test_shards_keep_rows_of_each_task_together(self):
        keys = tuple(bytes([i]) for i in range(15))
        task = np.repeat(np.arange(5), [1, 2, 3, 4, 5])
        panel = Panel(Inputs(keys, np.arange(15), task, 5), np.arange(15) % 2)
        for m in (1, 2, 4):
            output = [shard(panel, m, r) for r in range(m)]
            self.assertEqual(sorted(key for p in output for key in p.inputs.raw), list(keys))
            for r, p in enumerate(output):
                np.testing.assert_array_equal(task[p.inputs.bins], m * p.inputs.task + r)
                np.testing.assert_array_equal(p.y, panel.y[p.inputs.bins])

    def test_permuting_endpoints_does_not_change_splits(self):
        records, _ = generated(23)
        order = np.random.default_rng(871).permutation(len(records))
        for bits in (8, 16):
            q = quantize(np.stack([x[0] for x in records]), bits)
            tree = Replay(len(q), bits)
            a, me = split(q, 16, tree)
            b, theirs = split(q[order], 16, Replay(len(q), bits))
            np.testing.assert_array_equal(a, b)
            np.testing.assert_array_equal(theirs, me[order])
            for i, total in enumerate(a):
                np.testing.assert_array_equal(total, contributions(q[me == i]).sum(axis=0))
            self.assertEqual(tree.report()["frames"], 44 * len(a))

    def test_after_self_removal_each_radius_covers_all_original_peers(self):
        records, _ = generated(21)
        p = np.stack([x[0] for x in records])
        ref = full(records)
        for bits in (8, 16):
            for cap in (1, 4, 16):
                q = quantize(p, bits)
                totals, me = split(q, cap, lambda _, rows: rows.sum(axis=0))
                for i in range(len(p)):
                    count, means, radius = candidates(totals, me[i], q[i], bits)
                    groups = np.unique(np.delete(me, i))
                    for g, m, avg, rho in zip(groups, count, means, radius, strict=True):
                        where = (me == g) & (np.arange(len(p)) != i)
                        self.assertEqual(m, where.sum())
                        self.assertTrue(np.all(np.abs(p[where] - avg) <= rho + 1e-14))
                result = grouped(records, q, bits, totals, me)
                summary(result, ref)
                if bits == 16:
                    self.assertTrue(all(x.value + 1e-10 >= y.value
                                        for x, y in zip(ref, result, strict=True)))

    def test_duplicates_dilute_ridge_exactly(self):
        base, _ = generated(5)
        local = base * 3
        q = quantize(np.stack([x[0] for x in local]), 16)
        totals, own = split(q, 16, Replay(len(q), 16))
        self.assertEqual(len(totals), 5)
        approx = array(grouped(local, q, 16, totals, own))
        np.testing.assert_allclose(approx, array(full(local)), atol=1e-7, rtol=0)
        reduced = array(full(base, ridge=RIDGE / 3))
        np.testing.assert_allclose(approx[:5], reduced, atol=1e-7, rtol=0)
        self.assertGreater(float(np.max(np.abs(approx[:5] - array(full(base))))), 1e-4)

    def test_singleton_identical_and_zero_signal(self):
        base, _ = generated(6)
        zero = tuple((p, np.zeros(K), b) for p, _, b in base)
        for local in (base[:1], base[:1] * 11, zero):
            p = np.stack([item[0] for item in local])
            q = quantize(p, 16)
            totals, own = split(q, 16, Replay(len(q), 16))
            np.testing.assert_array_equal(array(grouped(local, q, 16, totals, own)), p)
            np.testing.assert_array_equal(array(full(local)), p)

    def test_validation_signal_can_be_invisible_to_cluster_assignment(self):
        case = minority()
        self.assertEqual(case["groups"], 16)
        self.assertGreater(case["full_gain"], .18)
        self.assertEqual(case["grouped_prediction"], case["receiver_prior"])
        self.assertTrue(case["full_gain"] <= case["certificate"])

    def test_small_tree_really_runs_peer_to_peer(self):
        local, _ = generated(5)
        packets = [encode(*item) for item in local]
        q = quantize(np.stack([x[0] for x in local]), 8)
        replay = Replay(len(q), 8)
        totals, own = split(q, 4, replay)
        expected = array(grouped(local, q, 8, totals, own))
        actual = execute(packets, 8, 4, expected)
        self.assertEqual(actual["peer_bytes"], replay.report()["bytes"])
        self.assertEqual(actual["max_difference"], 0.)


class PublishedTests(TestCase):
    def test_reconcile_prior_costs_and_fixed_coverage(self):
        data = json.loads(Path(__file__).with_name("results.json").read_bytes())
        old = json.loads(Path(__file__).parents[1].joinpath("results.json").read_bytes())
        self.assertEqual(central(12)["explicit"], old["selection"]["costs"]["full"]["total"])
        self.assertEqual(central(12)["compact64"], old["selection"]["costs"]["compact"]["total"])
        for name in ("base12", "fixed24", "fixed48"):
            info = data["models"][name]
            self.assertEqual(info["coverage"]["fit"], {"actions": 7337, "tasks": 92})
            self.assertEqual(info["coverage"]["validation"], {"actions": 7338, "tasks": 93})
            self.assertLess(info["full"]["max_gap"], 1e-10)
        for name in ("g16", "g16_u8"):
            info = data["models"]["fixed48"][name]
            self.assertEqual(info["pipe"]["processes"], 48)
            self.assertEqual(info["pipe"]["peer_bytes"], info["traffic"]["bytes"])
            self.assertLessEqual(info["pipe"]["max_difference"], 1e-12)

    @skipUnless(os.environ.get("MINI_TREE"), "requires the public pinned archives")
    def test_rebuild(self):
        published = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(run(os.environ["MINI_TREE"]))), published)
