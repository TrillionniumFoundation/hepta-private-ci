"""Fraction verification of two analytic recursive-properness families."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def sign(value):
    return int(value > 0) - int(value < 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Prior exact receipts must remain unchanged")
    qs = tuple(F(index, 8) for index in range(9))
    instants = (F(0), F(1, 4), F(1))
    betas = (F(1, 2), F(3, 4), F(1))
    offsets = (F(2), F(3), F(5))
    scales = (F(1), F(4))
    profiles = probes = conditional_outcomes = 0
    nonzero_brier_derivatives = nonzero_particle_shifts = 0
    degeneracies = {"i_zero": 0, "q_half_positive_i": 0, "boundary_positive_i": 0}
    for q, instant, beta, offset, scale in product(
        qs, instants, betas, offsets, scales
    ):
        def g(z):
            return z / (beta + instant * z)

        def gp(z):
            return beta / (beta + instant * z) ** 2

        # Report committed before Y; reveal Y before the nonlinear g.
        derivative = q * gp((offset + (q - 1) ** 2) / scale) * 2 * (q - 1) / scale
        derivative += (
            (1 - q) * gp((offset + q**2) / scale) * 2 * q / scale
        )
        identity = (
            2
            * q
            * (1 - q)
            / scale
            * (
                gp((offset + q**2) / scale)
                - gp((offset + (1 - q) ** 2) / scale)
            )
        )
        assert derivative == identity
        if 0 < q < 1 and q != F(1, 2) and instant > 0:
            assert sign(derivative) == -sign(2 * q - 1)
            nonzero_brier_derivatives += 1
        else:
            assert derivative == 0

        # F1 sees both generated samples, but not the independent external Y.
        conditional = {}
        for pair in product((0, 1), repeat=2):
            inverse_mean = F(0)
            for y in (0, 1):
                score = F(int(pair[0] == pair[1])) - sum(
                    F(int(z == y)) for z in pair
                )
                assert score in (F(-1), F(1))
                inverse_mean += (q if y else 1 - q) * (offset + score) / scale
                conditional_outcomes += 1
            conditional[pair] = g(inverse_mean)
        a, b, d = conditional[(0, 0)], conditional[(0, 1)], conditional[(1, 1)]
        assert conditional[(1, 0)] == b
        coefficient = a - 2 * b + d
        assert coefficient > 0
        vertex = (a - b) / coefficient
        A = beta + instant * (offset - 1) / scale
        B = 2 * instant / scale
        analytic = (A * q + B * q * (1 - q)) / (A + 2 * B * q * (1 - q))
        shift = B * q * (1 - q) * (1 - 2 * q) / (A + 2 * B * q * (1 - q))
        assert vertex == analytic
        assert vertex - q == shift
        assert 0 <= vertex <= 1
        assert 2 * (b - a) + 2 * coefficient * vertex == 0
        if 0 < q < 1 and q != F(1, 2) and instant > 0:
            assert sign(shift) == -sign(2 * q - 1)
            assert min(q, F(1, 2)) < vertex < max(q, F(1, 2))
            nonzero_particle_shifts += 1
        else:
            assert vertex == q
        if instant == 0:
            degeneracies["i_zero"] += 1
        elif q == F(1, 2):
            degeneracies["q_half_positive_i"] += 1
        elif q in (F(0), F(1)):
            degeneracies["boundary_positive_i"] += 1

        def objective(p):
            return sum(
                (p if pair[0] else 1 - p)
                * (p if pair[1] else 1 - p)
                * value
                for pair, value in conditional.items()
            )

        minimum = objective(vertex)
        for p in sorted({F(0), F(1, 3), F(1, 2), F(2, 3), F(1), q, vertex}):
            assert objective(p) - minimum == coefficient * (p - vertex) ** 2
            probes += 1
        profiles += 1

    # A zero derivative at q=1/2 alone does not establish properness.
    c, beta, instant = F(1, 10), F(1, 10), F(1)
    g_half = lambda z: z / (beta + instant * z)
    half_report = g_half(c + F(1, 4))
    endpoint_report = (g_half(c) + g_half(c + 1)) / 2
    assert half_report == F(7, 9)
    assert endpoint_report == F(17, 24)
    assert endpoint_report < half_report
    result = {
        "schema": "hepta.recursive-properness.two-parameter-families.v1",
        "status": "all_exact_checks_passed",
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "frozen_parameter_grid": {
            "q": [str(value) for value in qs],
            "i": [str(value) for value in instants],
            "beta": [str(value) for value in betas],
            "c": [str(value) for value in offsets],
            "scale": [str(value) for value in scales],
        },
        "complete_parameter_profiles": profiles,
        "Brier_direct_derivative_equals_closed_form": profiles,
        "Brier_nonzero_local_mode_bias_derivatives": nonzero_brier_derivatives,
        "particle_complete_pair_target_conditional_outcomes": conditional_outcomes,
        "particle_vertex_equals_closed_form": profiles,
        "particle_nonzero_shifts_strictly_toward_half": nonzero_particle_shifts,
        "global_quadratic_gap_identities": probes,
        "particle_zero_shift_cases": degeneracies,
        "Brier_half_probability_stationary_is_not_sufficient": {
            "c": str(c),
            "beta": str(beta),
            "i": str(instant),
            "value_at_half": str(half_report),
            "value_at_endpoint": str(endpoint_report),
            "comparison_exact": True,
        },
        "log_score_derivative_sign": "analytic monotonicity proof in appendix; not claimed as a Fraction logarithm computation",
        "scope": {
            "Torch_neural_autograd_optimizer_random_draws": 0,
            "frozen_science_sources_modified": 0,
            "Brier_mode_statement_is_local_not_global_point_mass_optimality": True,
            "particle_statement_is_unique_global_quadratic_optimality": True,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "sha256": sha256(args.output.read_bytes()).hexdigest(),
                "profiles": profiles,
                "quadratic_probes": probes,
            }
        )
    )


if __name__ == "__main__":
    main()
