"""Exact improper-nesting witness using the bridge's i, beta and G domain.

This is a finite mathematical reference, not a call to the Hepta bridge. It
does not import its source, change its observer, or execute a neural model.
"""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Existing exact receipts are immutable")
    q = F(3, 4)

    def g(value):
        return value / (F(3, 4) + value / 4)

    conditional = {}
    for pair in product((0, 1), repeat=2):
        inverse_mean = F(0)
        for y in (0, 1):
            score = F(int(pair[0] == pair[1])) - sum(
                F(int(z == y)) for z in pair
            )
            terminal = 4 / (3 + score)
            assert 1 <= terminal <= 2
            inverse_mean += (q if y else 1 - q) / terminal
        conditional[pair] = g(inverse_mean)
    a, b, c = conditional[(0, 0)], conditional[(0, 1)], conditional[(1, 1)]
    assert conditional[(1, 0)] == b
    assert (a, b, c) == (F(28, 31), F(4, 7), F(20, 29))
    quadratic = a - 2 * b + c
    optimum = (a - b) / quadratic
    assert quadratic > 0 and 0 < optimum < 1
    assert optimum == F(87, 118)

    def continuation(p):
        direct = sum(
            (p if pair[0] else 1 - p)
            * (p if pair[1] else 1 - p)
            * value
            for pair, value in conditional.items()
        )
        assert direct == a + 2 * (b - a) * p + quadratic * p**2
        return direct

    truth_q, optimum_q = continuation(q), continuation(optimum)
    truth_w, optimum_w = g(truth_q), g(optimum_q)

    def flat_inverse(p):
        return (F(7, 2) - 3 * p + 2 * p**2) / 4

    assert (truth_q, optimum_q) == (F(4145, 6293), F(272, 413))
    assert (truth_w, optimum_w) == (F(4145, 5756), F(1088, 1511))
    assert truth_w - optimum_w == F(567, 8697316)
    assert flat_inverse(q) == F(19, 32)
    assert flat_inverse(optimum) == F(16537, 27848)
    assert flat_inverse(optimum) - flat_inverse(q) == F(9, 111392)
    result = {
        "schema": "hepta.recursive-properness.current-profile-exact-witness.v1",
        "status": "all_exact_checks_passed",
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "target_q": str(q),
        "instant_i": "1/4",
        "beta": "3/4",
        "terminal_G": "4 / (3 + independent_m2_delta_kernel_U_stat)",
        "terminal_G_exact_bounds": ["1", "2"],
        "filtration": {
            "F0": "Commit generator probability p; target Y remains unknown",
            "F1": "Observe two independent generated samples Z1,Z2 only",
            "F2": "External independent target Y is revealed",
        },
        "conditional_W1_in_pair_order_00_01_10_11": [
            str(conditional[pair]) for pair in product((0, 1), repeat=2)
        ],
        "strictly_positive_quadratic_coefficient": str(quadratic),
        "unique_global_nested_optimum_p": str(optimum),
        "truth_Q0": str(truth_q),
        "optimum_Q0": str(optimum_q),
        "truth_W0": str(truth_w),
        "optimum_W0": str(optimum_w),
        "nested_W_improvement": str(truth_w - optimum_w),
        "truth_flat_proper_inverse": str(flat_inverse(q)),
        "nested_optimum_flat_proper_inverse": str(flat_inverse(optimum)),
        "flat_proper_risk_degradation": str(
            flat_inverse(optimum) - flat_inverse(q)
        ),
        "conditional_pair_target_outcomes": 8,
        "neural_forward_autograd_optimizer_or_random_draws": 0,
        "old_bridge_source_or_observer_changed": False,
        "finite_L_sampling_error_invoked": False,
        "scope": (
            "Exact conditional harmonic expectations under a finite law. "
            "The same constants and terminal bounds do not mean this is the "
            "actual Hepta law, old public observer, or a neural efficacy result."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "sha256": sha256(args.output.read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
