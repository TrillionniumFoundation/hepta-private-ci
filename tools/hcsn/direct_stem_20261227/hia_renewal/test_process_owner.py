"""Real-process owner publication and bounded Event-based contention controls."""
from dataclasses import asdict, replace
from fractions import Fraction as F
import os
from pathlib import Path
import tempfile
from threading import Event, Lock, Thread, current_thread
import unittest
from unittest.mock import patch

from .native_renewal import durable_json, exception_record
from .process_owner import ParallelContract, ProcessSession
from .process_pool import ProcessPool
from .process_wire import WireError
from .qualify_edit_admission import plain
from .state_router_native_support import bias
from .state_router_session import HybridContract
from .test_process_pool import first_batch


class ObservedLock:
    """Signals attempted acquisitions before blocking on the real lock."""
    def __init__(self, attempts):
        self.lock, self.attempts = Lock(), attempts

    def __enter__(self):
        event = self.attempts.get(current_thread().name)
        if event is not None:
            event.set()
        self.lock.acquire()
        return self

    def __exit__(self, *args):
        self.lock.release()


class ProcessOwnerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = None
        target = os.environ.get("HEPTA_PROCESS_OWNER_CASES")
        if target:
            self.directory = Path(target)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.pool = self.owner = None
        self.evidence = dict(native_FFI_calls=0, old_reference_rerun=False,
                             initial_reference_work_target=0)

    def tearDown(self):
        if self.pool is not None:
            if not self.pool.closed:
                self.pool.abort()
            report = self.pool.final_report
            self.evidence["pool_report"] = report
            workers = [item["actual_worker_result"] for item in report["worker_processes"]]
            self.evidence["actual_reference_pair_evaluations"] = sum(
                item["reference_pair_evaluations"] for item in workers if item is not None)
            self.evidence["missing_worker_results"] = sum(item is None for item in workers)
            self.evidence["processes_spawned"] = len(report["worker_processes"])
        else:
            self.evidence.update(actual_reference_pair_evaluations=0, missing_worker_results=0,
                                 processes_spawned=0)
        if self.owner is not None:
            self.evidence.update(final_owner=self.owner.snapshot(), histories=self.owner.histories(),
                                 owner_cleanup_error=self.owner.cleanup_error)
        durable_json(self.directory/"CASE.json", plain(self.evidence))
        if self.temporary is not None:
            self.temporary.cleanup()

    def opened(self, fault="none"):
        self.pool = ProcessPool(self.directory/"pool", "integer_reference", max_tasks=1, fault=fault)
        self.owner = ProcessSession(self.pool)
        self.owner.start_workers()
        initial = self.owner.snapshot()
        verdict = self.owner.stage(bias(initial.active.parameters, F(1,1024)), expected=initial)
        self.assertTrue(verdict.accepted)
        before = self.owner.snapshot()
        self.evidence.update(initial=initial, staged=before, histories_before=self.owner.histories())
        return before

    def advance(self, token):
        return self.owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8,
                                  parameter_age=0, expected=token)

    def retained_poison(self, before, history):
        after = self.owner.snapshot()
        self.assertEqual(after, replace(before, poisoned=True))
        self.assertIs(after.active, before.active)
        self.assertIs(after.staged, before.staged)
        self.assertIs(after.state, before.state)
        self.assertEqual(self.owner.histories(), history)
        self.assertIsNone(self.owner.cleanup_error)
        tasks = self.pool.tasks
        with self.assertRaisesRegex(RuntimeError, "hybrid_owner_poisoned"):
            self.advance(after)
        with self.assertRaisesRegex(RuntimeError, "hybrid_owner_poisoned"):
            self.owner.stage(before.active.parameters, expected=after)
        self.assertEqual(self.pool.tasks, tasks)
        self.evidence.update(publications=after.transition, poison_only=True, retry_rejected=True)

    def test_execution_identity_and_active_anchored_candidates_without_work(self):
        self.owner = ProcessSession()
        old = HybridContract("atomic_batch")
        self.assertEqual(asdict(self.owner.contract), asdict(old))
        self.assertNotEqual(self.owner.contract.identity, old.identity)
        self.assertEqual(self.owner.contract.execution_record["reference_contract_identity"], old.identity)
        initial = self.owner.snapshot()
        history = self.owner.histories()
        first = self.owner.stage(bias(initial.active.parameters, F(3,2048)), expected=initial)
        pending = self.owner.snapshot()
        second = self.owner.stage(bias(initial.active.parameters, F(3,1024)), expected=pending)
        self.assertTrue(first.accepted)
        self.assertFalse(second.accepted)
        self.assertEqual(second.reason, "aggregate_functional_drift")
        self.assertIs(self.owner.snapshot(), pending)
        self.assertEqual(self.owner.histories(), history)
        self.assertEqual(first.source_identity, second.source_identity)
        self.assertNotEqual(first.candidate_identity, second.candidate_identity)
        with self.assertRaisesRegex(ValueError, "registered_process_batch_only"):
            ParallelContract("serial")
        self.evidence.update(contract=self.owner.contract.execution_record, first=first, second=second)

    def test_real_batch_lock_competition_has_one_publication(self):
        self.evidence["initial_reference_work_target"] = 2
        before = self.opened()
        history = self.owner.histories()
        requests, expected = first_batch()
        attempts = {name: Event() for name in ("conflict_stage","conflict_advance")}
        self.owner._lock = ObservedLock(attempts)
        ready, release = Event(), Event()
        results, errors, done = {}, {}, {name: Event() for name in ("primary", *attempts)}
        original = self.pool.batch

        def barrier():
            ready.set()
            if not release.wait(1.5):
                raise RuntimeError("development_dispatch_barrier_timeout")

        def wrapped(payloads, **kwargs):
            for actual, recorded in zip(payloads, requests):
                self.assertEqual(list(actual["state"]), recorded["state"])
                self.assertEqual(list(actual["coefficients"]), recorded["coefficients"])
            return original(payloads, before_dispatch=barrier, **kwargs)

        def run(name, function):
            try:
                results[name] = function()
            except BaseException as error:
                errors[name] = error
            finally:
                done[name].set()

        threads = [Thread(name="primary", target=run,
                          args=("primary", lambda: self.advance(before)))]
        with patch.object(self.pool, "batch", side_effect=wrapped) as observed:
            threads[0].start()
            try:
                self.assertTrue(ready.wait(2), "both real processes reached readiness")
                threads.extend((Thread(name="conflict_stage", target=run, args=("conflict_stage",
                    lambda: self.owner.stage(before.active.parameters, expected=before))),
                    Thread(name="conflict_advance", target=run, args=("conflict_advance",
                    lambda: self.advance(before)))))
                for thread in threads[1:]:
                    thread.start()
                for event in attempts.values():
                    self.assertTrue(event.wait(0.5), "real conflicting acquisition was attempted")
                self.assertTrue(self.owner._lock.lock.locked())
                self.assertTrue(all(not done[name].is_set() for name in attempts))
                self.assertIs(self.owner._live.snapshot, before)
                self.assertEqual(self.pool.tasks, 0)
                self.assertEqual([slot.sealed for slot in self.pool.slots], [0,0])
            finally:
                release.set()
                for thread in threads:
                    thread.join(3)
            self.assertTrue(all(not thread.is_alive() for thread in threads))
            self.assertEqual(observed.call_count, 1)
        self.assertEqual(set(results), {"primary"})
        self.assertEqual(set(errors), set(attempts))
        self.assertTrue(all(isinstance(error, ValueError) and
            str(error) == "stale_or_foreign_hybrid_snapshot" for error in errors.values()))
        transition = results["primary"]
        self.assertEqual(tuple(block.result for block in transition.blocks), expected)
        self.assertEqual(transition.prestate, before.state)
        self.assertEqual(transition.value_state, before.state)
        self.assertEqual(transition.feature_state, before.state)
        after = self.owner.snapshot()
        self.assertEqual(after.transition, 1)
        self.assertEqual(after.active.generation, 1)
        self.assertIsNone(after.staged)
        self.assertFalse(after.poisoned)
        self.assertEqual(after.state, expected[0]+expected[1]+before.state[4:])
        self.assertEqual(self.pool.tasks, 1)
        report = self.pool.close()
        self.assertFalse(report["cleanup_errors"])
        self.evidence.update(publications=1, actual_conflicting_acquisitions=2,
            errors={name: exception_record(error) for name,error in errors.items()},
            transition=transition, old_history=history, original_first_batch_results=expected,
            barrier_is_development_only=True, no_native_overlap_claim=True)

    def check_fault(self, name, reason):
        self.evidence["initial_reference_work_target"] = 1
        before = self.opened(name)
        history = self.owner.histories()
        with self.assertRaisesRegex(WireError, reason) as caught:
            self.advance(before)
        self.retained_poison(before, history)
        self.assertEqual(self.pool.tasks, 0)
        report = self.pool.final_report
        self.assertFalse(report["cleanup_errors"])
        workers = [item["actual_worker_result"] for item in report["worker_processes"]]
        self.assertEqual([item["reference_pair_evaluations"] for item in workers], [1,0])
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_missing_response_preserves_pending_version_and_state(self):
        self.check_fault("missing", "process_EOF_before_response")

    def test_duplicate_identity_preserves_pending_version_and_state(self):
        self.check_fault("duplicate", "process_envelope_identity")

    def test_timeout_preserves_pending_version_and_state(self):
        self.check_fault("timeout", "process_response_timeout")

    def test_math_postcheck_failure_after_two_returns_still_publishes_nothing(self):
        self.evidence["initial_reference_work_target"] = 2
        before = self.opened()
        history, original = self.owner.histories(), self.pool.batch

        def corrupt(payloads, **kwargs):
            returned = original(payloads, **kwargs)
            self.evidence["genuine_two_slot_results"] = returned
            return ((returned[0][0]+1, returned[0][1]), returned[1])

        with patch.object(self.pool, "batch", side_effect=corrupt):
            with self.assertRaisesRegex(ArithmeticError, "hybrid_native_rounding_budget") as caught:
                self.advance(before)
        self.retained_poison(before, history)
        self.assertEqual(self.pool.tasks, 1)
        self.assertFalse(self.pool.final_report["cleanup_errors"])
        self.evidence.update(expected_refusal=exception_record(caught.exception),
            fault_scope="development host return corruption after actual protocol validation",
            fully_returned_process_batches=1, owner_publications=0)

    def test_publication_deadline_after_pure_recorded_returns_is_guarded(self):
        # This test reuses returned words as data; no process or Cell is executed.
        _, expected = first_batch()
        fake = object.__new__(ProcessPool)
        self.owner = ProcessSession(fake)
        initial = self.owner.snapshot()
        self.owner.stage(bias(initial.active.parameters, F(1,1024)), expected=initial)
        before, history = self.owner.snapshot(), self.owner.histories()
        fake.owner, fake.contract, fake.closed = before.owner_label, self.owner.contract.identity, False
        clock, aborts = [100], []

        def returned(payloads, *, deadline):
            self.assertEqual(len(payloads), 2)
            clock[0] = deadline
            return expected

        def aborted():
            fake.closed = True
            aborts.append("aborted_after_expired_publication_guard")

        fake.batch, fake.abort = returned, aborted
        with patch("tools.hcsn.direct_stem_20261227.hia_renewal.process_owner.time.monotonic_ns",
                   side_effect=lambda: clock[0]):
            with self.assertRaisesRegex(WireError, "process_owner_publication_timeout") as caught:
                self.advance(before)
        self.assertEqual(self.owner.snapshot(), replace(before, poisoned=True))
        self.assertEqual(self.owner.histories(), history)
        self.assertEqual(len(aborts), 1)
        with self.assertRaisesRegex(RuntimeError, "hybrid_owner_poisoned"):
            self.advance(self.owner.snapshot())
        self.evidence.update(expected_refusal=exception_record(caught.exception),
            pure_recorded_result_fixture=True, owner_publications=0, aborts=aborts)


if __name__ == "__main__":
    unittest.main()
