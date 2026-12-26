"""Synthetic fixtures for the threshold arithmetic and the same pre-outcome SDK gate."""
import asyncio
from contextlib import closing
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from host import Controller
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline
from host.native_cell.owner import Native, expected
from prefix import DOMAINS, Q
from ..reader import catalog
from .curves import extremes, integrate, limits, positive, rates, summarize
from .latency import PATHS, Reads
from .models import MODELS, TARGETS, logistic_fit, ordinary
from .run import one


class Math(unittest.TestCase):
    def test_ties_and_endpoints(self):
        grid = np.array([0,Q//2,Q])
        scores = np.array([0,Q//2,Q//2,Q])
        y = np.array([1,0,1,0])
        w = np.array([.1,.2,.3,.4])
        pair = rates(grid, scores, y, w)
        np.testing.assert_allclose(pair, [[.6,.1],[.4,.4],[0,.4]])
        for i, q in enumerate(grid):
            decision = scores > q
            self.assertAlmostEqual(pair[i,0], w[decision & (y == 0)].sum())
            self.assertAlmostEqual(pair[i,1], w[~decision & (y == 1)].sum())
        self.assertAlmostEqual(integrate(grid, limits(grid, pair)), w@((scores/Q-y)**2)/2)
        gain = np.array([[-1.,3.],[0.,0.]])
        self.assertAlmostEqual(positive(grid, gain), .375)
        e = extremes(grid, gain, 1.)
        self.assertEqual(e["best"], dict(value=2., q24=Q//2, left_limit=True))
        self.assertAlmostEqual(e["positive_width"], .25)

    def test_aggregate(self):
        low = {k:Q//4 for k in MODELS}
        high = dict(low, joint=Q*3//4)
        tasks = [[[0,1,high,1,0]], [[1,0,high,0,1]]*10]
        data = {d:{t:tasks for t in TARGETS} for d in DOMAINS}
        lock = {d:{t:{"latency":{"median_ns":dict.fromkeys(PATHS, 1000000)}}
                   for t in TARGETS} for d in DOMAINS}
        out = summarize(data, lock)
        self.assertIsNone(out["after_parallel"])
        self.assertAlmostEqual(out["primary"]["integrated"], 0.)
        self.assertAlmostEqual(out["primary"]["joint_cost"]["native"]["paid"], -.00001)
        self.assertAlmostEqual(out["primary"]["inference"]["positive_lower_width"], 0.)

    def test_integer_and_calibration(self):
        rows = [[i,j] for i in range(24) for j in range(24)]
        self.assertEqual(ordinary(rows), expected(rows))
        beta = logistic_fit([[1.,0.],[1.,0.]], [0,1])
        self.assertEqual(beta, [0.,0.])
        beta = logistic_fit([[1.,-1.],[1.,1.]], [0,1])
        self.assertAlmostEqual(beta[0], 0.)
        self.assertGreater(beta[1], 0.)


WORKER = os.environ.get("HEPTA_CELL_BIN")


@unittest.skipUnless(WORKER and os.environ.get("TEST_LOCAL_AGENT_TYPES") == "1", "offline SDK opt-in")
class Actual(unittest.TestCase):
    def test_receiver(self):
        def archive(*args):
            return [], dict(windows=3, decisions=7, parallel=1), [[[(), (1,), (2,1,1)]]]
        with offline(), patch("host.native_cell.utility.pricing.run.load", archive), TemporaryDirectory() as folder:
            lock = None
            for i in range(2):
                path = Path(folder)/str(i)
                with closing(Controller(path, "airline", create=True)) as host:
                    owner = Native(Endpoint(host, catalog("airline")), WORKER)
                    report, data = asyncio.run(one(path, owner, "", "airline", "gpt", lock))
                    if i == 0:
                        lock = report
                        self.assertIsNone(data)
                    else:
                        self.assertEqual(report["checked_receipts"], 7)
                        self.assertEqual(set(data[0][0][2]), set(MODELS))
                        self.assertTrue(report["revoked"])

    def test_cache_stops(self):
        from host import LEARN, SHADOW
        from host.native_cell.exercise import trial
        from secrets import token_hex
        from ..replay import enroll
        with offline(), TemporaryDirectory() as folder, closing(Controller(
                Path(folder)/"private", "airline", create=True)) as host:
            owner = Native(Endpoint(host, catalog("airline")), WORKER)
            provider, shadow = enroll(owner, LEARN), enroll(owner, SHADOW)
            asyncio.run(trial(owner, provider, token_hex(32)))
            fetch = Reads(owner, shadow)
            fetch.initialize()
            owner.revoke(provider[2])
            for name in PATHS:
                with self.assertRaises(ValueError):
                    fetch.read(name)


if __name__ == "__main__":
    unittest.main()
