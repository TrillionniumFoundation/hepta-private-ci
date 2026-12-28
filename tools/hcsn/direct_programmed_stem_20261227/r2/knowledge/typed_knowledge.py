"""Compact directly authored knowledge shared by typed Hepta roles.

The matrix contains declarative coefficients, not learned language embeddings.
Hashes detect accidental mismatch; this module does not authenticate callers.
"""

from dataclasses import dataclass
import hashlib
import json
from numbers import Real

import numpy as np

try:
    from .catalog import DIMENSION_NAMES, catalog
    from .pft_constraints import solve_protected_edit
except ImportError:
    from catalog import DIMENSION_NAMES, catalog
    from pft_constraints import solve_protected_edit

_CATALOG = catalog()
_NAMES = tuple(item["name"] for item in _CATALOG)
_ENTRIES = {item["name"]: item for item in _CATALOG}
_BASE = np.array([item["coefficients"] for item in _CATALOG], dtype="<f8").T
_MUTABLE = tuple(i for i, item in enumerate(_CATALOG) if item["editable"])
_SCHEMA = "hepta.hcsn.typed-knowledge.snapshot.v1"


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


_CONTRACT = hashlib.sha256(_canonical(dict(dimensions=DIMENSION_NAMES, entries=_CATALOG))).hexdigest()


def _number(value):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError("a real scalar is required")
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("a finite scalar is required")
    return value


def _generation(value):
    if type(value) is not int or not 0 <= value < 2**63 - 1:
        raise ValueError("generation must be a bounded nonnegative integer")
    return value


def _dimensions(value):
    if not isinstance(value, (list, tuple)) or len(value) != len(DIMENSION_NAMES):
        raise ValueError("invalid dimension vector shape")
    if any(type(v) is not int or not -12 <= v <= 12 for v in value):
        raise ValueError("dimension powers must be bounded integers")
    return tuple(value)


@dataclass(frozen=True)
class Quantity:
    si_value: float
    dimensions: tuple

    def __post_init__(self):
        object.__setattr__(self, "si_value", _number(self.si_value))
        object.__setattr__(self, "dimensions", _dimensions(self.dimensions))

    def to_dict(self):
        return dict(si_value=self.si_value, dimensions=list(self.dimensions))


@dataclass(frozen=True)
class Candidate:
    accepted: bool
    payload: bytes | None
    diagnostics: dict


def _validate_weights(value):
    if not isinstance(value, (list, tuple, np.ndarray)) or len(value) != 4:
        raise ValueError("knowledge weights must have four rows")
    if any(len(row) != len(_NAMES) for row in value):
        raise ValueError("invalid knowledge weight row length")
    w = np.array([[_number(v) for v in row] for row in value], dtype="<f8")
    if np.any(np.abs(w) > 1e10):
        raise ValueError("coefficient bound exceeded")
    immutable = [i for i in range(len(_NAMES)) if i not in _MUTABLE]
    if not np.array_equal(w[:, immutable], _BASE[:, immutable]):
        raise ValueError("immutable knowledge differs from the declared catalog")
    for name in ("sensor_tick", "sensor_length"):
        c = w[:, _NAMES.index(name)]
        if not 1e-12 <= c[0] <= 1e6 or abs(c[1]) > 1e6 or np.any(c[2:] != 0):
            raise ValueError("invalid calibration coefficients")
    c = w[:, _NAMES.index("execution_cost")]
    if np.any(c < 0) or np.any(c > 1e6):
        raise ValueError("execution prices must be bounded and nonnegative")
    c = w[:, _NAMES.index("discounted_value")]
    if c[0] != 0 or c[1] != 1 or not 0 <= c[2] <= 1 or not -1e6 <= c[3] <= 0:
        raise ValueError("invalid declared discounted-value coefficients")
    w.setflags(write=False)
    return w


class KnowledgeBank:
    """In-process typed memory with checked versions, explicit edits and rollback."""

    def __init__(self, weights=None, generation=0):
        self._weights = _validate_weights(_BASE if weights is None else weights)
        self._generation = _generation(generation)

    @property
    def generation(self):
        return self._generation

    @property
    def names(self):
        return _NAMES

    @property
    def model_identity(self):
        return hashlib.sha256(_CONTRACT.encode() + self._weights.tobytes()).hexdigest()

    @property
    def weights(self):
        return self._weights.copy()

    def coefficients(self, name):
        if name not in _ENTRIES:
            raise ValueError("unknown knowledge key")
        return self._weights[:, _NAMES.index(name)].copy()

    def quantity(self, value, unit):
        if unit not in _ENTRIES or _ENTRIES[unit]["kind"] != "unit":
            raise ValueError("unknown unit")
        c = self.coefficients(unit)
        return Quantity(c[0] * _number(value) + c[1], _ENTRIES[unit]["dimensions"])

    def convert(self, value, source_unit, target_unit):
        q = self.quantity(value, source_unit)
        if target_unit not in _ENTRIES or _ENTRIES[target_unit]["kind"] != "unit":
            raise ValueError("unknown destination unit")
        if q.dimensions != _ENTRIES[target_unit]["dimensions"]:
            raise ValueError("incompatible unit dimensions")
        c = self.coefficients(target_unit)
        return _number((q.si_value - c[1]) / c[0])

    def apply(self, skill_name, *inputs):
        if skill_name not in _ENTRIES or _ENTRIES[skill_name]["kind"] == "unit":
            raise ValueError("unknown typed skill")
        spec = _ENTRIES[skill_name]
        if len(inputs) != len(spec["inputs"]):
            raise ValueError("wrong skill input count")
        for q, expected in zip(inputs, spec["input_dimensions"]):
            if not isinstance(q, Quantity) or q.dimensions != expected:
                raise ValueError("skill input dimensions do not match")
        v = [q.si_value for q in inputs]
        if spec["nonnegative_inputs"] and any(x < 0 for x in v):
            raise ValueError("this skill requires nonnegative inputs")
        c = self.coefficients(skill_name)
        if spec["kind"] == "linear":
            result = c[0] + sum(c[i+1] * x for i, x in enumerate(v))
        else:
            result = c[0]
            for i, x in enumerate(v):
                exponent = int(c[i+1])
                if x == 0 and exponent < 0:
                    raise ValueError("a divisor cannot be zero")
                result *= x**exponent
        return Quantity(result, spec["dimensions"])

    def execute(self, nodes, inputs):
        if not isinstance(inputs, dict) or len(inputs) > 64 or not isinstance(nodes, list) or len(nodes) > 64:
            raise ValueError("a bounded named input mapping and node list are required")
        if any(type(k) is not str or not 0 < len(k) <= 128 or not isinstance(v, Quantity) for k, v in inputs.items()):
            raise ValueError("invalid named inputs")
        values = dict(inputs)
        for node in nodes:
            if not isinstance(node, dict) or set(node) != {"id", "skill", "args"}:
                raise ValueError("invalid composition node")
            name, args = node["id"], node["args"]
            if type(name) is not str or not 0 < len(name) <= 128 or name in values:
                raise ValueError("duplicate or invalid node identifier")
            if not isinstance(args, list) or len(args) > 3 or any(type(k) is not str or k not in values for k in args):
                raise ValueError("arguments must refer to prior typed values")
            values[name] = self.apply(node["skill"], *(values[k] for k in args))
        return values

    def snapshot(self):
        body = dict(schema=_SCHEMA, contract_identity=_CONTRACT, generation=self.generation,
                    dimension_names=list(DIMENSION_NAMES), model_identity=self.model_identity,
                    weight_sha256=hashlib.sha256(self._weights.tobytes()).hexdigest(),
                    weights=self._weights.tolist())
        body["snapshot_sha256"] = hashlib.sha256(_canonical(body)).hexdigest()
        return body

    @classmethod
    def restore(cls, snapshot):
        keys = {"schema", "contract_identity", "generation", "dimension_names", "model_identity",
                "weight_sha256", "weights", "snapshot_sha256"}
        if not isinstance(snapshot, dict) or set(snapshot) != keys:
            raise ValueError("invalid snapshot fields")
        if snapshot["schema"] != _SCHEMA or snapshot["contract_identity"] != _CONTRACT or snapshot["dimension_names"] != list(DIMENSION_NAMES):
            raise ValueError("snapshot schema or typed contract mismatch")
        bank = cls(snapshot["weights"], _generation(snapshot["generation"]))
        if bank.snapshot() != snapshot or len(_canonical(snapshot)) > 65536:
            raise ValueError("snapshot identity mismatch")
        return bank

    def propose_edit(self, updates, protected_names=None):
        if not isinstance(updates, dict) or not 0 < len(updates) <= len(_MUTABLE):
            raise ValueError("a bounded nonempty update mapping is required")
        if any(k not in _ENTRIES or not _ENTRIES[k]["editable"] for k in updates):
            raise ValueError("only declared calibration and task objectives are editable")
        names = sorted(updates)
        targets = np.array([[_number(x) for x in updates[k]] for k in names], dtype=np.float64).T
        if targets.shape != (4, len(names)):
            raise ValueError("each update must contain exactly four coefficients")
        protected = [k for k in _NAMES if k not in updates] if protected_names is None else list(protected_names)
        if len(protected) > len(_NAMES) or len(set(protected)) != len(protected) or any(k not in _ENTRIES for k in protected):
            raise ValueError("invalid protected key names")
        indices = [_NAMES.index(k) for k in names]
        conflicts = [k for i, k in enumerate(names) if k in protected
                     and not np.array_equal(targets[:, i], self.coefficients(k))]
        if conflicts:
            return Candidate(False, None, dict(reason="exact_named_key_conflict", keys=conflicts))
        basis = np.eye(len(_NAMES))
        delta, diagnostics = solve_protected_edit(self._weights, basis[:, [_NAMES.index(k) for k in protected]], basis[:, indices], targets)
        if delta is None:
            return Candidate(False, None, diagnostics)
        proposed = self._weights.copy()
        proposed[:, indices] = targets
        proposed = _validate_weights(proposed)
        if np.max(np.abs(proposed - (self._weights + delta)), initial=0) > diagnostics["acceptance_limit"]:
            return Candidate(False, None, dict(reason="direct_write_and_pft_solution_disagree"))
        if np.array_equal(proposed, self._weights):
            return Candidate(False, None, dict(reason="no_change"))
        payload = dict(parent_identity=self.model_identity, parent_generation=self.generation,
                       updates={k: targets[:, i].tolist() for i, k in enumerate(names)},
                       protected_names=protected, candidate_identity=KnowledgeBank(proposed, self.generation+1).model_identity)
        return Candidate(True, _canonical(payload), diagnostics)

    def adopt(self, candidate, expected_generation):
        if _generation(expected_generation) != self.generation:
            raise ValueError("stale generation")
        if not isinstance(candidate, Candidate) or candidate.accepted is not True or type(candidate.payload) is not bytes or len(candidate.payload) > 32768:
            raise ValueError("an accepted bounded candidate is required")
        p = json.loads(candidate.payload)
        if set(p) != {"parent_identity", "parent_generation", "updates", "protected_names", "candidate_identity"}:
            raise ValueError("invalid candidate payload")
        if _generation(p["parent_generation"]) != self.generation or p["parent_identity"] != self.model_identity:
            raise ValueError("candidate belongs to another parent")
        verified = self.propose_edit(p["updates"], p["protected_names"])
        if not verified.accepted or verified.payload != candidate.payload:
            raise ValueError("candidate revalidation failed")
        w = self._weights.copy()
        for name, value in p["updates"].items():
            w[:, _NAMES.index(name)] = value
        next_bank = KnowledgeBank(w, self.generation+1)
        self._weights, self._generation = next_bank._weights, next_bank._generation
        return dict(generation=self.generation, model_identity=self.model_identity,
                    changed_keys=sorted(p["updates"]), production_authority=False)

    def rollback(self, snapshot, expected_generation):
        if _generation(expected_generation) != self.generation:
            raise ValueError("stale rollback generation")
        previous = self.restore(snapshot)
        if previous.generation > self.generation:
            raise ValueError("rollback cannot use a future generation")
        next_bank = KnowledgeBank(previous._weights, self.generation+1)
        self._weights, self._generation = next_bank._weights, next_bank._generation
        return dict(generation=self.generation, model_identity=self.model_identity,
                    restored_model_identity=previous.model_identity, production_authority=False)


def build_default_bank():
    return KnowledgeBank()
