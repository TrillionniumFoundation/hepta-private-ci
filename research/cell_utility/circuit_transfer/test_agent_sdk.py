import asyncio
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if find_spec("agents") is None:
    raise unittest.SkipTest("see sdk_requirements.txt")

from sdk_fixture import (Arrival, Books, LEARN, MARK, Request, Script, Watch, actor,
                         call, execute, local, observe, permits, prefix, run)
from sdk_trial import checked, clean, simultaneous, unit


class Adapter(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 5
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.host = self.enterContext(local(self.tmp.name, clock=lambda: self.now))
        self.keys = permits(self.host, 10)
        self.r = Request(("order", "product"), "help")

    def opened(self):
        b = Books(30)
        a = actor(Script(self.r.plan), b)
        w, fresh = observe(self.host, self.keys, unit(0), "arrival", self.r, a)
        return a, b, w, fresh

    async def test_whole_and_conflict(self):
        submit = lambda **kw: run(self.host, self.keys, unit(0), "arrival", self.r, 3, **kw)
        self.assertEqual((await submit())["status"], "learned")
        self.assertEqual((await submit())["status"], "duplicate")
        self.assertEqual((await submit(backward=True))["status"], "invalid")
        checked(self.host, [(self.r, False)])
        clean(self.tmp.name, self.keys)

    async def test_end_does_not_learn_and_no_rebind(self):
        a, b, w, fresh = self.opened()
        self.assertTrue(b.verify(self.r, await execute(a, w)))
        self.assertEqual(w.phase, "ended")
        checked(self.host, [])
        self.assertEqual(w.finish(verified=True, current=lambda: self.host.start(
            self.keys[0], unit(1), 0, learn=self.keys[1])), "invalid")
        checked(self.host, [])

    async def test_wrong_or_missing_approval(self):
        source, learn, shadow = self.keys
        with self.assertRaises(PermissionError):
            Arrival(self.host, source, unit(2), 0, learn=shadow)
        with self.assertRaises(ValueError):
            self.host.grant(prefix.root("new"), LEARN, until=50)
        with self.assertRaises(TypeError):
            Arrival(self.host, source, unit(1), 0, learn=learn, expected="bad")
        with self.assertRaises(PermissionError):
            Arrival(self.host, prefix.root("new"), unit(2), 0, learn=learn)

    async def test_expiry(self):
        a, b, w, fresh = self.opened()
        await execute(a, w)
        self.now = 10
        self.assertEqual(w.finish(verified=True, current=fresh), "permission")
        checked(self.host, [])

    async def test_withdraw_in_flight(self):
        a, b, w, fresh = self.opened()
        await w.on_agent_start(None, a)
        self.host.withdraw(self.keys[0])
        await w.on_llm_start(None, a, MARK, [MARK])
        await w.on_llm_end(None, a, type("Response", (), {"output": [call(b.tools[0].name, 1)]}))
        self.assertEqual(w.reason, "permission")
        self.assertIsNone(w.sink)
        checked(self.host, [])

    async def test_parallel_results_not_learned(self):
        out = await run(self.host, self.keys, unit(0), "arrival", self.r, 7, steps=[self.r.plan])
        self.assertTrue(out["verified"])
        self.assertEqual(out["status"], "invalid")
        checked(self.host, [])

    async def test_failed_evidence(self):
        out = await run(self.host, self.keys, unit(0), "arrival", self.r, 7, steps=self.r.plan[:1])
        self.assertFalse(out["verified"])
        self.assertEqual(out["status"], "failed")
        checked(self.host, [])

    async def test_cancel(self):
        b, barrier = Books(70), asyncio.Barrier(2)
        a = actor(Script(self.r.plan, barrier), b)
        w, _ = observe(self.host, self.keys, unit(0), "arrival", self.r, a)
        async def owned():
            try:
                await execute(a, w)
            finally:
                w.cancel()
        job = asyncio.create_task(owned())
        async with asyncio.timeout(10):
            while barrier.n_waiting == 0:
                if job.done():
                    await job
                await asyncio.sleep(.001)
        job.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await job
        self.assertIsNone(w.sink)
        checked(self.host, [])

    async def test_wrong_agent_or_handoff(self):
        a, b, w, _ = self.opened()
        await w.on_agent_start(None, actor(a.model, b))
        self.assertEqual(w.reason, "invalid")
        a, b, w, _ = self.opened()
        await w.on_agent_start(None, a)
        await w.on_handoff(None, a, actor(a.model, b))
        self.assertEqual(w.phase, "closed")
        checked(self.host, [])

    async def test_tool_replacement(self):
        a, b, w, _ = self.opened()
        a.tools = Books(90).tools
        await execute(a, w)
        self.assertEqual(w.reason, "invalid")
        checked(self.host, [])

    async def test_unknown_unapproved_untouched(self):
        a, b, w, _ = self.opened()
        w.cancel()
        source, learn, _ = self.keys
        w = Watch(a, a.tools[1:], self.r.cues, Arrival(self.host, source, unit(0), 0, learn=learn))
        self.assertTrue(b.verify(self.r, await execute(a, w)))
        self.assertEqual(w.reason, "invalid")
        checked(self.host, [])

    async def test_plaintext_rejected(self):
        a, b, w, _ = self.opened()
        w.cancel()
        s = self.host.start(self.keys[0], unit(0), 0, learn=self.keys[1])
        with self.assertRaises(ValueError):
            Watch(a, a.tools, [MARK], s)
        self.assertIsNone(s._events)
        checked(self.host, [])

    async def test_fan_in(self):
        self.assertEqual((await simultaneous("learn", 4))["status"], {"learned": 1, "stale": 3})
        self.assertEqual((await simultaneous("arrival", 4))["status"], {"learned": 4})

    def test_receipt(self):
        data = json.loads(Path(__file__).with_name("sdk_trial.json").read_bytes())
        self.assertEqual(len(data["groups"]), 24)
        for group in data["groups"]:
            n, mode = group["n"], group["mode"]
            self.assertEqual(group["verified"], n)
            learned = n if mode == "arrival" else int(mode == "learn")
            self.assertEqual(group["learned_rows"], 3*learned)
            self.assertEqual(group["replay_duplicates"], learned)
            self.assertEqual(group["status"].get("stale", 0), n-1 if mode == "learn" else 0)
            self.assertTrue(group["restored"])
        self.assertEqual(data["imitation"]["rows"], [104, 208])
        self.assertEqual([r["hits"] for r in data["imitation"]["observations"]],
                         [20, 10, 20, 10, 14, 7, 26, 15, 0, 0, 0, 0])
