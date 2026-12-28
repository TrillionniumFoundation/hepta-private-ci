"""Focused owner regressions; every backend is an explicit integer reference."""
from dataclasses import asdict, replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
from threading import Event, Lock, Thread, current_thread
import unittest

from .native_renewal import Q, exact_integer_step, exception_record
from .state_router_oracle import probability as independent_probability
from .state_router_session import HybridSession, _pairs


class ReferenceWorker:
    def __init__(self, before=None, after=None):
        self.before, self.after = before, after
        self.calls, self.integer_evaluations = [], 0

    def step(self, state, coefficients, *, location):
        record = dict(state=state, coefficients=coefficients, location=location)
        self.calls.append(record)
        try:
            if self.before is not None:
                self.before(state, coefficients, location)
            result = exact_integer_step(state, coefficients)
            self.integer_evaluations += 1
            record["reference_result"] = result
            if self.after is not None:
                result = self.after(state, coefficients, result)
            record["returned"] = result
            return result
        except BaseException as error:
            record["raised"] = exception_record(error)
            raise


def bias(parameters, amount):
    row = parameters.rows[0]
    return replace(parameters, rows=(replace(row, biases=(amount, F(0))),)+parameters.rows[1:])


def step(owner, value=None, feature=None, age=0):
    return owner.advance(value_ages=(0,)*8 if value is None else value,
        feature_ages=(0,)*8 if feature is None else feature,
        parameter_age=age, expected=owner.snapshot())


def plain(value):
    def default(item):
        if type(item) is F:
            return str(item)
        return asdict(item)
    return json.loads(json.dumps(value, default=default, sort_keys=True))


class HybridOwnerTests(unittest.TestCase):
    def setUp(self):
        self.owners = []
        self.evidence = dict(test=self._testMethodName, native_FFI_calls=0,
                             scope="development_integer_reference_fixture")

    def owner(self, scheduler="serial", workers=None, initial=None):
        if workers is None:
            workers = tuple(ReferenceWorker() for _ in range(1 if scheduler == "serial" else 2))
        owner = HybridSession(workers, scheduler, **({} if initial is None else dict(initial=initial)))
        self.owners.append((owner, workers, owner.snapshot(), owner.histories()))
        return owner

    def tearDown(self):
        observations = []
        for owner, workers, initial, histories in self.owners:
            live = owner._live
            observations.append(dict(initial=initial, initial_histories=histories,
                final_observed=live.snapshot, final_states=live.states, final_maps=live.maps,
                workers=[dict(attempts=len(worker.calls), completed_integer_evaluations=worker.integer_evaluations,
                              calls=worker.calls) for worker in workers]))
        self.evidence["owners"] = observations
        destination = os.environ.get("HEPTA_HYBRID_OWNER_CASES")
        if destination:
            path = Path(destination)/self._testMethodName
            path.mkdir(parents=True, exist_ok=False)
            with (path/"CASE.json").open("x") as handle:
                json.dump(plain(self.evidence), handle, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

    def test_active_anchored_aggregate_both_schedulers(self):
        for scheduler, unit in (("serial", F(1, 1024)), ("atomic_batch", F(3, 2048))):
            owner = self.owner(scheduler)
            before = owner.snapshot()
            first = owner.stage(bias(before.active.parameters, unit), expected=before)
            self.assertTrue(first.accepted)
            pending = owner.snapshot()
            second = owner.stage(bias(before.active.parameters, 2*unit), expected=pending)
            self.assertFalse(second.accepted)
            self.assertEqual(second.reason, "aggregate_functional_drift")
            self.assertIs(owner.snapshot(), pending)
            transition = step(owner)
            self.assertEqual(transition.logical, pending.staged)
            self.assertEqual(owner.snapshot().active, pending.staged)
            self.assertEqual(owner.snapshot().active.generation, 1)
            self.assertEqual(owner.snapshot().transition, 1)
            self.evidence[scheduler] = dict(first=first, second=second, pending=pending, transition=transition)

    def test_two_old_vectors_and_complete_old_parameter_version(self):
        owner = self.owner("atomic_batch")
        initial = owner.snapshot()
        owner.stage(bias(initial.active.parameters, F(1, 1024)), expected=initial)
        first = step(owner)
        second = step(owner)
        states = {0:initial.state, 1:first.next_state, 2:second.next_state}
        before = owner.snapshot()
        owner.stage(bias(before.active.parameters, F(0)), expected=before)
        value_ages = tuple(r % 3 for r in range(8))
        feature_ages = tuple((2*r+1) % 3 for r in range(8))
        transition = step(owner, value_ages, feature_ages, 2)
        self.assertEqual(transition.parameter_transition, 0)
        self.assertEqual(transition.executed.identity, first.logical.identity)
        self.assertEqual(transition.executed.parameters.rows[0].biases[0], F(1, 1024))
        self.assertEqual(transition.logical.parameters.rows[0].biases[0], 0)
        self.assertEqual(transition.value_state, tuple(states[2-value_ages[r]][r] for r in range(8)))
        self.assertEqual(transition.feature_state, tuple(states[2-feature_ages[r]][r] for r in range(8)))
        for block in transition.blocks:
            row = transition.executed.parameters.rows[block.cell]
            oracle = independent_probability(row, _pairs(transition.feature_state))
            self.assertEqual(block.probability.word, oracle.word)
        self.assertEqual(tuple(t for t, _ in owner.histories()[0]), (1, 2, 3))
        self.assertEqual(tuple(t for t, _ in owner.histories()[1]), (1, 2))
        self.evidence["transition"] = transition

    def test_stale_foreign_cloned_snapshots_and_invalid_ages_do_no_backend_work(self):
        first, foreign = self.owner(), self.owner()
        initial = first.snapshot()
        for wrong in (foreign.snapshot(), replace(initial)):
            with self.assertRaisesRegex(ValueError, "stale_or_foreign"):
                first.stage(initial.active.parameters, expected=wrong)
        step(first)
        step(first)
        before = first.snapshot()
        workers = self.owners[0][1]
        calls = len(workers[0].calls)
        for value, feature, age in (((3,)*8, (0,)*8, 0), ((0,)*8, (3,)*8, 0),
                                   ((0,)*8, (0,)*8, 3), ((True,)*8, (0,)*8, 0),
                                   ((0,)*8, (0,)*8, True)):
            with self.assertRaises(ValueError):
                first.advance(value_ages=value, feature_ages=feature, parameter_age=age, expected=before)
            self.assertIs(first.snapshot(), before)
        with self.assertRaisesRegex(ValueError, "stale_or_foreign"):
            first.advance(value_ages=(0,)*8, feature_ages=(0,)*8, parameter_age=0, expected=initial)
        self.assertEqual(len(workers[0].calls), calls)

    def test_half_down_at_actual_native_half_lsb_poison_preserves_old_owner(self):
        def half_down(state, coefficients, result):
            self.assertEqual(state[1], Q//2)
            self.assertEqual(coefficients[3] % 2, 1)
            return result[0], result[1]-1
        worker = ReferenceWorker(after=half_down)
        owner = self.owner(workers=(worker,), initial=(Q//2,)*8)
        initial = owner.snapshot()
        owner.stage(bias(initial.active.parameters, F(1, 1024)), expected=initial)
        before, history = owner.snapshot(), owner.histories()
        with self.assertRaisesRegex(ArithmeticError, "half_up_rule") as caught:
            step(owner)
        after = owner.snapshot()
        self.assertEqual(after, replace(before, poisoned=True))
        self.assertEqual(owner.histories(), history)
        self.assertEqual(len(worker.calls), 1)
        with self.assertRaisesRegex(RuntimeError, "poisoned"):
            step(owner)
        self.assertEqual(len(worker.calls), 1)
        self.evidence.update(before_failure=before, before_histories=history,
                             raised=exception_record(caught.exception))

    def test_partial_batch_keeps_first_return_without_any_publication(self):
        def unavailable(*unused):
            raise RuntimeError("fixture_worker_unavailable_before_reference")
        workers = ReferenceWorker(), ReferenceWorker(before=unavailable)
        owner = self.owner("atomic_batch", workers=workers)
        initial = owner.snapshot()
        owner.stage(bias(initial.active.parameters, F(1, 1024)), expected=initial)
        before, history = owner.snapshot(), owner.histories()
        with self.assertRaisesRegex(RuntimeError, "fixture_worker_unavailable") as caught:
            step(owner)
        self.assertEqual(owner.snapshot(), replace(before, poisoned=True))
        self.assertEqual(owner.histories(), history)
        self.assertEqual([worker.integer_evaluations for worker in workers], [1, 0])
        self.assertIn("returned", workers[0].calls[0])
        self.assertIn("raised", workers[1].calls[0])
        with self.assertRaisesRegex(RuntimeError, "poisoned"):
            owner.stage(before.active.parameters, expected=owner.snapshot())
        self.evidence.update(before_failure=before, before_histories=history,
                             raised=exception_record(caught.exception))

    def test_real_contention_cannot_cross_the_owner_lock(self):
        entered, release = Event(), Event()
        attempted = {"stale-stage":Event(), "stale-advance":Event()}
        finished = {name:Event() for name in attempted}
        outcomes = {}
        def paused(*unused):
            entered.set()
            if not release.wait(5):
                raise TimeoutError("bounded fixture release")
        worker = ReferenceWorker(before=paused)
        owner = self.owner(workers=(worker,))
        before = owner.snapshot()
        class AnnouncedLock:
            def __init__(self):
                self.lock = Lock()
            def __enter__(self):
                name = current_thread().name
                if name in attempted:
                    attempted[name].set()
                self.lock.acquire()
                return self
            def __exit__(self, *unused):
                self.lock.release()
        owner._lock = AnnouncedLock()
        def primary():
            try:
                outcomes["primary"] = owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8,
                                                     parameter_age=0, expected=before)
            except BaseException as error:
                outcomes["primary_error"] = exception_record(error)
        def contender(name):
            try:
                if name == "stale-stage":
                    owner.stage(bias(before.active.parameters, F(1, 1024)), expected=before)
                else:
                    owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8, parameter_age=0, expected=before)
                outcomes[name] = "unexpected_success"
            except BaseException as error:
                outcomes[name] = exception_record(error)
            finally:
                finished[name].set()
        threads = [Thread(target=primary, daemon=True)]
        threads += [Thread(target=contender, args=(name,), name=name, daemon=True) for name in attempted]
        try:
            threads[0].start()
            self.assertTrue(entered.wait(5))
            for thread in threads[1:]:
                thread.start()
            self.assertTrue(all(event.wait(5) for event in attempted.values()))
            self.assertFalse(any(event.is_set() for event in finished.values()))
            self.assertIs(owner._live.snapshot, before)
        finally:
            release.set()
            for thread in threads:
                if thread.ident is not None:
                    thread.join(5)
            self.evidence["thread_outcomes"] = outcomes
            self.evidence["threads_alive"] = [thread.is_alive() for thread in threads]
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertNotIn("primary_error", outcomes)
        for name in attempted:
            self.assertEqual(outcomes[name]["type"], "ValueError")
            self.assertIn("stale_or_foreign", outcomes[name]["message"])
        self.assertEqual(len(worker.calls), 1)
        self.assertEqual(owner.snapshot().transition, 1)


if __name__ == "__main__":
    unittest.main()
