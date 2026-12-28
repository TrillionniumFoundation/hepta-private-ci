"""Atomic owner for the separate two-process execution of the fixed circuit."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from threading import Lock
import time
import uuid

from . import state_router as router
from .native_renewal import Q, exception_record
from .process_pool import ProcessPool
from .process_wire import require
from .state_router_session import (HybridContract, HybridSession, HybridSnapshot,
    HybridBlock, HybridTransition, INITIAL, _Live, _identity, _intervals, _pairs,
    _state, _version)

PARALLEL_PROTOCOL_SHA = "4caea7f7c96a62e85cc5db92c133fd1df6286ae4f1039f15b32892462dc83646"


@dataclass(frozen=True)
class ParallelContract(HybridContract):
    def __post_init__(self):
        super().__post_init__()
        if self.scheduler != "atomic_batch":
            raise ValueError("registered_process_batch_only")

    @property
    def execution_record(self):
        return dict(schema="hepta.hcsn.state-router.process-contract.v1",
            reference_contract_identity=HybridContract.identity.fget(self),
            process_protocol_sha256=PARALLEL_PROTOCOL_SHA, computation="two_local_processes",
            workers=2, publication="atomic", native_router=False)

    @property
    def identity(self):
        return _identity(self.execution_record)


class ProcessSession(HybridSession):
    """Stage semantics and CAS token are inherited; each advance has one publication.

    A None pool permits admission-only checks and never evaluates a local function.
    Startup is explicit so failed boot state and the owning process prefixes survive.
    """
    def __init__(self, pool=None, initial=INITIAL):
        if pool is not None and type(pool) is not ProcessPool:
            raise ValueError("registered_process_pool_required")
        self._lock = Lock()
        self._contract = ParallelContract("atomic_batch")
        self._pool = pool
        initial = _state(initial)
        active = _version(self.contract, self.contract.base)
        snapshot = HybridSnapshot(uuid.uuid4().hex, 0, active, None, initial, False)
        self._live = _Live(snapshot, ((0, initial),), ())
        self.startup_error = self.cleanup_error = None

    def start_workers(self):
        with self._lock:
            live = self._checked(self._live.snapshot)
            try:
                if self._pool is None:
                    raise RuntimeError("admission_only_owner_has_no_workers")
                return self._pool.start(live.snapshot.owner_label, self.contract.identity)
            except BaseException as error:
                self.startup_error = exception_record(error)
                self._live = replace(live, snapshot=replace(live.snapshot, poisoned=True))
                if self._pool is not None and not self._pool.closed:
                    try:
                        self._pool.abort()
                    except BaseException as cleanup:
                        self.cleanup_error = exception_record(cleanup)
                raise

    def advance(self, *, value_ages, feature_ages, parameter_age, expected):
        with self._lock:
            live = self._checked(expected)
            old, contract = live.snapshot, self.contract
            k = old.transition
            if k >= contract.transitions:
                raise ValueError("registered_hybrid_transition_limit")
            for ages in (value_ages, feature_ages):
                if (type(ages) is not tuple or len(ages) != 8
                        or any(type(age) is not int or not 0 <= age <= min(k, contract.D) for age in ages)):
                    raise ValueError("hybrid_read_age")
            if type(parameter_age) is not int or not 0 <= parameter_age <= min(k, contract.P):
                raise ValueError("hybrid_parameter_age")
            logical = old.staged or old.active
            parameter_transition = k-parameter_age
            value_indices = tuple(k-age for age in value_ages)
            feature_indices = tuple(k-age for age in feature_ages)
            cells = tuple(range((k % contract.H)*contract.B, (k % contract.H+1)*contract.B))
            deadline = time.monotonic_ns()+2_000_000_000
            try:
                if (self._pool is None or self._pool.owner != old.owner_label
                        or self._pool.contract != contract.identity):
                    raise RuntimeError("process_owner_pool_binding")
                executed = logical if parameter_age == 0 else dict(live.maps)[parameter_transition]
                history = dict(live.states)
                values = tuple(history[value_indices[r]][r] for r in range(8))
                features = tuple(history[feature_indices[r]][r] for r in range(8))
                value_pairs, feature_pairs = _pairs(values), _pairs(features)
                prepared, payloads = [], []
                for worker, cell in enumerate(cells):
                    began, cpu = time.perf_counter_ns(), time.thread_time_ns()
                    row = executed.parameters.rows[cell]
                    coefficients = executed.parameters.coefficients[cell]
                    probability = router.probability_word(row, feature_pairs)
                    weight = probability.word
                    numerators = tuple(weight*value_pairs[row.support[0]][r]+
                                       (Q-weight)*value_pairs[row.support[1]][r] for r in range(2))
                    mixed = tuple((number+Q//2)//Q for number in numerators)
                    routing_wall, routing_cpu = time.perf_counter_ns()-began, time.thread_time_ns()-cpu
                    location = dict(owner=old.owner_label, transition=k, cell=cell, worker=worker,
                        updated_cells=cells, parameter_transition=parameter_transition,
                        value_indices=value_indices, feature_indices=feature_indices,
                        value_state=values, feature_state=features,
                        logical_version=logical.identity, executed_version=executed.identity,
                        probability_word=weight, probability_interval=(str(probability.lower), str(probability.upper)),
                        probability_order=probability.order, mixed_state=mixed,
                        router_wall_ns=routing_wall, router_thread_cpu_ns=routing_cpu)
                    payloads.append(dict(state=mixed, coefficients=coefficients, location=location))
                    prepared.append((row, coefficients, probability, mixed, routing_wall, routing_cpu))
                results = self._pool.batch(tuple(payloads), deadline=deadline)
                if type(results) is not tuple or len(results) != contract.B:
                    raise ArithmeticError("hybrid_backend_batch_shape")
                updated, blocks = list(old.state), []
                for worker, (cell, result, local) in enumerate(zip(cells, results, prepared)):
                    row, coefficients, probability, mixed, routing_wall, routing_cpu = local
                    began, cpu = time.perf_counter_ns(), time.thread_time_ns()
                    if (type(result) is not tuple or len(result) != 2
                            or any(type(x) is not int or not 0 <= x <= Q for x in result)):
                        raise ArithmeticError("hybrid_backend_state_domain")
                    db, g, rb, da, ra = coefficients
                    native_numbers = (db*mixed[0]+g*mixed[1]+rb*Q, da*mixed[1]+ra*Q)
                    errors = tuple(F(result[r], Q)-F(native_numbers[r], Q*Q) for r in range(2))
                    if any(abs(error) > F(1, 2*Q) for error in errors):
                        raise ArithmeticError("hybrid_native_rounding_budget")
                    if result != tuple((number+Q//2)//Q for number in native_numbers):
                        raise ArithmeticError("hybrid_native_half_up_rule")
                    intervals = _intervals(row, coefficients, probability, value_pairs)
                    physical_error = max(max(abs(F(word, Q)-low), abs(F(word, Q)-high))
                                         for word, (low, high) in zip(result, intervals))
                    if physical_error > router.EPSILON:
                        raise ArithmeticError("hybrid_two_input_physical_error")
                    blocks.append(HybridBlock(cell, worker, probability, mixed, result, errors,
                        intervals, physical_error, routing_wall, routing_cpu,
                        time.perf_counter_ns()-began, time.thread_time_ns()-cpu))
                    updated[2*cell:2*cell+2] = result
                next_state = tuple(updated)
                transition = HybridTransition(k, cells, logical, executed, parameter_transition,
                    value_indices, feature_indices, old.state, values, features, next_state, tuple(blocks))
                states = tuple((t, state) for t, state in (*live.states, (k+1, next_state))
                               if t >= k+1-contract.D)
                maps = tuple((t, version) for t, version in (*live.maps, (k, logical))
                             if t >= k+1-contract.P)
                published = _Live(HybridSnapshot(old.owner_label, k+1, logical, None, next_state, False),
                                  states, maps)
                require(time.monotonic_ns()<deadline, "process_owner_publication_timeout")
            except BaseException:
                self._live = replace(live, snapshot=replace(old, poisoned=True))
                if self._pool is not None and not self._pool.closed:
                    try:
                        self._pool.abort()
                    except BaseException as cleanup:
                        self.cleanup_error = exception_record(cleanup)
                raise
            self._live = published
            return transition
