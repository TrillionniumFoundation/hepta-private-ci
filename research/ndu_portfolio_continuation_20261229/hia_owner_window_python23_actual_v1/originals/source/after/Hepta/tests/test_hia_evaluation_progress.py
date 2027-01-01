"""Ordinary real-pipe progress and failure tests; no executable image."""
from __future__ import annotations

import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from hepta.hia_agent_store import AgentRejected
from hepta import hia_evaluation_progress as progress


class EvaluationProgressTests(unittest.TestCase):
    def setUp(self):
        self.reader, self.writer = os.pipe()
        os.set_blocking(self.reader, False)
        self.addCleanup(os.close, self.reader)
        self.addCleanup(os.close, self.writer)
        self.clock = [1_000_000_000]
        self.mock = patch.object(progress.time, "monotonic_ns", side_effect=lambda: self.clock[0])
        self.mock.start()
        self.addCleanup(self.mock.stop)
        window = SimpleNamespace(job_id="job-1", parent_pid=os.getpid(),
                                 deadline_ns=100_000_000_000)
        self.ledger = progress.Progress(self.writer, "1" * 64, window)

    def frames(self):
        raw = bytearray()
        while True:
            try:
                chunk = os.read(self.reader, 4096)
                if not chunk:
                    break
                raw.extend(chunk)
            except BlockingIOError:
                break
        return [json.loads(line) for line in bytes(raw).splitlines()]

    def child(self, spec, cases, warmup, repetitions):
        with patch.object(progress.os, "getppid", return_value=os.getpid()):
            return progress.EntryProgress(spec, cases, warmup, repetitions)

    def test_intent_and_return_keep_original_case_and_warmup_indices(self):
        reservation = self.ledger.reserve_batch(3, (7,), 1, 1, 90_000_000_000)
        with reservation.inherited() as spec:
            child = self.child(spec, 1, 1, 1)
            for iteration in range(2):
                child.begin(0, iteration)
                child.returned()
        events = [row for row in self.frames() if row[0] == "HIAE1"]
        self.assertEqual([(r[2], r[3], r[4], r[5]) for r in events],
                         [(3, 3, 7, 0), (3, 4, 7, 0), (3, 3, 7, 1), (3, 4, 7, 1)])
        self.assertEqual(child.used, 2)

    def test_unreturned_intent_stays_pending_and_cannot_be_skipped(self):
        reservation = self.ledger.reserve_batch(1, (2, 9), 0, 1, 90_000_000_000)
        with reservation.inherited() as spec:
            child = self.child(spec, 2, 0, 1)
            child.begin(0, 0)
            with self.assertRaises(ValueError):
                child.begin(1, 0)
            self.assertEqual(child.used, 0)
            self.assertEqual(child.pending, (0, 0))
        events = [row for row in self.frames() if row[0] == "HIAE1"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][3:6], [3, 2, 0])

    def test_shared_reservation_is_not_refunded_or_reused(self):
        before = self.ledger.reserved_bytes
        reservation = self.ledger.reserve_batch(2, (0,), 0, 2, 90_000_000_000)
        charged = self.ledger.reserved_bytes
        self.assertGreaterEqual(charged - before, 4 * progress.ENTRY_BYTES)
        primary = RuntimeError("original")
        with self.assertRaises(RuntimeError) as raised:
            with reservation.inherited():
                inherited_charge = self.ledger.reserved_bytes
                self.assertGreater(inherited_charge, charged)
                raise primary
        self.assertIs(raised.exception, primary)
        self.assertEqual(self.ledger.reserved_bytes, inherited_charge)
        with self.assertRaises(AgentRejected):
            with reservation.inherited():
                self.fail("second entry was allowed")

    def test_cap_rejects_before_a_batch_object_can_enter(self):
        before = (self.ledger.sequence, self.ledger.reserved_bytes)
        with self.assertRaises(AgentRejected):
            self.ledger.reserve_batch(3, tuple(range(512)), 100, 10000, 90_000_000_000)
        self.assertEqual((self.ledger.sequence, self.ledger.reserved_bytes), before)
        self.assertLessEqual(self.ledger.reserved_bytes, progress.MAX_BYTES)

    def test_descriptor_close_cannot_replace_the_original_error(self):
        reservation = self.ledger.reserve_batch(1, (0,), 0, 1, 90_000_000_000)
        primary, cleanup = RuntimeError("original"), OSError("close")
        manager = reservation.inherited()
        manager.__enter__()
        close = os.close
        def failing_close(fd):
            close(fd)
            raise cleanup
        with patch.object(progress.os, "close", side_effect=failing_close):
            # False is the context-manager protocol's propagation of the same
            # primary exception; a replacement close error would escape here.
            self.assertFalse(manager.__exit__(type(primary), primary, None))
        self.assertIs(primary.hia_secondary_errors[0], cleanup)

    def test_binding_and_expired_entry_are_rejected_without_return(self):
        reservation = self.ledger.reserve_batch(4, (8,), 0, 1, 90_000_000_000)
        with reservation.inherited(50_000_000_000) as spec:
            self.assertEqual(spec["deadline_ns"], 50_000_000_000)
            with patch.object(progress.os, "getppid", return_value=os.getpid() + 1):
                with self.assertRaises(ValueError):
                    progress.EntryProgress(spec, 1, 0, 1)
            child = self.child(spec, 1, 0, 1)
            self.clock[0] = child.deadline
            with self.assertRaises(TimeoutError):
                child.begin(0, 0)
            self.assertIsNone(child.pending)
        self.assertEqual([r for r in self.frames() if r[0] == "HIAE1"], [])
        self.clock[0] = 1_000_000_000
        another = self.ledger.reserve_batch(4, (9,), 0, 1, 50_000_000_000)
        with another.inherited() as spec:
            child = self.child(spec, 1, 0, 1)
            write = progress._write
            def delayed_write(fd, raw):
                write(fd, raw)
                self.clock[0] = child.deadline
            with patch.object(progress, "_write", side_effect=delayed_write):
                with self.assertRaises(TimeoutError):
                    child.begin(0, 0)
            self.assertEqual(child.pending, (0, 0))
            self.assertEqual(child.used, 0)
        self.assertEqual([r[3] for r in self.frames() if r[0] == "HIAE1"], [3])

    def test_completed_artifact_reference_is_copied_and_closed(self):
        ref = {"id": "a-" + "2" * 32, "sha256": "3" * 64,
               "uri": "hia://artifacts/" + "4" * 32}
        self.ledger.artifact(5, ref)
        ref["id"] = "changed"
        self.assertEqual(self.ledger.completed_artifacts[0]["id"], "a-" + "2" * 32)
        with self.assertRaises(AgentRejected):
            self.ledger.artifact(5, {**ref, "private_path": "not-an-artifact"})
        records = [r for r in self.frames() if r[0] == "HIAE1_artifact"]
        self.assertEqual(len(records), 1)


if __name__ == "__main__":
    unittest.main()
