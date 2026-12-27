"""Fabricated shape tests. The version-pinned Runner is exercised separately."""
from contextlib import closing
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from host import Controller, LEARN, SHADOW
from ..adapter.demo import fixture
from ..adapter.live import VisibleRun
from ..adapter.projection import Exporter
from ..adapter.receiver import Endpoint
from .observer import Batch, attach


def packet(events):
    return tuple((True, lambda event=e: event) for e in events)


class Batches(TestCase):
    def setUp(self):
        base = self.enterContext(TemporaryDirectory())
        self.host = self.enterContext(closing(Controller(
            Path(base)/"local", "airline", create=True, clock=lambda: 1)))
        self.endpoint = Endpoint(self.host, {"one": "get_flight_status", "two": "list_all_airports"})
        self.source, self.agent = token_hex(32), object()
        self.fit = self.endpoint.grant(self.source, LEARN, approved=True, until=80)
        self.view = self.endpoint.grant(self.source, SHADOW, approved=True, until=80)
        calls = [fixture(self.agent, "tool_called", str(i), "one") for i in range(2)]
        results = [fixture(self.agent, "tool_output", str(i)) for i in reversed(range(2))]
        last = fixture(self.agent, "message_output_created")
        last.item.raw_item.id = "end"
        self.seq = calls+results+[last]
        self.end = SimpleNamespace(is_complete=True, interruptions=[], last_agent=self.agent,
                                   new_items=[e.item for e in self.seq],
                                   raw_responses=[SimpleNamespace(output=[e.item.raw_item for e in group])
                                                  for group in (calls, [last])],
                                   checkpoint_reason=None, _cancel_mode="none")

    def make(self, teaching=True):
        channel = self.endpoint.start(self.source, token_hex(32), 0,
                                      **({"learn": self.fit} if teaching else {"shadow": self.view}))
        live = VisibleRun(Exporter(channel, self.agent))
        live.begin(accepted=True)
        return Batch(live)

    def clean(self):
        self.assertFalse(self.host._store._read()[2].any())
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(), (0,))

    def test_overlap(self):
        b = self.make()
        self.assertIsNone(b.deliver(b.identity, 0, packet(self.seq[:3])))
        self.assertIsNone(b.deliver(b.identity, 1, packet(self.seq[1:])))
        self.assertEqual((b.retry_items, b.count), (2, 5))
        self.clean()
        self.assertEqual(b.finish(lambda: self.end, success=True, drained=True,
                                  terminal_approved=True, cancelled=False), "learned")
        v = self.make(False)
        self.assertIsNone(v.deliver(v.identity, 0, packet(self.seq[:3])))
        self.assertEqual(v.deliver(v.identity, 2, packet(self.seq[2:4])).label, "reply")
        self.assertIsNone(v.deliver(v.identity, 2, packet(self.seq[2:4])))
        v.stop()
        h = self.make(False)
        self.assertIsNone(h.deliver(h.identity, 0, packet(self.seq)))
        h.stop()

    def test_no_default_learning(self):
        with self.assertRaises(ValueError):
            attach(self.endpoint, self.agent, self.source, token_hex(32), grant=self.fit)
        with self.assertRaises(PermissionError):
            attach(self.endpoint, self.agent, self.source, token_hex(32), grant=self.fit, input_approved=True)
        self.clean()

    def test_conflicting_and_missing(self):
        for kind in ("gap", "different", "identity", "permission", "oversize"):
            b = self.make()
            b.deliver(b.identity, 0, packet(self.seq[:1]))
            bad = fixture(self.agent, "tool_called", "0", "two")
            wrong = dict(gap=(b.identity, 2, packet([bad])),
                         different=(b.identity, 0, packet([bad])),
                         identity=("stale", 0, ((True, self.fail),)),
                         permission=(b.identity, 0, ((False, self.fail),)),
                         oversize=(b.identity, 0, ((True, self.fail),)*17))
            with self.assertRaises(ValueError):
                b.deliver(*wrong[kind])
            self.assertEqual(b.channel.phase, "closed")
            self.clean()

    def test_terminal(self):
        for key, value in (("checkpoint_reason", "paused"), ("_cancel_mode", "immediate"),
                           ("interruptions", [1]), ("is_complete", False), ("new_items", [])):
            b = self.make()
            b.deliver(b.identity, 0, packet(self.seq))
            altered = SimpleNamespace(**{**vars(self.end), key: value})
            with self.assertRaises(ValueError):
                b.finish(lambda: altered, success=True, terminal_approved=True, drained=True, cancelled=False)
            self.clean()
        for key in ("drained", "success", "terminal_approved", "cancelled"):
            b = self.make()
            b.deliver(b.identity, 0, packet(self.seq))
            args = dict(success=True, terminal_approved=True, drained=True, cancelled=False)
            del args[key]
            with self.assertRaises(ValueError):
                b.finish(self.fail, **args)
            self.clean()

    def test_withdraw_between_items(self):
        b = self.make()
        def first():
            self.host.withdraw(self.source)
            return self.seq[0]
        with self.assertRaises(PermissionError):
            b.deliver(b.identity, 0, ((True, first), (True, self.fail)))
        self.clean()

    def test_revoke_during_retry(self):
        b = self.make()
        b.deliver(b.identity, 0, packet(self.seq[:2]))
        self.host.withdraw(self.source)
        with self.assertRaises(PermissionError):
            b.deliver(b.identity, 0, ((True, self.fail),))
        self.clean()
