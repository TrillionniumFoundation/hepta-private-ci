"""Finite four-cell HCSN circuit with exact aggregate topology admission.

Only the peer matrix is editable. Fixed actual HCSN preparations define the
local operators. The host mixer and pinned native renewal both round ties up.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from threading import Lock

from research.cell_federation.circuit_admission.affine_admission import (
    AffineContract, AffineMap, admit_affine_edit,
)
from .edit_admission import prepared_version, profile_contract
from .native_renewal import Q

CELL_CONTROLS = ((-3/16, 0.), (-1/16, 0.), (1/16, 0.), (3/16, 0.))
INITIAL_STATE = (Q//4, 3*Q//4, 3*Q//8, 5*Q//8, Q//2, Q//2, 5*Q//8, 3*Q//8)
EDGE_DELTA = Q//4096
LOCAL_GAIN = ((F(7, 10), F(1, 20)), (F(0), F(3, 4)))


def circuit_contract():
    gain = tuple(tuple(LOCAL_GAIN[r % 2][s % 2] *
                       (1 if r//2 == s//2 else F(1, 20))
                       for s in range(8)) for r in range(8))
    return AffineContract(
        name="hcsn-four-cell-q24-mixer-v1",
        coordinates=tuple("cell"+str(i)+"_"+name for i in range(4)
                          for name in ("centered_boundary", "centered_ready")),
        weights=(1,)*8, radius=F(1, 2), gain_upper=gain,
        H=4, D=2, P=2, epsilon=F(1, Q), error_budget=F(1, 16),
    )


def identity_peers():
    return tuple(tuple(Q if i == j else 0 for j in range(4)) for i in range(4))


def _row(value):
    if type(value) not in (tuple, list):
        raise ValueError("concrete_peer_row_required")
    row = tuple(value)  # Validate the immutable snapshot, never a later mutable read.
    if (len(row) != 4 or any(type(x) is not int or not 0 <= x <= Q for x in row)
            or sum(row) != Q):
        raise ValueError("peer_row_requires_four_nonnegative_integer_words_summing_to_Q")
    return row


def peer_matrix(value):
    if type(value) not in (tuple, list):
        raise ValueError("concrete_peer_matrix_required")
    outer = tuple(value)
    if len(outer) != 4:
        raise ValueError("four_peer_rows_required")
    rows = tuple(_row(row) for row in outer)
    if any(rows[i][j] > Q//20 for i in range(4) for j in range(4) if i != j):
        raise ValueError("peer_weight_exceeds_one_twentieth")
    return rows


def edit_peer(weights, cell, peer, amount=EDGE_DELTA):
    rows = [list(row) for row in peer_matrix(weights)]
    if (type(cell) is not int or type(peer) is not int
            or not 0 <= cell < 4 or not 0 <= peer < 4 or cell == peer
            or type(amount) is not int or not 1 <= amount <= Q):
        raise ValueError("invalid_peer_transfer")
    rows[cell][cell] -= amount
    rows[cell][peer] += amount
    return peer_matrix(rows)


def mix_q24(weights, values):
    weights = _row(weights)
    if (type(values) is not tuple or len(values) != 4
            or any(type(x) is not int or not 0 <= x <= Q for x in values)):
        raise ValueError("four_Q24_state_words_required")
    return (sum(w*x for w, x in zip(weights, values))+Q//2)//Q


@dataclass(frozen=True)
class CircuitVersion:
    cells: tuple
    peers: tuple
    affine: AffineMap


def circuit_version(weights, parent=None):
    """Bind the full map to actual fixed prepare/quantize results, never input matrices."""
    peers = peer_matrix(weights)
    if parent is not None and type(parent) is not CircuitVersion:
        raise ValueError("circuit_parent_type")
    contract = circuit_contract()
    cells = tuple(prepared_version(profile_contract(), *controls)
                  for controls in CELL_CONTROLS)
    matrix = tuple(tuple(F(peers[r//2][s//2], Q) *
                         cells[r//2].affine.matrix[r % 2][s % 2]
                         for s in range(8)) for r in range(8))
    affine = AffineMap(
        contract_identity=contract.identity, coordinates=contract.coordinates,
        generation=0 if parent is None else parent.affine.generation+1,
        parent_identity=None if parent is None else parent.affine.identity,
        matrix=matrix, bias=tuple(x for cell in cells for x in cell.affine.bias),
    )
    return CircuitVersion(cells, peers, affine)


@dataclass(frozen=True)
class CircuitSnapshot:
    transition: int
    active: CircuitVersion
    staged: object
    state: tuple
    poisoned: bool


@dataclass(frozen=True)
class _Live:
    snapshot: CircuitSnapshot
    states: tuple
    maps: tuple


@dataclass(frozen=True)
class CircuitTransition:
    index: int
    cell: int
    logical: CircuitVersion
    executed: CircuitVersion
    parameter_transition: int
    state_indices: tuple
    prestate: tuple
    read_state: tuple
    mixed_state: tuple
    mixing_errors: tuple
    next_state: tuple
    native_rounding_errors: tuple
    physical_errors: tuple


class CircuitEditSession:
    """One in-process owner: immutable history, CAS snapshots, one atomic live pointer."""
    def __init__(self, backend, initial=INITIAL_STATE):
        self._lock = Lock()
        self._contract = circuit_contract()
        self._backend = backend
        if (type(initial) is not tuple or len(initial) != 8
                or any(type(x) is not int or not 0 <= x <= Q for x in initial)):
            raise ValueError("eight_Q24_initial_state_words_required")
        active = circuit_version(identity_peers())
        check = replace(active.affine, generation=1, parent_identity=active.affine.identity)
        verdict = admit_affine_edit(self.contract, active.affine, check)
        if not verdict.accepted:
            raise ValueError("initial_circuit_outside_contract:"+",".join(verdict.rejection_codes))
        self._live = _Live(CircuitSnapshot(0, active, None, initial, False),
                           ((0, initial),), ())

    @property
    def contract(self):
        return self._contract

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def _check_snapshot(self, expected):
        current = self._live.snapshot
        if current.poisoned:
            raise RuntimeError("circuit_poisoned")
        if type(expected) is not CircuitSnapshot or expected != current:
            raise ValueError("stale_circuit_snapshot")
        return self._live

    def stage(self, weights, *, expected):
        with self._lock:
            live = self._check_snapshot(expected)
            source = live.snapshot.active
            proposed = circuit_version(weights, parent=source)
            verdict = admit_affine_edit(self.contract, source.affine, proposed.affine)
            if verdict.accepted:
                self._live = replace(live, snapshot=replace(live.snapshot, staged=proposed))
            return verdict

    def advance(self, *, state_ages, parameter_age, expected):
        with self._lock:
            live = self._check_snapshot(expected)
            old = live.snapshot
            k, cell = old.transition, old.transition % 4
            if (type(state_ages) is not tuple or len(state_ages) != 8
                    or any(type(age) is not int or not 0 <= age <= min(k, self.contract.D)
                           for age in state_ages)):
                raise ValueError("state_age_outside_transition_contract")
            if (type(parameter_age) is not int
                    or not 0 <= parameter_age <= min(k, self.contract.P)):
                raise ValueError("parameter_age_outside_transition_contract")
            logical = old.staged or old.active
            parameter_transition = k-parameter_age
            executed = logical if parameter_age == 0 else dict(live.maps)[parameter_transition]
            indices = tuple(k-age for age in state_ages)
            history = dict(live.states)
            reads = tuple(history[indices[r]][r] for r in range(8))
            weights = executed.peers[cell]
            try:
                numerators = tuple(sum(weights[j]*reads[2*j+r] for j in range(4))
                                   for r in range(2))
                mixed = tuple(mix_q24(weights, tuple(reads[2*j+r] for j in range(4)))
                              for r in range(2))
                if (any(type(x) is not int or not 0 <= x <= Q for x in mixed)
                        or mixed != tuple((n+Q//2)//Q for n in numerators)):
                    raise ArithmeticError("mixer_rounding_rule")
                mixing_errors = tuple(F(mixed[r], Q)-F(numerators[r], Q*Q) for r in range(2))
                location = dict(transition=k, cell=cell, state_indices=indices,
                                parameter_transition=parameter_transition,
                                logical_generation=logical.affine.generation,
                                executed_generation=executed.affine.generation,
                                peer_row=weights, mixed_state=mixed)
                coefficients = executed.cells[cell].coefficients
                result = self._backend.step(mixed, coefficients, location=location)
                if (type(result) is not tuple or len(result) != 2
                        or any(type(x) is not int or not 0 <= x <= Q for x in result)):
                    raise ArithmeticError("backend_state_domain")
                db, g, rb, da, ra = coefficients
                native_nums = (db*mixed[0]+g*mixed[1]+rb*Q, da*mixed[1]+ra*Q)
                native_errors = tuple(F(result[r], Q)-F(native_nums[r], Q*Q) for r in range(2))
                if any(abs(e) > F(1, 2*Q) for e in native_errors):
                    raise ArithmeticError("backend_rounding_error_budget")
                if result != tuple((n+Q//2)//Q for n in native_nums):
                    raise ArithmeticError("backend_rounding_rule")
                exact = tuple(executed.affine.bias[2*cell+r]+F(1, 2)+sum(
                    (executed.affine.matrix[2*cell+r][s]*(F(reads[s], Q)-F(1, 2))
                     for s in range(8)), F(0)) for r in range(2))
                physical_errors = tuple(F(result[r], Q)-exact[r] for r in range(2))
                if any(abs(e) > min(self.contract.epsilon, F(7, 8*Q))
                       for e in physical_errors):
                    raise ArithmeticError("global_physical_error_budget")
                updated = old.state[:2*cell]+result+old.state[2*cell+2:]
                step = CircuitTransition(k, cell, logical, executed, parameter_transition,
                                         indices, old.state, reads, mixed, mixing_errors,
                                         updated, native_errors, physical_errors)
                states = tuple((t, x) for t, x in (*live.states, (k+1, updated))
                               if t >= k+1-self.contract.D)
                maps = tuple((t, f) for t, f in (*live.maps, (k, logical))
                             if t >= k+1-self.contract.P)
                next_live = _Live(CircuitSnapshot(k+1, logical, None, updated, False),
                                  states, maps)
            except BaseException:
                self._live = replace(live, snapshot=replace(old, poisoned=True))
                raise
            self._live = next_live
            return step
