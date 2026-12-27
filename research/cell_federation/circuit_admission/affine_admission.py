"""Exact, advisory affine-edit admission under a fixed bounded-state contract.

This module does not write parameters, perform adoption/CAS, or certify a runtime.
Only scalar coordinates in a finite weighted infinity norm are covered.
"""

from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction
import hashlib
import json
import re

MAX_DIMENSION = 64
MAX_INPUT_BITS = 256
MAX_CLOCK = (1 << 31) - 1
MAX_GENERATION = (1 << 63) - 1
SCHEMA = "f83-bounded-affine-admission-v1"
_NAME = re.compile(r"[A-Za-z0-9_./:-]{1,96}")
_DIGEST = re.compile(r"[0-9a-f]{64}")

RUNTIME_CONDITIONS = (
    "Every actual adjacent map uses this identical full contract.",
    "Each candidate is adopted from the actual current source identity; runtime CAS is external.",
    "There is at most one admitted aggregate map change per state transition.",
    "The actual H fairness and D read-age limits use the theorem's state-transition clock.",
    "The actual map-age P is measured on that same map sequence; version labels alone do not prove it.",
    "All executed old map versions also passed this contract's physical-epsilon box check.",
    "Initial state and any retained read history lie in the common box.",
    "Each physical coordinate-update error is uniformly bounded by epsilon times its weight.",
    "All input, parameter and topology effects are included in the fixed-space admitted affine map.",
    "Coordinate-name equality is contract consistency, not proof of semantic alignment.",
    "Every future edit must preserve these conditions; this pair check does not certify future execution.",
)


class AdmissionInputError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(code + ": " + detail)


def _fail(code, detail):
    raise AdmissionInputError(code, detail)


def _rational(value, label):
    if type(value) is int:
        if value.bit_length() > MAX_INPUT_BITS:
            _fail("input_bits_exceeded", label)
        result = Fraction(value)
    elif type(value) is Fraction:
        if (value.numerator.bit_length() > MAX_INPUT_BITS
                or value.denominator.bit_length() > MAX_INPUT_BITS):
            _fail("input_bits_exceeded", label)
        result = value
    else:
        _fail("exact_numeric_type_required", label)
    return result


def _integer(value, label, minimum, maximum):
    if type(value) is not int:
        _fail("integer_type_required", label)
    if not minimum <= value <= maximum:
        _fail("integer_range", label)
    return value


def _name(value, label):
    if type(value) is not str or _NAME.fullmatch(value) is None:
        _fail("invalid_identifier", label)
    return value


def _digest(value, label):
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        _fail("invalid_identity", label)
    return value


def _container(value, label):
    # Reject generators and list/tuple subclasses before iteration.
    if type(value) is not list and type(value) is not tuple:
        _fail("concrete_sequence_required", label)
    return value


def _coordinates(value):
    value = _container(value, "coordinates")
    if not 1 <= len(value) <= MAX_DIMENSION:
        _fail("dimension_range", "coordinates")
    result = tuple(_name(value[i], "coordinate") for i in range(len(value)))
    if len(set(result)) != len(result):
        _fail("duplicate_coordinate", "coordinates")
    return result


def _vector(value, n, label):
    value = _container(value, label)
    if len(value) != n:
        _fail("shape_mismatch", label)
    return tuple(_rational(value[i], label + "[" + str(i) + "]")
                 for i in range(n))


def _matrix(value, n, label):
    value = _container(value, label)
    if len(value) != n:
        _fail("shape_mismatch", label)
    return tuple(_vector(value[i], n, label + "[" + str(i) + "]")
                 for i in range(n))


def json_value(value):
    """Lossless output conversion; rational strings are NOT accepted as API input."""
    if type(value) is Fraction:
        return str(value.numerator) + "/" + str(value.denominator)
    if is_dataclass(value):
        return {field.name: json_value(getattr(value, field.name))
                for field in fields(value)}
    if type(value) is tuple:
        return [json_value(item) for item in value]
    if type(value) in (str, int, bool) or value is None:
        return value
    raise TypeError("unsupported output type")


def _identity(payload):
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class AffineContract:
    name: str
    coordinates: tuple
    weights: tuple
    radius: Fraction
    gain_upper: tuple
    H: int
    D: int
    P: int
    epsilon: Fraction
    error_budget: Fraction

    def __post_init__(self):
        name = _name(self.name, "contract name")
        coordinates = _coordinates(self.coordinates)
        n = len(coordinates)
        weights = _vector(self.weights, n, "weights")
        if any(weights[i] <= 0 for i in range(n)):
            _fail("nonpositive_weight", "weights")
        radius = _rational(self.radius, "radius")
        if radius <= 0:
            _fail("nonpositive_radius", "radius")
        gain = _matrix(self.gain_upper, n, "gain_upper")
        if any(gain[i][j] < 0 for i in range(n) for j in range(n)):
            _fail("negative_gain_upper", "gain_upper")
        epsilon = _rational(self.epsilon, "epsilon")
        error_budget = _rational(self.error_budget, "error_budget")
        if epsilon < 0 or error_budget < 0:
            _fail("negative_error_parameter", "epsilon or error_budget")
        values = {
            "name": name, "coordinates": coordinates, "weights": weights,
            "radius": radius, "gain_upper": gain,
            "H": _integer(self.H, "H", 1, MAX_CLOCK),
            "D": _integer(self.D, "D", 0, MAX_CLOCK),
            "P": _integer(self.P, "P", 0, MAX_CLOCK),
            "epsilon": epsilon, "error_budget": error_budget,
        }
        for key, value in values.items():
            object.__setattr__(self, key, value)

    @property
    def identity(self):
        return _identity({"schema": SCHEMA, "kind": "contract",
                          "value": json_value(self)})


@dataclass(frozen=True)
class AffineMap:
    contract_identity: str
    coordinates: tuple
    generation: int
    parent_identity: object
    matrix: tuple
    bias: tuple

    def __post_init__(self):
        identity = _digest(self.contract_identity, "contract_identity")
        coordinates = _coordinates(self.coordinates)
        generation = _integer(self.generation, "generation", 0, MAX_GENERATION)
        if generation == 0:
            if self.parent_identity is not None:
                _fail("initial_parent_must_be_none", "parent_identity")
            parent = None
        else:
            parent = _digest(self.parent_identity, "parent_identity")
        n = len(coordinates)
        values = {
            "contract_identity": identity, "coordinates": coordinates,
            "generation": generation, "parent_identity": parent,
            "matrix": _matrix(self.matrix, n, "matrix"),
            "bias": _vector(self.bias, n, "bias"),
        }
        for key, value in values.items():
            object.__setattr__(self, key, value)

    @property
    def identity(self):
        return _identity({"schema": SCHEMA, "kind": "affine_map",
                          "value": json_value(self)})


@dataclass(frozen=True)
class InvarianceRow:
    map_label: str
    coordinate: str
    maximum_output_magnitude: Fraction
    box_limit: Fraction
    ordinary_margin: Fraction
    physical_error_margin: Fraction


@dataclass(frozen=True)
class AdmissionVerdict:
    accepted: bool
    rejection_codes: tuple
    contract_identity: str
    source_identity: str
    candidate_identity: str
    alpha: Fraction
    nu_pair: Fraction
    budget_numerator: object
    budget_denominator: object
    nu_max: object
    computed_pair_floor: object
    computed_budget_floor: object
    gain_violations: tuple
    invariance_rows: tuple
    verified_inputs: tuple
    runtime_conditions: tuple = RUNTIME_CONDITIONS
    production_adoption: bool = False


def _snapshot_contract(value):
    if type(value) is not AffineContract:
        _fail("contract_type_required", "contract")
    return AffineContract(**{f.name: getattr(value, f.name)
                             for f in fields(AffineContract)})


def _snapshot_map(value):
    if type(value) is not AffineMap:
        _fail("map_type_required", "source or candidate")
    return AffineMap(**{f.name: getattr(value, f.name) for f in fields(AffineMap)})


def admit_affine_edit(contract, source, candidate):
    """Return an immutable advisory verdict; malformed inputs raise AdmissionInputError.

    Constructors and this boundary take fresh immutable snapshots. A checksum binds
    data, not a user, process, actual deployed parent, or semantic representation.
    """
    contract = _snapshot_contract(contract)
    source = _snapshot_map(source)
    candidate = _snapshot_map(candidate)
    contract_identity = contract.identity
    for value in (source, candidate):
        if value.contract_identity != contract_identity:
            _fail("contract_identity_mismatch", "map is bound to a different contract")
        if value.coordinates != contract.coordinates:
            _fail("coordinate_mismatch", "unknown, missing or reordered coordinates")
    n = len(contract.coordinates)
    w = contract.weights
    radius = contract.radius
    alpha = max(sum((contract.gain_upper[i][j] * w[j]
                     for j in range(n)), Fraction(0)) / w[i]
                for i in range(n))
    reasons = []
    if candidate.generation != source.generation + 1:
        reasons.append("generation_not_successor")
    if candidate.parent_identity != source.identity:
        reasons.append("parent_identity_mismatch")

    violations = []
    rows = []
    for label, value in (("source", source), ("candidate", candidate)):
        bad_gain = False
        bad_domain = False
        bad_robust_domain = False
        for i in range(n):
            for j in range(n):
                actual = abs(value.matrix[i][j])
                declared = contract.gain_upper[i][j]
                if actual > declared:
                    bad_gain = True
                    violations.append((label, contract.coordinates[i],
                                       contract.coordinates[j], actual, declared))
            maximum = abs(value.bias[i]) + sum(
                (abs(value.matrix[i][j]) * radius * w[j] for j in range(n)),
                Fraction(0))
            limit = radius * w[i]
            ordinary = limit - maximum
            physical = ordinary - contract.epsilon * w[i]
            rows.append(InvarianceRow(label, contract.coordinates[i], maximum,
                                      limit, ordinary, physical))
            bad_domain = bad_domain or ordinary < 0
            bad_robust_domain = bad_robust_domain or physical < 0
        if bad_gain:
            reasons.append(label + "_gain_exceeds_common_upper")
        if bad_domain:
            reasons.append(label + "_not_box_invariant")
        if bad_robust_domain:
            reasons.append(label + "_physical_error_not_box_invariant")

    nu_pair = max((abs(candidate.bias[i] - source.bias[i]) + sum(
        (abs(candidate.matrix[i][j] - source.matrix[i][j]) * radius * w[j]
         for j in range(n)), Fraction(0))) / w[i] for i in range(n))
    numerator = None
    denominator = None
    nu_max = None
    pair_floor = None
    budget_floor = None
    if alpha >= 1:
        reasons.append("common_upper_not_contractive")
    else:
        gap = 1 - alpha
        numerator = gap * gap * contract.error_budget - gap * contract.epsilon
        denominator = contract.H + alpha * contract.D + contract.P * gap
        # denominator >= H >= 1, so every division below is well defined.
        pair_floor = ((contract.H + alpha * contract.D) * nu_pair / (gap * gap)
                      + (contract.epsilon + contract.P * nu_pair) / gap)
        if numerator < 0:
            reasons.append("infeasible_error_budget")
        else:
            nu_max = numerator / denominator
            budget_floor = ((contract.H + alpha * contract.D) * nu_max / (gap * gap)
                            + (contract.epsilon + contract.P * nu_max) / gap)
            if nu_pair > nu_max:
                reasons.append("drift_budget_exceeded")
    return AdmissionVerdict(
        accepted=not reasons,
        rejection_codes=tuple(dict.fromkeys(reasons)),
        contract_identity=contract_identity,
        source_identity=source.identity,
        candidate_identity=candidate.identity,
        alpha=alpha,
        nu_pair=nu_pair,
        budget_numerator=numerator,
        budget_denominator=denominator,
        nu_max=nu_max,
        computed_pair_floor=pair_floor,
        computed_budget_floor=budget_floor,
        gain_violations=tuple(violations),
        invariance_rows=tuple(rows),
        verified_inputs=(contract, source, candidate),
    )
