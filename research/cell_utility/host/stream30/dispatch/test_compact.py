"""No SDK needed. Two synthetic functions, an isolated throwaway controller and one worker."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace as Object
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from host import Controller
from host.adapter.demo import fixture
from host.adapter.projection import Exporter
from host.adapter.receiver import Endpoint
from prefix import ACTIONS
from stream_owner import heads
from ..observer import Projection30
from ..trial import NAMES, Study, close, entries, state
from .compact import Book, begin, packet, reachable


class Transactions(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path, self.tick = Path(directory)/"db", 1
        self.host = self.enterContext(closing(Controller(
            self.path, "airline", create=True, clock=lambda: self.tick)))
        self.study = Study(self.host)
        self.token = token_hex(32)
        self.agent = object()
        self.enterContext(patch.object(Projection30, "for_sdk", side_effect=Exporter))
        calls = [fixture(self.agent, "tool_called", str(i), "fixture_tick") for i in range(2)]
        values = [fixture(self.agent, "tool_output", str(i)) for i in (1, 0)]
        final = fixture(self.agent, "message_output_created")
        final.item.raw_item.id = "done"
        self.seq = tuple(calls+values+[final])
        self.end = Object(last_agent=self.agent, interruptions=[], is_complete=True,
                          new_items=[e.item for e in self.seq], checkpoint_reason=None, _cancel_mode="none",
                          raw_responses=[Object(output=[e.item.raw_item for e in v])
                                         for v in (calls, [final])])
        self.teach()
        self.book = Book()
        self.book.build(self.study.table, self.study.source, self.study.view)
        self.initial = state(self.host)

    def teach(self):
        layer, _ = self.study.start(self.agent, token_hex(32), teach=True)
        layer.deliver(layer.identity, 0, entries(self.seq))
        self.assertEqual(close(layer, self.end), "learned")

    def fresh(self, book, group=None):
        return begin(self.study.table, self.agent, self.study.source, group or token_hex(32),
                     self.study.view, book, input_approved=True)

    def test_finite_labels(self):
        total = self.host._store._read()[2]
        model = heads(total)
        visited = set()
        for x in reachable(self.study.table.allowed):
            weights = model["after_tool" if x[0] else "after_user"]
            y = np.asarray(weights, dtype=np.int64) @ np.asarray((*x, 1), dtype=np.int64)
            best = np.flatnonzero(y == y.max())
            label = ACTIONS["airline"][int(best[0])] if len(best) == 1 else None
            self.assertEqual(self.book.labels[bytes(x)], label)
            visited.add(bytes(x))
        self.assertEqual(set(self.book.labels), visited)
        self.assertEqual({len(k) for k in visited}, {64})

    def test_duplicate_and_overlap(self):
        for book in (None, self.book):
            b, hint = self.fresh(book)
            self.assertEqual(hint.label, NAMES["fixture_tick"])
            self.assertIsNone(packet(b, b.identity, 0, self.seq[:3], approved=True))
            self.assertEqual(packet(b, b.identity, 1, self.seq[1:4], approved=True).label, "reply")
            self.assertIsNone(packet(b, b.identity, 0, self.seq[:4], approved=True))
            self.assertIsNone(packet(b, b.identity, 4, self.seq[4:], approved=True))
            self.assertEqual((b.count, b.retry_items), (5, 6))
            self.assertEqual(close(b, self.end), "observed")
            self.assertEqual(state(self.host), self.initial)

    def test_conflict_refusal(self):
        for fault in ("other", "conflict", "denied", "gap"):
            book = Book()
            book.build(self.study.table, self.study.source, self.study.view)
            b, _ = self.fresh(book)
            packet(b, b.identity, 0, self.seq[:1], approved=True)
            alias = fixture(self.agent, "tool_called", "0", "fixture_scan")
            data = (alias,) if fault == "conflict" else self.seq[:1]
            with self.assertRaises(ValueError):
                packet(b, "other" if fault == "other" else b.identity,
                       3 if fault == "gap" else 0, data, approved=fault != "denied")
            self.assertEqual(b.channel.phase, "closed")
            self.assertFalse(book.labels)
        self.assertEqual(state(self.host), self.initial)

    def test_terminal(self):
        b, _ = self.fresh(self.book)
        packet(b, b.identity, 0, self.seq, approved=True)
        with self.assertRaises(ValueError):
            close(b, self.end, False)
        self.assertEqual(b.channel.phase, "closed")
        self.assertEqual(state(self.host), self.initial)

    def test_new_revision(self):
        b, _ = self.fresh(self.book)
        packet(b, b.identity, 0, self.seq[:2], approved=True)
        self.teach()
        self.assertNotEqual(self.initial, state(self.host))
        with self.assertRaises(ValueError):
            packet(b, b.identity, 0, self.seq[:2], approved=True)
        self.assertFalse(self.book.labels)
        self.book.build(self.study.table, self.study.source, self.study.view)
        self.fresh(self.book)[0].stop()

    def test_expiration(self):
        b, _ = self.fresh(self.book)
        self.tick = 80
        with self.assertRaises(PermissionError):
            packet(b, b.identity, 0, self.seq[:1], approved=True)
        self.assertFalse(self.book.labels)
        self.assertFalse(self.host._store._read()[2].any())

    def test_queued_retry_after_withdraw(self):
        # Hold the sole worker between two admitted packets, never inside a transaction.
        paused, resume = Event(), Event()
        book = Book()
        pool = self.enterContext(ThreadPoolExecutor(1))

        def open_live():
            host = Controller(self.path, "airline", clock=lambda: self.tick)
            ep = Endpoint(host, NAMES)
            book.build(ep, self.study.source, self.study.view)
            b, _ = begin(ep, self.agent, self.study.source, self.token,
                         self.study.view, book, input_approved=True)
            packet(b, b.identity, 0, self.seq[:2], approved=True)
            return host, b

        def pause():
            paused.set()
            self.assertTrue(resume.wait(10))

        host, b = pool.submit(open_live).result(10)
        pause_job = pool.submit(pause)
        try:
            self.assertTrue(paused.wait(10))
            future = pool.submit(packet, b, b.identity, 0, self.seq[:2], approved=True)
            self.assertEqual(self.host.withdraw(self.study.source), 2)
            resume.set()
            pause_job.result(10)
            with self.assertRaises(PermissionError):
                future.result(10)
            self.assertEqual((b.count, b.retry_items), (2, 0))
            self.assertFalse(book.labels)
            self.assertFalse(self.host._store._read()[2].any())
        finally:
            resume.set()
            pool.submit(host.close).result(10)

    def test_stale_terminal_and_unsupported_readout(self):
        b, _ = self.fresh(self.book)
        packet(b, b.identity, 0, self.seq, approved=True)
        self.assertEqual(self.host.withdraw(self.study.source), 2)
        with self.assertRaises(PermissionError):
            close(b, self.end)
        self.assertFalse(self.book.labels)
        study = Study(self.host)
        self.book.build(study.table, study.source, study.view)
        self.assertTrue(self.book.labels)
        self.assertTrue(all(v is None for v in self.book.labels.values()))

    def test_group_exclusion_and_foreign_book(self):
        known = token_hex(32)
        teacher, _ = self.study.start(self.agent, known, teach=True)
        teacher.deliver(teacher.identity, 0, entries(self.seq))
        close(teacher, self.end)
        self.book.build(self.study.table, self.study.source, self.study.view)
        with self.assertRaises(ValueError):
            self.fresh(self.book, known)
        second = Study(self.host)
        self.book.build(second.table, second.source, second.view)
        with self.assertRaises(ValueError):
            self.fresh(self.book)
        self.assertFalse(self.book.labels)
