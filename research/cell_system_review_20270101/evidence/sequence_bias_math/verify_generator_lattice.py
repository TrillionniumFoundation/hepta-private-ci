"""Exact integer checks for the declared generator/Q24 lattice profile.

This replays arithmetic only. It does not invoke Rust, HIA, an owner, or a task.
The separate Rust integration tests invoke the original V3 generator.
"""

import hashlib
import json
import math
from pathlib import Path
import sys


Q24 = 1 << 24
Q32 = 1 << 32
BIAS_BOUND = 8 * Q24


def truncate_division(value, denominator):
    return (-1 if value < 0 else 1) * (abs(value) // denominator)


def multiply(left, right):
    value = truncate_division(left * right, Q32)
    assert -(1 << 63) <= value < (1 << 63)
    return value


def generate_raw(eligibility, modulator, rate, scale, lower, upper):
    value = multiply(multiply(multiply(eligibility, modulator), rate), scale)
    return min(upper, max(lower, value))


def main(destination):
    eligibilities = sorted(set(range(-1024, 1025)) | {-Q24, Q24})
    transcript = hashlib.sha256()
    checked = 0
    for eligibility in eligibilities:
        for sign in (-1, 0, 1):
            for bound in (0, 1, 3, 65536):
                actual = generate_raw(
                    256 * eligibility, sign * Q32, Q32, Q32,
                    -256 * bound, 256 * bound,
                )
                expected = 256 * min(bound, max(-bound, sign * eligibility))
                assert actual == expected and actual % 256 == 0
                transcript.update(f"{eligibility},{sign},{bound},{actual}\n".encode())
                checked += 1

    max_norm_q48 = (4 * 512 + 64) * Q24**2
    norms = (1, 159999, 160000, 160001, 4 * Q24**2, max_norm_q48)
    boundaries = []
    for norm_q48 in norms:
        norm_q64 = 256**2 * norm_q48
        budget = math.isqrt(norm_q48 // 160000)
        assert budget == math.isqrt(norm_q64 // (160000 * 256**2))
        assert budget == math.isqrt(norm_q48) // 400
        assert 160000 * budget**2 <= norm_q48
        assert 160000 * (budget + 1)**2 > norm_q48
        for bias in (-BIAS_BOUND, -1, 0, 1, BIAS_BOUND):
            lower = max(-budget, -BIAS_BOUND - bias)
            upper = min(budget, BIAS_BOUND - bias)
            assert lower <= 0 <= upper
            for delta in sorted({lower - 1, lower, 0, upper, upper + 1}):
                original_norm_check = (256 * delta)**2 * 10**12 <= norm_q64 * 2500**2
                reduced_norm_check = 160000 * delta**2 <= norm_q48
                assert original_norm_check == reduced_norm_check
                valid_bias = -BIAS_BOUND <= bias + delta <= BIAS_BOUND
                assert (original_norm_check and valid_bias) == (lower <= delta <= upper)
            boundaries.append({
                "norm_raw_q48": str(norm_q48), "norm_raw_q64": str(norm_q64),
                "bias_raw_q24": bias, "budget_raw_q24": budget,
                "lower_raw_q24": lower, "upper_raw_q24": upper,
            })

    fractional = generate_raw(256, Q32, Q32, Q32 // 2, -768, 768)
    assert fractional == 128 and fractional % 256 != 0
    result = {
        "schema": "hepta.generator-q24-lattice.arithmetic.v1",
        "status": "passed", "integer_profile_comparisons": checked,
        "profile_transcript_sha256": transcript.hexdigest(),
        "norm_bias_boundary_profiles": boundaries,
        "fractional_scale_counterexample_raw_q32": fractional,
        "zero_norm_policy": "Rejected by the original norm contract; no epsilon or update claimed.",
        "rust_calls": 0, "native_calls": 0, "owner_calls": 0,
        "independent_scientific_tasks": 0,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        "status": result["status"], "integer_profile_comparisons": checked,
        "norm_bias_boundary_profiles": len(boundaries),
        "rust_or_native_execution": False,
    }))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
