import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..compact.fields import N
from ..directions.wire import replay
from ..policy import Panel
from ..statistics.test_statistics import fake, trial
from .study import EVIDENCE, run
from .train import (ARMS, SEEDS, assignments_by_feature, freeze, pooled_values, predict)
from .wire import (AMAX, GMAX, HEADER, SIZES, candidates, centroid_decode, centroid_encode,
                   centroids, coefficients, gate_decode, gate_encode, local, optimal, reduce_gate)


class FormatTests(TestCase):
    def test_groups_unchanged_and_fallback_charged(self):
        p, counts = fake()
        for method in ("ward", "random"):
            old, ids, old_bill = replay(p, counts, method, 13)
            q, groups, price = centroids(p, counts, method, 13)
            wide, groups2, bill = centroids(p, counts, method, 13, forced=range(N))
            np.testing.assert_array_equal(ids, groups)
            np.testing.assert_array_equal(ids, groups2)
            np.testing.assert_array_equal(old.counts, q.counts)
            np.testing.assert_array_equal(q.values, wide.values)
            self.assertEqual(price["total"], 11515)
            self.assertEqual(old_bill["total"] - price["total"], 3008)
            self.assertEqual(bill["wide"], 94)
            self.assertGreater(bill["total"], 14523)
            for i in range(N):
                mass, means = candidates(p[i], groups[i], q)
                self.assertEqual(mass.sum(), N-1)
                self.assertTrue(np.all((0 <= means) & (means <= 1)))

    def test_malformed_frames(self):
        table, _, _ = centroids(*fake(), "ward", 0)
        # Edge 1 has a full 16-entry mapping.
        raw = centroid_encode(b"testkey0", 1, 1, True, table)
        for damaged in (raw[:-1], raw+b"X", b"T"+raw[1:]):
            with self.assertRaises(ValueError):
                centroid_decode(b"testkey0", 1, 1, True, damaged)
        rows = local(1, 0.8, -0.4)
        frame = gate_encode(b"testkey0", 2, N-1, False, rows)
        self.assertEqual(len(frame), HEADER.size+17)
        with self.assertRaises(ValueError):
            gate_decode(b"testkey0", 1, N-1, False, frame)
        with self.assertRaises(ValueError):
            gate_decode(b"testkey0", 2, N-1, True, frame)
        with self.assertRaises(ValueError):
            gate_decode(b"testkey0", 2, N-1, False, frame[:-1])
        with self.assertRaises(ValueError):
            gate_encode(b"testkey0", 2, N-1, False, 2*rows)

    def test_extrema_and_intermediate_subtree(self):
        values = np.stack([local(i%4, 1., -1. if i%2 else 1.) for i in range(N)])
        result, price = reduce_gate(values)
        np.testing.assert_array_equal(result, [255, 0, 255, 0])
        self.assertEqual(price, dict(frames=94, up=1692, down=1081,total=2773))
        extreme = local(3, 1., -1.) * SIZES[1]
        frame = gate_encode(b"testkey0", 2, 1, False, extreme)
        decoded = gate_decode(b"testkey0", 2, 1, False, frame)
        np.testing.assert_array_equal(decoded, extreme)
        self.assertEqual(decoded[0, 3], SIZES[1]*AMAX)
        self.assertEqual(decoded[1, 3], -SIZES[1]*GMAX)
        np.testing.assert_array_equal(coefficients(np.zeros_like(extreme)), [128]*4)
        with self.assertRaises(ValueError):
            local(4, .5, 0)
        with self.assertRaises(ValueError):
            local(0, 1., -1.01)


class EstimationTests(TestCase):
    def test_pool_minimizes_group_quadratic_before_rounding(self):
        rng = np.random.default_rng(17)
        x, y, p = rng.random((3, N))
        a = (x-p)**2
        g = (y-p)**2 - (y-x)**2
        bins = rng.integers(0, 4, size=N)
        opt = pooled_values(a, g, bins)
        for j in range(4):
            cur = bins == j
            self.assertTrue(np.all(opt[cur] == opt[cur][0]))
            def cost(z):
                return ((p[cur]+z*(x[cur]-p[cur])-y[cur])**2).mean(axis=-1)
            self.assertLessEqual(cost(opt[cur]), cost(np.linspace(0,1,501)[:, None]).min()+1e-12)
        np.testing.assert_array_equal(optimal(np.zeros(4), np.zeros(4)), [.5]*4)

    def test_quantization_regret_for_fixed_held_predictions(self):
        rng = np.random.default_rng(119)
        for scale in (.001, 1.):
            p, q, y = rng.random((3, 1000, 4))
            q = p + scale*(q-p)
            a = ((q-p)**2).mean(axis=-1)
            g = ((p-y)**2-(q-y)**2).mean(axis=-1)
            exact = optimal(a, g)
            x, z = np.rint(a*AMAX)/AMAX, np.rint(g*GMAX)/GMAX
            weight = np.rint(255*optimal(x, z))/255
            def cost(u):
                return -u*(1-u)*a-u*g
            bound = np.where(x == 0, .015752, .001104)
            self.assertTrue(np.all(cost(weight)-cost(exact) <= bound))
            self.assertTrue(np.all(cost(weight)-cost(exact) >= -1e-12))

    def test_position_replays_and_length_split(self):
        first = (np.arange(N)%2).astype(int)
        second = ((np.arange(N)//2)%2).astype(int)
        order = np.random.default_rng(919).permutation(N)
        a = assignments_by_feature(first, second, SEEDS[0], 1, order)
        b = assignments_by_feature(1-first, 1-second, SEEDS[0], 1, order)
        np.testing.assert_array_equal(a[0], 2*first+second)
        np.testing.assert_array_equal(np.bincount(a[2]), [12]*4)
        np.testing.assert_array_equal(a[2], b[2])

    def test_frozen_forecast(self):
        rows = [(trial(n,t), trial(n+1,t)) for n in (16,38,38) for t in range(4)]
        policy = freeze(rows, "fit_skew", SEEDS[0], live=False)
        held = trial(6, 2)
        result = predict(policy, 0, held.inputs)
        other = predict(policy, 0, Panel(held.inputs, 1-held.y).inputs)
        np.testing.assert_array_equal(result, other)
        base = result[:, :, ARMS.index("refit")]
        tree = result[:, :, ARMS.index("ward4")]
        np.testing.assert_allclose(result[:, :, ARMS.index("pooled")],
                                   base + policy.weights[0,:,0]*(tree-base))
        self.assertEqual(policy.info["prices"]["combined"], 14288)

    def test_archived_audits(self):
        doc = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(len(doc["evidence"]), 9)
        for mode in doc["regimes"].values():
            live = mode["receipts"][0]["live"]
            self.assertEqual(live["bytes"], 14288)
            self.assertEqual((live["checked_tables"], live["checked_weight_vectors"]), (N, N))
            self.assertEqual(live["processes"], N)
            for p in mode["proxy"].values():
                self.assertEqual(sum(p["counts"]), len(SEEDS)*16)
        for name, passed in doc["evidence"].items():
            key, domain, group = name.split(".")
            paired = doc["regimes"][key]["domains"][domain][group]["paired"]
            tests = [paired[k] for k in EVIDENCE]
            self.assertEqual(passed, all(row["sign"]["adjusted"] <= .05 and
                                         row["brier"] < 0 and row["brier_interval"][1] < 0 and
                                         row["hit"] >= -.005 for row in tests))

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_full_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
