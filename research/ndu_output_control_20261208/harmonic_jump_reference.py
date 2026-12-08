#!/usr/bin/env python3
"""Exact identities for a declared harmonic Brownian/finite-jump profile."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform


def pack(value):
    if isinstance(value, F):
        return {
            "numerator": value.numerator,
            "denominator": value.denominator,
            "float": float(value),
        }
    raise TypeError(type(value).__name__)


def verify():
    cases = 0
    for u in [F(1, 4), F(1), F(2), F(5)]:
        for after in [F(1, 8), F(1, 2), F(1), F(3), F(7)]:
            for rate in [F(1, 7), F(1, 2), F(3)]:
                for variance in [F(0), F(1, 10), F(3, 4)]:
                    jump = after - u
                    ell, discount = F(3, 10), F(1, 5)
                    jump_correction = -1 / after + 1 / u - jump / u**2
                    assert jump_correction == -(jump**2) / (u**2 * after)
                    f = ell - discount * u - variance / u - rate * jump**2 / after
                    transformed_drift = (
                        -f / u**2 - variance / u**3 + rate * jump_correction
                    )
                    y = -1 / u
                    assert transformed_drift == -(ell * y**2 + discount * y)
                    assert -1 / after + 1 / u == jump / (u * after)
                    assert jump - jump**2 / after == u * jump / after
                    derivative = -2 * jump / after + jump**2 / after**2
                    assert 1 + derivative == u**2 / after**2
                    assert 1 + derivative > 0
                    cases += 1
    u = F(2)
    jumps, rates = [F(-3, 4), F(11, 10)], [F(2, 5), F(7, 10)]
    coefficient = sum(rate * u * jump / (u + jump) for jump, rate in zip(jumps, rates))
    expansion_rows = []
    for denominator in [10, 100, 1000, 10000, 100000]:
        dt = F(1, denominator)
        moment = (1 - dt * sum(rates)) / u + sum(
            rate * dt / (u + jump) for jump, rate in zip(jumps, rates)
        )
        harmonic = 1 / moment
        slope = (harmonic - u) / dt
        error = abs(slope - coefficient)
        expansion_rows.append(
            {
                "dt": dt,
                "exact_harmonic_increment_rate": slope,
                "limit_rate": coefficient,
                "absolute_error": error,
            }
        )
    assert all(
        a["absolute_error"] > b["absolute_error"]
        for a, b in zip(expansion_rows, expansion_rows[1:])
    )
    return {
        "schema": "hepta.research.harmonic-finite-jump-identities.v1",
        "scope": "specified finite-intensity mathematical model; not first-hit reset qualification",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_version": platform.python_version(),
        "exact_rational_identity_cases": cases,
        "small_step_exact_rational_expansion": expansion_rows,
        "large_negative_jump_example": {
            "before": F(2),
            "jump": F(-3, 2),
            "after": F(1, 2),
            "exact_transformed_jump": F(-3, 2),
            "incorrect_linearized_transformed_jump": F(-3, 8),
            "exact_risk_penalty_per_jump": F(9, 2),
            "incorrect_brownian_style_penalty": F(9, 8),
        },
        "neural_network_calls": 0,
        "optimizer_steps": 0,
        "media_files": 0,
        "status": "passed",
    }


if __name__ == "__main__":
    result = verify()
    target = Path(__file__).with_name("harmonic_jump_results.json")
    target.write_text(
        json.dumps(result, default=pack, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "exact_cases": result["exact_rational_identity_cases"],
                "script_sha256": result["script_sha256"],
            }
        )
    )
