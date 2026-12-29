"""Substantive contract, history, atomicity and independent-solver regressions."""
from copy import copy
from dataclasses import replace
from fractions import Fraction as F
from queue import Queue
import threading
import unittest
from unittest.mock import patch

from .scalable_circuit import (
    Q, ALPHA, INITIAL_PATTERN, ScalableContract, ScalableCircuitSession,
    admit_routing, checked_contract, checked_version, identity_peers, routing_version,
)
from .scalable_fixed_point import ring_fixed_point
from .native_renewal import exact_integer_step


def transfer(peers, cell, peer, amount=4096):
    rows = [list(row) for row in peers]
    rows[cell][cell] -= amount
    rows[cell][peer] += amount
    return tuple(tuple(row) for row in rows)


class Reference:
    def __init__(self, mode=None):
        self.mode, self.requests, self.returns = mode, [], []

    def step(self, state, coefficients, *, location):
        self.requests.append((state, coefficients, location))
        if self.mode == "fail":
            raise RuntimeError("registered_reference_fault")
        result = exact_integer_step(state, coefficients)
        if self.mode == "half_down":
            db, g, rb, _, _ = coefficients
            numerator = db*state[0]+g*state[1]+rb*Q
            if numerator % Q != Q//2:
                raise AssertionError("exact-half fixture")
            result = (numerator//Q, result[1])
        self.returns.append(result)
        return result


def dense_physical_point(contract, version):
    """Independent integer full-system equations, without the cyclic elimination."""
    size = 2*contract.cells
    rows = [[F(0) for _ in range(size+1)] for _ in range(size)]
    for i in range(contract.cells):
        db, g, rb, da, ra = contract.local(i)
        rows[2*i][2*i] = rows[2*i+1][2*i+1] = F(Q*Q)
        rows[2*i][-1], rows[2*i+1][-1] = F(rb*Q), F(ra*Q)
        for j, weight in enumerate(version.peers[i]):
            rows[2*i][2*j] -= db*weight
            rows[2*i][2*j+1] -= g*weight
            rows[2*i+1][2*j+1] -= da*weight
    for col in range(size):
        pivot = next(i for i in range(col, size) if rows[i][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [v/divisor for v in rows[col]]
        for i in range(size):
            if i != col:
                factor = rows[i][col]
                rows[i] = [a-factor*b for a, b in zip(rows[i], rows[col])]
    return tuple(row[-1] for row in rows)


class ScaleTests(unittest.TestCase):
    def test_registered_sizes_norm_and_serial_32_refusal(self):
        for count in (4, 8, 16, 32):
            for scheduler in ("serial", "atomic_batch"):
                contract = ScalableContract(count, scheduler)
                source = routing_version(contract, identity_peers(count))
                peers = source.peers
                for i in range(count):
                    peers = transfer(peers, i, (i+1) % count)
                candidate = routing_version(contract, peers, source)
                verdict = admit_routing(contract, source, candidate)
                self.assertEqual(verdict.accepted, scheduler == "atomic_batch" or count < 32)
                self.assertEqual(verdict.alpha, ALPHA)
                self.assertGreater(verdict.minimum_physical_margin, 0)
                self.assertEqual(verdict.nu_pair, max(verdict.per_cell_drift))
                self.assertEqual(contract.nu_max, F(262143, 67108864)/(contract.H+2))
                if scheduler == "atomic_batch" and count == 32:
                    self.assertGreater(sum(verdict.per_cell_drift), verdict.nu_max)

    def test_exact_global_drift_matches_factorized_admission(self):
        contract = ScalableContract(8, "atomic_batch")
        source = routing_version(contract, identity_peers(8))
        peers = transfer(transfer(source.peers, 0, 3), 5, 7, 2048)
        candidate = routing_version(contract, peers, source)
        supports = []
        for i in range(8):
            db, g, _, da, _ = contract.local(i)
            for row in ((db, g), (0, da)):
                difference = [F(word*(candidate.peers[i][j]-source.peers[i][j]), Q*Q)
                              for j in range(8) for word in row]
                supports.append(sum(map(abs, difference), F(0))/2)
        self.assertEqual(admit_routing(contract, source, candidate).nu_pair, max(supports))

    def test_registered_same_row_aggregate_probes(self):
        for count, words in ((4, 8192), (8, 8192), (16, 4096), (32, 2048)):
            owner = ScalableCircuitSession((Reference(),), count, "serial")
            first = transfer(owner.snapshot().active.peers, 0, 1, words)
            self.assertTrue(owner.stage(first, expected=owner.snapshot()).accepted)
            before = owner.snapshot()
            both = transfer(first, 0, 2, words)
            pair = routing_version(owner.contract, both, before.staged)
            self.assertTrue(admit_routing(owner.contract, before.staged, pair).accepted)
            rejected = owner.stage(both, expected=before)
            self.assertEqual(rejected.rejection_codes, ("drift_budget_exceeded",))
            self.assertEqual(owner.snapshot(), before)

    def test_strict_types_contract_lineage_and_frozen_rows(self):
        with self.assertRaises(ValueError):
            ScalableContract(True, "serial")
        contract = ScalableContract(4, "serial")
        corrupted = copy(contract)
        object.__setattr__(corrupted, "batch_size", True)
        with self.assertRaisesRegex(ValueError, "contract_field_types"):
            checked_contract(corrupted)
        source = routing_version(contract, identity_peers(4))
        candidate = routing_version(contract, transfer(source.peers, 0, 1), source)
        with self.assertRaises(ValueError):
            checked_version(contract, replace(candidate, generation=True))
        self.assertIn("parent_identity_mismatch",
                      admit_routing(contract, source, replace(candidate, parent_identity="0"*64)).rejection_codes)
        owner = ScalableCircuitSession((Reference(),), 4, "serial")
        before = owner.snapshot()
        for bad in (((Q-1, True, 0, 0),)+identity_peers(4)[1:],
                    ((Q-Q//20-1, Q//20+1, 0, 0),)+identity_peers(4)[1:],
                    ((Q-1, 0, 0, 0),)+identity_peers(4)[1:],
                    iter(identity_peers(4))):
            with self.assertRaises(ValueError):
                owner.stage(bad, expected=before)
            self.assertEqual(owner.snapshot(), before)
        mutable = [list(row) for row in candidate.peers]
        self.assertTrue(owner.stage(mutable, expected=before).accepted)
        frozen = owner.snapshot()
        mutable[0][0] = 0
        self.assertEqual(owner.snapshot(), frozen)
        self.assertNotEqual(frozen.staged.peers[0][0], 0)

    def test_atomic_batch_old_histories_and_topology_clocks(self):
        workers = (Reference(), Reference())
        owner = ScalableCircuitSession(workers, 8, "atomic_batch")
        initial = owner.snapshot()
        states, maps = [initial.state], []
        for k in range(12):
            peers = owner.snapshot().active.peers
            cells = tuple(range(2*(k % 4), 2*(k % 4)+2))
            for cell in cells:
                peers = transfer(peers, cell, (cell+1) % 8)
            self.assertTrue(owner.stage(peers, expected=owner.snapshot()).accepted)
            ages = tuple(min(k, (k+r) % 3) for r in range(16))
            age = min(k, (2*k+1) % 3)
            step = owner.advance(state_ages=ages, parameter_age=age, expected=owner.snapshot())
            maps.append(step.logical)
            self.assertEqual(step.executed, maps[k-age])
            self.assertEqual(step.updated_cells, cells)
            self.assertEqual(step.read_state, tuple(states[k-ages[r]][r] for r in range(16)))
            for r in range(16):
                if r//2 not in cells:
                    self.assertEqual(step.next_state[r], step.prestate[r])
            self.assertTrue(all(abs(e) <= F(7, 8*Q) for b in step.blocks for e in b.physical_errors))
            states.append(step.next_state)
        self.assertEqual([len(w.requests) for w in workers], [12, 12])
        before = owner.snapshot()
        for invoke in (
            lambda: owner.stage(identity_peers(8), expected=initial),
            lambda: owner.advance(state_ages=(3,)+(0,)*15, parameter_age=0, expected=before),
            lambda: owner.advance(state_ages=(0,)*16, parameter_age=3, expected=before),
        ):
            with self.assertRaises(ValueError):
                invoke()
            self.assertEqual(owner.snapshot(), before)
        self.assertEqual([len(w.requests) for w in workers], [12, 12])

    def test_later_block_reads_prebatch_state_of_earlier_block(self):
        workers = (Reference(), Reference())
        owner = ScalableCircuitSession(workers, 8, "atomic_batch")
        owner.stage(transfer(identity_peers(8), 1, 0), expected=owner.snapshot())
        before = owner.snapshot()
        step = owner.advance(state_ages=(0,)*16, parameter_age=0, expected=before)
        row = step.executed.peers[1]
        expected = tuple((sum(row[j]*before.state[2*j+r] for j in range(8))+Q//2)//Q
                         for r in range(2))
        self.assertEqual(workers[1].requests[0][0], expected)
        self.assertNotEqual(step.blocks[0].result, before.state[:2])

    def test_rejected_serial32_edit_advances_clock_without_advancing_generation(self):
        backend = Reference()
        owner = ScalableCircuitSession((backend,), 32, "serial")
        source = owner.snapshot().active
        self.assertFalse(owner.stage(transfer(source.peers, 0, 1), expected=owner.snapshot()).accepted)
        for k in range(5):
            step = owner.advance(state_ages=(min(k, 2),)*64, parameter_age=min(k, 2),
                                 expected=owner.snapshot())
            self.assertEqual(step.executed, source)
        self.assertEqual(owner.snapshot().transition, 5)
        self.assertEqual(owner.snapshot().active.generation, 0)
        self.assertEqual(len(backend.requests), 5)

    def test_partial_batch_failure_keeps_all_state_and_pending_endpoint(self):
        workers = (Reference(), Reference(), Reference("fail"), Reference())
        owner = ScalableCircuitSession(workers, 16, "atomic_batch")
        owner.stage(transfer(identity_peers(16), 0, 1), expected=owner.snapshot())
        before = owner.snapshot()
        with self.assertRaisesRegex(RuntimeError, "registered_reference_fault"):
            owner.advance(state_ages=(0,)*32, parameter_age=0, expected=before)
        after = owner.snapshot()
        self.assertTrue(after.poisoned)
        self.assertEqual((after.transition, after.state, after.active, after.staged),
                         (before.transition, before.state, before.active, before.staged))
        self.assertEqual([len(w.requests) for w in workers], [1, 1, 1, 0])
        self.assertEqual([len(w.returns) for w in workers], [1, 1, 0, 0])
        with self.assertRaisesRegex(RuntimeError, "scalable_owner_poisoned"):
            owner.advance(state_ages=(0,)*32, parameter_age=0, expected=after)

    def test_mixer_and_native_half_down_poison_before_any_publication(self):
        workers = (Reference(), Reference())
        owner = ScalableCircuitSession(workers, 8, "atomic_batch", (0, 0, 2048, 0)+(0,)*12)
        owner.stage(transfer(identity_peers(8), 0, 1), expected=owner.snapshot())
        before = owner.snapshot()
        with patch(__package__+".scalable_circuit.mix_q24",
                   side_effect=lambda w, x: sum(a*b for a, b in zip(w, x))//Q):
            with self.assertRaisesRegex(ArithmeticError, "mixer_rounding_rule"):
                owner.advance(state_ages=(0,)*16, parameter_age=0, expected=before)
        self.assertTrue(owner.snapshot().poisoned)
        self.assertEqual(owner.snapshot().state, before.state)
        self.assertEqual([len(w.requests) for w in workers], [0, 0])
        contract = ScalableContract(8, "atomic_batch")
        db = contract.local(0)[0]
        initial = (Q//(2*(db & -db)), 0)+tuple(INITIAL_PATTERN[r % 8] for r in range(2, 16))
        workers = (Reference("half_down"), Reference())
        owner = ScalableCircuitSession(workers, 8, "atomic_batch", initial)
        owner.stage(transfer(identity_peers(8), 5, 6), expected=owner.snapshot())
        before = owner.snapshot()
        with self.assertRaisesRegex(ArithmeticError, "backend_rounding_rule"):
            owner.advance(state_ages=(0,)*16, parameter_age=0, expected=before)
        self.assertTrue(owner.snapshot().poisoned)
        self.assertEqual(owner.snapshot().state, before.state)
        self.assertEqual(owner.snapshot().staged, before.staged)

    def test_actual_threads_cannot_enter_during_multi_block_batch(self):
        entered, release = threading.Event(), threading.Event()
        blocked, outcomes = Queue(), Queue()

        class ObservedLock:
            def __init__(self):
                self.real = threading.Lock()

            def __enter__(self):
                if not self.real.acquire(blocking=False):
                    blocked.put(threading.current_thread().name)
                    self.real.acquire()
                return self

            def __exit__(self, *_):
                self.real.release()

        class PausedReference(Reference):
            def step(self, state, coefficients, *, location):
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("bounded_test_release")
                return super().step(state, coefficients, location=location)

        workers = (PausedReference(), Reference())
        owner = ScalableCircuitSession(workers, 8, "atomic_batch")
        owner.stage(transfer(identity_peers(8), 1, 0), expected=owner.snapshot())
        before = owner.snapshot()
        owner._lock = ObservedLock()

        def invoke(label, action):
            try:
                outcomes.put((label, "returned", action()))
            except BaseException as exc:
                outcomes.put((label, type(exc).__name__, str(exc)))

        actions = (
            ("owner", lambda: owner.advance(state_ages=(0,)*16, parameter_age=0, expected=before)),
            ("stale_stage", lambda: owner.stage(before.active.peers, expected=before)),
            ("stale_advance", lambda: owner.advance(
                state_ages=(0,)*16, parameter_age=0, expected=before)),
        )
        threads = [threading.Thread(target=invoke, args=item, name=item[0]) for item in actions]
        threads[0].start()
        started = threads[:1]
        try:
            self.assertTrue(entered.wait(5))
            for thread in threads[1:]:
                thread.start()
                started.append(thread)
            blocked_names = {blocked.get(timeout=5), blocked.get(timeout=5)}
            self.assertEqual(blocked_names, {"stale_stage", "stale_advance"})
            self.assertTrue(all(thread.is_alive() for thread in started))
        finally:
            release.set()
            for thread in started:
                thread.join(5)
        self.assertTrue(all(not thread.is_alive() for thread in started))
        results = {item[0]: item[1:] for item in (outcomes.get(timeout=5) for _ in range(3))}
        self.assertEqual(results["owner"][0], "returned")
        for label in ("stale_stage", "stale_advance"):
            self.assertEqual(results[label], ("ValueError", "stale_scalable_snapshot"))
        self.assertEqual([len(worker.requests) for worker in workers], [1, 1])
        self.assertEqual(owner.snapshot().transition, 1)
        self.assertEqual(owner.snapshot().active.generation, 1)
        print("SCALABLE_THREAD_EVENTS", dict(blocked=sorted(blocked_names),
              stale_refusals=2, reference_calls_by_worker=[1, 1], publications=1))

    def test_exact_ring_solver_against_independent_full_system(self):
        for count in (4, 8):
            contract = ScalableContract(count, "atomic_batch")
            peers = identity_peers(count)
            for i in range(count):
                peers = transfer(peers, i, (i+1) % count, (i % 3+1)*4096)
            version = routing_version(contract, peers)
            self.assertEqual(ring_fixed_point(contract, version), dense_physical_point(contract, version))
        contract = ScalableContract(4, "serial")
        nonring = routing_version(contract, transfer(identity_peers(4), 0, 2))
        with self.assertRaisesRegex(ValueError, "requires_registered_ring"):
            ring_fixed_point(contract, nonring)


if __name__ == "__main__":
    unittest.main()
