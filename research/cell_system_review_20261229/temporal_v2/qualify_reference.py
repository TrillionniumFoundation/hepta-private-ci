#!/usr/bin/env python3
"""Independent integer/rational qualification for the versioned trace design.

This program evaluates arithmetic and frozen oracle vectors. It does not run
the Rust kernel, an HIA object, a learned model, or a production Cell owner.
"""

import hashlib
import json
import random
import sys
import time
from fractions import Fraction
from pathlib import Path


F = 1 << 37
H = 8 * (1 << 24)
T = 86_400_000_000
U64_MAX = (1 << 64) - 1
I128_LIMIT = 1 << 127
SEED = 0x82BFB0D6061D


def truncate(numerator, denominator):
    magnitude = abs(numerator) // denominator
    return -magnitude if numerator < 0 else magnitude


def reference_step(state, drive, tau, elapsed):
    # Arbitrary-size direct numerator: independent of the overflow-avoiding
    # quotient/remainder identity intended for the fixed-width implementation.
    return truncate(tau * state + elapsed * (drive * F), tau + elapsed)


def decomposed_step(state, drive, tau, elapsed):
    target = drive * F
    numerator = tau * (state - target)
    denominator = tau + elapsed
    quotient = truncate(numerator, denominator)
    remainder = numerator - quotient * denominator
    integral = target + quotient
    assert all(-I128_LIMIT <= x < I128_LIMIT for x in (
        state, target, numerator, denominator, quotient, remainder, integral
    ))
    if integral > 0 and remainder < 0:
        integral -= 1
    elif integral < 0 and remainder > 0:
        integral += 1
    return integral, abs(numerator).bit_length()


def legacy_step(state, drive, tau, elapsed):
    return truncate(tau * state + elapsed * drive, tau + elapsed)


def bounded_fraction_report(value):
    return {
        "approximate_decimal": float(value),
        "numerator_bits": abs(value.numerator).bit_length(),
        "denominator_bits": value.denominator.bit_length(),
    }


def qualify():
    started = time.monotonic()
    stream = hashlib.sha256()
    examples = []
    tested = 0
    maximum_product_bits = 0
    maximum_direct_product_bits = 0
    boundary_states = [
        -H * F, -H * F + 1, -17 * F - 1, -F, -F + 1, -1,
        0, 1, F - 1, F, 17 * F + 1, H * F - 1, H * F,
    ]
    drives = [-H, -H + 1, -1, 0, 1, H - 1, H]
    taus = [1, 2, 65537, 1 << 36, T - 1, T]

    def check(state, drive, tau, elapsed, retain=False):
        nonlocal tested, maximum_product_bits, maximum_direct_product_bits
        expected = reference_step(state, drive, tau, elapsed)
        candidate, product_bits = decomposed_step(state, drive, tau, elapsed)
        assert candidate == expected
        assert min(state, drive * F) <= expected <= max(state, drive * F)
        assert -H <= truncate(expected, F) <= H
        maximum_product_bits = max(maximum_product_bits, product_bits)
        direct = tau * state + elapsed * (drive * F)
        maximum_direct_product_bits = max(maximum_direct_product_bits, abs(direct).bit_length())
        row = [state, drive, tau, elapsed, expected, truncate(expected, F)]
        encoded = json.dumps(row, separators=(",", ":")).encode() + b"\n"
        stream.update(encoded)
        if retain:
            # Strings preserve exact integers in readers with binary64 JSON numbers.
            examples.append([str(x) for x in row])
        tested += 1

    for tau in taus:
        elapsed_values = sorted({
            1, 2, tau, tau + 1, U64_MAX - tau - 1,
            U64_MAX - tau, min(U64_MAX - tau + 1, U64_MAX - 1), U64_MAX - 1,
        })
        for elapsed in elapsed_values:
            for state in boundary_states:
                for drive in drives:
                    check(state, drive, tau, elapsed, retain=True)
    boundary_cases = tested
    rng = random.Random(SEED)
    for _ in range(50_000):
        check(rng.randrange(-H * F, H * F + 1), rng.randrange(-H, H + 1),
              rng.randrange(1, T + 1), rng.randrange(1, U64_MAX))

    sequence_count = 64
    steps_per_sequence = 48
    largest_error = Fraction(0)
    universal_bound = Fraction(T + 1, F)
    for _ in range(sequence_count):
        tau = rng.choice(taus)
        drive = rng.randrange(-H, H + 1)
        state = drive * F
        real = Fraction(drive)
        clock = 1
        for _ in range(steps_per_sequence):
            elapsed = rng.choice([1, 2, 17, tau, tau + 1, 1 << 32])
            assert clock + elapsed <= U64_MAX
            clock += elapsed
            drive = rng.randrange(-H, H + 1)
            state, _ = decomposed_step(state, drive, tau, elapsed)
            real = (tau * real + elapsed * drive) / (tau + elapsed)
            error = abs(Fraction(state, F) - real)
            assert error <= universal_bound
            assert abs(Fraction(truncate(state, F)) - real) < 1 + universal_bound
            largest_error = max(largest_error, error)

    # A real V1 failure mode in the supported clock/configuration domain.
    # The rational comparison is exact at 8192 steps; later reports use the
    # bounded integer trajectories rather than a floating-point pass criterion.
    rising_v1 = 0
    falling_v1 = 1 << 24
    rising_v2 = 0
    falling_v2 = (1 << 24) * F
    observations = []
    checkpoints = {1, 8192, 100_000, 1_000_000}
    for step in range(1, 1_000_001):
        rising_v1 = legacy_step(rising_v1, 1 << 24, T, 1)
        falling_v1 = legacy_step(falling_v1, 0, T, 1)
        rising_v2, _ = decomposed_step(rising_v2, 1 << 24, T, 1)
        falling_v2, _ = decomposed_step(falling_v2, 0, T, 1)
        if step in checkpoints:
            row = {
                "steps": step, "elapsed_micros": step,
                "rising_v1_q24": rising_v1, "rising_v2_q24": truncate(rising_v2, F),
                "falling_v1_q24": falling_v1, "falling_v2_q24": truncate(falling_v2, F),
                "rising_v2_internal": str(rising_v2),
                "falling_v2_internal": str(falling_v2),
            }
            if step == 8192:
                retained = Fraction(T, T + 1) ** step
                rising_real = (1 << 24) * (1 - retained)
                falling_real = (1 << 24) * retained
                assert rising_v1 == 0 and truncate(rising_v2, F) > 0
                assert abs(Fraction(rising_v2, F) - rising_real) <= universal_bound
                assert abs(Fraction(falling_v2, F) - falling_real) <= universal_bound
                row["exact_rational_comparison_passed"] = True
                row["rising_real_q24"] = bounded_fraction_report(rising_real)
                row["falling_real_q24"] = bounded_fraction_report(falling_real)
            observations.append(row)

    # Keep the remaining least-significant-unit deadzone explicit.
    fixed_a = reference_step(F, 1, T, 1)
    fixed_b = reference_step(F - T, 1, T, 1)
    assert fixed_a == F and fixed_b == F - T
    vectors = {
        "schema": "hepta.temporal-v2.integer-oracle-v1",
        "columns": ["prior_internal", "drive_q24", "tau_micros", "elapsed_micros",
                    "next_internal", "projected_q24"],
        "integers_encoded_as_decimal_strings": True,
        "rows": examples,
    }
    vector_bytes = (json.dumps(vectors, indent=2) + "\n").encode()
    Path("reference_vectors.json").write_bytes(vector_bytes)
    result = {
        "schema": "hepta.temporal-v2.reference-qualification-v1",
        "python": sys.version.split()[0], "seed": SEED, "status": "passed",
        "extra_fraction_bits": 37, "time_constant_max_micros": T,
        "boundary_cases": boundary_cases, "random_cases": 50_000,
        "all_integer_cases": tested, "integer_case_stream_sha256": stream.hexdigest(),
        "maximum_decomposed_product_bits_observed": maximum_product_bits,
        "maximum_direct_numerator_bits_observed": maximum_direct_product_bits,
        "exact_rational_sequences": sequence_count, "steps_per_sequence": steps_per_sequence,
        "largest_observed_internal_error_q24": bounded_fraction_report(largest_error),
        "proved_internal_error_bound_q24": {"numerator": T + 1, "denominator": F},
        "proved_projected_error_bound_q24_strict": {"numerator": F + T + 1, "denominator": F},
        "long_tau_observations": observations,
        "remaining_lsb_fixed_points": [str(fixed_a), str(fixed_b)],
        "strict_contraction_claimed": False, "continuous_time_error_included": False,
        "rust_or_hia_execution_claimed": False,
        "vectors": {"path": "reference_vectors.json", "bytes": len(vector_bytes),
                    "sha256": hashlib.sha256(vector_bytes).hexdigest()},
        "wall_seconds": time.monotonic() - started,
    }
    Path("reference_result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    qualify()
