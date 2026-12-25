import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..compact.fields import D, INDEX, N
from ..directions.reduce import pooled
from ..policy import Inputs, Panel
from ..selector import RIDGE
from ..support.protocol import OMIT
from .estimators import (BLIND, SEEDS, freeze, informed, merged, summaries)
from .examples import examples
from .study import run
from .wire import (CAP, RULES, decode, encode, merge, own, replay)


def fake():
    c = np.zeros((N, 2, D), dtype=np.int64)
    c[:, 0, INDEX[0]] = 1 + np.arange(N)
    c[:, 1, INDEX[0]] = np.arange(N) % 2
    return np.stack([pooled(x) for x in c]), c


def trial(n, t):
    ids = np.arange(n)
    rows = []
    for j in ids:
        bits = [0]*64
        bits[0] = bits[2] = int(j%2)
        bits[20+t] = 1
        rows.append(bytes(bits))
    x = Inputs(tuple(rows), ids % 2 * 40, ids, n)
    return Panel(x, ((ids+t) % 3 == 1).astype(np.int64))


class WireTests(TestCase):
    def test_standalone_and_joint(self):
        p, c = fake()
        results = merged(p, c)
        for rule, expected in zip(RULES, (4418, 6110, 7050, 13818), strict=True):
            data, bill = results[rule]
            self.assertFalse(data.wide)
            self.assertEqual(bill["total"], expected)
            self.assertEqual(bill["frames"], 94)
            full, cost = replay(p, c, rule, range(N))
            np.testing.assert_array_equal(full.x, data.x)
            self.assertTrue(full.wide)
            self.assertGreater(cost["total"], expected)
        for i in (0, 4, N-1):
            remote = np.arange(N) != i
            q = np.rint(p[remote]*255)
            e, w, k = summaries(p[i], c[i], results["joint"][0])
            np.testing.assert_allclose(e, q.mean(axis=0)/255)
            np.testing.assert_allclose(w, np.average(q, weights=c[remote, 0].sum(axis=1), axis=0)/255)
            np.testing.assert_array_equal(k, pooled(c[remote].sum(axis=0)))

    def test_wide_fallback_and_invalid_frames(self):
        p, c = fake()
        c[-1, 0, np.flatnonzero(OMIT)[0]] = 1
        total, bill = replay(p, c, "joint")
        self.assertTrue(total.wide)
        self.assertGreater(bill["total"], 14523)
        self.assertLess(bill["wide"], 94)
        raw = encode(b"wiretest", 2, "joint", True, N, total)
        for payload in (raw[:-1], raw+b" ", b"X"+raw[1:]):
            with self.assertRaises(ValueError):
                decode(b"wiretest", 2, "joint", True, N, payload)
        with self.assertRaises(ValueError):
            decode(b"wiretest", 1, "joint", True, N, raw)
        with self.assertRaises(ValueError):
            decode(b"wiretest", 2, "joint", False, N, raw)

    def test_count_and_epoch_guards(self):
        p, c = fake()
        c[0, 1, INDEX[0]] = 2
        with self.assertRaises(ValueError):
            own(p[0], c[0], "joint")
        c[0, 0, INDEX[0]] = CAP
        single = own(p[0], c[0], "joint")
        with self.assertRaises(ValueError):
            merge([single, single], "joint", 2)
        with self.assertRaises(ValueError):
            replay(p, c, "joint")


class ReadoutTests(TestCase):
    def test_symmetric_and_asymmetric_laws(self):
        demo = examples()
        self.assertAlmostEqual(demo["symmetric"]["risks"]["equal"], .21/12)
        self.assertLess(demo["unequal"]["risks"]["counts"], demo["unequal"]["risks"]["equal"])
        self.assertTrue(demo["asymmetric"]["matching_marginals"])
        self.assertLess(demo["asymmetric"]["selector_risk"], demo["asymmetric"]["summary_minimum"])

    def test_identical_summaries_share_scalar_penalty(self):
        p, c = fake()
        b = .1*np.ones(D)
        s = np.repeat(p[2:3], 3, axis=0)
        d = s[0] - p[0]
        u = .3*b*d
        row = informed((p[0], u, b), c[0], 4, s)
        alpha = np.clip((u @ d)/((b*d) @ d + RIDGE/(N-1)), 0, 1)
        np.testing.assert_allclose(row["mixed"], p[0]+alpha*d)
        np.testing.assert_allclose(row["mixed"], row["scalar_equal"])
        with self.assertRaises(ValueError):
            informed((p[0], u, b), c[0], 1, s)

    def test_blind_invariance_to_local_validation_labels(self):
        rows = [(trial(n, t), trial(n+1, t)) for n in (16, 38, 38) for t in range(4)]
        flipped = [(x, Panel(y.inputs, 1-y.y)) for x, y in rows]
        a, b = [freeze(t, "fit_skew", SEEDS[1]).priors for t in (rows, flipped)]
        np.testing.assert_array_equal(a[:, :, :len(BLIND)], b[:, :, :len(BLIND)])
        self.assertFalse(np.array_equal(a[:, :, len(BLIND):], b[:, :, len(BLIND):]))

    def test_live_receipts_and_gate(self):
        report = json.loads(Path(__file__).with_name("results.json").read_text())
        for row in report["regimes"].values():
            first = row["audits"][0]
            self.assertEqual(first["live"]["costs"], first["bytes"])
            self.assertEqual(first["live"]["tables_checked"], N*4)
            self.assertEqual(first["live"]["processes"], N)
        for key in report["passes"]:
            ok = all(group[key]["within"] for r in report["regimes"].values()
                     for name, group in r["verdict"].items() if name in ("equal", "small"))
            self.assertEqual(report["passes"][key], ok and report["maximum_bytes"][key] <= 14523)

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_full_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
