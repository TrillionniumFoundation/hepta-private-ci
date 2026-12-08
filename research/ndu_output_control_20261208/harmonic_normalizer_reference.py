"""Exact-rational reference for harmonic population normalizer certificates.

No model, neural kernel, codec, optimizer, Monte Carlo or provider job is used.
The uncapped randomized estimator is checked through an independent recursive
moment system, rather than silently truncating its random stopping time.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def serial(value):
    if isinstance(value, F):
        return {"fraction": str(value), "float": float(value)}
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value


def solve(matrix, right):
    """Exact Gaussian elimination; the moment equations are independently built."""
    rows = [[F(x) for x in row] + [F(y)] for row, y in zip(matrix, right, strict=True)]
    n = len(rows)
    for column in range(n):
        pivot = next(i for i in range(column, n) if rows[i][column])
        rows[column], rows[pivot] = rows[pivot], rows[column]
        divisor = rows[column][column]
        rows[column] = [x / divisor for x in rows[column]]
        for i in range(n):
            if i == column:
                continue
            multiplier = rows[i][column]
            rows[i] = [x - multiplier * y for x, y in zip(rows[i], rows[column], strict=True)]
    return [row[-1] for row in rows]


def recursive_moments(alpha, gamma, r):
    """S=1+L*S', T=1+L*(S'+T'), E L=alpha, E L²=gamma/r.

    The geometric stopping law is memoryless. The primed pair has the same
    law, independent of L=C*B/r with C~Bernoulli(r). This is an infinite-law
    identity, not finite-horizon Monte Carlo.
    """
    c = gamma / r
    assert 0 <= alpha < 1 and 0 <= c < 1
    matrix = [
        [1-alpha, 0, 0, 0, 0],
        [-alpha, 1-alpha, 0, 0, 0],
        [-2*alpha, 0, 1-c, 0, 0],
        [-2*alpha, -alpha, -c, 1-c, 0],
        [-2*alpha, -2*alpha, -c, -2*c, 1-c],
    ]
    return dict(zip(("E_S", "E_T", "E_S2", "E_ST", "E_T2"),
                    solve(matrix, [1] * 5), strict=True))


def closed_second(alpha, c, b):
    return ((1+alpha)/(1-alpha)*(1+c)/(1-c)**3
            + 2*alpha/((1-alpha)**2*(1-c)**2)) / b**4


def fixed_expectation(alpha, b, k):
    return sum((n+1)*alpha**n for n in range(k+1)) / b**2


def relative_tail(alpha, k):
    return alpha**(k+1) * ((k+2) - (k+1)*alpha)


def poly_derivative(coefficients):
    return [i*value for i, value in enumerate(coefficients)][1:]


def poly_value(coefficients, value):
    result = F(0)
    for coefficient in reversed(coefficients):
        result = result * value + coefficient
    return result


def capped_enumeration(values, probabilities, b, r, k):
    """Exact finite-tree expectation of A_(r,K), explicitly a biased estimator."""
    first = second = mass = F(0)
    nodes = 0

    def visit(depth, product, total, prefix_mass):
        nonlocal first, second, mass, nodes
        nodes += 1
        stop_mass = r**depth * (1-r if depth < k else 1) * prefix_mass
        observation = total / b**2
        first += stop_mass * observation
        second += stop_mass * observation**2
        mass += stop_mass
        if depth == k:
            return
        for x, probability in zip(values, probabilities, strict=True):
            following = product * (1-x/b)
            visit(depth+1, following,
                  total + (depth+2)*following/r**(depth+1),
                  prefix_mass * probability)

    visit(0, F(1), F(1), F(1))
    assert mass == 1
    return {"mean": first, "second": second, "probability_mass": mass,
            "enumerated_prefix_nodes": nodes, "maximum_samples": k}


def check_distribution(label, a, b, values, probabilities, r):
    assert 0 < a <= b and all(a <= x <= b for x in values)
    assert all(p >= 0 for p in probabilities) and sum(probabilities) == 1
    rho = 1-a/b
    assert rho**2 < r < 1
    q = sum(p*x for p, x in zip(probabilities, values, strict=True))
    alpha = sum(p*(1-x/b) for p, x in zip(probabilities, values, strict=True))
    gamma = sum(p*(1-x/b)**2 for p, x in zip(probabilities, values, strict=True))
    assert alpha == 1-q/b and gamma <= rho*alpha <= rho**2
    recursive = recursive_moments(alpha, gamma, r)
    expected, second = recursive["E_T"]/b**2, recursive["E_T2"]/b**4
    assert expected == 1/q**2
    assert second == closed_second(alpha, gamma/r, b)
    assert second <= closed_second(rho, rho**2/r, b)
    if r == rho:
        assert second*q**4 <= 1+4*alpha+alpha**2 <= 1+4*rho+rho**2 < 6
    capped = capped_enumeration(values, probabilities, b, r, 6)
    assert capped["mean"] == fixed_expectation(alpha, b, 6)
    assert expected-capped["mean"] == relative_tail(alpha, 6)/q**2
    assert capped["second"] <= second
    return {"label": label, "a": a, "b": b, "values": values,
            "probabilities": probabilities, "r": r, "rho": rho,
            "q": q, "alpha": alpha, "gamma": gamma,
            "exact_E_A": expected, "exact_E_A2": second,
            "relative_variance": second/expected**2-1,
            "E_N": r/(1-r), "recursive_moments": recursive,
            "explicitly_capped_tree_check": capped}


def check_fixed_tail_and_primitive():
    checks = 0
    for b in (F(1), F(3), F(7, 2)):
        for k in (0, 1, 2, 4, 8, 12):
            # H_K(q)=b^-1 sum_(n=0)^(K+1)(1-q/b)^n.
            primitive = [1/b] * (k+2)
            derivative_in_q = [-coefficient/b for coefficient in poly_derivative(primitive)]
            assert derivative_in_q == [-(n+1)/b**2 for n in range(k+1)]
            tail_coefficients = [F(0)]*(k+3)
            tail_coefficients[k+1], tail_coefficients[k+2] = F(k+2), F(-k-1)
            monotone_derivative = [F(0)]*(k+2)
            monotone_derivative[k] = F((k+1)*(k+2))
            monotone_derivative[k+1] = -monotone_derivative[k]
            assert poly_derivative(tail_coefficients) == monotone_derivative
            for index in range(20):
                alpha = F(index, 20)
                q = b*(1-alpha)
                truncated = fixed_expectation(alpha, b, k)
                assert 1/q**2-truncated == relative_tail(alpha, k)/q**2
                assert poly_value(derivative_in_q, alpha) == -truncated
                assert 1/q-poly_value(primitive, alpha) == alpha**(k+2)/q
                assert poly_value(monotone_derivative, alpha) >= 0
                checks += 1
    rho, k = F(1, 2), 12
    gradient_bound = relative_tail(rho, k)
    assert gradient_bound == F(15, 16384)
    assert rho**(k+2) == F(1, 16384)
    assert relative_tail(F(0), k) == 0
    assert relative_tail(F(1), k) == 1
    return {"exact_grid_checks": checks, "polynomial_coefficient_identities": True,
            "chosen_K": k, "rho": rho, "maximum_normalizer_samples": k,
            "uniform_relative_gradient_bias_bound": gradient_bound,
            "uniform_relative_primitive_value_gap": rho**(k+2),
            "capped_randomized_expected_samples_r_rho": rho*(1-rho**k)/(1-rho)}


def shared_sample_counterexample():
    a, b, r = F(1, 2), F(3), F(5, 6)
    values, probabilities = (F(1), F(2)), (F(1, 2), F(1, 2))
    q = F(3, 2)
    alpha = sum(p*(1-x/b) for p, x in zip(probabilities, values, strict=True))
    gamma = sum(p*(1-x/b)**2 for p, x in zip(probabilities, values, strict=True))
    moments = recursive_moments(alpha, gamma, r)
    e_db = sum(p*x*(1-x/b) for p, x in zip(probabilities, values, strict=True))
    # D=X0 is the exact path derivative for X_theta=theta*X0 at theta=1.
    actual = (q+e_db*(moments["E_S"]+moments["E_T"]))/b**2
    independent = moments["E_T"]/b**2*q
    assert actual == F(11, 18) and independent == F(2, 3)
    assert -actual-(-independent) == F(1, 18)
    assert all(a <= theta*x <= b for theta in (F(3, 4), F(5, 4)) for x in values)
    return {"parameterization": "X_theta=theta*X0; X0=1 or 2 equiprobable",
            "theta_domain": [F(3, 4), F(5, 4)], "a": a, "b": b,
            "shared_E_A_times_D": actual, "independent_E_A_times_E_D": independent,
            "shared_gradient": -actual, "true_gradient": -independent,
            "gradient_bias": F(1, 18)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Exact mathematical qualification results are immutable")
    started = time.perf_counter()
    specifications = [
        ("harmonic_domain_endpoint_mixture", F(1,2), F(1), (F(1,2), F(1)), (F(1,2), F(1,2)), F(1,2)),
        ("sharp_r_rho_relative_variance", F(1,2), F(1), (F(1,2), F(1,2)), (F(1,2), F(1,2)), F(1,2)),
        ("nonuniform_endpoint_probabilities", F(1), F(4), (F(1), F(4)), (F(1,3), F(2,3)), F(4,5)),
        ("second_domain_r_rho", F(2), F(5), (F(2), F(5)), (F(2,5), F(3,5)), F(3,5)),
        ("interior_support", F(1), F(5), (F(3), F(4)), (F(1,2), F(1,2)), F(9,10)),
        ("near_uniform_L2_threshold", F(1,2), F(1), (F(1,2), F(1,2)), (F(1,2), F(1,2)), F(13,50)),
    ]
    distributions = [check_distribution(*row) for row in specifications]
    assert distributions[1]["exact_E_A"] == 4
    assert distributions[1]["exact_E_A2"] == 52
    assert distributions[1]["relative_variance"] == F(9, 4)
    # Degenerate rho=0 has no random computation and avoids division by r=0.
    degenerate = {"rho": F(0), "constant_X": F(2), "N": 0,
                  "A": F(1,4), "E_A2": F(1,16)}
    assert degenerate["A"]**2 == degenerate["E_A2"]
    primitive = check_fixed_tail_and_primitive()
    shared = shared_sample_counterexample()
    result = {"schema": "hepta.harmonic-population-normalizer.exact-reference.v1",
              "status": "passed", "arithmetic": "fractions.Fraction",
              "uncapped_moments": "independent five-equation memoryless recursion; no random-time cap",
              "two_point_distributions": distributions,
              "fixed_K_tail_and_primitive": primitive,
              "shared_sample_counterexample": shared,
              "rho_zero_endpoint": degenerate,
              "scope": {"neural_calls": 0, "codec_calls": 0, "optimizer_steps": 0,
                        "random_draws": 0, "Monte_Carlo_used": False,
                        "physical_deadline_proved": False, "TEST_used": False,
                        "bounded_sample_unbiased_claim": False},
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "elapsed_seconds": time.perf_counter()-started}
    args.output.write_text(json.dumps(serial(result), indent=2)+"\n")
    print(json.dumps({"status": "passed", "distributions": len(distributions),
                      "tail_primitive_checks": primitive["exact_grid_checks"],
                      "output": str(args.output),
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
