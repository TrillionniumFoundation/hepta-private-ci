"""Bounded in-process owner for the registered nonlinear HCSN hybrid experiment.

Snapshot object identity is an in-process CAS token. Serialized snapshots are
evidence, not a remote authorization capability. Batch workers run sequentially.
"""
from dataclasses import asdict, dataclass, field, replace
from fractions import Fraction as F
import hashlib
import json
from threading import Lock
import time
import uuid

from . import state_router as router
from .native_renewal import Q

INITIAL = (Q//4, 3*Q//4, 3*Q//8, 5*Q//8, Q//2, Q//2, 5*Q//8, 3*Q//8)


def _identity(value):
    def default(item):
        if type(item) is F:
            return str(item)
        return asdict(item)
    return hashlib.sha256(json.dumps(value, default=default, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class HybridContract:
    scheduler: str
    B: int = field(init=False)
    H: int = field(init=False)
    transitions: int = field(init=False)
    base: router.Version = field(init=False)
    D: int = field(init=False, default=2)
    P: int = field(init=False, default=2)

    def __post_init__(self):
        if type(self.scheduler) is not str or self.scheduler not in ("serial", "atomic_batch"):
            raise ValueError("registered_hybrid_scheduler")
        B, H, steps = (1, 4, 256) if self.scheduler == "serial" else (2, 2, 128)
        for name, value in (("B", B), ("H", H), ("transitions", steps),
                            ("base", router.prepared_version())):
            object.__setattr__(self, name, value)

    @property
    def nu_max(self):
        gap = 1-router.ALPHA
        return (gap*gap*F(1, 16)-gap*router.EPSILON)/(self.H+2*router.ALPHA+2*gap)

    @property
    def identity(self):
        return _identity(dict(schema="hepta.hcsn.state-router.hybrid-contract.v1",
            scheduler=self.scheduler, B=self.B, H=self.H, transitions=self.transitions,
            D=self.D, P_age=self.P, Q=Q, coordinates=("normalized_boundary_fraction", "ready_fraction"),
            local_coefficients=self.base.coefficients, supports=router.SUPPORTS,
            alpha=router.ALPHA, epsilon=router.EPSILON, target=F(1, 16),
            computation="sequential", publication="atomic", native_router=False))


@dataclass(frozen=True)
class FunctionalVersion:
    contract_identity: str
    generation: int
    parent_identity: object
    parameters: router.Version

    @property
    def identity(self):
        return _identity(dict(schema="hepta.hcsn.state-router.function-version.v1",
            contract=self.contract_identity, generation=self.generation,
            parent=self.parent_identity, parameters=self.parameters))


@dataclass(frozen=True)
class HybridVerdict:
    accepted: bool
    reason: str
    source_identity: str
    candidate_identity: object
    nu_pair: object
    nu_max: F


@dataclass(frozen=True)
class HybridSnapshot:
    owner_label: str
    transition: int
    active: FunctionalVersion
    staged: object
    state: tuple
    poisoned: bool


@dataclass(frozen=True)
class _Live:
    snapshot: HybridSnapshot
    states: tuple
    maps: tuple


@dataclass(frozen=True)
class HybridBlock:
    cell: int
    worker: int
    probability: router.Probability
    mixed_state: tuple
    result: tuple
    native_rounding_errors: tuple
    ideal_intervals: tuple
    physical_error_upper: F
    router_wall_ns: int
    router_thread_cpu_ns: int
    postcheck_wall_ns: int
    postcheck_thread_cpu_ns: int


@dataclass(frozen=True)
class HybridTransition:
    index: int
    updated_cells: tuple
    logical: FunctionalVersion
    executed: FunctionalVersion
    parameter_transition: int
    value_indices: tuple
    feature_indices: tuple
    prestate: tuple
    value_state: tuple
    feature_state: tuple
    next_state: tuple
    blocks: tuple


def _pairs(flat):
    return tuple((flat[2*i], flat[2*i+1]) for i in range(4))


def _state(value):
    if (type(value) is not tuple or len(value) != 8
            or any(type(x) is not int or not 0 <= x <= Q for x in value)):
        raise ValueError("hybrid_state_domain")
    return value


def _parameters(contract, value):
    router.gain_bound(value)
    if value.coefficients != contract.base.coefficients:
        raise ValueError("registered_local_profiles_are_frozen")
    return value


def _version(contract, parameters, parent=None):
    parameters = _parameters(contract, parameters)
    generation = 0 if parent is None else parent.generation+1
    if not 0 <= generation < 2**63:
        raise ValueError("hybrid_generation")
    return FunctionalVersion(contract.identity, generation,
                             None if parent is None else parent.identity, parameters)


def _intervals(row, coefficients, probability, values):
    first, second = (values[j] for j in row.support)
    db, g, rb, da, ra = coefficients
    images = []
    for p in (probability.lower, probability.upper):
        b = (p*first[0]+(1-p)*second[0])/Q
        a = (p*first[1]+(1-p)*second[1])/Q
        images.append(((db*b+g*a+rb)/Q, (da*a+ra)/Q))
    return tuple((min(image[k] for image in images), max(image[k] for image in images))
                 for k in range(2))


class HybridSession:
    def __init__(self, workers, scheduler, initial=INITIAL):
        self._lock = Lock()
        self._contract = HybridContract(scheduler)
        if type(workers) is not tuple or len(workers) != self.contract.B:
            raise ValueError("one_backend_per_hybrid_worker_slot")
        if any(not callable(getattr(worker, "step", None)) for worker in workers):
            raise ValueError("hybrid_worker_step_required")
        self._workers = workers
        initial = _state(initial)
        active = _version(self.contract, self.contract.base)
        snapshot = HybridSnapshot(uuid.uuid4().hex, 0, active, None, initial, False)
        self._live = _Live(snapshot, ((0, initial),), ())

    @property
    def contract(self):
        return self._contract

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def histories(self):
        with self._lock:
            return self._live.states, self._live.maps

    def _checked(self, expected):
        if self._live.snapshot.poisoned:
            raise RuntimeError("hybrid_owner_poisoned")
        if type(expected) is not HybridSnapshot or expected is not self._live.snapshot:
            raise ValueError("stale_or_foreign_hybrid_snapshot")
        return self._live

    def stage(self, parameters, *, expected):
        with self._lock:
            live = self._checked(expected)
            active = live.snapshot.active
            try:
                candidate = _version(self.contract, parameters, active)
                drift = router.functional_drift(active.parameters, candidate.parameters)
            except (router.RouterError, ValueError) as error:
                return HybridVerdict(False, str(error), active.identity, None, None, self.contract.nu_max)
            accepted = drift <= self.contract.nu_max
            verdict = HybridVerdict(accepted, "admitted" if accepted else "aggregate_functional_drift",
                                    active.identity, candidate.identity, drift, self.contract.nu_max)
            if accepted:
                self._live = replace(live, snapshot=replace(live.snapshot, staged=candidate))
            return verdict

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
            try:
                executed = logical if parameter_age == 0 else dict(live.maps)[parameter_transition]
                history = dict(live.states)
                values = tuple(history[value_indices[r]][r] for r in range(8))
                features = tuple(history[feature_indices[r]][r] for r in range(8))
                value_pairs, feature_pairs = _pairs(values), _pairs(features)
                updated, blocks = list(old.state), []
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
                    result = self._workers[worker].step(mixed, coefficients, location=location)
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
            except BaseException:
                self._live = replace(live, snapshot=replace(old, poisoned=True))
                raise
            self._live = published
            return transition
