"""Exact finite Euler/secant audit of a proposed external baseline bound.

No model, randomness, training, network access, or measured speedup.
The examples and relaxed analytic upper bound are fixed before execution.
"""

import hashlib
import json
import platform
from fractions import Fraction
from pathlib import Path


STEPS = (3, 8, 32)
DECLARED_SPATIAL_LIPSCHITZ = Fraction(1)
DECLARED_PARTIAL_TT_BOUND = Fraction(1, 10)


def run_case(total_steps):
    h = Fraction(1, total_steps)
    exact_euler = Fraction(1)
    approximate = Fraction(1)
    actual_velocities = {}
    skipped_mismatch = None
    for index in range(total_steps):
        reference_velocity = exact_euler  # v(x,t)=x
        if index == 2:
            earlier, latest = actual_velocities[0], actual_velocities[1]
            used_velocity = latest + h * (latest - earlier) / h
            skipped_mismatch = approximate - used_velocity
        else:
            used_velocity = approximate
            actual_velocities[index] = used_velocity
        exact_euler += h * reference_velocity
        approximate += h * used_velocity
    error = exact_euler - approximate
    closed_error = h**3 * (1 + h)**(total_steps - 3)
    # The paper's explicit bound is (M*exp(L)/2)*h**3 for one skip.
    # exp(1)<3 gives a strictly larger bound without floating arithmetic.
    relaxed_paper_upper = 3 * DECLARED_PARTIAL_TT_BOUND * h**3 / 2
    if skipped_mismatch != h**2:
        raise AssertionError("independent step ledger disagrees with h**2")
    if error != closed_error or error <= relaxed_paper_upper:
        raise AssertionError("counterexample algebra failed")
    return {
        "total_steps": total_steps,
        "grid_h": str(h),
        "initial_state": "1",
        "skipped_velocity_index": 2,
        "exact_euler_terminal": str(exact_euler),
        "secant_terminal": str(approximate),
        "skipped_velocity_mismatch": str(skipped_mismatch),
        "terminal_difference": str(error),
        "closed_form_difference": str(closed_error),
        "relaxed_claimed_upper_using_exp1_lt_3": str(relaxed_paper_upper),
        "strict_violation_of_relaxed_upper": True,
    }


def main():
    source = Path(__file__).read_bytes()
    result = {
        "schema": "hepta.external_baseline.secant_bound_algebra.v1",
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "python": platform.python_version(),
        "arithmetic": "fractions.Fraction only",
        "field": "v(x,t)=x",
        "spatial_lipschitz": str(DECLARED_SPATIAL_LIPSCHITZ),
        "fixed_x_partial_t_second_derivative": "0",
        "admissible_positive_partial_t_second_bound": str(
            DECLARED_PARTIAL_TT_BOUND),
        "rows": [run_case(value) for value in STEPS],
        "scope": {
            "paper_equation_4_one_skip_interpretation": True,
            "official_code_executed": False,
            "natural_model_executed": False,
            "random_sampling": False,
            "training": False,
            "speedup_measured": False,
            "universal_failure_of_method_claimed": False,
        },
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
