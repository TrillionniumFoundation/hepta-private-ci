"""Fixed-size research circuits with stochastic routing and a uniform norm bound.

Local HCSN preparations are frozen. A batch computes blocks sequentially from
immutable old reads and publishes once; no physical parallelism is claimed.
"""
from dataclasses import dataclass, field, replace
from fractions import Fraction as F
import hashlib
import json
import re
from threading import Lock

from .edit_admission import prepared_version, profile_contract
from .native_renewal import Q

SIZES = (4, 8, 16, 32)
DIGEST = re.compile(r"[0-9a-f]{64}")
ALPHA, EPSILON, TARGET = F(3, 4), F(1, Q), F(1, 16)
LOCAL_CONTROLS = ((-3/16, 0.), (-1/16, 0.), (1/16, 0.), (3/16, 0.))
INITIAL_PATTERN = (Q//4, 3*Q//4, 3*Q//8, 5*Q//8, Q//2, Q//2, 5*Q//8, 3*Q//8)


def _identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class ScalableContract:
    cells: int
    scheduler: str
    coefficients: tuple = field(init=False)
    batch_size: int = field(init=False)
    H: int = field(init=False)
    D: int = field(init=False, default=2)
    P: int = field(init=False, default=2)

    def __post_init__(self):
        if type(self.cells) is not int or self.cells not in SIZES:
            raise ValueError("registered_cell_count_required")
        if type(self.scheduler) is not str or self.scheduler not in ("serial", "atomic_batch"):
            raise ValueError("registered_scheduler_required")
        coefficients = tuple(prepared_version(profile_contract(), *control).coefficients
                             for control in LOCAL_CONTROLS)
        if any(type(row) is not tuple or len(row) != 5
               or any(type(word) is not int for word in row) for row in coefficients):
            raise ValueError("actual_preparation_requires_integer_words")
        for db, g, rb, da, ra in coefficients:
            if (min(db, g, rb, da, ra) < 0 or max(db, g, rb, da, ra) > Q
                    or max(db+g, da)*4 > 3*Q
                    or min(rb, ra, Q-db-g-rb, Q-da-ra) < 1):
                raise ValueError("actual_preparation_outside_uniform_norm_or_physical_domain")
        batch = 1 if self.scheduler == "serial" else self.cells//4
        object.__setattr__(self, "coefficients", coefficients)
        object.__setattr__(self, "batch_size", batch)
        object.__setattr__(self, "H", self.cells//batch)

    @property
    def identity(self):
        return _identity(dict(schema="hepta.hcsn.scalable-convex-profile.v1", cells=self.cells,
            scheduler=self.scheduler, execution="serial-compute-atomic-publication",
            coordinates=("normalized_boundary_fraction", "ready_fraction"),
            center="1/2", weights=("1", "1"), radius="1/2", Q=Q,
            local_drive_numerators_over_16=(-3, -1, 1, 3), time_pre=0,
            local_coefficients=self.coefficients, cell_profile="index modulo 4",
            alpha=str(ALPHA), epsilon=str(EPSILON), target=str(TARGET),
            batch_size=self.batch_size, H=self.H, D=self.D, P_age=self.P))

    @property
    def nu_max(self):
        gap = 1-ALPHA
        return (gap*gap*TARGET-gap*EPSILON)/(self.H+ALPHA*self.D+self.P*gap)

    def local(self, cell):
        return self.coefficients[cell % 4]


def checked_contract(value):
    if type(value) is not ScalableContract:
        raise ValueError("scalable_contract_type")
    fresh = ScalableContract(value.cells, value.scheduler)
    if (any(type(getattr(value, name)) is not int for name in ("batch_size", "H", "D", "P"))
            or type(value.coefficients) is not tuple
            or any(type(row) is not tuple or len(row) != 5
                   or any(type(word) is not int for word in row) for row in value.coefficients)):
        raise ValueError("contract_field_types")
    if value != fresh:
        raise ValueError("contract_fields_differ_from_registered_profile")
    return fresh


def peers_snapshot(value, cells):
    if type(value) not in (tuple, list):
        raise ValueError("concrete_peer_matrix_required")
    outer = tuple(value)
    if len(outer) != cells:
        raise ValueError("peer_matrix_shape")
    result = []
    for i, source in enumerate(outer):
        if type(source) not in (tuple, list):
            raise ValueError("concrete_peer_row_required")
        row = tuple(source)
        if (len(row) != cells or any(type(x) is not int or not 0 <= x <= Q for x in row)
                or sum(row) != Q):
            raise ValueError("peer_row_integer_stochasticity")
        if any(row[j] > Q//20 for j in range(cells) if j != i):
            raise ValueError("peer_weight_cap")
        result.append(row)
    return tuple(result)


def identity_peers(cells):
    if type(cells) is not int or cells not in SIZES:
        raise ValueError("registered_cell_count_required")
    return tuple(tuple(Q if i == j else 0 for j in range(cells)) for i in range(cells))


@dataclass(frozen=True)
class RoutingVersion:
    contract_identity: str
    generation: int
    parent_identity: object
    peers: tuple

    @property
    def identity(self):
        return _identity(dict(schema="hepta.hcsn.scalable-routing-version.v1",
                              contract=self.contract_identity, generation=self.generation,
                              parent=self.parent_identity, peers=self.peers))


def checked_version(contract, version):
    if (type(version) is not RoutingVersion or type(version.contract_identity) is not str
            or version.contract_identity != contract.identity):
        raise ValueError("routing_version_contract")
    if type(version.generation) is not int or not 0 <= version.generation < 2**63:
        raise ValueError("routing_generation")
    parent = version.parent_identity
    if ((version.generation == 0 and parent is not None)
            or (version.generation > 0 and
                (type(parent) is not str or DIGEST.fullmatch(parent) is None))):
        raise ValueError("routing_parent_identity")
    return RoutingVersion(contract.identity, version.generation, parent,
                          peers_snapshot(version.peers, contract.cells))


def routing_version(contract, peers, parent=None):
    contract = checked_contract(contract)
    source = None if parent is None else checked_version(contract, parent)
    return checked_version(contract, RoutingVersion(
        contract.identity, 0 if source is None else source.generation+1,
        None if source is None else source.identity, peers_snapshot(peers, contract.cells)))


@dataclass(frozen=True)
class RoutingVerdict:
    accepted: bool
    rejection_codes: tuple
    source_identity: str
    candidate_identity: str
    alpha: F
    nu_pair: F
    nu_max: F
    per_cell_drift: tuple
    minimum_physical_margin: F
    production_adoption: bool = False


def admit_routing(contract, source, candidate):
    """Exact full-domain drift for fixed local maps and arbitrary stochastic rows."""
    contract = checked_contract(contract)
    source, candidate = (checked_version(contract, v) for v in (source, candidate))
    reasons = []
    if candidate.generation != source.generation+1:
        reasons.append("generation_not_successor")
    if candidate.parent_identity != source.identity:
        reasons.append("parent_identity_mismatch")
    drifts = tuple(F(max(contract.local(i)[0]+contract.local(i)[1], contract.local(i)[3]) *
                     sum(abs(a-b) for a, b in zip(source.peers[i], candidate.peers[i])),
                     2*Q*Q) for i in range(contract.cells))
    nu = max(drifts)
    if nu > contract.nu_max:
        reasons.append("drift_budget_exceeded")
    margin = min(F(min(rb, ra, Q-db-g-rb, Q-da-ra), Q)-EPSILON
                 for db, g, rb, da, ra in contract.coefficients)
    return RoutingVerdict(not reasons, tuple(reasons), source.identity, candidate.identity,
                          ALPHA, nu, contract.nu_max, drifts, margin)


def mix_q24(weights, values):
    if (type(weights) is not tuple or type(values) is not tuple or len(weights) != len(values)
            or len(weights) not in SIZES
            or any(type(x) is not int or not 0 <= x <= Q for x in weights+values)
            or sum(weights) != Q):
        raise ValueError("mixer_requires_integer_stochastic_row_and_domain_state")
    return (sum(w*x for w, x in zip(weights, values))+Q//2)//Q


@dataclass(frozen=True)
class ScaleSnapshot:
    transition: int
    active: RoutingVersion
    staged: object
    state: tuple
    poisoned: bool


@dataclass(frozen=True)
class _Live:
    snapshot: ScaleSnapshot
    states: tuple
    maps: tuple


@dataclass(frozen=True)
class BlockResult:
    cell: int
    worker: int
    mixed_state: tuple
    result: tuple
    mixing_errors: tuple
    native_rounding_errors: tuple
    physical_errors: tuple


@dataclass(frozen=True)
class BatchTransition:
    index: int
    updated_cells: tuple
    logical: RoutingVersion
    executed: RoutingVersion
    parameter_transition: int
    state_indices: tuple
    prestate: tuple
    read_state: tuple
    next_state: tuple
    blocks: tuple


class ScalableCircuitSession:
    """Bounded in-process owner; sequential compute, one atomic publication per batch."""
    def __init__(self, backend_workers, cells, scheduler, initial=None):
        self._lock = Lock()
        self._contract = ScalableContract(cells, scheduler)
        if type(backend_workers) is not tuple or len(backend_workers) != self.contract.batch_size:
            raise ValueError("one_backend_per_worker_slot_required")
        self._workers = backend_workers
        if initial is None:
            initial = tuple(INITIAL_PATTERN[r % 8] for r in range(2*cells))
        if (type(initial) is not tuple or len(initial) != 2*cells
                or any(type(x) is not int or not 0 <= x <= Q for x in initial)):
            raise ValueError("initial_state_domain")
        active = routing_version(self.contract, identity_peers(cells))
        self._live = _Live(ScaleSnapshot(0, active, None, initial, False), ((0, initial),), ())

    @property
    def contract(self):
        return self._contract

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def _checked_live(self, expected):
        if self._live.snapshot.poisoned:
            raise RuntimeError("scalable_owner_poisoned")
        if type(expected) is not ScaleSnapshot or expected != self._live.snapshot:
            raise ValueError("stale_scalable_snapshot")
        return self._live

    def stage(self, peers, *, expected):
        with self._lock:
            live = self._checked_live(expected)
            proposed = routing_version(self.contract, peers, live.snapshot.active)
            verdict = admit_routing(self.contract, live.snapshot.active, proposed)
            if verdict.accepted:
                self._live = replace(live, snapshot=replace(live.snapshot, staged=proposed))
            return verdict

    def advance(self, *, state_ages, parameter_age, expected):
        with self._lock:
            live = self._checked_live(expected)
            old, contract = live.snapshot, self.contract
            k, count = old.transition, 2*contract.cells
            if (type(state_ages) is not tuple or len(state_ages) != count
                    or any(type(age) is not int or not 0 <= age <= min(k, contract.D)
                           for age in state_ages)):
                raise ValueError("state_age_outside_transition_contract")
            if type(parameter_age) is not int or not 0 <= parameter_age <= min(k, contract.P):
                raise ValueError("parameter_age_outside_transition_contract")
            logical = old.staged or old.active
            parameter_transition = k-parameter_age
            executed = logical if parameter_age == 0 else dict(live.maps)[parameter_transition]
            indices = tuple(k-age for age in state_ages)
            history = dict(live.states)
            reads = tuple(history[indices[r]][r] for r in range(count))
            start = (k % contract.H)*contract.batch_size
            cells = tuple(range(start, start+contract.batch_size))
            try:
                blocks, updated = [], list(old.state)
                for worker, cell in enumerate(cells):
                    weights = executed.peers[cell]
                    numerators = tuple(sum(weights[j]*reads[2*j+r] for j in range(contract.cells))
                                       for r in range(2))
                    mixed = tuple(mix_q24(weights, reads[r::2]) for r in range(2))
                    if (any(type(x) is not int or not 0 <= x <= Q for x in mixed)
                            or mixed != tuple((n+Q//2)//Q for n in numerators)):
                        raise ArithmeticError("mixer_rounding_rule")
                    location = dict(transition=k, cell=cell, worker=worker, updated_cells=cells,
                                    parameter_transition=parameter_transition, state_indices=indices,
                                    logical_version=logical.identity, executed_version=executed.identity,
                                    peer_row=weights, mixed_state=mixed)
                    coeffs = contract.local(cell)
                    result = self._workers[worker].step(mixed, coeffs, location=location)
                    if (type(result) is not tuple or len(result) != 2
                            or any(type(x) is not int or not 0 <= x <= Q for x in result)):
                        raise ArithmeticError("backend_state_domain")
                    db, g, rb, da, ra = coeffs
                    native_nums = (db*mixed[0]+g*mixed[1]+rb*Q, da*mixed[1]+ra*Q)
                    native_errors = tuple(F(result[r], Q)-F(native_nums[r], Q*Q) for r in range(2))
                    if any(abs(e) > F(1, 2*Q) for e in native_errors):
                        raise ArithmeticError("backend_rounding_error_budget")
                    if result != tuple((n+Q//2)//Q for n in native_nums):
                        raise ArithmeticError("backend_rounding_rule")
                    ideal = (F(db*numerators[0]+g*numerators[1]+rb*Q*Q, Q**3),
                             F(da*numerators[1]+ra*Q*Q, Q**3))
                    physical_errors = tuple(F(result[r], Q)-ideal[r] for r in range(2))
                    if any(abs(e) > F(7, 8*Q) for e in physical_errors):
                        raise ArithmeticError("full_map_physical_error_budget")
                    mixing_errors = tuple(F(mixed[r], Q)-F(numerators[r], Q*Q) for r in range(2))
                    blocks.append(BlockResult(cell, worker, mixed, result, mixing_errors,
                                              native_errors, physical_errors))
                    updated[2*cell:2*cell+2] = result
                result_state = tuple(updated)
                transition = BatchTransition(k, cells, logical, executed, parameter_transition,
                                             indices, old.state, reads, result_state, tuple(blocks))
                states = tuple((t, x) for t, x in (*live.states, (k+1, result_state))
                               if t >= k+1-contract.D)
                maps = tuple((t, v) for t, v in (*live.maps, (k, logical)) if t >= k+1-contract.P)
                next_live = _Live(ScaleSnapshot(k+1, logical, None, result_state, False), states, maps)
            except BaseException:
                self._live = replace(live, snapshot=replace(old, poisoned=True))
                raise
            self._live = next_live
            return transition
