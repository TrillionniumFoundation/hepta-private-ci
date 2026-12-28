"""Source-only V96 exact row-reduction reference.

No top-level scientific analysis, model/solver calls, candidate generation or I/O.
Not an admitted worker: a later source-bound wrapper must pin the saved arrays,
input mapping, resource counters, all original validation and output collection.
This module preserves original row indices; it does not recode a reduced RHS.
"""
from fractions import Fraction
from hashlib import sha256
from math import gcd

N_COMPARISONS = 18_251
N_EPIGRAPH = 310
N_ROWS = N_COMPARISONS + N_EPIGRAPH
N_PHYSICAL = 155
N_COLUMNS = 311
ROW_BYTES = 8 * N_COLUMNS
TAU = Fraction(1, 1 << 20)
MAX_CANONICAL_COMPARISONS = 2 * N_COMPARISONS
ZERO_AUX = bytes(8 * 155)


class ReductionLimit(RuntimeError):
    pass


def dyadic(word):
    """Decode one exact little-endian finite IEEE754 binary64 word: n * 2**e."""
    if type(word) is not bytes or len(word) != 8:
        raise ValueError("finite f64 word bytes")
    bits = int.from_bytes(word, "little")
    exponent = (bits >> 52) & 0x7ff
    fraction = bits & ((1 << 52) - 1)
    if exponent == 0x7ff:
        raise ValueError("nonfinite coefficient")
    if exponent == 0:
        magnitude, power = fraction, -1074
    else:
        magnitude, power = (1 << 52) | fraction, exponent - 1075
    if magnitude == 0:
        return (0, 0)  # +/-0 values coincide; original bytes are still retained.
    low = (magnitude & -magnitude).bit_length() - 1
    magnitude >>= low
    power += low
    return (-magnitude if bits >> 63 else magnitude, power)


def rational(pair):
    n, e = pair
    return Fraction(n << e, 1) if e >= 0 else Fraction(n, 1 << (-e))


def ratio_json(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def directed_digest(primitive):
    """Digest indexes candidates only. Matching digests never prove equality."""
    h = sha256(b"V96-directed-primitive-155-v1\0")
    for integer in primitive:
        magnitude = abs(integer)
        raw = magnitude.to_bytes((magnitude.bit_length() + 7) // 8, "big")
        h.update(bytes((1 if integer < 0 else 0,)))
        h.update(len(raw).to_bytes(4, "big"))
        h.update(raw)
    return h.digest()


def reduce_comparisons(array_a, array_b, objective, check_budget, emit_prefix):
    """Return original kept rows and exact reduction records, never new floats.

    array_a: original saved C-order little-endian f64 [18561,311] bytes.
    array_b: original saved little-endian f64 [18561] bytes.
    objective: original saved little-endian f64 [311] bytes.
    check_budget: mandatory owner callback; no implicit relaxed default.

    Fixed tau and all boxes remain the original request's responsibility.
    Every retained row, including all 310 epigraph rows, is copied by index
    directly from array_a/array_b. Objective is returned by byte identity.
    The outer wrapper must preserve all other bounds and exact endpoint gates.
    """
    if type(array_a) is not bytes or len(array_a) != N_ROWS * ROW_BYTES:
        raise ValueError("saved A shape")
    if type(array_b) is not bytes or len(array_b) != N_ROWS * 8:
        raise ValueError("saved b shape")
    if type(objective) is not bytes or len(objective) != N_COLUMNS * 8:
        raise ValueError("saved objective shape")
    if not callable(check_budget) or not callable(emit_prefix):
        raise ValueError("explicit budget callback required")

    counts = {"original_rows": 0, "canonicalizations": 0,
              "physical_words_decoded": 0, "exact_vector_comparisons": 0,
              "zero_true": 0, "zero_false": 0}
    records, groups, digest_buckets = [], [], {}
    max_canonicalizations = N_COMPARISONS + MAX_CANONICAL_COMPARISONS

    def canonical(row_id):
        check_budget()
        counts["canonicalizations"] += 1
        if counts["canonicalizations"] > max_canonicalizations:
            raise ReductionLimit("canonicalization cap")
        start = row_id * ROW_BYTES
        # Source construction has exact +0 in omitted auxiliary columns.
        # Reject even unexpected -0 instead of assuming auxiliary coverage.
        if array_a[start + 8 * 156:start + ROW_BYTES] != ZERO_AUX:
            raise ValueError("nonzero or noncanonical omitted auxiliary word")
        pairs = []
        for column in range(N_PHYSICAL):
            if column % 16 == 0:
                check_budget()
            offset = start + 8 * column
            pairs.append(dyadic(array_a[offset:offset + 8]))
            counts["physical_words_decoded"] += 1
        nonzero = [pair for pair in pairs if pair[0] != 0]
        if not nonzero:
            return None, None
        minimum_power = min(pair[1] for pair in nonzero)
        integers = tuple(0 if n == 0 else n << (e - minimum_power)
                         for n, e in pairs)
        divisor = 0
        for integer in integers:
            divisor = gcd(divisor, abs(integer))
        if divisor <= 0:
            raise AssertionError("positive gcd")
        primitive = tuple(integer // divisor for integer in integers)
        alpha = rational((divisor, minimum_power))
        if alpha <= 0:
            raise AssertionError("positive multiplier")
        return primitive, alpha

    for row_id in range(N_COMPARISONS):
        check_budget()
        if row_id % 128 == 0:
            emit_prefix({"completed_input_rows":row_id,"groups_so_far":len(groups),"counts":dict(counts)})
        counts["original_rows"] += 1
        start = row_id * ROW_BYTES
        a_tau = rational(dyadic(array_a[start + 8 * N_PHYSICAL:
                                        start + 8 * (N_PHYSICAL + 1)]))
        rhs = rational(dyadic(array_b[8 * row_id:8 * (row_id + 1)]))
        effective_rhs = rhs - a_tau * TAU
        primitive, alpha = canonical(row_id)
        if primitive is None:
            true = effective_rhs >= 0
            counts["zero_true" if true else "zero_false"] += 1
            records.append({"row_id": row_id,
                            "kind": "constant_true" if true else "constant_false",
                            "effective_rhs": effective_rhs})
            continue
        threshold = effective_rhs / alpha
        digest = directed_digest(primitive)
        matching = None
        for group_id in digest_buckets.get(digest, ()):
            check_budget()
            counts["exact_vector_comparisons"] += 1
            if counts["exact_vector_comparisons"] > MAX_CANONICAL_COMPARISONS:
                raise ReductionLimit("exact comparison cap")
            representative = groups[group_id]["representative"]
            other_primitive, unused_alpha = canonical(representative)
            if primitive == other_primitive:
                matching = group_id
                break
        if matching is None:
            matching = len(groups)
            groups.append({"representative": row_id,
                           "threshold": threshold, "alpha": alpha,
                           "effective_rhs": effective_rhs, "digest": digest})
            digest_buckets.setdefault(digest, []).append(matching)
        else:
            group = groups[matching]
            # Iteration order is original row ID ascending: equal threshold
            # therefore retains the lower original row ID deterministically.
            if threshold < group["threshold"]:
                group.update(representative=row_id, threshold=threshold,
                             alpha=alpha, effective_rhs=effective_rhs)
        records.append({"row_id": row_id, "kind": "nonzero", "group": matching,
                        "alpha": alpha, "effective_rhs": effective_rhs})

    check_budget()
    emit_prefix({"completed_input_rows":N_COMPARISONS,"groups_so_far":len(groups),"counts":dict(counts)})
    kept = {group["representative"] for group in groups}
    # A false constant remains an original impossible row; never discard it.
    kept.update(record["row_id"] for record in records
                if record["kind"] == "constant_false")
    kept.update(range(N_COMPARISONS, N_ROWS))
    proofs = []
    for record in records:
        check_budget()
        row_id, kind = record["row_id"], record["kind"]
        if kind != "nonzero":
            proofs.append({"row_id": row_id, "kind": kind,
                           "kept": kind == "constant_false",
                           "effective_rhs_exact": ratio_json(
                               record["effective_rhs"])})
            continue
        group = groups[record["group"]]
        multiplier = record["alpha"] / group["alpha"]
        slack = record["effective_rhs"] - multiplier * group["effective_rhs"]
        if multiplier <= 0 or slack < 0:
            raise AssertionError("exact directed implication")
        proofs.append({"row_id": row_id, "kind": kind,
                       "representative": group["representative"],
                       "kept": row_id == group["representative"],
                       "positive_multiplier_exact": ratio_json(multiplier),
                       "effective_rhs_slack_exact": ratio_json(slack),
                       "directed_digest_hex": group["digest"].hex()})
    check_budget()
    return {
        "schema": "v96-original-word-directed-row-reduction-reference-v1",
        "status": "guarded_domain_empty_constant"
                  if counts["zero_false"] else "exact_reduction_complete",
        "raw_model_impossibility_proved": False,
        "old_numeric_shape": [N_ROWS, N_COLUMNS],
        "kept_original_row_indices": sorted(kept),
        "retained_epigraph_rows": N_EPIGRAPH,
        "retained_columns": N_COLUMNS,
        "tau_exact": ratio_json(TAU),
        "keep_original_tau_column_and_bounds": True,
        "require_original_boxes_objective_and_endpoint_gates": True,
        "input_array_sha256": sha256(array_a).hexdigest(),
        "input_rhs_sha256": sha256(array_b).hexdigest(),
        "unchanged_objective_sha256": sha256(objective).hexdigest(),
        "counts": counts,
        "reduction_records": proofs,
        "solver_calls": 0,
        "model_calls": 0,
        "candidate_generation_calls": 0,
    }
