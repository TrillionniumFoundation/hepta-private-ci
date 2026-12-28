import itertools
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from transfer_domain.freeze import features
from .fields import (BITS, D, N, SLOTS, contribution, deserialize, mean_table,
                     narrow, pack, quantized, serialize, unpack)
from .protocols import audit, central_decode, central_upload, star, tree
from .study import run
from .version import HEADER, Link, Traffic


class ContractTests(TestCase):
    def test_exactly_the_reachable_slots(self):
        observed = set()
        for n in range(6):
            for actions in itertools.product(("", "one", "two"), repeat=n):
                for parallel in (False, True):
                    if parallel and (not actions or not actions[-1]):
                        continue
                    for role in ("user", "tool"):
                        x = features(role, list(actions), 1, 1, 0, parallel)
                        observed.add(sum(x[i] << j for j, i in enumerate((5, 4, 3, 2, 11, 0))))
        self.assertEqual(sorted(observed), SLOTS.tolist())
        self.assertEqual(D, 32)
        u = np.zeros(64)
        u[4] = .1
        with self.assertRaises(ValueError):
            narrow((np.zeros(64), u, np.zeros(64)))

    def test_pack_unaligned_word_widths_and_limits(self):
        rng = np.random.default_rng(317)
        for width in range(1, 23):
            x = rng.integers(0, 1 << width, D)
            x[0], x[-1] = 0, (1 << width) - 1
            raw = pack(x, width)
            self.assertEqual(len(raw), width * D // 8)
            np.testing.assert_array_equal(unpack(raw, width), x)
            x[1] = 1 << width
            with self.assertRaises(ValueError):
                pack(x, width)

    def test_fixed_tree_upper_sums_and_rounded_means(self):
        rng = np.random.default_rng(331)
        base = [(np.rint(rng.random(D) * 65535) / 65535, np.zeros(D), np.ones(D)/D) for _ in range(N)]
        repeated = base[:1] * N
        for values in (base, repeated):
            for bits, groups in itertools.product(BITS, (8, 16)):
                traffic = Traffic()
                tables = tree(values, bits, groups, traffic)
                expected = sum(contribution(item[0], bits, groups) for item in values)
                for table in tables:
                    np.testing.assert_array_equal(table, mean_table(expected, bits))
                report = audit(values, tables, bits)
                self.assertLessEqual(report["max_mean_error"], report["rounding_bound"] + 1e-12)
                self.assertEqual(traffic.end()["frames"], 2 * (N - 1))
                if bits == 6 and groups == 8:
                    center = star(values, Traffic())
                    np.testing.assert_array_equal(np.stack(tables), np.stack(center))

    def test_encoding_masks_and_invalid_rows(self):
        p = np.rint(np.linspace(.01, .99, D)*65535)/65535
        whole = N * contribution(p, 6, 8)
        raw = serialize(whole, 6, False)
        for invalid in (raw[:-1], raw + b"x", bytes(len(raw))):
            with self.assertRaises(ValueError):
                deserialize(invalid, 6, 8, False)
        with self.assertRaises(ValueError):
            serialize(whole, 6, True)
        u = np.zeros(D)
        u[[0, D-1]] = [.25, -.25]
        for bits in (8, 16):
            body = central_upload((p, u, np.abs(u)), bits)
            prior, a, b = central_decode(body, bits)
            np.testing.assert_array_equal(prior, quantized(p, bits)/(2**bits - 1))
            np.testing.assert_array_equal(a, u)
            np.testing.assert_array_equal(b, np.abs(u))
            with self.assertRaises(ValueError):
                central_decode(body[:-1], bits)


class SnapshotTests(TestCase):
    def test_replay_skip_cross_channel_and_bad_mask(self):
        tx, rx = Link(b"session1", b"U"), Link(b"session1", b"U")
        body = bytes(32)
        first = tx.encode(0, body)
        self.assertEqual(rx.decode(0, first), body)
        patch = tx.encode(1, b"x" + body[1:])
        self.assertEqual(patch[2:3], b"D")
        for incorrect in (Link(b"session1", b"D"), Link(b"session2", b"U")):
            with self.assertRaises(ValueError):
                incorrect.decode(0, first)
        for n, raw in ((0, first), (2, patch), (1, patch[:-1]), (1, patch + b"x"),
                       (1, patch[:HEADER.size] + bytes(5))):
            with self.assertRaises(ValueError):
                rx.decode(n, raw)
        self.assertEqual(rx.decode(1, patch), b"x" + body[1:])
        with self.assertRaises(ValueError):
            tx.encode(3, body)
        with self.assertRaises(ValueError):
            Link(b"session1", b"U").decode(1, patch)

    def test_same_size_edits_resizing_and_complete_replacement(self):
        t = Traffic()
        values = [b"a"*81, b"a"*81, b"a"*80 + b"b", b"a"*80, b"x"*80]
        for value, mode in zip(values, ("fresh", "reuse", "patch", "fresh", "fresh"), strict=True):
            self.assertEqual(t.exchange(b"B", 0, value), value)
            bill = t.end()
            self.assertEqual(bill[mode], 1)
            self.assertLessEqual(bill["bytes"], bill["cold"])
            if mode == "reuse":
                self.assertEqual(bill["bytes"], HEADER.size)


class ResultsTests(TestCase):
    def test_all_primary_bytes_and_counts_include_repeated_versions(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        states = ["start80", "repeat80", "extra81", "all92"]
        self.assertEqual([data["stages"][v]["tasks"] for v in states], [80, 80, 81, 92])
        self.assertEqual(data["pipe"][1]["bytes"], HEADER.size * (N-1) * 2)
        for row, stage in zip(data["pipe"], states, strict=True):
            info = data["stages"][stage]
            bill = info["protocols"]["tree6"]["wire"]
            self.assertEqual(row["processes"], N)
            self.assertEqual(row["bytes"], bill["up"] + bill["down"])
            self.assertEqual(row["cold"], bill["up_cold"] + bill["down_cold"])
            self.assertLessEqual(row["max_difference"], 1e-12)
        self.assertEqual(sum(x["bytes"] for x in data["pipe"]), data["totals"]["tree6"]["four_actual"])

    @skipUnless(os.environ.get("MINI_TREE"), "public pinned archive clone required")
    def test_rebuild(self):
        published = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(run(os.environ["MINI_TREE"]), published)
