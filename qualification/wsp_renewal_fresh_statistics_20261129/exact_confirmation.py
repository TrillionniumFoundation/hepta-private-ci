"""Exact eight-test kernel for the pre-freeze four-stratum fresh-study design.

Pure supplied-input arithmetic only. No entropy, model, source authentication,
empirical NumPy gate, optimization, or adoption is performed here.
"""
from fractions import Fraction
import hashlib
import json
import math
import struct

N = 512
STRATA = ("11/IID", "11/OOD", "23/IID", "23/OOD")
# Least binary64 number not below the exact rational #7480 bound.
B_F64_HEX = "0x1.c000000225c18p+1"
B_F64 = float.fromhex(B_F64_HEX)
B = Fraction(985162418768771, 281474976710656)
DELTA = Fraction.from_float(1e-8)
ALPHA = Fraction(1, 160)
BAD_TAIL = Fraction.from_float(-0.05)
MAX_BITS = 1_048_576
MAX_CERTIFICATE_BYTES = 65_536


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def tick(work, budget, key, amount=1):
    work[key] = work.get(key, 0) + amount
    budget()


def guarded(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise OverflowError("bounded exact statistical integer")
    return value


def add(a, b, work, budget):
    tick(work, budget, "fraction_additions_attempted")
    value = guarded(a + b)
    work["fraction_additions_completed"] = work.get("fraction_additions_completed", 0) + 1
    return value


def multiply(a, b, work, budget):
    tick(work, budget, "fraction_multiplications_attempted")
    if (abs(a.numerator).bit_length() + abs(b.numerator).bit_length() > MAX_BITS
            or a.denominator.bit_length() + b.denominator.bit_length() > MAX_BITS):
        raise OverflowError("bounded intermediate statistical product")
    value = guarded(a * b)
    work["fraction_multiplications_completed"] = work.get("fraction_multiplications_completed", 0) + 1
    return value


def power(value, exponent, work, budget):
    result = Fraction(1)
    while exponent:
        if exponent & 1:
            result = multiply(result, value, work, budget)
        exponent >>= 1
        if exponent:
            value = multiply(value, value, work, budget)
    return result


def greater(a, b, work, budget):
    tick(work, budget, "exact_comparisons_attempted")
    if max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
           abs(b.numerator).bit_length() + a.denominator.bit_length()) > MAX_BITS:
        raise OverflowError("bounded statistical comparison products")
    result = a > b
    work["exact_comparisons_completed"] = work.get("exact_comparisons_completed", 0) + 1
    return result


def dyadic(value):
    denominator = value.denominator
    if denominator & (denominator - 1):
        raise ValueError("dyadic statistical value required")
    return value.numerator, -(denominator.bit_length() - 1)


def fingerprint(value):
    """No enormous decimal integer or floating overflow in the certificate."""
    numerator, exponent = dyadic(value)
    if numerator < 0:
        raise ValueError("nonnegative statistical product required")
    raw = numerator.to_bytes(max(1, (numerator.bit_length() + 7) // 8), "little")
    return dict(numerator_le_sha256=hashlib.sha256(raw).hexdigest(),
                numerator_bits=numerator.bit_length(), denominator_power2=-exponent)


def exact_value(value):
    numerator, exponent = dyadic(value)
    sign = "-" if numerator < 0 else ""
    return dict(coefficient_hex=sign + format(abs(numerator), "x"), exponent2=exponent)


def zero_event_tail_gate(count):
    if type(count) is not int or not 1 <= count <= N:
        raise ValueError("bounded fixed tail count")
    return 160 * pow(99, count) < pow(100, count)


def summarize(values, threshold, work, budget):
    if type(values) not in (list, tuple) or len(values) != N:
        raise ValueError("exactly512 complete paired differences required")
    tick(work, budget, "strata_attempted")
    product, total, tails = Fraction(1), Fraction(0), 0
    raw = bytearray()
    for value in values:
        tick(work, budget, "paired_words_checked")
        if type(value) is not float or not math.isfinite(value) or not -B_F64 <= value <= B_F64:
            raise ValueError("finite binary64 difference within the pinned range")
        raw.extend(struct.pack("<d", value))
        tick(work, budget, "exact_f64_conversions_attempted")
        represented = guarded(Fraction.from_float(value))
        total = add(total, represented, work, budget)
        factor = add(B, represented, work, budget)
        product = multiply(product, factor, work, budget)
        tails += greater(BAD_TAIL, represented, work, budget)
    tick(work, budget, "mean_divisions_attempted")
    mean = guarded(total / N)
    mean_pass = greater(product, threshold, work, budget)
    # Two bounded integer powers; this counts calls, not BigInt machine operations.
    tick(work, budget, "binomial_integer_power_calls_attempted", 2)
    tail_bound_pass = zero_event_tail_gate(N)
    tail_pass = tails == 0 and tail_bound_pass
    result = dict(n=N, paired_difference_f64_le_sha256=hashlib.sha256(raw).hexdigest(),
        product=fingerprint(product), threshold=fingerprint(threshold),
        product_mean_test_pass=mean_pass, bad_tail_count=tails,
        zero_event_1pct_tail_test_pass=tail_pass,
        all_two_primary_tests_pass=mean_pass and tail_pass,
        sample_mean_exact=exact_value(mean), sample_mean_display=float(mean),
        worst_f64_le_hex=struct.pack("<d", min(values)).hex(),
        exact_sample_mean_above_delta=greater(mean, DELTA, work, budget),
        empirical_numpy_mean_gate_evaluated=False)
    tick(work, budget, "strata_completed")
    return result


def evaluate_family(strata, work, budget=lambda: None):
    """All four fixed strata, with no favorable pooling or partial-family claim."""
    tick(work, budget, "families_attempted")
    if type(strata) is not dict or set(strata) != set(STRATA):
        raise ValueError("exact fixed four-stratum family required")
    threshold = multiply(Fraction(160), power(add(B, DELTA, work, budget), N, work, budget), work, budget)
    results = {name: summarize(strata[name], threshold, work, budget) for name in STRATA}
    result = dict(schema="hepta.fixed-upper.fresh-eight-tests.pure.v2",
        status="COMPLETE_CONDITIONAL_STATISTICAL_ARITHMETIC",
        strata=results, mean_null_threshold=exact_value(DELTA),
        bound=dict(numerator=B.numerator, denominator=B.denominator, f64_hex=B_F64_HEX), per_test_alpha=dict(numerator=1, denominator=160),
        primary_tests=8, family_false_rejection_bound=dict(numerator=1, denominator=20),
        all_eight_primary_tests_pass=all(v["all_two_primary_tests_pass"] for v in results.values()),
        source_and_freshness_authenticated=False, sampling_independence_authenticated=False,
        numeric_profile_authenticated=False, original_empirical_gate_evaluated=False,
        candidate_adoption_eligible=False, actual_model_quality_claim=False,
        entropy_draws=0, model_forwards=0, parameter_writes=0,
        cost_scope="Explicit Fraction/BigInt call counts only; complete CPU/I/O belongs to outer owner.")
    tick(work, budget, "complete_certificate_encodings_attempted")
    final_work = dict(work, families_completed=work.get("families_completed", 0) + 1)
    result["work"] = final_work
    encoded = canonical(result)
    if len(encoded) > MAX_CERTIFICATE_BYTES:
        raise ValueError("complete statistical certificate byte cap")
    budget()
    work.clear()
    work.update(final_work)
    return result
