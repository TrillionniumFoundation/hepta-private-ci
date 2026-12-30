"""Bounded exact-rational reference for finite-alphabet affine head protection.

This is a mathematical reference, not an HCSN compiler, live edit permission,
or a floating-point all-time guarantee. Operators and head edits are immutable
rational data; the source-to-HCSN correspondence is documented separately.
"""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import re


PROFILE = "exact-rational-affine-finite-alphabet-v1"
MAX_STATE = 9
MAX_FEATURES = 9
MAX_SYMBOLS = 4
MAX_WORD = 64
MAX_INPUT_BITS = 256
MAX_WORK_BITS = 4096


def _bounded(value):
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_WORK_BITS:
        raise ValueError("exact arithmetic budget exceeded")
    return value


def _rational(value):
    if type(value) not in (int, Fraction):
        raise ValueError("only native int and Fraction are accepted; no implicit float conversion")
    value = Fraction(value)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_INPUT_BITS:
        raise ValueError("input rational bit budget exceeded")
    return value


def _sequence(value, name, maximum):
    if type(value) not in (list, tuple) or not 1 <= len(value) <= maximum:
        raise ValueError(name + " requires a bounded nonempty list or tuple")
    return value


def _vector(value, size, name):
    value = _sequence(value, name, max(size, 1))
    if len(value) != size:
        raise ValueError(name + " shape mismatch")
    return tuple(_rational(x) for x in value)


def _matrix(value, rows, columns, name):
    value = _sequence(value, name, max(rows, 1))
    if len(value) != rows:
        raise ValueError(name + " shape mismatch")
    return tuple(_vector(row, columns, name) for row in value)


def _dot(left, right):
    total = Fraction(0)
    for x, y in zip(left, right):
        total = _bounded(total + _bounded(x * y))
    return total


def _matvec(matrix, vector):
    return tuple(_dot(row, vector) for row in matrix)


def _subtract_multiple(vector, scale, basis):
    return tuple(_bounded(x - _bounded(scale * y)) for x, y in zip(vector, basis))


def _rref(rows, columns):
    work = [list(row) for row in rows]
    pivots = []
    for column in range(columns):
        pivot = next((i for i in range(len(pivots), len(work)) if work[i][column]), None)
        if pivot is None:
            continue
        rank = len(pivots)
        work[rank], work[pivot] = work[pivot], work[rank]
        divisor = work[rank][column]
        work[rank] = [_bounded(x / divisor) for x in work[rank]]
        for i in range(len(work)):
            if i != rank and work[i][column]:
                work[i] = list(_subtract_multiple(work[i], work[i][column], work[rank]))
        pivots.append(column)
    return tuple(tuple(row) for row in work), tuple(pivots)


@dataclass(frozen=True)
class Symbol:
    name: str
    transition: tuple
    feature_map: tuple


@dataclass(frozen=True)
class ExactSystem:
    identity: str
    symbols: tuple
    initial: tuple
    state_size: int
    feature_size: int


@dataclass(frozen=True)
class ReachableSpace:
    system_identity: str
    basis: tuple
    witness_words: tuple
    feature_columns: tuple
    feature_rank: int
    head_nullspace: tuple
    transition_images: int


def make_system(operators, initial, *, profile=PROFILE):
    """Freeze explicitly supplied rational affine maps, including intercepts.

    No model parameters or source strings are interpreted as operators. A and
    C must preserve the last homogeneous coordinate. Word symbols are fixed
    externally; a head edit cannot choose or change the future input policy.
    """
    if profile != PROFILE:
        raise ValueError("unsupported profile; this is only an exact-rational reference")
    initial = _sequence(initial, "initial", MAX_STATE)
    size = len(initial)
    initial = _vector(initial, size, "initial")
    if initial[-1] != 1:
        raise ValueError("initial homogeneous coordinate must be one")
    if type(operators) is not dict or not 1 <= len(operators) <= MAX_SYMBOLS:
        raise ValueError("one through four explicitly declared symbols required")
    if any(type(name) is not str or not re.fullmatch(r"[a-z][a-z0-9_]{0,15}", name)
           for name in operators):
        raise ValueError("invalid symbol name")
    symbols = []
    features = None
    homogeneous = (Fraction(0),) * (size - 1) + (Fraction(1),)
    for name in sorted(operators):
        pair = _sequence(operators[name], "operator pair", 2)
        if len(pair) != 2:
            raise ValueError("each symbol requires A and C")
        a = _matrix(pair[0], size, size, "transition")
        c = _sequence(pair[1], "feature map", MAX_FEATURES)
        features = len(c) if features is None else features
        c = _matrix(c, features, size, "feature map")
        if a[-1] != homogeneous or c[-1] != homogeneous:
            raise ValueError("operators must preserve the homogeneous coordinate")
        symbols.append(Symbol(name, a, c))
    payload = {
        "profile": PROFILE,
        "initial": [str(x) for x in initial],
        "symbols": [{"name": s.name,
                     "A": [[str(x) for x in row] for row in s.transition],
                     "C": [[str(x) for x in row] for row in s.feature_map]}
                    for s in symbols],
    }
    identity = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return ExactSystem(identity, tuple(symbols), initial, size, features)


def _canonical_system(system):
    """Validate direct dataclass construction and freeze its actual data again."""
    if type(system) is not ExactSystem:
        raise ValueError("a frozen exact system is required")
    if (type(system.identity) is not str
            or not re.fullmatch(r"[0-9a-f]{64}", system.identity)
            or type(system.state_size) is not int
            or not 1 <= system.state_size <= MAX_STATE
            or type(system.feature_size) is not int
            or not 1 <= system.feature_size <= MAX_FEATURES
            or type(system.symbols) is not tuple
            or not 1 <= len(system.symbols) <= MAX_SYMBOLS):
        raise ValueError("invalid exact system metadata")
    operators = {}
    for symbol in system.symbols:
        if (type(symbol) is not Symbol or type(symbol.name) is not str
                or symbol.name in operators):
            raise ValueError("invalid or duplicate symbol")
        operators[symbol.name] = (symbol.transition, symbol.feature_map)
    canonical = make_system(operators, system.initial)
    if (system.identity != canonical.identity
            or system.state_size != canonical.state_size
            or system.feature_size != canonical.feature_size):
        raise ValueError("exact system data or identity mismatch")
    return canonical


def reachable_space(system):
    """Construct span{A_w s0}; every retained column is an actual reachable state.

    Process each independent column once. With N state coordinates and m
    symbols there are at most N accepted columns and m*N transition images.
    No numerical rank tolerance or short-word enumeration defines closure.
    """
    system = _canonical_system(system)
    basis, words, echelon, pivots = [], [], [], []

    def insert(vector, word):
        residual = vector
        for pivot, row in zip(pivots, echelon):
            residual = _subtract_multiple(residual, residual[pivot], row)
        pivot = next((i for i, value in enumerate(residual) if value), None)
        if pivot is None:
            return
        if len(basis) >= system.state_size:
            raise AssertionError("exact rank exceeded the state dimension")
        divisor = residual[pivot]
        echelon.append(tuple(_bounded(value / divisor) for value in residual))
        pivots.append(pivot)
        basis.append(vector)
        words.append(word)

    insert(system.initial, ())
    cursor = images = 0
    while cursor < len(basis):
        for symbol in system.symbols:
            insert(_matvec(symbol.transition, basis[cursor]), words[cursor] + (symbol.name,))
            images += 1
        cursor += 1
    columns = tuple(
        _matvec(symbol.feature_map, _matvec(symbol.transition, vector))
        for symbol in system.symbols for vector in basis
    )
    equations, feature_pivots = _rref(columns, system.feature_size)
    nullspace = []
    for free in range(system.feature_size):
        if free in feature_pivots:
            continue
        vector = [Fraction(0)] * system.feature_size
        vector[free] = Fraction(1)
        for row, pivot in enumerate(feature_pivots):
            vector[pivot] = -equations[row][free]
        nullspace.append(tuple(vector))
    return ReachableSpace(system.identity, tuple(basis), tuple(words), columns,
                          len(feature_pivots), tuple(nullspace), images)


def word_features(system, word):
    """Return inclusive post-token augmented features for one bounded word."""
    system = _canonical_system(system)
    word = _sequence(word, "word", MAX_WORD)
    lookup = {symbol.name: symbol for symbol in system.symbols}
    state, features = system.initial, []
    for name in word:
        if type(name) is not str or name not in lookup:
            raise ValueError("word contains an undeclared symbol")
        symbol = lookup[name]
        state = _matvec(symbol.transition, state)
        features.append(_matvec(symbol.feature_map, state))
    return tuple(features)


def assess_head_delta(system, space, delta_rows):
    """Recompute C_u A_u V before reporting exact protection.

    The supplied space binds the caller's intended system, but its basis,
    feature columns and rank are never trusted as evidence of protection.
    """
    system = _canonical_system(system)
    if (type(space) is not ReachableSpace or type(space.system_identity) is not str
            or space.system_identity != system.identity):
        raise ValueError("reachable-space identity mismatch")
    space = reachable_space(system)
    rows = _sequence(delta_rows, "head delta rows", 8)
    rows = _matrix(rows, len(rows), system.feature_size, "head delta")
    residuals = tuple(_dot(row, feature) for row in rows for feature in space.feature_columns)
    return {
        "profile": PROFILE,
        "system_identity": system.identity,
        "space_recomputed_from_validated_system": True,
        "reachable_dimension": len(space.basis),
        "feature_rank": space.feature_rank,
        "free_dimensions_per_head_row": system.feature_size - space.feature_rank,
        "transition_images": space.transition_images,
        "exact_max_abs_residual": str(max(map(abs, residuals))),
        "exact_rational_all_finite_words_protected": all(value == 0 for value in residuals),
        "actual_hcsn_model_parity_established": False,
        "unbounded_floating_point_protection_established": False,
        "production_adoption_established": False,
        "quality_improvement_claimed": False,
    }
