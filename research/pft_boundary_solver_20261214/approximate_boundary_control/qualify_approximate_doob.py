"""Fixed analytic/Fraction qualification; no imported scientific solver.

Decimal log/exp comparisons are diagnostics, not outward machine bounds.
The five input models and predicates are fixed before the first execution.
"""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from math import comb
from pathlib import Path
import platform
import time
import traceback


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def dec(value):
    value = F(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def trim(values):
    values = list(values)
    while len(values) > 1 and values[-1] == 0:
        values.pop()
    return values


def add(left, right):
    out = [F(0)] * max(len(left), len(right))
    for i, value in enumerate(left):
        out[i] += value
    for i, value in enumerate(right):
        out[i] += value
    return trim(out)


def scale(values, scalar):
    return trim([scalar * value for value in values])


def multiply(left, right):
    out = [F(0)] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            out[i + j] += a * b
    return trim(out)


def evaluate(values, value):
    out = value * 0
    for coefficient in reversed(values):
        converted = dec(coefficient) if isinstance(value, Decimal) else coefficient
        out = out * value + converted
    return out


def derivative(values):
    return trim([i * values[i] for i in range(1, len(values))] or [F(0)])


def primitive(values):
    return [F(0)] + [v / (i + 1) for i, v in enumerate(values)]


def log2_coefficient(value):
    value = F(value)
    require(value > 0, "positive logarithm")
    numerator, denominator = value.numerator, value.denominator
    require(numerator & (numerator - 1) == 0, "power-of-two numerator")
    require(denominator & (denominator - 1) == 0, "power-of-two denominator")
    return F(numerator.bit_length() - denominator.bit_length())


def tanh(value):
    exponential = (2 * value).exp()
    return (exponential - 1) / (exponential + 1)


def two_state_from_zero(a, b, log2_duration):
    """Exact endpoint and occupation polynomial in L=log(2)."""
    total = a + b
    require(a >= 0 and b >= 0 and total > 0, "valid two-state rates")
    exponent = total * log2_duration
    require(exponent.denominator == 1 and exponent >= 0, "rational semigroup profile")
    decay = F(1, 2 ** exponent.numerator)
    p1 = a * (1 - decay) / total
    occupied0 = [a * (1 - decay) / total**2, b * log2_duration / total]
    return decay, p1, trim(occupied0)


def constant_wrong_backward(case, tolerance):
    qa, qb = map(F, case["reference_rates"])
    g0, g1 = map(F, case["terminal_g"])
    h0, h1 = map(F, case["approximate_h"])
    duration = F(case["duration_log2_multiple"])
    beta = F(case["beta"])
    require(case["initial_state"] == 0 and qa == qb == 1, "fixed symmetric reference")
    require(g0 > 0 and g1 > 0 and h0 > 0 and h1 > 0, "positive terminal and potential")
    reference_decay, reference_p1, _ = two_state_from_zero(qa, qb, duration)
    normalizer = (1 - reference_p1) * g0 + reference_p1 * g1
    optimal_p1 = reference_p1 * g1 / normalizer
    a, b = qa * h1 / h0, qb * h0 / h1
    candidate_decay, candidate_p1, occupied0 = two_state_from_zero(a, b, duration)
    occupied1 = add([F(0), duration], scale(occupied0, F(-1)))
    residual = [qa * (h1 - h0) / h0, qb * (h0 - h1) / h1]
    terminal_logs = [log2_coefficient(h0 / g0), log2_coefficient(h1 / g1)]
    require(terminal_logs[0] == terminal_logs[1], "terminal mismatch is scalar gauge")
    # Each row's entropy rate is a polynomial in L; compute before simplification.
    entropy_rate0 = [qa - a, a * log2_coefficient(a / qa)]
    entropy_rate1 = [qb - b, b * log2_coefficient(b / qb)]
    kl_reference = add(multiply(occupied0, entropy_rate0), multiply(occupied1, entropy_rate1))
    terminal_cost = [F(0), -beta * ((1 - candidate_p1) * log2_coefficient(g0)
                                     + candidate_p1 * log2_coefficient(g1))]
    objective = add(scale(kl_reference, beta), terminal_cost)
    expected_residual = add(scale(occupied0, residual[0]), scale(occupied1, residual[1]))
    gap_from_density = add([F(0), terminal_logs[0] - log2_coefficient(h0)],
                           scale(expected_residual, F(-1)))
    # Independent optimum occupation: integrate P(X_t=0)*h(t,0)/Z.
    u, v = (g0 + g1) / 2, (g0 - g1) / 2
    optimal_occupied0 = [(u + v) * (1 - reference_decay) / (4 * normalizer),
                        duration * (u + v * reference_decay) / (2 * normalizer)]
    optimal_occupied1 = add([F(0), duration], scale(optimal_occupied0, F(-1)))
    optimal_expected_residual = add(scale(optimal_occupied0, residual[0]),
                                    scale(optimal_occupied1, residual[1]))
    reverse_without_logz = add(optimal_expected_residual,
                               [F(0), log2_coefficient(h0) - terminal_logs[0]])
    expected = {
        "rational_endpoints": (reference_p1, normalizer, optimal_p1, candidate_p1)
                              == (F(15, 32), F(47, 64), F(30, 47), F(31, 40)),
        "candidate_rates_and_residual": (a, b, residual) == (F(2), F(1, 2), [F(1), F(-1, 2)]),
        "semigroup_decays": (reference_decay, candidate_decay) == (F(1, 16), F(1, 32)),
        "candidate_occupation": occupied0 == [F(31, 100), F(2, 5)],
        "optimal_occupation": optimal_occupied0 == [F(15, 94), F(1)],
        "entropy_exact_polynomial": kl_reference == [F(-93, 200), F(47, 40)],
        "objective_exact_polynomial": objective == [F(-93, 200), F(7, 5)],
        "likelihood_objective_identity": scale(gap_from_density, beta) == objective,
        "reverse_kl_exact_polynomial": reverse_without_logz == [F(45, 188), F(-1, 2)],
    }
    require(all(expected.values()), "constant backward exact identities")
    ell = Decimal(2).ln()
    logz = dec(normalizer).ln()
    forward = evaluate(gap_from_density, ell) + logz
    reverse = evaluate(reverse_without_logz, ell) - logz
    gap = evaluate(objective, ell) + dec(beta) * logz
    omega = dec((max(residual) - min(residual)) * duration) * ell
    bound = omega * omega / 8
    endpoint_tv = abs(candidate_p1 - optimal_p1)
    diagnostics = {
        "forward_kl_nonnegative_and_bounded": 0 <= forward <= bound,
        "reverse_kl_nonnegative_and_bounded": 0 <= reverse <= bound,
        "objective_gap_equals_beta_kl": abs(gap - dec(beta) * forward) <= tolerance,
        "endpoint_tv_below_path_tv_upper": dec(endpoint_tv) <= tanh(omega / 4),
    }
    require(all(diagnostics.values()), "constant backward Decimal diagnostics")
    return {"checks": expected | diagnostics, "reference_terminal_p1": reference_p1,
            "normalizer": normalizer, "optimal_terminal_p1": optimal_p1,
            "candidate_terminal_p1": candidate_p1, "candidate_rates": [a, b],
            "residual": residual, "occupied0_polynomial_in_log2": occupied0,
            "optimal_occupied0_polynomial_in_log2": optimal_occupied0,
            "kl_to_reference_polynomial_in_log2": kl_reference,
            "objective_polynomial_before_beta_logz": objective,
            "kl_forward": forward, "kl_reverse": reverse, "objective_gap": gap,
            "omega": omega, "kl_upper": bound, "path_tv_upper": tanh(omega / 4),
            "endpoint_tv": endpoint_tv, "full_path_tv_evaluated": False}


def pure_scalar_gauge(case, tolerance):
    require(case["reference_rates"] == ["1", "1"] and case["terminal_g"] == ["1", "1"],
            "fixed gauge reference and terminal")
    require(F(case["duration"]) == 1 and case["initial_state"] == 0, "fixed gauge interval")
    power = case["power"]
    require(type(power) is int and power == 16, "fixed gauge power")
    coefficients = [F(comb(power, k)) for k in range(power + 1)]
    differentiated = derivative(coefficients)
    expected_derivative = [F(power * comb(power - 1, k)) for k in range(power)]
    endpoint = evaluate(coefficients, F(1))
    log_endpoint = dec(endpoint).ln()
    integrated_residual = dec(power) * Decimal(2).ln()
    checks = {
        "polynomial_derivative_identity": differentiated == expected_derivative,
        "positive_polynomial_coefficients": all(c > 0 for c in coefficients),
        "same_potential_for_both_states": endpoint == 65536,
        "endpoint_and_residual_gauge_cancel": abs(log_endpoint - integrated_residual) <= tolerance,
    }
    require(all(checks.values()), "pure gauge identities")
    return {"checks": checks, "scalar_coefficients": coefficients, "terminal_scalar": endpoint,
            "terminal_log_error": log_endpoint, "absolute_residual_integral": integrated_residual,
            "rates_unchanged_by_exact_common_ratio": True, "omega": F(0),
            "path_kl": F(0), "path_tv": F(0), "objective_gap": F(0)}


def hidden_between_snapshots(case, tolerance):
    require(case["reference_rates"] == ["1", "0"] and case["terminal_g"] == ["1", "1"],
            "fixed absorbing reference and terminal")
    require(F(case["duration"]) == 1 and case["initial_state"] == 0, "fixed bump interval")
    alpha = F(case["bump_factor"])
    b = scale(multiply(multiply([F(0), F(0), F(1)], [F(1), F(-2), F(1)]),
                       [F(1), F(-4), F(4)]), alpha)
    integral = primitive(b)
    area = evaluate(integral, F(1))
    u = F(1, 6)
    maximum = alpha * u * u * (1 - 4 * u)
    snapshots = [F(value) for value in case["snapshots"]]
    checks = {
        "expanded_polynomial": b == list(map(F, [0, 0, 210, -1260, 2730, -2520, 840])),
        "primitive_derivative": derivative(integral) == b,
        "snapshot_values_exact": all(evaluate(b, t) == 0 for t in snapshots),
        "integrated_hazard_error_exact": area == 1,
        "maximum_by_polynomial_factor_proof": maximum == F(35, 18),
    }
    require(all(checks.values()), "hidden bump polynomial identities")
    paths = []
    for item in case["absorption_times"]:
        t = F(item)
        bt, integrated = evaluate(b, t), evaluate(integral, t)
        direct = dec(1 + bt).ln() - dec(integrated)
        residual_integral = dec(integrated) + Decimal(1).ln() - dec(1 + bt).ln()
        defect = direct + residual_integral
        require(abs(defect) <= tolerance, "one-jump density identity")
        paths.append({"absorption_time": t, "b": bt, "integrated_b": integrated,
                      "direct_log_ratio": direct, "residual_integral": residual_integral,
                      "identity_defect": defect})
    no_jump_reference = Decimal(-1).exp()
    no_jump_candidate = (-Decimal(1) - dec(area)).exp()
    tv_lower = no_jump_reference - no_jump_candidate
    checks["positive_full_path_tv_lower"] = tv_lower > dec(F(23, 100))
    require(checks["positive_full_path_tv_lower"], "snapshot counterexample gap")
    return {"checks": checks, "b_coefficients": b, "primitive_coefficients": integral,
            "snapshot_times": snapshots, "uniform_h_range_from_factor_proof": [F(1), 1 + maximum],
            "integrated_hazard_error": area, "no_jump_log_density_ratio_exact": -area,
            "reference_no_jump_probability": no_jump_reference,
            "candidate_no_jump_probability": no_jump_candidate,
            "path_tv_lower": tv_lower, "one_jump_path_checks": paths,
            "full_path_kl_evaluated": False}


def deterministic_refresh(case, tolerance):
    require(case["reference_rates"] == ["1", "0"] and case["terminal_g"] == ["1", "1"],
            "fixed refresh reference and terminal")
    require(F(case["duration"]) == 1 and case["initial_state"] == 0, "fixed refresh interval")
    before, after = [list(map(F, case[key])) for key in ["h_before", "h_after"]]
    first = F(case["refresh_time"])
    second = F(case["duration"]) - first
    a, b = before[1] / before[0], after[1] / after[0]
    hazard_difference = first * (a - 1) + second * (b - 1)
    endpoint_log_coefficient = log2_coefficient(after[0] / before[0])
    jumps = [log2_coefficient(after[i] / before[i]) for i in range(2)]
    correct_log_ratio = [-hazard_difference, endpoint_log_coefficient - jumps[0]]
    incorrect_log_ratio = [-hazard_difference, endpoint_log_coefficient]
    ell = Decimal(2).ln()
    survival_first = (-dec(a * first)).exp()
    survival_second = (-dec(b * second)).exp()
    occupied_first = (1 - survival_first) / dec(a)
    occupied_second = survival_first * (1 - survival_second) / dec(b)
    psi_a = dec(a) * dec(a).ln() - dec(a) + 1
    psi_b = dec(b) * dec(b).ln() - dec(b) + 1
    path_kl = occupied_first * psi_a + occupied_second * psi_b
    terminal_logs = [log2_coefficient(after[i]) for i in range(2)]
    omega = dec(max(terminal_logs) - min(terminal_logs) + max(jumps) - min(jumps)) * ell
    omega += dec(first * abs(a - 1) + second * abs(b - 1))
    # Independent expected log density: jump mark expectation minus integrated exit difference.
    jump_prob_first = 1 - survival_first
    jump_prob_second = survival_first * (1 - survival_second)
    density_kl = jump_prob_first * dec(a).ln() + jump_prob_second * dec(b).ln()
    density_kl -= (dec(a) - 1) * occupied_first + (dec(b) - 1) * occupied_second
    checks = {
        "rates_exact": [a, b] == [F(2), F(1, 2)],
        "direct_no_jump_ratio_exact": trim(correct_log_ratio) == [F(-1, 4)],
        "omitted_refresh_is_factor_two_wrong": incorrect_log_ratio == [F(-1, 4), F(1)],
        "refresh_log_jump_coefficients": jumps == [F(1), F(-1)],
        "complete_path_kl_identity": abs(path_kl - density_kl) <= tolerance,
        "complete_path_kl_bounded": 0 <= path_kl <= omega * omega / 8,
    }
    require(all(checks.values()), "deterministic refresh identities")
    return {"checks": checks, "actual_phase_rates": [a, b],
            "phase_durations": [first, second], "no_jump_log_ratio_exact": -hazard_difference,
            "correct_no_jump_log_polynomial": trim(correct_log_ratio),
            "incorrect_no_jump_log_polynomial": incorrect_log_ratio,
            "refresh_log_jumps_in_log2": jumps, "expected_occupations": [occupied_first, occupied_second],
            "path_kl": path_kl, "path_kl_from_density": density_kl,
            "omega_with_refresh": omega, "kl_upper": omega * omega / 8}


def fixed_initial_distribution(case, tolerance):
    require(case["reference_rates"] == ["0", "0"] and F(case["duration"]) == 1,
            "fixed zero generator")
    rho = list(map(F, case["initial_distribution"]))
    g = list(map(F, case["terminal_g"]))
    require(sum(rho) == 1 and all(v > 0 for v in rho + g), "positive fixed initial profile")
    normalizer = sum(p * v for p, v in zip(rho, g))
    conditional = [p * (v / v) for p, v in zip(rho, g)]
    incorrectly_global = [p * v / normalizer for p, v in zip(rho, g)]
    initial_tv = sum(abs(a - b) for a, b in zip(rho, incorrectly_global)) / 2
    checks = {
        "conditional_initial_preserved": conditional == rho,
        "global_tilt_changes_initial": incorrectly_global == [F(1, 3), F(2, 3)] != rho,
        "initial_tv_exact": initial_tv == F(1, 6),
        "fixed_initial_has_no_available_state_change": case["reference_rates"] == ["0", "0"],
    }
    require(all(checks.values()), "same initial condition")
    return {"checks": checks, "fixed_initial": rho, "conditional_optimal_initial": conditional,
            "invalid_global_tilt_initial": incorrectly_global, "initial_tv_violation": initial_tv,
            "fixed_initial_path_kl": F(0), "fixed_initial_objective": -sum(dec(p) * dec(v).ln()
                                                                               for p, v in zip(rho, g))}


def probability_lemma(specification, tolerance):
    mu, nu = [list(map(F, specification[key])) for key in ["mu", "nu"]]
    require(sum(mu) == sum(nu) == 1 and all(x > 0 for x in mu + nu), "lemma probabilities")
    ratios = [a / b for a, b in zip(nu, mu)]
    omega = dec(max(ratios) / min(ratios)).ln()
    tv = sum(abs(a - b) for a, b in zip(nu, mu)) / 2
    forward = sum(dec(p) * dec(r).ln() for p, r in zip(nu, ratios))
    reverse = -sum(dec(p) * dec(r).ln() for p, r in zip(mu, ratios))
    checks = {"tv_exact": tv == F(specification["expected_tv"]) == F(3, 5),
              "tv_tanh_constant_attained": abs(dec(tv) - tanh(omega / 4)) <= tolerance,
              "both_kl_bounds": 0 <= forward <= omega * omega / 8 and 0 <= reverse <= omega * omega / 8}
    require(all(checks.values()), "probability lemma")
    return {"checks": checks, "density_ratios": ratios, "omega": omega,
            "tv": tv, "tanh_upper": tanh(omega / 4), "kl_forward": forward, "kl_reverse": reverse}


def qualify(directory):
    started, cpu = time.perf_counter(), time.process_time()
    result = {"schema": "hepta.approximate-doob.qualification.v1", "passed": False,
              "case_count": 0, "cases": [], "failure": None,
              "strict_machine_bound_claimed": False, "old_finite_qualification_rerun": False,
              "owner_adoption": False, "actual_distributed_control": False}
    try:
        manifest_bytes = (directory / "SOURCE_MANIFEST.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        for name, metadata in manifest["files"].items():
            content = (directory / name).read_bytes()
            require(len(content) == metadata["bytes"]
                    and hashlib.sha256(content).hexdigest() == metadata["sha256"], "frozen source: " + name)
        fixed = json.loads((directory / "fixed_inputs.json").read_bytes())
        require(fixed["schema"] == "hepta.approximate-doob.fixed-inputs.v1", "fixed input profile")
        require(fixed["decimal_precision"] == 80
                and fixed["diagnostic_absolute_tolerance"] == "1e-60"
                and fixed["strict_machine_bound_claimed"] is False, "fixed numerical protocol")
        functions = [constant_wrong_backward, pure_scalar_gauge, hidden_between_snapshots,
                     deterministic_refresh, fixed_initial_distribution]
        require([case["name"] for case in fixed["cases"]] == [fun.__name__ for fun in functions],
                "five fixed cases")
        with localcontext() as context:
            context.prec = fixed["decimal_precision"]
            tolerance = Decimal(fixed["diagnostic_absolute_tolerance"])
            for case, function in zip(fixed["cases"], functions):
                result["cases"].append({"name": case["name"], **function(case, tolerance)})
            result["probability_lemma"] = probability_lemma(fixed["probability_lemma"], tolerance)
        result["case_count"] = len(result["cases"])
        result["source_sha256"] = {name: metadata["sha256"] for name, metadata in manifest["files"].items()}
        result["source_manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
        result["passed"] = True
    except Exception:
        result["failure"] = traceback.format_exc()
        result["case_count"] = len(result["cases"])
    result["execution"] = {"python": platform.python_version(),
                           "decimal_precision": 80,
                           "wall_seconds": time.perf_counter() - started,
                           "cpu_seconds": time.process_time() - cpu,
                           "scope": "Source read/hash, fixed input parsing and Fraction/Decimal qualification only."}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("preserve first results")
    result = qualify(Path(__file__).resolve().parent)
    with args.output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, default=str)
        handle.write("\n")
    print(json.dumps({key: result[key] for key in ["passed", "case_count", "failure", "execution"]}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
