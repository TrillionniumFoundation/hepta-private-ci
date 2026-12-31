"""Exact F32 LayerNorm/head geometry; no model, torch, or native execution.

The outside row is local index 0. Its identity and genuine unchanged status,
body identity, untied rows, and feature/error contracts are external premises.
fractional_bits <= 128 bounds dyadic grid precision, not integer word width.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from math import isqrt
from typing import Optional

SCHEMA = "pft.layernorm-head-f32-geometry.v1"
MAX_D = 128
MAX_K = 8
MAX_FRACTIONAL_BITS = 128
MAX_EXTERNAL_RATIONAL_BITS = 512
MAX_ROW_ID = (1 << 63) - 1


def _integer(value, name: str, lower: int, upper: int) -> int:
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(name + ": integer outside declared domain")
    return value


def _external_fraction(value, name: str, *, positive: bool) -> Fraction:
    if type(value) is not Fraction:
        raise ValueError(name + ": exact Fraction required")
    if (value <= 0 if positive else value < 0):
        raise ValueError(name + ": invalid sign")
    if (abs(value.numerator).bit_length() > MAX_EXTERNAL_RATIONAL_BITS
            or value.denominator.bit_length() > MAX_EXTERNAL_RATIONAL_BITS):
        raise ValueError(name + ": rational input exceeds bit budget")
    return value


def decode_f32_le(raw: bytes, count: int, label: str = "f32") -> tuple[Fraction, ...]:
    """Decode immutable little-endian bytes directly, without an intermediate float."""
    _integer(count, "count", 0, MAX_D * MAX_K)
    if type(raw) is not bytes or len(raw) != 4 * count:
        raise ValueError(label + ": immutable bytes of exact declared length required")
    result = []
    for index in range(count):
        word = int.from_bytes(raw[4 * index:4 * index + 4], "little", signed=False)
        exponent = (word >> 23) & 0xff
        significand = word & 0x7fffff
        if exponent == 0xff:
            raise ValueError(label + ": non-finite F32 at index " + str(index))
        if exponent == 0:
            shift = -149
        else:
            significand |= 1 << 23
            shift = exponent - 150
        if word >> 31:
            significand = -significand
        if shift >= 0:
            result.append(Fraction(significand << shift, 1))
        else:
            result.append(Fraction(significand, 1 << (-shift)))
    return tuple(result)


def _fraction_record(value: Fraction) -> dict:
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


@dataclass(frozen=True)
class _Bounds:
    bits: int
    lower_integer: int
    upper_integer: int

    def endpoints(self) -> tuple[Fraction, Fraction]:
        scale = 1 << self.bits
        return Fraction(self.lower_integer, scale), Fraction(self.upper_integer, scale)

    def record(self) -> dict:
        return {
            "fractional_bits": self.bits,
            "lower_numerator": str(self.lower_integer),
            "upper_numerator": str(self.upper_integer),
            "denominator": str(1 << self.bits),
        }


def _outward(lower: Fraction, upper: Fraction, bits: int) -> _Bounds:
    if not Fraction(0) <= lower <= upper:
        raise ArithmeticError("nonnegative interval invariant failed")
    scale = 1 << bits
    low = (lower.numerator * scale) // lower.denominator
    un = upper.numerator * scale
    high = (un + upper.denominator - 1) // upper.denominator
    return _Bounds(bits, low, high)


def _sqrt_outward(value: Fraction, bits: int) -> _Bounds:
    if value < 0:
        raise ArithmeticError("negative exact square-root argument")
    scaled_numerator = value.numerator << (2 * bits)
    lower = isqrt(scaled_numerator // value.denominator)
    exact = lower * lower * value.denominator == scaled_numerator
    return _Bounds(bits, lower, lower if exact else lower + 1)


def _maximum_record(entries: list[tuple[tuple[int, int], _Bounds]],
                    temperature: Fraction, bits: int) -> dict:
    low = max(bound.lower_integer for _, bound in entries)
    high = max(bound.upper_integer for _, bound in entries)
    bound = _Bounds(bits, low, high)
    lo, hi = bound.endpoints()
    upper_pair = next(pair for pair, b in entries if b.upper_integer == high)
    possible_pairs = [list(pair) for pair, b in entries if b.upper_integer >= low]
    return {
        "radius": bound.record(),
        "squared_radius": _outward(lo * lo, hi * hi, bits).record(),
        "hoeffding_kl_bound_value": _outward(
            lo * lo / (8 * temperature * temperature),
            hi * hi / (8 * temperature * temperature), bits
        ).record(),
        "upper_endpoint_attaining_pair": list(upper_pair),
        "possibly_maximizing_pairs": possible_pairs,
        "unique_maximizing_pair_certified_by_intervals": len(possible_pairs) == 1,
        "interval_scope": "encloses the stated radius/bound formula; not actual native KL",
    }


def verify_geometry(
    *, d: int, k: int, gamma: bytes, beta: bytes,
    parent_rows: bytes, candidate_rows: bytes,
    edited_row_ids: tuple[int, ...], outside_row_id: int,
    temperature: Fraction, fractional_bits: int = 64,
    feature_l2_error: Optional[Fraction] = None,
    logit_oscillation_error: Optional[Fraction] = None,
) -> dict:
    """Enclose a structural LayerNorm-family radius from exact stored F32 values.

    This function does not verify model identity, aliases, an outside row,
    actual feature reachability, a native error bound, or a deployment gate.
    """
    _integer(d, "d", 1, MAX_D)
    _integer(k, "k", 1, MAX_K)
    _integer(fractional_bits, "fractional_bits", 0, MAX_FRACTIONAL_BITS)
    _integer(outside_row_id, "outside_row_id", 0, MAX_ROW_ID)
    if type(edited_row_ids) is not tuple or len(edited_row_ids) != k:
        raise ValueError("edited_row_ids: exact immutable tuple of length k required")
    for row_id in edited_row_ids:
        _integer(row_id, "edited_row_id", 0, MAX_ROW_ID)
    if len(set(edited_row_ids)) != k or outside_row_id in edited_row_ids:
        raise ValueError("row identities must be distinct, including outside")
    tau = _external_fraction(temperature, "temperature", positive=True)
    nu = (Fraction(0) if feature_l2_error is None else
          _external_fraction(feature_l2_error, "feature_l2_error", positive=False))
    eta = (Fraction(0) if logit_oscillation_error is None else
           _external_fraction(logit_oscillation_error,
                              "logit_oscillation_error", positive=False))

    # All byte fields are length-checked and decoded before pair arithmetic.
    gamma_values = decode_f32_le(gamma, d, "gamma")
    beta_values = decode_f32_le(beta, d, "beta")
    parent_values = decode_f32_le(parent_rows, d * k, "parent_rows")
    candidate_values = decode_f32_le(candidate_rows, d * k, "candidate_rows")
    deltas = (tuple(Fraction(0) for _ in range(d)),) + tuple(
        tuple(candidate_values[row * d + col] - parent_values[row * d + col]
              for col in range(d))
        for row in range(k)
    )
    row_ids = (outside_row_id,) + edited_row_ids
    pairs = []
    ideal_entries = []
    feature_entries = []
    total_entries = []
    for i in range(1, k + 1):
        for j in range(i):
            pair = (i, j)
            v = tuple(deltas[i][col] - deltas[j][col] for col in range(d))
            gamma_v = tuple(gamma_values[col] * v[col] for col in range(d))
            centered_sum = sum(gamma_v, Fraction(0))
            q = (d * sum((x * x for x in gamma_v), Fraction(0))
                 - centered_sum * centered_sum)
            if q < 0:
                raise ArithmeticError("exact centered-sphere q must be nonnegative")
            a = abs(sum((v[col] * beta_values[col] for col in range(d)), Fraction(0)))
            v_norm_squared = sum((x * x for x in v), Fraction(0))
            sqrt_q = _sqrt_outward(q, fractional_bits)
            q_lo, q_hi = sqrt_q.endpoints()
            ideal = _outward(a + q_lo, a + q_hi, fractional_bits)
            if nu:
                norm_lo, norm_hi = _sqrt_outward(
                    v_norm_squared, fractional_bits).endpoints()
                feature = _outward(a + q_lo + nu * norm_lo,
                                   a + q_hi + nu * norm_hi, fractional_bits)
            else:
                feature = ideal
            f_lo, f_hi = feature.endpoints()
            total = _outward(f_lo + eta, f_hi + eta, fractional_bits)
            ideal_entries.append((pair, ideal))
            feature_entries.append((pair, feature))
            total_entries.append((pair, total))
            pairs.append({
                "pair_indices": list(pair),
                "row_ids": [row_ids[i], row_ids[j]],
                "a": _fraction_record(a),
                "q": _fraction_record(q),
                "v_norm_squared": _fraction_record(v_norm_squared),
                "sqrt_q": sqrt_q.record(),
                "ideal_radius": ideal.record(),
                "feature_envelope_radius": feature.record(),
                "total_envelope_radius": total.record(),
            })

    raw_fields = {
        "gamma": gamma, "beta": beta,
        "parent_rows": parent_rows, "candidate_rows": candidate_rows,
    }
    pair_count = k * (k + 1) // 2
    return {
        "schema": SCHEMA,
        "scope": "exact stored-F32 structural LayerNorm/head geometry only",
        "d": d, "k": k, "fractional_bits": fractional_bits,
        "temperature": _fraction_record(tau),
        "outside_index": 0, "row_ids": list(row_ids),
        "input_identity": {
            name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                   "encoding": "finite-f32-little-endian"}
            for name, raw in raw_fields.items()
        },
        "delta_semantics": "exact Fraction(candidate F32) - Fraction(parent F32); no F32 subtraction",
        "optional_errors": {
            "feature_l2_error": {
                "supplied": feature_l2_error is not None,
                "value": None if feature_l2_error is None else _fraction_record(nu),
                "external_bound_verified_here": False,
            },
            "logit_oscillation_error": {
                "supplied": logit_oscillation_error is not None,
                "value": None if logit_oscillation_error is None else _fraction_record(eta),
                "external_bound_verified_here": False,
            },
        },
        "native_error_bound_proved": False,
        "external_assumptions_not_verified_here": [
            "Parent and candidate share the declared body and feature definition.",
            "Provided physical row identities are correct and untied as required.",
            "Outside index 0 denotes a genuinely unchanged physical vocabulary row.",
            "The actual ideal feature set is contained in beta + Gamma {z: sum z=0, ||z||<=sqrt(d)}.",
            "Any supplied nu and eta are valid for the adopted edit and intended domain.",
        ],
        "pairs": pairs,
        "maxima": {
            "ideal": _maximum_record(ideal_entries, tau, fractional_bits),
            "with_feature_bound": _maximum_record(feature_entries, tau, fractional_bits),
            "with_feature_and_logit_bounds": _maximum_record(total_entries, tau, fractional_bits),
        },
        "formula_work_counts": {
            "decoded_f32_values_on_success": 2 * d * (1 + k),
            "exact_candidate_minus_parent_subtractions": d * k,
            "pairs": pair_count,
            "coordinate_pair_visits": d * pair_count,
            "coordinate_fraction_products": 4 * d * pair_count,
            "additional_q_products": 2 * pair_count,
            "isqrt_calls": pair_count * (1 + int(bool(nu))),
            "scope": "loop formula counts; excludes rational reduction and interval/output arithmetic",
        },
        "not_claimed": [
            "Actual body reachability of every structural feature",
            "Native LayerNorm/readout/softmax numerical correctness",
            "A lower bound on actual KL from the lower endpoint of a bound formula",
            "Endpoint/protection/quality/deployment acceptance or model-identifiability",
        ],
    }

