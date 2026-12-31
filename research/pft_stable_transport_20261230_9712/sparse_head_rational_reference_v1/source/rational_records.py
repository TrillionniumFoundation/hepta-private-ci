"""Immutable typed records; reference identities are not remote attestations."""
from dataclasses import dataclass, fields
from fractions import Fraction
import hashlib
import json
from rational_arithmetic import ReferenceError, BudgetError, MAX_DIM, ZERO

SCHEMA = "sparse-head-rational-reference-v1"
BUDGET_VERSION = "axes32-owners4-bits512-work100000-v1"
BINDING_NAMES = ("parent", "body", "features", "protection", "numeric_path", "source")


@dataclass(frozen=True)
class Context:
    bindings: tuple
    prefix_ids: tuple
    protection_ids: tuple
    edited_rows: tuple
    targets: tuple
    prefix_weights: tuple
    owners: tuple
    schema: str = SCHEMA
    objective: str = "forward_KL_then_min_Frobenius"
    storage: str = "exact_rational_reference"
    bias: str = "fixed"
    temperature: str = "1"
    budget_version: str = BUDGET_VERSION


@dataclass(frozen=True)
class Projection:
    context: Context
    prefix_index: int
    parent_digest: str
    edited_rows: tuple
    p_compressed: tuple
    q_compressed: tuple
    q_full: tuple
    target_probability: Fraction
    competitor_ids: tuple
    a: tuple
    active: tuple
    ties: tuple
    mu: tuple
    normalization_multiplier: Fraction
    exp_logit_shift: tuple
    logit_shift: object = None
    numeric_kl: object = None


@dataclass(frozen=True)
class PhysicalStatistic:
    context: Context
    owner: str
    coordinates: tuple
    block_digest: str
    A: tuple
    Q: tuple
    M: tuple
    role: str = "physical_feature_gram_statistics"
    axes: tuple = ("target,target", "protection,protection", "protection,target")


@dataclass(frozen=True)
class CommonSolution:
    context: Context
    statistic_digests: tuple
    A: tuple
    Q: tuple
    M: tuple
    T: tuple
    G: tuple
    G_inverse: tuple
    protection_rank: int
    pivots: tuple
    selection: str = "rref_free_zero_solution_of_QT_equals_M"


@dataclass(frozen=True)
class OwnerCoefficients:
    context: Context
    owner: str
    coordinates: tuple
    local_statistic_digest: str
    common_solution_digest: str
    E: tuple


RECORD_TYPES = (Context, Projection, PhysicalStatistic, CommonSolution, OwnerCoefficients)


def _safe(value):
    if type(value) is Fraction:
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) in RECORD_TYPES:
        return {"record_type": type(value).__name__,
                **{f.name: _safe(getattr(value, f.name)) for f in fields(value)}}
    if type(value) is tuple:
        return [_safe(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: _safe(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise ReferenceError("UNSUPPORTED_CANONICAL_TYPE")


def canonical(value, work, cap=65536):
    work.step("canonical_encodings")
    raw = json.dumps(_safe(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    work.counts["canonical_bytes_encoded"] = work.counts.get("canonical_bytes_encoded", 0) + len(raw)
    if len(raw) > cap:
        raise BudgetError("CANONICAL_MESSAGE_BYTES")
    return raw


def digest(value, work, cap=65536):
    raw = canonical(value, work, cap)
    work.step("sha256_calls")
    work.counts["sha256_bytes"] = work.counts.get("sha256_bytes", 0) + len(raw)
    return hashlib.sha256(raw).hexdigest()


def require_digest(x):
    return type(x) is str and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def identifiers(x, size, label):
    if type(x) is not tuple or len(x) != size:
        raise ReferenceError(label)
    if any(type(v) is not str or not 1 <= len(v) <= 64 or not v.isascii() for v in x):
        raise ReferenceError(label)
    if len(set(x)) != len(x):
        raise ReferenceError(label)


def validate_context(context, work):
    work.step("context_validations")
    if type(context) is not Context:
        raise ReferenceError("CONTEXT_TYPE")
    if (context.schema, context.objective, context.storage, context.bias, context.temperature, context.budget_version) != (
            SCHEMA, "forward_KL_then_min_Frobenius", "exact_rational_reference", "fixed", "1", BUDGET_VERSION):
        raise ReferenceError("CONTEXT_SEMANTICS")
    if type(context.bindings) is not tuple or len(context.bindings) != len(BINDING_NAMES):
        raise ReferenceError("CONTEXT_BINDINGS")
    if tuple(x[0] for x in context.bindings if type(x) is tuple and len(x) == 2) != BINDING_NAMES:
        raise ReferenceError("CONTEXT_BINDING_NAMES")
    if any(not require_digest(x[1]) for x in context.bindings):
        raise ReferenceError("CONTEXT_BINDING_DIGEST")
    if type(context.prefix_ids) is not tuple or type(context.protection_ids) is not tuple:
        raise ReferenceError("CONTEXT_AXES")
    n, m = len(context.prefix_ids), len(context.protection_ids)
    if not (1 <= n <= MAX_DIM and 1 <= m <= MAX_DIM):
        raise ReferenceError("CONTEXT_AXIS_LIMIT")
    identifiers(context.prefix_ids, n, "PREFIX_IDENTITIES")
    identifiers(context.protection_ids, m, "PROTECTION_IDENTITIES")
    if type(context.edited_rows) is not tuple or not 1 <= len(context.edited_rows) <= 3:
        raise ReferenceError("EDIT_ROW_COUNT")
    if any(type(j) is not int or not 0 <= j < 2**31 for j in context.edited_rows):
        raise ReferenceError("EDIT_ROW_IDENTITIES")
    if len(set(context.edited_rows)) != len(context.edited_rows):
        raise ReferenceError("DUPLICATE_EDIT_ROW")
    if type(context.targets) is not tuple or len(context.targets) != n or any(type(t) is not int or t not in context.edited_rows for t in context.targets):
        raise ReferenceError("TARGET_IDENTITIES")
    if type(context.prefix_weights) is not tuple or len(context.prefix_weights) != n:
        raise ReferenceError("PREFIX_WEIGHTS")
    for weight in context.prefix_weights:
        if type(weight) is not Fraction or not work.lt(ZERO, work.value(weight)):
            raise ReferenceError("POSITIVE_PREFIX_WEIGHTS")
    if type(context.owners) is not tuple or not 1 <= len(context.owners) <= 4:
        raise ReferenceError("OWNER_ROSTER")
    owner_ids, coordinates = [], []
    for item in context.owners:
        work.step("owner_validations")
        if type(item) is not tuple or len(item) != 2:
            raise ReferenceError("OWNER_RECORD")
        owner, coords = item
        identifiers((owner,), 1, "OWNER_ID")
        if type(coords) is not tuple or not 1 <= len(coords) <= MAX_DIM or any(type(x) is not int for x in coords):
            raise ReferenceError("OWNER_COORDINATES")
        owner_ids.append(owner)
        coordinates.extend(coords)
    if len(set(owner_ids)) != len(owner_ids) or len(coordinates) > 128 or sorted(coordinates) != list(range(len(coordinates))):
        raise ReferenceError("OWNER_PARTITION")
    canonical(context, work)
    return n, m


def owner_coordinates(context, owner):
    for expected_owner, coordinates in context.owners:
        if type(owner) is str and owner == expected_owner:
            return coordinates
    raise ReferenceError("UNKNOWN_OWNER")
