"""One development fixture and structural tests, no full-matrix scoring."""
import asyncio
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
from .fit import PREFIX, infer, loss_grad


class Algebra(unittest.TestCase):
    def test_basis_and_first_pair(self):
        rows = list(zip(PREFIX, (-1, 1, -1, 1, -1, 1), strict=True))
        self.assertEqual(infer(rows), (21, -1, 5))
        with self.assertRaises(ValueError):
            infer([(x, 1) for x in PREFIX])

    def test_backprop(self):
        rng = np.random.default_rng(42)
        x = rng.normal(size=(7, 6))
        y = rng.normal(size=7)
        a = rng.normal(size=(6, 2))
        b = rng.normal(size=3)
        _, da, db = loss_grad(x, y, a, b)
        for param, grad in ((a, da), (b, db)):
            for index in np.ndindex(param.shape):
                old = param[index]
                param[index] = old+1e-6
                plus = loss_grad(x, y, a, b)[0]
                param[index] = old-1e-6
                minus = loss_grad(x, y, a, b)[0]
                param[index] = old
                self.assertAlmostEqual(grad[index], (plus-minus)/2e-6, places=6)


@unittest.skipUnless(all(os.getenv(k) for k in
                         ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_CROSS_HEAD")),
                     "export all three worker paths")
class Local(unittest.TestCase):
    def test_loaded_revocation(self):
        from host.native_cell.exercise import offline
        from ...bridge import opened
        from .gate import Host
        from .panel import collect, timer, market
        from .fit import train
        from .port import session, pack
        args = [Path(os.environ[k]) for k in
                ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_CROSS_HEAD")]
        binary = args[-1]
        with tempfile.TemporaryDirectory() as tmp, offline(), opened(
                Path(tmp)/"host", *args[:2], create=True) as owner:
            with self.assertRaises(ValueError):
                Host(owner, binary)
            host = Host(owner, binary, approved=True)
            m = timer()
            data = asyncio.run(collect(host, lambda x: market(21, False, "one", x), m))
            heads = train(binary, data, m)
            bundle = pack(host.stamp, heads["protected"])
            host.issue("protected", bundle)
            with self.assertRaises(ValueError):
                host.check("protected", pack(host.stamp, heads["frozen"]))
            with session(binary, bundle, lambda: host.check("protected", bundle), m["probe"]) as read:
                self.assertEqual(read(7), -1)
                self.assertEqual(owner.revoke(host.teachers[5][2]), 1)
                with self.assertRaises(ValueError):
                    read(7)
                self.assertEqual(m["probe"]["query_n"], 1)
                self.assertEqual(owner.db.execute("SELECT count(*) FROM cell_counts").fetchone()[0], 6)

    def test_sdk(self):
        from host.native_cell.exercise import offline
        from .panel import world, panel, timer, ARMS
        args = [Path(os.environ[k]) for k in
                ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_CROSS_HEAD")]
        metrics, state = timer(), panel()
        with tempfile.TemporaryDirectory() as tmp, offline():
            asyncio.run(world(Path(tmp), *args, (21, False, "one"), metrics, state))
        results = state["one"]
        self.assertEqual(set(results), set(ARMS))
        for arm in ARMS:
            self.assertEqual(results[arm]["completed"], 16)
        self.assertEqual(metrics["cold"]["loads"], 16)
        self.assertEqual(metrics["protected"]["loads"], 1)
        self.assertEqual(results["protected"]["errors"], 0)
        self.assertEqual(results["frozen"]["errors"], 13)
        self.assertEqual(results["hand_reverse"]["errors"], 4)
        self.assertEqual(results["protected"]["support_miss"], 0)


if __name__ == "__main__":
    unittest.main()
