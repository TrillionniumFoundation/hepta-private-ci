"""Exact integer vector checking for a separate randomized Gram profile.

Original Typed admission and deterministic source verification are unchanged.
Callers supply source-admitted integers. This module checks ranges, not origin.
"""
from dataclasses import dataclass
import hashlib
import json
import os
import time

PROFILE = "pft.local-dyadic-gram.random-vector.reference.v1"
MAX_ROWS, MAX_COLUMNS = 32, 33
SOURCE_BITS, WEIGHT_BITS, GRAM_BITS, CHALLENGE_BITS = 62, 52, 181, 128


def need(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class PreparedGram:
    weights: tuple
    rows: tuple
    upper: tuple
    source_identity: str
    claim_sha256: str

    @property
    def m(self):
        return len(self.weights)

    @property
    def k(self):
        return len(self.rows[0])


def prepare(weights, rows, upper, source_identity):
    """Copy, check, and freeze all arithmetic inputs before any challenge."""
    need(type(weights) in (list, tuple) and type(rows) in (list, tuple), "row containers")
    weights = tuple(weights)
    need(1 <= len(weights) == len(rows) <= MAX_ROWS, "row count")
    need(all(type(row) in (list, tuple) for row in rows), "row container")
    rows = tuple(tuple(row) for row in rows)
    k = len(rows[0])
    need(1 <= k <= MAX_COLUMNS and all(len(row) == k for row in rows), "column count")
    need(all(type(n) is int and 0 <= n < (1 << WEIGHT_BITS) for n in weights), "weight range")
    need(all(type(z) is int and abs(z) < (1 << SOURCE_BITS) for row in rows for z in row), "source range")
    need(type(upper) in (list, tuple), "upper container")
    upper = tuple(upper)
    need(len(upper) == k * (k + 1) // 2, "upper length")
    need(all(type(g) is int and abs(g) < (1 << GRAM_BITS) for g in upper), "Gram range")
    index = 0
    for j in range(k):
        need(upper[index] >= 0, "negative claimed diagonal")
        index += k - j
    need(type(source_identity) is str and len(source_identity) == 64 and
         all(c in "0123456789abcdef" for c in source_identity), "source identity")
    raw = json.dumps({"profile": PROFILE, "source_identity": source_identity,
                      "weights": weights, "rows": rows, "upper": upper},
                     sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return PreparedGram(weights, rows, upper, source_identity, hashlib.sha256(raw).hexdigest())


def _probe_prepared(claim, challenge):
    """Internal fixed-vector arithmetic; no probabilistic statement by itself."""
    need(type(claim) is PreparedGram, "prepared claim")
    need(type(challenge) is tuple and len(challenge) == claim.k and
         all(type(r) is int and 0 <= r < (1 << CHALLENGE_BITS) for r in challenge), "challenge range")
    m, k = claim.m, claim.k
    lhs, cursor = [0] * k, 0
    for j in range(k):
        for l in range(j, k):
            g = claim.upper[cursor]
            cursor += 1
            lhs[j] += g * challenge[l]
            if l != j:
                lhs[l] += g * challenge[j]
    rhs = [0] * k
    largest_dot_bits = largest_weighted_dot_bits = 0
    for n, row in zip(claim.weights, claim.rows):
        dot = 0
        for z, r in zip(row, challenge):
            dot += z * r
        need(abs(dot) < (1 << 196), "source-vector dot bound")
        weighted_dot = n * dot
        need(abs(weighted_dot) < (1 << 248), "weighted dot bound")
        largest_dot_bits = max(largest_dot_bits, abs(dot).bit_length())
        largest_weighted_dot_bits = max(largest_weighted_dot_bits, abs(weighted_dot).bit_length())
        for j, z in enumerate(row):
            rhs[j] += z * weighted_dot
    need(cursor == k * (k + 1) // 2, "incomplete upper read")
    need(all(abs(v) < (1 << 315) for v in lhs + rhs), "vector output bound")
    mismatch = [j for j, (a, b) in enumerate(zip(lhs, rhs)) if a != b]
    return {
        "arithmetic_pass": not mismatch, "mismatching_coordinates": mismatch,
        "rows": m, "augmented_columns": k,
        "completed_integer_multiplications": k * k + 2 * m * k + m,
        "completed_integer_additions": k * k + 2 * m * k,
        "coordinate_equalities_checked": k,
        "counts_interpretation": "Fixed loop counts after complete return; not machine instructions.",
        "largest_final_dot_bits": largest_dot_bits,
        "largest_final_weighted_dot_bits": largest_weighted_dot_bits,
        "largest_final_lhs_bits": max(abs(v).bit_length() for v in lhs),
        "largest_final_rhs_bits": max(abs(v).bit_length() for v in rhs),
        "native_hia_execution": False,
    }


def fresh_check(weights, rows, upper, source_identity):
    """Freeze first, then sample one 128-bit coordinate per column.

    Probability claims assume independent uniform private entropy. This code
    records the sampling order; it cannot establish the entropy distribution.
    The challenge is returned for the private receipt after this claim is checked.
    """
    t0, c0 = time.perf_counter(), time.process_time()
    claim = prepare(weights, rows, upper, source_identity)
    preparation = {"wall_seconds": time.perf_counter() - t0, "cpu_seconds": time.process_time() - c0}
    t1, c1 = time.perf_counter(), time.process_time()
    raw = os.urandom(16 * claim.k)
    challenge = tuple(int.from_bytes(raw[16*j:16*(j+1)], "little") for j in range(claim.k))
    entropy = {"wall_seconds": time.perf_counter() - t1, "cpu_seconds": time.process_time() - c1,
               "bytes_returned": len(raw), "provider": "os.urandom"}
    t2, c2 = time.perf_counter(), time.process_time()
    result = _probe_prepared(claim, challenge)
    result.update({
        "profile": PROFILE, "claim_sha256": claim.claim_sha256, "source_identity": source_identity,
        "challenge_hex_little_endian": raw.hex(), "challenge_generated_after_freeze": True,
        "preparation_cost": preparation, "entropy_cost": entropy,
        "arithmetic_cost": {"wall_seconds": time.perf_counter() - t2, "cpu_seconds": time.process_time() - c2},
        "false_pass_bound_if_assumptions_hold": {"numerator": "1", "denominator": str(1 << 128)},
        "probability_measured_by_this_run": False, "typed_deterministic_acceptance": False,
        "source_provenance_verified_by_this_module": False,
    })
    return claim, challenge, result


def _recompute_prepared(claim):
    """Direct upper-Gram baseline using the same integers, without JSON/Fraction."""
    need(type(claim) is PreparedGram, "prepared claim")
    m, k = claim.m, claim.k
    upper = [0] * (k * (k + 1) // 2)
    for n, row in zip(claim.weights, claim.rows):
        weighted = [n * z for z in row]
        cursor = 0
        for j in range(k):
            for l in range(j, k):
                upper[cursor] += weighted[j] * row[l]
                cursor += 1
    need(all(abs(g) < (1 << GRAM_BITS) for g in upper), "recomputed Gram bound")
    return tuple(upper), {
        "completed_integer_multiplications": m * k + m * k * (k + 1) // 2,
        "completed_integer_additions": m * k * (k + 1) // 2,
        "counts_interpretation": "Fixed loop counts after complete return; not machine instructions.",
    }
