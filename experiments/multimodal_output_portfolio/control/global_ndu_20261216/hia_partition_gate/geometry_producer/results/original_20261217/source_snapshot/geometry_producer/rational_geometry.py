"""Finite exact-rational geometry bounds for the existing HIA STOP gate.

This computes a conditional bound; it does not establish external model,
coverage, cost or numeric-error premises and never supplies bounds_valid=True.
Import as a repository package. No native call, model query or float arithmetic.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

from ..quantization_bridge.partition_quantization import PartitionBounds, quantize_bounds

MAX_DIMENSION = 768
MAX_ENDPOINTS = 64
MAX_INPUT_BITS = 256
MAX_WORK_BITS = 4096
MAX_SQRT_BITS = 256
QUANTIZER_GIT_BLOB = "99e9b2fb1b982166f6da0fb5fafd22f512ee1a73"
BINDING_KEYS = (
    "objective", "model", "state", "coverage", "cost_ledger",
    "vector_provenance", "quality_error",
)


def _checked(value, name, limit=MAX_WORK_BITS):
    if type(value) is not Fraction:
        raise TypeError(name + " must be an exact Fraction")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > limit:
        raise ValueError(name + " exceeds the rational bit cap")
    return value


def _input(value, name):
    return _checked(value, name, MAX_INPUT_BITS)


def _vector(value, name, dimension=None):
    if type(value) is not tuple:
        raise TypeError(name + " must be an immutable tuple")
    if not 1 <= len(value) <= MAX_DIMENSION or (dimension is not None and len(value) != dimension):
        raise ValueError(name + " has an invalid dimension")
    for component in value:
        _input(component, name + " component")
    return value


def _inner(left, right):
    total = Fraction(0)
    for a, b in zip(left, right):
        total = _checked(total + _checked(a * b, "inner product term"), "inner product")
    return total


def _sqrt_bounds(value, bits):
    """Return exact rationals lo <= sqrt(value) <= hi without binary floats."""
    _checked(value, "square-root argument")
    if value < 0:
        raise ValueError("negative square-root argument")
    n, d = value.numerator, value.denominator
    rn, rd = isqrt(n), isqrt(d)
    if rn * rn == n and rd * rd == d:
        root = Fraction(rn, rd)
        return root, root
    scale = 1 << bits
    k = isqrt((n * scale * scale) // d)
    lo, hi = Fraction(k, scale), Fraction(k + 1, scale)
    if not lo * lo <= value <= hi * hi:
        raise ArithmeticError("invalid square-root enclosure")
    return _checked(lo, "sqrt lower"), _checked(hi, "sqrt upper")


@dataclass(frozen=True, slots=True)
class Endpoint:
    """One declared suffix endpoint; fee is additional unpaid cost versus STOP."""
    endpoint_id: int
    raw_vector: tuple
    additional_remaining_fee_lower: Fraction
    quality_error: Fraction


@dataclass(frozen=True, slots=True)
class EndpointBound:
    endpoint: Endpoint
    norm_sq: Fraction
    dot: Fraction
    norm_product_sqrt_lower: Fraction
    norm_product_sqrt_upper: Fraction
    cosine_lower: Fraction
    distance_upper: Fraction
    margin_lower: Fraction

    def record(self):
        return {
            "endpoint_id": self.endpoint.endpoint_id,
            "raw_vector": [str(x) for x in self.endpoint.raw_vector],
            "additional_remaining_fee_lower": str(self.endpoint.additional_remaining_fee_lower),
            "quality_error": str(self.endpoint.quality_error),
            "norm_sq": str(self.norm_sq), "dot_with_stop": str(self.dot),
            "norm_product_sqrt_lower": str(self.norm_product_sqrt_lower),
            "norm_product_sqrt_upper": str(self.norm_product_sqrt_upper),
            "cosine_lower": str(self.cosine_lower),
            "distance_upper": str(self.distance_upper),
            "margin_lower": str(self.margin_lower),
        }


@dataclass(frozen=True, slots=True)
class GeometryBounds:
    stop_vector: tuple
    stop_norm_sq: Fraction
    stop_quality_error: Fraction
    eta: Fraction
    sqrt_bits: int
    margin_lower: Fraction
    endpoints: tuple
    source_bindings: tuple
    quantized: PartitionBounds

    def record(self):
        return {
            "schema": "hepta.finite-rational-stop-geometry.v1",
            "stop_vector": [str(x) for x in self.stop_vector],
            "stop_norm_sq": str(self.stop_norm_sq),
            "stop_quality_error": str(self.stop_quality_error),
            "eta": str(self.eta), "margin_lower": str(self.margin_lower),
            "endpoint_count": len(self.endpoints), "dimension": len(self.stop_vector),
            "sqrt_bits": self.sqrt_bits,
            "bit_caps": {"input": MAX_INPUT_BITS, "stored_work": MAX_WORK_BITS},
            "source_bindings": dict(self.source_bindings),
            "bindings_are_caller_labels_not_verified": True,
            "required_external_conditions": [
                "The declared bank covers every feasible continuation terminal for this same root, model, state and objective.",
                "All raw vectors and the unknown target are nonzero; quality is the common normalized cosine score (1+dot)/2.",
                "Each quality_error uniformly bounds actual quality minus the exact represented-vector score in absolute value.",
                "Each fee lower bounds additional unpaid cost versus immediate STOP; common sunk computation is removed.",
                "All model, vector, coverage, cost and error provenance is independently admitted before setting bounds_valid.",
            ],
            "normalization": {
                "common_positive_scale": "1 / Z_STOP",
                "source_stop_upper": "1",
                "cross_root_or_cross_prompt_objective_equivalence_claimed": False,
            },
            "endpoints": [row.record() for row in self.endpoints],
            "outward_quantization": self.quantized.record(),
            "quantizer_reference_git_blob": QUANTIZER_GIT_BLOB,
            "dependency_identity_verified_at_runtime": False,
            "external_admission_established_here": False,
            "bounds_valid": None,
            "native_execution_performed_here": False,
        }


def geometry_bounds(
    stop_vector, endpoints, *, expected_terminal_count, stop_quality_error,
    eta, unit, source_bindings, sqrt_bits=128,
):
    """Produce relative partition bounds for a declared complete finite bank.

    The caller supplies Fraction inputs, explicit error bounds, a common unit,
    and provenance labels. Structural checks do not prove real-world coverage.
    Access quantized.arguments(..., bounds_valid=...) only after external
    admission; this function never calls it or decides bounds_valid.
    """
    stop_vector = _vector(stop_vector, "STOP vector")
    if type(expected_terminal_count) is not int or not 1 <= expected_terminal_count <= MAX_ENDPOINTS:
        raise ValueError("expected_terminal_count must be an integer in [1, 64]")
    if type(endpoints) is not tuple or len(endpoints) != expected_terminal_count:
        raise ValueError("endpoint tuple must match the explicitly declared terminal count")
    if type(sqrt_bits) is not int or not 1 <= sqrt_bits <= MAX_SQRT_BITS:
        raise ValueError("sqrt_bits must be an integer in [1, 256]")
    if type(source_bindings) is not dict or len(source_bindings) != len(BINDING_KEYS) or set(source_bindings) != set(BINDING_KEYS):
        raise ValueError("all seven explicit source bindings are required")
    for key in BINDING_KEYS:
        text = source_bindings[key]
        if type(text) is not str or len(text) > 256 or not text.strip():
            raise ValueError("source binding must be a nonempty bounded string: " + key)
    e0 = _input(stop_quality_error, "STOP quality error")
    eta, unit = _input(eta, "eta"), _input(unit, "unit")
    if e0 < 0 or eta <= 0 or unit <= 0:
        raise ValueError("nonnegative error, positive eta and unit required")
    n0 = _inner(stop_vector, stop_vector)
    if n0 == 0:
        raise ValueError("STOP vector must be nonzero")
    rows = []
    for position, endpoint in enumerate(endpoints, 1):
        if type(endpoint) is not Endpoint or type(endpoint.endpoint_id) is not int or endpoint.endpoint_id != position:
            raise ValueError("endpoint IDs must be exactly the ordered contiguous sequence 1..K")
        vector = _vector(endpoint.raw_vector, "endpoint vector", len(stop_vector))
        fee = _input(endpoint.additional_remaining_fee_lower, "additional remaining fee lower")
        ej = _input(endpoint.quality_error, "endpoint quality error")
        if ej < 0:
            raise ValueError("endpoint quality error must be nonnegative")
        nj = _inner(vector, vector)
        if nj == 0:
            raise ValueError("every endpoint vector must be nonzero")
        dot = _inner(stop_vector, vector)
        product = _checked(n0 * nj, "norm-square product")
        if dot * dot > product:
            raise ArithmeticError("exact Cauchy-Schwarz invariant failed")
        lo, hi = _sqrt_bounds(product, sqrt_bits)
        if hi <= 0:
            raise ArithmeticError("positive norm product requires positive sqrt upper")
        if dot >= 0:
            cosine_lower = dot / hi
        elif lo > 0:
            cosine_lower = dot / lo
        else:
            cosine_lower = Fraction(-1)
        cosine_lower = _checked(max(Fraction(-1), min(Fraction(1), cosine_lower)), "cosine lower")
        d2_upper = _checked((1 - cosine_lower) / 2, "distance square upper")
        _, distance_upper = _sqrt_bounds(d2_upper, sqrt_bits)
        distance_upper = min(Fraction(1), distance_upper)
        margin = _checked(_checked(fee - distance_upper, "fee minus distance") - e0 - ej, "margin")
        rows.append(EndpointBound(endpoint, nj, dot, lo, hi, cosine_lower, distance_upper, margin))
    margin = min(row.margin_lower for row in rows)
    linear_lower = _checked(1 + _checked(eta * margin, "eta times margin"), "relative lower")
    lower = max(Fraction(0), linear_lower)
    quantized = quantize_bounds(Fraction(1), lower, unit)
    return GeometryBounds(
        stop_vector, n0, e0, eta, sqrt_bits, margin, tuple(rows),
        tuple((key, source_bindings[key]) for key in BINDING_KEYS), quantized,
    )

