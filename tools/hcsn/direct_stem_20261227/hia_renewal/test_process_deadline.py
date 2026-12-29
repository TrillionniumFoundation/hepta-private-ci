"""No-worker clock controls: expired queued or retained batches cannot succeed."""
from collections import deque
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from .native_renewal import durable_json, exception_record
from .process_pool import ProcessPool
from .process_wire import WireError, digest, envelope


class DeadlineTests(unittest.TestCase):
    def setUp(self):
        self.temporary = None
        root = os.environ.get("HEPTA_PROCESS_DEADLINE_CASES")
        if root:
            self.directory = Path(root)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(native_FFI_calls=0, reference_Cell_evaluations=0, processes_spawned=0,
                             scope="pure queued-frame and clock boundary; no real workers")

    def tearDown(self):
        durable_json(self.directory/"CASE.json", self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_expired_pending_frame_is_not_consumed(self):
        pool = object.__new__(ProcessPool)
        packet = {"retained": "already queued before deadline"}
        slot = SimpleNamespace(pending=deque([(packet, 99)]))
        pool.slots = [slot]
        with patch("tools.hcsn.direct_stem_20261227.hia_renewal.process_pool.time.monotonic_ns",
                   return_value=100):
            with self.assertRaisesRegex(WireError, "process_response_timeout") as caught:
                pool.next(100, {0})
        self.assertEqual(list(slot.pending), [(packet, 99)])
        self.evidence.update(expected_refusal=exception_record(caught.exception), expired_deadline=100,
                             pending_frame_preserved=True)

    def harness(self, fault="none"):
        pool = object.__new__(ProcessPool)
        pool.nonce, pool.owner, pool.contract = "a"*32, "b"*32, "c"*64
        pool.mode, pool.fault, pool.max_tasks = "integer_reference", fault, 1
        pool.failed = pool.closed = False
        pool.tasks, pool.batches, pool.cleanup_errors = 0, [], []
        pool.last_failure = None
        pool.slots = [SimpleNamespace(number=i, sealed=0, pending=deque(), last_result=None) for i in (0,1)]
        clock, requests, prepared = SimpleNamespace(value=100), {}, deque()
        pool.event = lambda kind,data: None

        def send(slot, packet, deadline):
            if packet["kind"] == "prepare":
                requests[slot.number] = packet
                prepared.append(slot.number)

        def next_packet(deadline, waiting):
            number = prepared.popleft()
            return pool.slots[number], envelope("ready", pool.nonce, number, 0,
                request_sha256=digest(requests[number]), prefix_before=None), clock.value

        def abort():
            pool.closed = True

        pool.send, pool.next, pool.abort = send, next_packet, abort
        pool.results = lambda waiting,*args: tuple(
            dict(result=[1,2], work_start_ns=100, work_end_ns=100) for _ in sorted(waiting))
        return pool, clock

    def test_retention_crossing_deadline_prevents_successful_return(self):
        pool, clock = self.harness()
        deadline = 2_000_000_100

        def retain(kind, data):
            if kind in ("batch_returned", "batch_validated"):
                clock.value = deadline

        pool.event = retain
        with patch("tools.hcsn.direct_stem_20261227.hia_renewal.process_pool.time.monotonic_ns",
                   side_effect=lambda: clock.value):
            with self.assertRaisesRegex(WireError, "process_return_timeout") as caught:
                pool.batch(({"fixture": 0}, {"fixture": 1}))
        self.assertEqual(pool.tasks, 0)
        self.assertEqual(pool.batches, [])
        self.assertTrue(pool.failed)
        self.evidence.update(expected_refusal=exception_record(caught.exception),
                             completed_batch_counter=pool.tasks)

    def test_fault_timeout_cannot_extend_original_batch_deadline(self):
        pool, clock = self.harness("timeout")
        deadline = 2_000_000_100
        observed = []

        def results(waiting, task, requests, started, response_deadline):
            if waiting == {0}:
                clock.value = deadline-10
                return (dict(result=[1,2]),)
            observed.append(response_deadline)
            raise WireError("injected_response_timeout")

        pool.results = results
        with patch("tools.hcsn.direct_stem_20261227.hia_renewal.process_pool.time.monotonic_ns",
                   side_effect=lambda: clock.value):
            with self.assertRaisesRegex(WireError, "injected_response_timeout"):
                pool.batch(({"fixture": 0}, {"fixture": 1}))
        self.assertEqual(observed, [deadline])
        self.assertTrue(pool.failed)
        self.evidence.update(original_deadline=deadline, actual_fault_deadlines=observed)


if __name__ == "__main__":
    unittest.main()
