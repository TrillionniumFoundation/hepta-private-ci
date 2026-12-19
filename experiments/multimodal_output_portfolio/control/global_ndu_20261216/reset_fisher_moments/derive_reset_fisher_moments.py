"""Exact algebra for an unbounded-negative-state reset Fisher moment bound.

This is a deterministic engineering oracle, not a probability-law execution.
All decisions use Fraction; decimal displays do not establish inequalities.
"""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time


MOMENTS = (F(1), F(8, 5), F(2), F(16, 5), F(6))
R_COHORT = tuple(map(F, ("0", ".1", ".3", "1", "2", "10", "100")))
H_COHORT = (0, 1, 2, 4, 8, 16, 32, 64)
OLD_TRACE = F(136216256131, 777924)
OLD_ROWS = {"v": F(1143068, 567), "sigma": F(54981425, 441),
            "b": F(127535675, 5292), "t": F(4727761025, 194481)}
SOURCES = {
    "compact_note": "80374c311746618651f51b800f58ff17ec0b8046",
    "compact_oracle": "bcf3219acb55fe38ed77e0c6867d1db7d940c66a",
    "compact_result": "6085c7d7131605ff59223301c9ce510dad49e2da",
    "reset_law": "1025ab7e0a86d3debfec16744fbcaca5a9070d0f",
}


def add(*polynomials):
    result = [F(0)] * max(map(len, polynomials))
    for p in polynomials:
        for k, x in enumerate(p):
            result[k] += x
    return result


def scale(p, factor):
    return [factor * x for x in p]


def multiply(p, q):
    result = [F(0)] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        for j, y in enumerate(q):
            result[i + j] += x * y
    return result


def evaluate(p, x):
    result = F(0)
    for coefficient in reversed(p):
        result = result * x + coefficient
    return result


def encoded(x):
    if isinstance(x, F):
        return {"numerator": str(x.numerator), "denominator": str(x.denominator),
                "decimal_display_only": float(x)}
    if isinstance(x, dict):
        return {k: encoded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [encoded(v) for v in x]
    return x


def build_envelopes():
    # Each entry is [alpha(r), beta(r), gamma(r)], for alpha+beta*B+gamma*B^2.
    b, gap, s, lo, tmax, amplitude = F(4, 5), F(1, 2), F(3, 5), F(7, 10), F(9, 10), F(4, 5)
    q = s * s * lo
    d = [tmax, F(1)]
    d_plus_r = add(d, [F(0), F(1)])
    twice_d_plus_r = add(scale(d, 2), [F(0), F(1)])
    kb = max(1 / min(b, gap), 2 / b)
    rows = {
        "v": [add(scale(d, 4 / q), [1 / gap]), [5 * amplitude / q], [F(0)]],
        "sigma": [add([3 / s], scale(multiply(d, d_plus_r), 8 / (q * s))),
                  scale(twice_d_plus_r, 8 * amplitude / (q * s)), [9 * amplitude**2 / (q * s)]],
        "b": [add(scale(multiply(d, d), 4 / (b * q)), scale(d_plus_r, 2 / q), [kb]),
              add([3 * amplitude / q], scale(d, 9 * amplitude / (b * q))), [5 * amplitude**2 / (b * q)]],
        "t": [add([F(3, 2) / lo], scale(multiply(d, d_plus_r), 4 / (q * lo))),
              add([amplitude / q], scale(twice_d_plus_r, 4 * amplitude / (q * lo))),
              [F(9, 2) * amplitude**2 / (q * lo)]],
    }
    fisher_rows = {}
    for name, row in rows.items():
        fisher_rows[name] = add(*(scale(multiply(x, y), MOMENTS[i + j])
                                 for i, x in enumerate(row) for j, y in enumerate(row)))
    return rows, fisher_rows, add([tmax / s**2], *fisher_rows.values())


def scalar_reference(r):
    # Independent direct substitution into the historical four score formulas.
    d, q, a, s, b, lo = r + F(9, 10), F(63, 250), F(4, 5), F(3, 5), F(4, 5), F(7, 10)
    rows = ((4*d/q+2, 5*a/q, 0),
            (3/s+8*d*(d+r)/(q*s), 8*a*(2*d+r)/(q*s), 9*a*a/(q*s)),
            (4*d*d/(b*q)+2*(d+r)/q+F(5, 2), 3*a/q+9*d*a/(b*q), 5*a*a/(b*q)),
            (F(3, 2)/lo+4*d*(d+r)/(q*lo), a/q+4*a*(2*d+r)/(q*lo), F(9, 2)*a*a/(q*lo)))
    return F(5, 2) + sum(x*y*MOMENTS[i+j] for row in rows
                            for i, x in enumerate(row) for j, y in enumerate(row))


def power_sums(h):
    h = F(h)
    return (h, h*(h-1)/2, h*(h-1)*(2*h-1)/6, h*h*(h-1)*(h-1)/4,
            (h-1)*h*(2*h-1)*(3*h*h-3*h-1)/30)


def compose_linear(p, intercept, slope):
    result, power = [F(0)], [F(1)]
    for coefficient in p:
        result = add(result, scale(power, coefficient))
        power = multiply(power, [intercept, slope])
    return result


def pathwise_cases():
    # Piecewise-linear rational path representatives; no Brownian samples.
    cohort = itertools.product((F(-20), F(-3, 10), F(0), F(3, 10)),
                               (F(4, 5), F(1)), (F(3, 5), F(4, 5)),
                               (F(-1), F(0), F(1)), range(-2, 3), range(-2, 3))
    count, min_slack, min_upper_gap = 0, None, None
    for v, b, sigma, mu, mid, end in cohort:
        t, root_t = F(81, 100), F(9, 10)
        assert b-v >= F(1, 2)
        xmid, xend = v+mu*t/2+sigma*root_t*mid, v+mu*t+sigma*root_t*end
        maximum = max(v, xmid, xend)
        n = max(0, maximum // b)
        terminal = xend-b*n
        brownian_bound = max(abs(mid), abs(end))
        lower = -max(-v, F(0))-2*F(9, 10)-2*F(4, 5)*brownian_bound
        assert b*n <= max(maximum, F(0))
        assert max(maximum, F(0)) <= max(v, F(0))+F(9, 10)+F(4, 5)*brownian_bound
        assert terminal >= lower and terminal < b
        slack, upper_gap = terminal-lower, b-terminal
        min_slack = slack if min_slack is None else min(min_slack, slack)
        min_upper_gap = upper_gap if min_upper_gap is None else min(min_upper_gap, upper_gap)
        count += 1
    assert count == 1200
    return {"deterministic_piecewise_linear_paths": count, "minimum_lower_slack": min_slack,
            "minimum_positive_terminal_gap": min_upper_gap, "random_samples": 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    assert F(4, 5)**2 >= F(4, 5)**2 * F(9, 10)
    assert F(8, 5)**4 >= 6
    pi_lower = 4*sum((F(1, 2*k+1) if k % 2 == 0 else -F(1, 2*k+1)) for k in range(64))
    assert pi_lower > F(25, 8)
    score_rows, fisher_rows, polynomial = build_envelopes()
    assert len(polynomial) == 5 and polynomial[-1] > 0 and all(x >= 0 for x in polynomial)
    q0, s0, b0, lo = F(63, 250), F(3, 5), F(4, 5), F(7, 10)
    assert polynomial[4] == 256/(q0*q0*s0*s0)+16/(b0*b0*q0*q0)+64/(q0*q0*lo*lo)
    for name, row in fisher_rows.items():
        assert evaluate(row, F(3, 10)) == OLD_ROWS[name]
    assert evaluate(polynomial, F(3, 10)) == OLD_TRACE
    scalar_checks = [{"abs_voltage": r, "trace_upper": evaluate(polynomial, r)} for r in R_COHORT]
    assert all(evaluate(polynomial, r) == scalar_reference(r) for r in R_COHORT)
    c0, gamma = F(13, 10), F(109, 25)
    assert gamma == 2*(F(9, 10)+F(8, 5)*F(4, 5))
    in_k = compose_linear(polynomial, c0, gamma)
    horizons = []
    for h in H_COHORT:
        direct = sum((evaluate(polynomial, c0+gamma*k) for k in range(h)), F(0))
        closed = sum(x*y for x, y in zip(in_k, power_sums(h)))
        growth_upper = evaluate(polynomial, c0+gamma)*h**5
        assert direct == closed and direct <= growth_upper
        horizons.append({"H": h, "sum_trace_upper_for_LJ_one": direct,
                         "H_power_five_upper_for_LJ_one": growth_upper})
    weighted_growth = []
    for growth_q, normal_max_moment in ((1, F(30)), (2, F(210))):
        p = 4+2*growth_q
        assert F(2)**p >= normal_max_moment
        gamma_p = 2*(F(9, 10)+2*F(4, 5))
        for h in H_COHORT:
            direct = sum(((1+(c0+gamma_p*k)**(2*growth_q))*evaluate(polynomial, c0+gamma_p*k)
                          for k in range(h)), F(0))
            constant = (1+(c0+gamma_p)**(2*growth_q))*evaluate(polynomial, c0+gamma_p)
            upper = constant*h**(5+2*growth_q)
            assert direct <= upper
            weighted_growth.append({"q": growth_q, "p": p, "H": h,
                "brownian_p_moment_upper": normal_max_moment, "rational_p_norm_upper": F(2),
                "initial_negative_Lp_norm_for_this_cohort": F(3, 10),
                "sum_weighted_trace_for_LJ_one": direct, "H_polynomial_upper_for_LJ_one": upper})
    next_v = F(4, 5)*F(9, 10)
    assert next_v < 1 and 1-next_v < F(1, 2)
    result = {
        "schema": "hepta-reset-fisher-negative-tail-rational-oracle-v1", "complete": True,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_version": platform.python_version(), "historical_source_blobs": SOURCES,
        "scope": "exact algebra plus deterministic path representatives; no stochastic-law or model execution",
        "groups_passed": 6, "groups": ["rational_moment_bounds", "quartic_coefficients_and_historical_trace",
            "independent_scalar_substitution", "pathwise_reset_inequalities", "finite_horizon_polynomial",
            "next_active_gap_not_automatic"],
        "brownian_moment_upper": MOMENTS, "pi_integral_lower": pi_lower,
        "fourth_root_six_rational_upper": F(8, 5), "score_envelopes_polynomial_in_abs_v": score_rows,
        "coordinate_second_moment_polynomials": fisher_rows,
        "trace_polynomial_coefficients_ascending": polynomial,
        "historical_abs_v": F(3, 10), "historical_trace_reproduced": OLD_TRACE,
        "scalar_substitution_cohort": scalar_checks, "pathwise_checks": pathwise_cases(),
        "L4_state_upper_intercept": c0, "L4_state_upper_slope": gamma,
        "initial_state_for_horizon_cohorts": {"kind": "deterministic", "v0": F(-3, 10),
            "negative_Lp_norm": F(3, 10), "orders_p": [4, 6, 8]},
        "trace_polynomial_in_step_k": in_k, "sum_trace_asymptotic_H5_coefficient": in_k[4]/5,
        "horizon_cohort": horizons,
        "polynomial_Jacobian_growth_cohort": weighted_growth,
        "gap_witness": {"old_initial_v": F(0), "old_b": F(1), "old_gap": F(1),
            "mu": F(0), "sigma": F(4, 5), "t": F(81, 100), "path_mid_W": F(0), "path_end_W": F(1),
            "N": 0, "terminal_v": next_v, "required_gap": F(1, 2),
            "largest_new_barrier": F(1), "largest_possible_next_gap": 1-next_v},
        "conditions": ["piecewise frozen predictable physical parameters", "positive sigma/time/barrier lower bounds",
            "active initial gap at least delta", "initial positive voltage at most b_max and initial negative fourth moment finite",
            "fixed-gap mean-zero conditional scores and valid differentiation of the joint law",
            "weighted full-Jacobian moments; uniform LJ only for the displayed H5 bound",
            "horizon examples use deterministic v0=-3/10, hence negative L4/L6/L8 norms all equal 3/10",
            "policy/STOP derivatives and payoff derivative moments are separate"],
        "ledger": {"random_draws": 0, "density_calls": 0, "score_calls": 0,
            "quadrature_points": 0, "model_forward_calls": 0, "training_updates": 0},
        "elapsed_seconds_before_output_write": time.perf_counter()-started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(encoded(result), indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"complete": True, "groups_passed": 6,
        "pathwise_representatives": 1200, "historical_trace_exact": str(OLD_TRACE),
        "source_sha256": result["source_sha256"], "output_bytes": args.output.stat().st_size,
        "elapsed_seconds": time.perf_counter()-started}))


if __name__ == "__main__":
    main()
