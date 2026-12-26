"""Only generated fixtures, including independent-process cases with an unavailable lease."""
import asyncio
from collections import Counter
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline, trial
from host.native_cell.owner import Native
from prefix import Q
from .reader import Ledger, blend, catalog
from .replay import enroll, reader, score
from .windows import project, window

WORKER = os.environ.get("HEPTA_CELL_BIN")


class Fixtures(unittest.TestCase):
    def test_roles(self):
        u, a = {"role":"user"}, {"role":"assistant"}
        t = {"role":"tool", "requestor":"assistant"}
        c = dict(a, tool_calls=[dict(requestor="assistant")]*3)
        report = Counter()
        self.assertEqual(list(project([a, u, c, t, t, t, a, u, a, u, c, t, u], report)), [(2,), ()])
        self.assertEqual((report["pre_user_items"], report["dropped"], report["decisions"]), (1, 2, 3))
        for group in ([u, t, a], [u, c, a], [u, a, a], [dict(u, tool_calls=[{}]), a],
                      [u, dict(c, tool_calls=[dict(requestor="user")]), t, a],
                      [u, dict(c, tool_calls=c["tool_calls"]*6), *([t]*18), a],
                      [u, *([c, t, t, t]*65), a]):
            self.assertIsNone(window(group))

    def test_task_mean(self):
        from .report import PROBS, summarize
        call = {k: Q for k in PROBS}
        tasks = [[[0, 0, call, 1, 0]], [[1, 0, call, 0, 1]]*3]
        results = summarize({"airline":tasks, "retail":tasks[:1]})
        self.assertAlmostEqual(results["task_mean"]["saved_rate"], .5)
        self.assertEqual(results["total"]["saved"], -1)
        self.assertEqual(results["start"]["saved"], 2)

    def test_blend(self):
        self.assertEqual(blend(Q//4, [0,0]), Q//4)
        self.assertEqual(blend(Q//4, [0,8]), Q*5//8)


@unittest.skipUnless(WORKER and os.environ.get("TEST_LOCAL_AGENT_TYPES") == "1", "offline SDK opt-in")
class Live(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"fixture"
        self.offline = offline()
        self.offline.__enter__()
        self.addCleanup(self.offline.__exit__, None, None, None)
        self.host = Controller(self.path, "retail", create=True)
        self.addCleanup(self.host.close)
        self.owner = Native(Endpoint(self.host, catalog("retail")), WORKER)
        self.learn = enroll(self.owner, LEARN)
        self.shadow = enroll(self.owner, SHADOW)
        self.feedback = enroll(self.owner, LEARN, self.shadow[0], native=False)
        self.assertEqual(asyncio.run(trial(self.owner, self.learn, token_hex(32))), "learned")

    def test_ledger(self):
        with self.assertRaises(ValueError):
            Ledger(self.owner, self.shadow, self.feedback)
        with self.assertRaises(PermissionError):
            Ledger(self.owner, self.shadow, self.learn[1], approved=True)
        b = Ledger(self.owner, self.shadow, self.feedback, approved=True)
        b.accept(["trial"])
        b.accept(["predict", 0, -1])
        b.accept(["abort"])
        self.assertEqual(sum(map(sum, b.local)), 0)
        for invalid in ([["settle", [0], True]], [["predict", 1, 0]],
                        [["predict", 0, 0], ["predict", 0, 0]],
                        [["predict", 0, 0], ["settle", [0], False]],
                        [["predict", 0, 0], ["predict", 1, 1], ["settle", [2,0], True]]):
            b.accept(["trial"])
            with self.assertRaises(ValueError):
                for cmd in invalid:
                    b.accept(cmd)
            self.assertIsNone(b.local)
            self.assertEqual(b.pending, [])
        b.accept(["trial"])
        b.accept(["predict", 0, 1])
        self.host.revoke(self.feedback)
        with self.assertRaises(PermissionError):
            b.accept(["settle", [0], True])
        self.assertIsNone(b.local)

    def test_study(self):
        from unittest.mock import patch
        from .study import run_domain
        def archive(path, domain, source, roster):
            return [], dict(windows=2, decisions=3), [[[(), (1,)]]]
        with patch("host.native_cell.utility.study.load", archive), TemporaryDirectory() as folder:
            path = Path(folder)/"private"
            host = Controller(path, "retail", create=True)
            self.addCleanup(host.close)
            owner = Native(Endpoint(host, catalog("retail")), WORKER)
            rows, checks, seconds = asyncio.run(run_domain(path, owner, "", "retail"))
            self.assertEqual(len(rows[0]), 3)
            self.assertEqual(checks["training_counts"][:2], [[2,2], [2,0]])
            self.assertGreater(seconds["score_s"], seconds["read"]["total_s"])

    def test_gated(self):
        async def demo():
            with reader(self.owner, self.path, self.shadow, self.feedback) as link:
                self.assertTrue(link.rpc("control", ["trial"]))
                a = await score(self.owner, self.shadow, link, (2,1,2))
                b = await score(self.owner, self.shadow, link, ())
                self.assertEqual([row[0] for row in a], [0,2,3,4])
                self.assertEqual(a[0][2]["local"], Q//2)
                self.assertGreater(b[0][2]["local"], Q//2)
                self.assertTrue(link.rpc("control", ["trial"]))
                c = await score(self.owner, self.shadow, link, ())
                self.assertEqual(c[0][2]["local"], Q//2)
                self.assertEqual(link.bytes["predict"][0], 6)
                self.owner.revoke(self.shadow[2])
                self.assertFalse(link.rpc("control", ["predict", 0, 0]))
                self.assertEqual(link.child.wait(timeout=30), 0)
        asyncio.run(demo())


if __name__ == "__main__":
    unittest.main()
