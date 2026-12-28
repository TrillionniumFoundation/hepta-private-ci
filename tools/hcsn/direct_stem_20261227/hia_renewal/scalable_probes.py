"""Reference-only failures and aggregate-edit counterexamples, outside main traces."""
from dataclasses import replace
from unittest.mock import patch

from . import scalable_circuit
from .native_renewal import Q, exception_record, require
from .qualify_edit_admission import IntegerReference
from .scalable_circuit import (
    ScalableContract, ScalableCircuitSession, admit_routing, checked_version,
    identity_peers, routing_version,
)
from .scalable_evidence import FactorEvidence, MeasuredWorker, worker_costs


def transfer(peers, cell, peer, words=4096):
    rows = [list(row) for row in peers]
    rows[cell][cell] -= words
    rows[cell][peer] += words
    return tuple(tuple(row) for row in rows)


def reference_probes(log, count, scheduler):
    contract = ScalableContract(count, scheduler)
    workers = tuple(MeasuredWorker(IntegerReference(), i, log, "reference_probe") for i in range(contract.batch_size))
    owner = ScalableCircuitSession(workers, count, scheduler)
    book = FactorEvidence(log, owner.contract, "reference_probe")
    initial = owner.snapshot()
    words = {4: 8192, 8: 8192, 16: 4096, 32: 2048}[contract.H]
    first = transfer(initial.active.peers, 0, 1, words)
    log.append("reference_aggregate_request", dict(before=book.snapshot(initial), words=words,
                                                 first_endpoint=first))
    verdict = owner.stage(first, expected=initial)
    before = owner.snapshot()
    log.append("reference_aggregate_first_result", dict(verdict=verdict, after=book.snapshot(before)))
    require(verdict.accepted, "registered first aggregate-probe increment refused")
    both = transfer(first, 0, 2, words)
    pair = routing_version(contract, both, before.staged)
    pair_verdict = admit_routing(contract, before.staged, pair)
    log.append("reference_sequential_pair", dict(candidate=book.version(pair), verdict=pair_verdict))
    require(pair_verdict.accepted, "registered successive pair must pass")
    log.append("reference_aggregate_request", dict(before=book.snapshot(before), endpoint=both))
    rejected = owner.stage(both, expected=before)
    log.append("reference_aggregate_result", dict(after=book.snapshot(owner.snapshot()), verdict=rejected))
    require(rejected.rejection_codes == ("drift_budget_exceeded",) and owner.snapshot() == before,
            "aggregate refusal failed to preserve original pending endpoint")
    for k in range(7):
        snapshot = owner.snapshot()
        log.append("reference_guard_setup_request", dict(snapshot=book.snapshot(snapshot), index=k))
        step = owner.advance(state_ages=(min(k, 2),)*(2*count), parameter_age=min(k, 2),
                             expected=snapshot)
        book.transition(step)
    malformed = []
    for name, diagonal, peer in (("row_sum", Q-1, 0), ("boolean_word", Q-1, True),
                                 ("negative_word", Q+1, -1), ("out_of_range", -1, Q+1),
                                 ("peer_cap", Q-Q//20-1, Q//20+1)):
        row = (diagonal, peer)+(0,)*(count-2)
        malformed.append((name, (row,)+identity_peers(count)[1:]))
    actions = [(name, lambda rows=rows: owner.stage(rows, expected=owner.snapshot()))
               for name, rows in malformed]
    wrong = replace(owner.snapshot().active, contract_identity="0"*64)
    actions += [
        ("coordinate_contract", lambda: checked_version(owner.contract, wrong)),
        ("stale_snapshot", lambda: owner.stage(identity_peers(count), expected=initial)),
        ("state_age_3", lambda: owner.advance(state_ages=(3,)+(0,)*(2*count-1),
                                              parameter_age=0, expected=owner.snapshot())),
        ("parameter_age_3", lambda: owner.advance(state_ages=(0,)*(2*count),
                                                  parameter_age=3, expected=owner.snapshot())),
    ]
    for name, invoke in actions:
        before, attempts = owner.snapshot(), tuple(w.attempts for w in workers)
        log.append("reference_guard_request", dict(name=name, before=book.snapshot(before)))
        observed = None
        try:
            invoke()
        except ValueError as error:
            observed = exception_record(error)
        after = owner.snapshot()
        log.append("reference_guard_result", dict(name=name, exception=observed,
            after=book.snapshot(after), attempts_before=attempts,
            attempts_after=tuple(w.attempts for w in workers)))
        require(observed is not None and before == after and
                attempts == tuple(w.attempts for w in workers), "reference guard changed owner or called backend")
    faults = batch_faults(log)
    return dict(native_calls=0, aggregate_refusals=1, malformed_or_stale_refusals=len(actions),
                aggregate_increment_words=words, completed_setup_transitions=7,
                reference_worker_costs=worker_costs(workers), fault_cases=faults)


class FaultReference(IntegerReference):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode

    def step(self, state, coefficients, *, location):
        if self.mode == "exception":
            raise RuntimeError("registered_reference_partial_batch_failure")
        result = super().step(state, coefficients, location=location)
        if self.mode == "half_down":
            db, g, rb, _, _ = coefficients
            numerator = db*state[0]+g*state[1]+rb*Q
            require(numerator % Q == Q//2, "registered exact-half reference fixture")
            result = (numerator//Q, result[1])
        return result


def batch_faults(log):
    result = []
    for mode in ("partial_batch_exception", "mixer_half_down", "native_half_down"):
        count = 16 if mode == "partial_batch_exception" else 8
        contract = ScalableContract(count, "atomic_batch")
        backends = [IntegerReference() for _ in range(contract.batch_size)]
        initial = None
        if mode == "partial_batch_exception":
            backends[2] = FaultReference("exception")
        elif mode == "mixer_half_down":
            initial = (0, 0, 2048, 0)+(0,)*(2*count-4)
        else:
            db = contract.local(0)[0]
            initial = (Q//(2*(db & -db)), 0)+(0,)*(2*count-2)
            backends[0] = FaultReference("half_down")
        workers = tuple(MeasuredWorker(backend, i, log, "reference_fault:"+mode) for i, backend in enumerate(backends))
        owner = ScalableCircuitSession(workers, count, "atomic_batch", initial)
        book = FactorEvidence(log, owner.contract, "reference_fault:"+mode)
        cell, peer = (5, 6) if mode == "native_half_down" else (0, 1)
        endpoint = transfer(identity_peers(count), cell, peer)
        log.append("reference_fault_staging", dict(mode=mode, endpoint=endpoint))
        require(owner.stage(endpoint, expected=owner.snapshot()).accepted, "fault endpoint must stage")
        before = owner.snapshot()
        log.append("reference_fault_request", dict(mode=mode, before=book.snapshot(before)))
        original = scalable_circuit.mix_q24
        replacement = ((lambda w, x: sum(a*b for a, b in zip(w, x))//Q)
                       if mode == "mixer_half_down" else original)
        observed = None
        with patch.object(scalable_circuit, "mix_q24", side_effect=replacement):
            try:
                owner.advance(state_ages=(0,)*(2*count), parameter_age=0, expected=before)
            except (RuntimeError, ArithmeticError) as error:
                observed = exception_record(error)
        after = owner.snapshot()
        log.append("reference_fault_result", dict(mode=mode, exception=observed,
            before=book.snapshot(before), after=book.snapshot(after), costs=worker_costs(workers)))
        require(observed is not None and after == replace(before, poisoned=True),
                "failed batch published state, clock, generation or erased pending endpoint")
        attempts = [w.attempts for w in workers]
        expected = ([1, 1, 1, 0] if mode == "partial_batch_exception" else
                    [0, 0] if mode == "mixer_half_down" else [1, 0])
        require(attempts == expected, "unexpected work after a failing block")
        observed_retry = None
        try:
            owner.advance(state_ages=(0,)*(2*count), parameter_age=0, expected=after)
        except RuntimeError as error:
            observed_retry = exception_record(error)
        log.append("reference_poison_retry", dict(mode=mode, exception=observed_retry,
                                                  after=book.snapshot(owner.snapshot())))
        require(observed_retry is not None and [w.attempts for w in workers] == attempts
                and owner.snapshot() == after, "poisoned batch retried")
        result.append(dict(mode=mode, attempts_by_worker=attempts,
                           returns_by_worker=[w.returned for w in workers], native_calls=0))
    return result
