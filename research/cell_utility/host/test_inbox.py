"""Deterministic async races use barriers, never a guessed sleep duration."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from host import Controller, LEARN, SHADOW, Suggestion
from host.benchmark_inbox import HERE, MODES, PROTOCOL
from host.controller import _Session
from host.inbox import Inbox
from host.test_controller import USER, ACT
from prefix import root


@contextmanager
def pause(method):
    entered, resume = Event(), Event()
    original = getattr(_Session, method)
    def paused(*args, **kwargs):
        entered.set()
        if not resume.wait(10):
            raise TimeoutError("test release")
        return original(*args, **kwargs)
    with patch.object(_Session, method, paused):
        try:
            yield entered
        finally:
            resume.set()


class InboxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "simulation"
        self.now = 10
        self.host = Controller(self.path, "airline", create=True, clock=lambda: self.now)
        self.addCleanup(self.host.close)
        self.source, self.other = root("teacher-a"), root("teacher-b")
        self.fit = self.host.grant(self.source, LEARN, until=50, approved=True)
        self.second = self.host.grant(self.other, LEARN, until=50, approved=True)
        self.shadow = self.host.grant(self.source, SHADOW, until=50, approved=True)

    def inbox(self, **kw):
        return Inbox(self.path, "airline", clock=lambda: self.now, **kw)

    def start(self, box, group="session"):
        return box.start(self.source, root(group), 0, learn=self.fit)

    def trained(self, handle, expected="learned"):
        self.assertTrue(handle.push(USER))
        self.assertTrue(handle.push(ACT))
        self.assertTrue(handle.finish(success=True))
        self.assertEqual(handle.wait(5), expected)

    def assert_empty(self):
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(), (0,))
        self.assertFalse(self.host._store._read()[2].any())

    def test_overflow_and_terminal_overflow_discard_entire_session(self):
        for at_terminal in (False, True):
            with self.inbox(capacity=2) as box, pause("push") as barrier:
                handle = self.start(box)
                self.assertTrue(handle.push(USER))
                self.assertTrue(barrier.wait(5))
                self.assertTrue(handle.push(ACT))
                self.assertTrue(handle.push(dict(kind="tool", seq=2)))
                result = (handle.finish(success=True) if at_terminal else
                          handle.push(dict(ACT, seq=3, action="reply")))
                self.assertFalse(result)
                self.assertEqual(box.metrics()["peak"], 2)
                self.assertEqual(handle.wait(1), "overload")
                self.assertFalse(handle.finish(success=True))
            self.assert_empty()

    def test_cancel_queued_terminal_and_limit_open_sessions(self):
        with self.inbox(max_sessions=1) as box, pause("push") as barrier:
            handle = self.start(box)
            self.assertEqual(self.start(box, "blocked").wait(1), "overload")
            handle.push(USER)
            self.assertTrue(barrier.wait(5))
            handle.push(ACT)
            handle.finish(success=True)
            self.assertTrue(handle.cancel())
            self.assertEqual(handle.wait(1), "cancelled")
        self.assert_empty()

    def test_withdraw_before_callback_processing(self):
        with self.inbox() as box:
            with pause("push") as barrier:
                handle = self.start(box)
                handle.push(USER)
                self.assertTrue(barrier.wait(5))
                handle.push(ACT)
                handle.finish(success=True)
                self.host.withdraw(self.source)
            self.assertEqual(handle.wait(5), "permission")
        self.assert_empty()

    def test_withdraw_or_expire_after_terminal_claim(self):
        for expire in (True, False):
            with self.subTest(expire=expire), self.inbox() as box:
                with pause("finish") as barrier:
                    handle = self.start(box)
                    handle.push(USER)
                    handle.push(ACT)
                    handle.finish(success=True)
                    self.assertTrue(barrier.wait(5))
                    self.assertFalse(handle.cancel())
                    with self.assertRaises(TimeoutError):
                        handle.wait(0)
                    if expire:
                        self.now = 50
                    else:
                        self.host.withdraw(self.source)
                self.assertEqual(handle.wait(5), "permission")
            self.assert_empty()
            if expire:
                self.fit = self.host.grant(self.source, LEARN, until=100, approved=True)

    def test_two_sources_never_rebase_in_place(self):
        with self.inbox() as box:
            a = self.start(box)
            b = box.start(self.other, root("b"), 0, learn=self.second)
            for session in (a, b):
                session.push(USER)
                session.push(ACT)
            a.finish(success=True)
            b.finish(success=True)
            self.assertEqual((a.wait(5), b.wait(5)), ("learned", "stale"))
            self.assertEqual(self.host._store._read()[2][:, 64, 64].sum(), 1)
            self.trained(box.start(self.other, root("b"), 0, learn=self.second))
            self.assertEqual(self.host._store._read()[2][:, 64, 64].sum(), 2)

    def test_simultaneous_producers_have_one_winner_and_three_stale_prefixes(self):
        rendezvous = Barrier(4, timeout=10)
        with self.inbox() as box, ThreadPoolExecutor(max_workers=4) as pool:
            def run(i):
                source, fit = (self.source, self.fit) if i % 2 else (self.other, self.second)
                ticket = box.start(source, root(["concurrent", i]), 0, learn=fit)
                ticket.push(USER)
                ticket.push(ACT)
                rendezvous.wait()
                ticket.finish(success=True)
                return ticket.wait(5)
            outcomes = list(pool.map(run, range(4)))
            self.assertEqual(sorted(outcomes), ["learned", "stale", "stale", "stale"])
            self.assertEqual(self.host._store._read()[2][:, 64, 64].sum(), 1)
            for i, status in enumerate(outcomes):
                if status == "stale":
                    source, fit = (self.source, self.fit) if i % 2 else (self.other, self.second)
                    self.trained(box.start(source, root(["concurrent", i]), 0, learn=fit))
        self.assertEqual(self.host._store._read()[2][:, 64, 64].sum(), 4)

    def test_delayed_shadow_delivery_uses_each_sessions_version_and_grant(self):
        with self.inbox() as box:
            self.trained(self.start(box))
            version = self.host.version(self.source, self.shadow)
            older = box.start(self.source, root("old"), 0, shadow=self.shadow, expected=version)
            older.push(USER)
            # A second start is also a FIFO barrier for all earlier pushes.
            self.trained(self.start(box, "more"))
            newer = box.start(self.source, root("fresh"), 0, shadow=self.shadow)
            newer.push(USER)
            self.start(box, "barrier").cancel()
            self.assertIsNone(older.take(self.host))
            self.assertEqual(older.wait(1), "cancelled")
            current = self.host.version(self.source, self.shadow)
            self.assertNotEqual(version, current)
            self.assertEqual(newer.take(self.host), Suggestion("get_flight_status", 0, current))
            self.assertIsNone(newer.take(self.host))
            delayed = box.start(self.source, root("late"), 0, shadow=self.shadow)
            delayed.push(USER)
            self.start(box, "barrier").cancel()
            self.host.revoke(self.shadow)
            self.assertIsNone(delayed.take(self.host))
            self.assertEqual(delayed.wait(1), "cancelled")

    def test_pre_auth_copy_and_invalid_suffix(self):
        with self.inbox() as box:
            wrong = box.start(self.other, root("x"), 0, learn=self.fit)
            self.assertFalse(wrong.push(USER))
            self.assertEqual(wrong.wait(1), "permission")
            handle = self.start(box)
            handle.push(USER)
            self.assertFalse(handle.push(dict(ACT, args="forbidden")))
            self.assertEqual(handle.wait(1), "invalid")
            self.assert_empty()
            with pause("push") as barrier:
                live = self.start(box)
                mutable = dict(USER, cues=list(USER["cues"]))
                live.push(mutable)
                self.assertTrue(barrier.wait(5))
                mutable["cues"].clear()
                self.assertTrue(live.push(USER))
                live.push(ACT)
                live.finish(success=True)
            self.assertEqual(live.wait(5), "learned")
            self.trained(self.start(box), "duplicate")

    def test_failed_worker_and_lost_ack(self):
        with self.inbox() as box, patch.object(_Session, "push", side_effect=SystemExit):
            handle = self.start(box)
            handle.push(USER)
            self.assertEqual(handle.wait(5), "worker_error")
        self.assert_empty()
        original = _Session.finish
        def lose_ack(*args, **kwargs):
            original(*args, **kwargs)
            raise RuntimeError("lost acknowledgement")
        with self.inbox() as box:
            with patch.object(_Session, "finish", lose_ack):
                self.trained(self.start(box), "unknown")
            self.trained(self.start(box), "duplicate")
        self.assertEqual(self.host._store._read()[2][:, 64, 64].sum(), 1)

    def test_real_worker_process_loss_and_exact_replay(self):
        program = """
import json, sys, os
from host.inbox import Inbox
from host.controller import _Session
from host.test_controller import USER, ACT
from prefix import root
path, key, phase = json.load(sys.stdin)
original = _Session.finish
def interrupted(*args, **kwargs):
    if phase == 1:
        os._exit(81)
    original(*args, **kwargs)
    os._exit(82)
_Session.finish = interrupted
with Inbox(path, "airline", clock=lambda: 10) as box:
    t = box.start(root("teacher-a"), root("session"), 0, learn=key)
    t.push(USER)
    t.push(ACT)
    t.finish(success=True)
    t.wait(5)
"""
        for phase in (1, 2):
            result = subprocess.run([sys.executable, "-B", "-c", program], cwd=HERE.parent,
                                    input=json.dumps([str(self.path), self.fit, phase]),
                                    text=True, timeout=30)
            self.assertEqual(result.returncode, 80 + phase)
            if phase == 1:
                self.assert_empty()
        with self.inbox() as box:
            self.trained(self.start(box), "duplicate")
        self.assertEqual(self.host._store._read()[2][:, 64, 64].sum(), 1)

    def test_benchmark_inventory(self):
        report = json.loads((HERE / "inbox_results.json").read_bytes())
        self.assertEqual(report["protocol"], PROTOCOL)
        for name, expected in report["sources"].items():
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), expected)
        for data in report["domains"].values():
            self.assertEqual(len({r["model"] for r in data["runs"]}), 1)
            for mode in MODES:
                rows = [row for row in data["runs"] if row["mode"] == mode]
                self.assertEqual(len(rows), 3)
                for row in rows:
                    self.assertEqual(sum(row["completed"].values()), data["episodes"])
                    self.assertEqual(row["first"].get("stale", 0), sum(row["retries"].values()))
                    if row["queue"]:
                        self.assertEqual(row["queue"]["dequeued"],
                                         row["push"]["count"] + 2 * row["finish"]["count"])
                        self.assertLessEqual(row["queue"]["peak"], 512 if mode == "async_one" else 2048)
