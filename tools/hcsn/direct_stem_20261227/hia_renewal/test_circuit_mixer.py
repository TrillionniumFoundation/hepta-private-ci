"""Real prepared-operator, clock and failure regressions for the finite circuit."""
from dataclasses import FrozenInstanceError
from fractions import Fraction as F
import unittest
import json
import threading
from queue import Queue
from unittest.mock import patch

from research.cell_federation.circuit_admission.affine_admission import admit_affine_edit
from .circuit_mixer import (
    Q, INITIAL_STATE, CircuitEditSession, circuit_contract, circuit_version,
    edit_peer, identity_peers, mix_q24, peer_matrix,
)
from .native_renewal import exact_integer_step


class RecordingReference:
    def __init__(self, mode=None):
        self.mode, self.requests = mode, []

    def step(self, state, coefficients, *, location):
        self.requests.append((state, coefficients, location))
        if self.mode == "exception":
            raise RuntimeError("injected_reference_failure")
        result = exact_integer_step(state, coefficients)
        if self.mode == "domain":
            return Q+1, result[1]
        if self.mode == "rounding":
            return result[0]+2, result[1]
        if self.mode == "half_down":
            db, g, rb, _, _ = coefficients
            numerator = db*state[0]+g*state[1]+rb*Q
            if numerator % Q != Q//2:
                raise AssertionError("half-down fixture lacks an exact tie")
            return numerator//Q, result[1]
        return result


class CircuitTests(unittest.TestCase):
    def test_real_global_mapping_gain_domain_and_exact_budget(self):
        weights = identity_peers()
        for i in range(4):
            weights = edit_peer(weights, i, (i+1) % 4)
        initial = circuit_version(identity_peers())
        candidate = circuit_version(weights, parent=initial)
        contract = circuit_contract()
        verdict = admit_affine_edit(contract, initial.affine, candidate.affine)
        self.assertTrue(verdict.accepted, verdict.rejection_codes)
        self.assertEqual(verdict.alpha, F(69, 80))
        self.assertEqual(verdict.nu_max, F(2643267, 13421772800))
        self.assertLess(F(3, 16384), verdict.nu_max)
        self.assertTrue(all(row.physical_error_margin > 0 for row in verdict.invariance_rows))
        self.assertEqual(len({cell.coefficients for cell in candidate.cells}), 4)
        for state in ((0,)*8, (Q,)*8, INITIAL_STATE, tuple(range(1, 9))):
            for i, cell in enumerate(candidate.cells):
                b, a = (F(sum(weights[i][j]*state[2*j+r] for j in range(4)), Q*Q)
                        for r in range(2))
                db, g, rb, da, ra = (F(x, Q) for x in cell.coefficients)
                physical = (db*b+g*a+rb, da*a+ra)
                for r in range(2):
                    centered = candidate.affine.bias[2*i+r]+F(1, 2)+sum(
                        (candidate.affine.matrix[2*i+r][s]*(F(state[s], Q)-F(1, 2))
                         for s in range(8)), F(0))
                    self.assertEqual(centered, physical[r])

    def test_aggregate_two_peer_edit_retains_first_pending_endpoint(self):
        owner = CircuitEditSession(RecordingReference())
        original = owner.snapshot()
        first = edit_peer(original.active.peers, 0, 1)
        self.assertTrue(owner.stage(first, expected=original).accepted)
        pending = owner.snapshot()
        both = edit_peer(first, 0, 2)
        sequential = circuit_version(both, parent=pending.staged)
        self.assertTrue(admit_affine_edit(owner.contract, pending.staged.affine,
                                         sequential.affine).accepted)
        rejected = owner.stage(both, expected=pending)
        self.assertEqual(rejected.rejection_codes, ("drift_budget_exceeded",))
        self.assertEqual(owner.snapshot(), pending)
        self.assertEqual(pending.active, original.active)

    def test_peer_input_validation_and_deep_freeze(self):
        owner = CircuitEditSession(RecordingReference())
        before = owner.snapshot()
        for bad in (
            ((Q-1, 0, 0, 0),)+identity_peers()[1:],
            ((Q-1, True, 0, 0),)+identity_peers()[1:],
            ((Q-Q//20-1, Q//20+1, 0, 0),)+identity_peers()[1:],
        ):
            with self.assertRaises(ValueError):
                owner.stage(bad, expected=before)
            self.assertEqual(owner.snapshot(), before)
        mutable = [list(row) for row in edit_peer(identity_peers(), 0, 1)]
        self.assertTrue(owner.stage(mutable, expected=before).accepted)
        pending = owner.snapshot()
        mutable[0][0] = 0
        self.assertNotEqual(pending.staged.peers[0][0], 0)
        with self.assertRaises(FrozenInstanceError):
            pending.staged.peers = identity_peers()
        with self.assertRaises(ValueError):
            peer_matrix(iter(identity_peers()))

    def test_mixer_exact_half_up(self):
        self.assertEqual(mix_q24((Q-4096, 4096, 0, 0), (0, 2048, 0, 0)), 1)
        self.assertEqual(mix_q24((Q-4096, 4096, 0, 0), (Q, Q, Q, Q)), Q)

    def test_round_robin_actual_old_states_and_old_topologies(self):
        backend = RecordingReference()
        owner = CircuitEditSession(backend)
        initial = owner.snapshot()
        states, versions, witnesses = [INITIAL_STATE], [], [0]*4
        for k in range(12):
            before = owner.snapshot()
            weights = edit_peer(before.active.peers, k % 4, (k+1) % 4)
            self.assertTrue(owner.stage(weights, expected=before).accepted)
            ages = tuple(min(k, (k+r) % 3) for r in range(8))
            age = min(k, (2*k+1) % 3)
            step = owner.advance(state_ages=ages, parameter_age=age, expected=owner.snapshot())
            versions.append(step.logical)
            self.assertEqual(step.executed, versions[k-age])
            self.assertEqual(step.read_state, tuple(states[k-ages[r]][r] for r in range(8)))
            self.assertEqual(step.cell, k % 4)
            for r in range(8):
                if r//2 != step.cell:
                    self.assertEqual(step.next_state[r], states[-1][r])
            self.assertEqual(backend.requests[-1][:2],
                             (step.mixed_state, step.executed.cells[step.cell].coefficients))
            self.assertTrue(all(abs(e) <= F(7, 8*Q) for e in step.physical_errors))
            own = step.read_state[2*step.cell:2*step.cell+2]
            counterfactual = exact_integer_step(own, step.executed.cells[step.cell].coefficients)
            witnesses[step.cell] += counterfactual != step.next_state[2*step.cell:2*step.cell+2]
            states.append(step.next_state)
        self.assertTrue(all(witnesses))
        for name, invoke in (
            ("snapshot", lambda: owner.stage(identity_peers(), expected=initial)),
            ("state", lambda: owner.advance(state_ages=(3,)+(0,)*7, parameter_age=0,
                                            expected=owner.snapshot())),
            ("parameter", lambda: owner.advance(state_ages=(0,)*8, parameter_age=3,
                                                expected=owner.snapshot())),
        ):
            with self.subTest(name=name):
                before, calls = owner.snapshot(), len(backend.requests)
                with self.assertRaises(ValueError):
                    invoke()
                self.assertEqual(owner.snapshot(), before)
                self.assertEqual(len(backend.requests), calls)

    def test_backend_faults_poison_without_publishing_state_or_generation(self):
        for mode in ("exception", "domain", "rounding", "half_down"):
            with self.subTest(mode=mode):
                db = circuit_version(identity_peers()).cells[0].coefficients[0]
                initial = (Q//(2*(db & -db)), 0)+INITIAL_STATE[2:]
                backend = RecordingReference(mode)
                owner = CircuitEditSession(backend, initial)
                owner.stage(edit_peer(identity_peers(), 3, 0), expected=owner.snapshot())
                before = owner.snapshot()
                with self.assertRaises((RuntimeError, ArithmeticError)):
                    owner.advance(state_ages=(0,)*8, parameter_age=0, expected=before)
                after = owner.snapshot()
                self.assertTrue(after.poisoned)
                self.assertEqual((after.transition, after.active, after.staged, after.state),
                                 (before.transition, before.active, before.staged, before.state))
                with self.assertRaisesRegex(RuntimeError, "circuit_poisoned"):
                    owner.advance(state_ages=(0,)*8, parameter_age=0, expected=after)
                self.assertEqual(len(backend.requests), 1)

    def test_real_thread_contention_serializes_stale_stage_and_advance(self):
        entered, release = threading.Event(), threading.Event()
        outcomes, trace = Queue(), Queue()
        finished = {name: threading.Event() for name in ("current", "stale-stage", "stale-advance")}

        class ObservedLock:
            def __init__(self):
                self.inner = threading.Lock()
                self.blocked = {name: threading.Event() for name in ("stale-stage", "stale-advance")}

            def __enter__(self):
                if not self.inner.acquire(blocking=False):
                    name = threading.current_thread().name
                    trace.put(dict(event="actual_lock_contention", thread=name))
                    if name in self.blocked:
                        self.blocked[name].set()
                    if not self.inner.acquire(timeout=5):
                        raise TimeoutError("bounded_owner_lock_wait")
                return self

            def __exit__(self, *unused):
                self.inner.release()

        class PausedReference(RecordingReference):
            def step(self, state, coefficients, *, location):
                trace.put(dict(event="backend_entered", state=state, coefficients=coefficients,
                               location=location))
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("bounded_backend_pause")
                trace.put(dict(event="backend_released"))
                return super().step(state, coefficients, location=location)

        backend = PausedReference()
        owner = CircuitEditSession(backend)
        owner.stage(edit_peer(identity_peers(), 0, 1), expected=owner.snapshot())
        before = owner.snapshot()
        observed_lock = ObservedLock()
        owner._lock = observed_lock  # Instrument the actual mutex, without replacing its exclusion.

        def run(name, invoke):
            try:
                outcomes.put((name, invoke()))
            except BaseException as error:
                outcomes.put((name, error))
            finally:
                trace.put(dict(event="request_finished", thread=name))
                finished[name].set()

        operations = {
            "current": lambda: owner.advance(state_ages=(0,)*8, parameter_age=0, expected=before),
            "stale-stage": lambda: owner.stage(edit_peer(identity_peers(), 1, 2), expected=before),
            "stale-advance": lambda: owner.advance(state_ages=(0,)*8, parameter_age=0, expected=before),
        }
        threads = {name: threading.Thread(target=run, args=(name, invoke), name=name)
                   for name, invoke in operations.items()}
        started = []
        try:
            threads["current"].start()
            started.append(threads["current"])
            self.assertTrue(entered.wait(5))
            for name in ("stale-stage", "stale-advance"):
                threads[name].start()
                started.append(threads[name])
            for name in ("stale-stage", "stale-advance"):
                self.assertTrue(observed_lock.blocked[name].wait(5))
                self.assertFalse(finished[name].is_set())
        finally:
            release.set()
            for thread in started:
                thread.join(timeout=5)
        self.assertTrue(all(not thread.is_alive() for thread in started))
        observed = dict(outcomes.get_nowait() for _ in range(3))
        self.assertEqual(observed["current"].index, 0)
        for name in ("stale-stage", "stale-advance"):
            self.assertIsInstance(observed[name], ValueError)
            self.assertEqual(str(observed[name]), "stale_circuit_snapshot")
        after = owner.snapshot()
        self.assertEqual(len(backend.requests), 1)
        self.assertEqual(after.transition, 1)
        self.assertEqual(after.active.affine.generation, 1)
        self.assertIsNone(after.staged)
        self.assertEqual(after.state, observed["current"].next_state)
        self.assertFalse(after.poisoned)
        events = []
        while not trace.empty():
            events.append(trace.get_nowait())
        print(json.dumps(dict(case="actual_thread_owner_contention", wait_timeout_seconds=5,
                              backend_step_requests=len(backend.requests), before_state=before.state,
                              after_state=after.state, before_clock=before.transition,
                              after_clock=after.transition, events=events), sort_keys=True))

    def test_mixer_half_down_fault_is_rejected_before_backend(self):
        backend = RecordingReference()
        owner = CircuitEditSession(backend, (0, 0, 2048, 0, 0, 0, 0, 0))
        owner.stage(edit_peer(identity_peers(), 0, 1), expected=owner.snapshot())
        before = owner.snapshot()
        with patch(__package__+".circuit_mixer.mix_q24",
                   side_effect=lambda w, x: sum(a*b for a, b in zip(w, x))//Q):
            with self.assertRaisesRegex(ArithmeticError, "mixer_rounding_rule"):
                owner.advance(state_ages=(0,)*8, parameter_age=0, expected=before)
        after = owner.snapshot()
        self.assertTrue(after.poisoned)
        self.assertEqual((after.transition, after.active, after.staged, after.state),
                         (before.transition, before.active, before.staged, before.state))
        self.assertFalse(backend.requests)


if __name__ == "__main__":
    unittest.main()
