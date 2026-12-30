#!/usr/bin/env python3
"""New exact finite verification of the paired-risk bridge; Python stdlib only.

Scientific arithmetic uses int, Fraction and outward sqrt intervals, never float.
Elapsed wall/CPU metadata use clocks. This is not restoration of any lost result,
not random sampling, not a training run, and not a four-arm admission consumer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
from fractions import Fraction as F
import sys
import tempfile
import time

SQRT_CALLS = 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def qtext(value):
    value = F(value)
    return str(value.numerator) + "/" + str(value.denominator)


def decimal_bound(value, *, upper, digits=30):
    value = F(value)
    scale = 10 ** digits
    a = value.numerator * scale
    b = value.denominator
    whole = -((-a) // b) if upper else a // b
    sign = "-" if whole < 0 else ""
    whole = abs(whole)
    return sign + str(whole // scale) + "." + str(whole % scale).zfill(digits)


def probability_record(value):
    value = F(value)
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "decimal_upper_30_places": decimal_bound(value, upper=True),
    }


def interval_record(lower, upper):
    lower, upper = F(lower), F(upper)
    require(lower <= upper, "reversed interval")
    return {
        "lower": qtext(lower), "upper": qtext(upper),
        "decimal_lower_30_places": decimal_bound(lower, upper=False),
        "decimal_upper_30_places": decimal_bound(upper, upper=True),
    }


def sqrt_bounds(numerator, denominator, bits):
    """Return L,U with L/2**bits <= sqrt(numerator/denominator) <= U/2**bits."""
    global SQRT_CALLS
    require(type(numerator) is int and numerator >= 0, "sqrt numerator domain")
    require(type(denominator) is int and denominator > 0, "sqrt denominator domain")
    require(type(bits) is int and bits >= 0, "sqrt precision domain")
    scale = 1 << bits
    squared_scaled_numerator = numerator * scale * scale
    lower = math.isqrt(squared_scaled_numerator // denominator)
    exact = lower * lower * denominator == squared_scaled_numerator
    upper = lower if exact else lower + 1
    require(lower * lower * denominator <= squared_scaled_numerator, "sqrt lower")
    require(upper * upper * denominator >= squared_scaled_numerator, "sqrt upper")
    require(exact or (lower + 1) ** 2 * denominator > squared_scaled_numerator,
            "sqrt enclosure width")
    SQRT_CALLS += 1
    return lower, upper


def exact_moments(values, weights, denominator):
    require(sum(weights) == denominator, "probabilities must sum to one")
    mean = sum(F(w, denominator) * x for w, x in zip(weights, values))
    second = sum(F(w, denominator) * x * x for w, x in zip(weights, values))
    return mean, second - mean * mean


def validate_input(data):
    expected_parameters = {
        "M": "1", "delta_time": "1", "rho": "1", "lambda": "0",
        "beta": "1/10", "continuation_drift": "1/20",
    }
    require(data["schema"] == "hepta.paired-risk-independent-finite-verification.v2",
            "schema identity")
    require(data["parameters"] == expected_parameters, "fixed parameter contract")
    contract = data["fixed_contract"]
    require(contract == {
        "n_per_action": 128, "continuation_families": 2, "action_rows": 2,
        "J": 4, "alpha_total": "1/20", "pair_weight": "2/5",
        "candidate_test_index": 1, "zeta": "1/100",
        "rational_threshold": "1/50", "sqrt_precision_bits": [32, 64, 96],
    }, "fixed sampling and threshold contract")
    require(data["old_continuation"] == ["-17/20", "-17/20", "-3/20", "-3/20"],
            "old continuation")
    require(data["new_continuation"] == ["-9/10", "-4/5", "-1/5", "-1/10"],
            "new continuation")
    require(data["actions"] == {
        "A": {"probability_numerators": [1, 3, 1, 3], "probability_denominator": 8},
        "B": {"probability_numerators": [3, 1, 3, 1], "probability_denominator": 8},
    }, "physical distributions")
    require(data["policy"] == {
        "old_tie_action": "B", "new_action": "A", "shared_rate": "-1/50",
        "legal_actions": ["B", "A"], "fixed_physical_law": True,
        "terminal_error": "0", "full_policy_gap": "0",
    }, "policy contract")
    require(data["historical_count_fixture"]["A"] == [23, 51, 10, 44] and
            data["historical_count_fixture"]["B"] == [48, 16, 56, 8], "fixture")
    require(data["sampling"]["random_sampling"] is False and
            data["sampling"]["seed"] is None, "no random run")
    require(data["counterexamples"] == {
        "changed_law": {"continuation": ["-1", "0"],
                        "old_probabilities": ["0", "1"], "new_probabilities": ["1", "0"]},
        "small_embedding": {"epsilon": "1/1000000", "wrong_action_terminal_loss": "2/5"},
    }, "counterexample inputs")
    require(data["method_source"] == {
        "git_blob": "badc7fb2112b87556065d5a9acfd15e7b1338b8c",
        "sha256": "7381545df463e3d20fedc31e9d3793fd838c9dabf8306b07c8d09cd670614895",
    }, "restored method identity")


def rational_threshold_proof():
    n, r, delta, beta = 128, F(1, 50), F(1, 20), F(1, 10)
    K = 2 + 3 * beta + F(5, 16) * beta
    required_log = 2 * n * (r / (delta * K)) ** 2
    e_series_head = sum(F(1, math.factorial(k)) for k in range(6))
    e_geometric_tail = F(1, 720) / (1 - F(1, 7))
    e_upper = e_series_head + e_geometric_tail
    require(K == F(373, 160), "K formula")
    require(required_log == F(1048576, 139129) < 8, "required log < 8")
    require(e_series_head == F(163, 60) and e_geometric_tail == F(7, 4320),
            "exponential series bound")
    require(e_upper == F(11743, 4320) < F(87, 32), "rational e bound")
    require(87 ** 8 < 3200 * 32 ** 8, "exp(8) < 3200")
    require(r < 2 * delta and r < delta * K, "both clipped branches exceed r")
    require(F(1, 20) * F(2, 5) / (1 * 2) == F(1, 100), "global attempt budget")
    return {
        "K": qtext(K), "r": qtext(r), "required_log_lower_bound": qtext(required_log),
        "proved_log_3200_strictly_above": "8",
        "e_series_head": qtext(e_series_head),
        "e_tail_strict_upper": qtext(e_geometric_tail), "e_strict_upper": qtext(e_upper),
        "power_integer_left": str(87 ** 8), "power_integer_right": str(3200 * 32 ** 8),
        "theoretical_radius": "min(1/10, (373/3200)*min(1,sqrt(log(3200)/256)))",
        "r_strictly_below_theoretical_radius": True,
        "log_exp_or_float_calls_for_this_comparison": 0,
    }


def empirical_terms(counts, n):
    c0, c1, c2, c3 = counts
    require(sum(counts) == n and min(counts) >= 0, "count vector domain")
    g0, g1 = c0 + c1, c2 + c3
    m0num = -17 * g0 - 3 * g1
    m1num = -9 * c0 - 8 * c1 - 2 * c2 - c3
    v0num = (289 * g0 + 9 * g1) * n - m0num * m0num
    v1num = (81 * c0 + 64 * c1 + 4 * c2 + c3) * n - m1num * m1num
    require(v0num >= 0 and v1num >= 0, "negative empirical variance")
    return 2 * m1num - m0num, v0num, v1num


def make_true_intervals(bits):
    scale = 1 << bits
    require(scale % 4 == 0, "true mean scaling")
    old_lo, old_hi = sqrt_bounds(449, 400, bits)
    new_lo, new_hi = sqrt_bounds(1799, 1600, bits)
    return {
        name: (sign * (scale // 4) - (new_hi - old_lo),
               sign * (scale // 4) - (new_lo - old_hi))
        for name, sign in (("A", 1), ("B", -1))
    }


def correction_intervals(terms, n, bits, old_sqrt_cache):
    dmean_num, v0num, v1num = terms
    scale = 1 << bits
    require(scale % (2 * n) == 0, "empirical mean scaling")
    old_key = (v0num, bits)
    if old_key not in old_sqrt_cache:
        old_sqrt_cache[old_key] = sqrt_bounds(400 * n * n + v0num, 400 * n * n, bits)
    old_lo, old_hi = old_sqrt_cache[old_key]
    new_lo, new_hi = sqrt_bounds(100 * n * n + v1num, 100 * n * n, bits)
    mean_num = dmean_num * (scale // (2 * n))
    return mean_num - (new_hi - old_lo), mean_num - (new_lo - old_hi)


def classify_error(err_lo, err_hi, denominator):
    """Classify the strict event |error| > 1/50 with integer comparisons."""
    require(err_lo <= err_hi, "invalid error interval")
    if 50 * err_lo > denominator or 50 * err_hi < -denominator:
        return "bad"
    if 50 * err_lo >= -denominator and 50 * err_hi <= denominator:
        return "good"
    return "unresolved"


def exact_finite_enumeration(data):
    n = data["fixed_contract"]["n_per_action"]
    precisions = data["fixed_contract"]["sqrt_precision_bits"]
    denominator = 8 ** n
    true_intervals = {bits: make_true_intervals(bits) for bits in precisions}
    old_sqrt_cache = {}
    pow3 = [3 ** j for j in range(n + 1)]
    choose = [[math.comb(nn, kk) for kk in range(nn + 1)] for nn in range(n + 1)]
    stats = {
        action: {
            "mass": {label: 0 for label in ("bad", "good", "unresolved")},
            "vectors": {label: 0 for label in ("bad", "good", "unresolved")},
            "resolved_at_bits": {str(bits): 0 for bits in precisions},
            "unresolved_examples": [],
        } for action in ("A", "B")
    }
    vectors = 0
    for c0 in range(n + 1):
        for c1 in range(n - c0 + 1):
            for c2 in range(n - c0 - c1 + 1):
                c3 = n - c0 - c1 - c2
                counts = (c0, c1, c2, c3)
                terms = empirical_terms(counts, n)
                classification = {}
                for bits in precisions:
                    lo, hi = correction_intervals(terms, n, bits, old_sqrt_cache)
                    risk_denominator = 10 * (1 << bits)
                    for action in ("A", "B"):
                        if action in classification:
                            continue
                        true_lo, true_hi = true_intervals[bits][action]
                        label = classify_error(lo - true_hi, hi - true_lo, risk_denominator)
                        if label != "unresolved":
                            classification[action] = label
                            stats[action]["resolved_at_bits"][str(bits)] += 1
                    if len(classification) == 2:
                        break
                multinomial = choose[n][c0] * choose[n - c0][c1] * choose[n - c0 - c1][c2]
                for action in ("A", "B"):
                    # Select probability weights directly, never from continuation/update signs.
                    weights = data["actions"][action]["probability_numerators"]
                    positive_counts = sum(c for c, w in zip(counts, weights) if w == 3)
                    mass = multinomial * pow3[positive_counts]
                    label = classification.get(action, "unresolved")
                    stats[action]["mass"][label] += mass
                    stats[action]["vectors"][label] += 1
                    if label == "unresolved" and len(stats[action]["unresolved_examples"]) < 5:
                        stats[action]["unresolved_examples"].append(list(counts))
                vectors += 1
    require(vectors == math.comb(n + 3, 3) == 366145, "enumeration cardinality")
    output = {}
    upper_sum = F(0)
    unknown_sum = F(0)
    for action in ("A", "B"):
        item = stats[action]
        require(sum(item["mass"].values()) == denominator, "exact total mass")
        require(sum(item["vectors"].values()) == vectors, "exact vector count")
        upper = F(item["mass"]["bad"] + item["mass"]["unresolved"], denominator)
        lower = F(item["mass"]["bad"], denominator)
        unknown = F(item["mass"]["unresolved"], denominator)
        upper_sum += upper
        unknown_sum += unknown
        output[action] = {
            "probability_weights": data["actions"][action]["probability_numerators"],
            "count_vectors": vectors,
            "classification_vectors": item["vectors"],
            "classified_at_precision_bits": item["resolved_at_bits"],
            "mass_common_denominator": str(denominator),
            "mass_numerators": {label: str(mass) for label, mass in item["mass"].items()},
            "mass_sum_equals_denominator": True,
            "strict_r_tail_lower": probability_record(lower),
            "strict_r_tail_upper": probability_record(upper),
            "unresolved_mass": probability_record(unknown),
            "unresolved_examples": item["unresolved_examples"],
        }
    family_union_upper = min(F(1), upper_sum)
    require(family_union_upper <= F(data["fixed_contract"]["zeta"]), "finite tail exceeds budget")
    return {
        "unique_count_vectors": vectors, "action_count_classifications": 2 * vectors,
        "count_probability_denominator": str(denominator),
        "actions": output,
        "four_family_event_explanation":
            "At this one-stage terminal problem, the two continuation families coincide "
            "for each action. Their events are identical. The two-action union bound "
            "requires no independence between the action batches.",
        "original_xi_tail_upper_via_stricter_r": probability_record(family_union_upper),
        "r_union_bound_upper": probability_record(family_union_upper),
        "unresolved_union_mass_upper": probability_record(min(F(1), unknown_sum)),
        "within_zeta_one_percent": True,
        "exact_probability_at_original_xi_claimed": False,
        "sqrt_cache_entries": len(old_sqrt_cache),
    }


def exact_fixture_policy_check(data):
    n, bits, r = 128, 96, F(1, 50)
    true = make_true_intervals(bits)
    denominator = 10 * (1 << bits)
    cache, errors = {}, {}
    abs_intervals = []
    for action in ("A", "B"):
        counts = data["historical_count_fixture"][action]
        lo, hi = correction_intervals(empirical_terms(counts, n), n, bits, cache)
        true_lo, true_hi = true[action]
        err_lo, err_hi = F(lo - true_hi, denominator), F(hi - true_lo, denominator)
        abs_lo = F(0) if err_lo <= 0 <= err_hi else min(abs(err_lo), abs(err_hi))
        abs_hi = max(abs(err_lo), abs(err_hi))
        require(abs_hi < r, "fixture fails conservative paired validation")
        abs_intervals.append((abs_lo, abs_hi))
        errors[action] = {
            "counts": counts, "error_interval": interval_record(err_lo, err_hi),
            "absolute_error_interval": interval_record(abs_lo, abs_hi),
        }
    worst_lo = max(pair[0] for pair in abs_intervals)
    worst_hi = max(pair[1] for pair in abs_intervals)
    lower, upper = worst_lo + r, worst_hi + r
    # C = 1/2, e0 = epsilon_T = epsilon_rate = gamma = 0. Hence 2E0 = max epsilon_pair.
    old_regret, new_regret = F(1, 40), F(0)
    require(lower > old_regret > new_regret, "the uncertainty bound excludes strict admission")
    return {
        "fixture_provenance": data["historical_count_fixture"]["provenance"],
        "n": n, "sqrt_bits": bits, "C": "1/2", "errors": errors,
        "policy_bound_using_stricter_r_interval": interval_record(lower, upper),
        "original_xi_bound_strictly_larger_than_r_bound": True,
        "old_policy_actual_regret": qtext(old_regret),
        "new_policy_actual_regret": qtext(new_regret),
        "r_bound_lower_endpoint_exceeds_old_actual_regret": True,
        "strict_improvement_admission": False,
        "four_arm_admission_runs": 0,
        "actual_new_regret_is_below_bound": True,
        "scope": "Exact finite-policy comparison and stated error propagation only.",
    }


def exact_counterexamples(data):
    f = [F(s) for s in data["counterexamples"]["changed_law"]["continuation"]]
    old_m, old_v = exact_moments(f, [0, 1], 1)
    new_m, new_v = exact_moments(f, [1, 0], 1)
    require(old_v == new_v == 0 and old_m == 0 and new_m == -1, "changed-law counterexample")
    epsilon = F(data["counterexamples"]["small_embedding"]["epsilon"])
    wrong = F(data["counterexamples"]["small_embedding"]["wrong_action_terminal_loss"])
    C = F(1, 2)
    old_latent, new_latent = [-epsilon, epsilon], [F(0), F(0)]
    require(old_latent[0] != old_latent[1] and new_latent[0] == new_latent[1], "aliasing")
    utility = [[F(0), -wrong], [-wrong, F(0)]]
    action_worst_losses = []
    for action in (0, 1):
        losses = [C * (max(row) - row[action]) for row in utility]
        action_worst_losses.append(max(losses))
    require(action_worst_losses == [F(1, 5), F(1, 5)], "latent-only deterministic policy loss")
    return {
        "zero_drift_changed_law": {
            "delta": "0/1", "paired_risk_increment_under_either_fixed_law": "0/1",
            "paired_radius": "0/1", "old_true_risk": qtext(old_m), "new_true_risk": qtext(new_m),
            "risk_change_magnitude": qtext(abs(new_m - old_m)),
            "TV": "1/1", "L_P": "21/20", "L_P_times_TV_covers_change": True,
        },
        "small_embedding_action_loss": {
            "epsilon": qtext(epsilon), "maximum_embedding_step": qtext(epsilon),
            "old_latents": [qtext(x) for x in old_latent],
            "new_latents": [qtext(x) for x in new_latent],
            "terminal_utility": [[qtext(x) for x in row] for row in utility],
            "worst_state_loss_for_each_deterministic_latent_only_action":
                [qtext(x) for x in action_worst_losses],
            "scope": "Two deterministic latent-only actions, not a claim about every randomized policy.",
        },
    }


def algebraic_update_check(data):
    f0, f1 = [F(s) for s in data["old_continuation"]], [F(s) for s in data["new_continuation"]]
    target, theta0, step = F(1, 20), F(0), F(1, 2)
    grad = 2 * (theta0 - target)
    theta1 = theta0 - step * grad
    direction = [-1, 1, -1, 1]
    require([x + theta1 * s for x, s in zip(f0, direction)] == f1, "analytic update")
    require(max(abs(x - y) for x, y in zip(f0, f1)) == target, "full-support drift")
    moments = {}
    for action in ("A", "B"):
        weights = data["actions"][action]["probability_numerators"]
        m0, v0 = exact_moments(f0, weights, 8)
        m1, v1 = exact_moments(f1, weights, 8)
        require(m0 == -F(1, 2) and v0 == F(49, 400) and v1 == F(199, 1600),
                "finite true moments")
        require(m1 == (-F(19, 40) if action == "A" else -F(21, 40)), "finite true mean")
        moments[action] = {"old_mean": qtext(m0), "old_variance": qtext(v0),
                           "new_mean": qtext(m1), "new_variance": qtext(v1)}
    require(sqrt_bounds(4, 1, 0) == (2, 2), "exact-square sqrt test")
    require(sqrt_bounds(2, 1, 0) == (1, 2), "non-square sqrt test")
    require(sqrt_bounds(0, 7, 32) == (0, 0), "zero sqrt test")
    return {
        "description": "Rational algebra check, no training execution or random draw.",
        "theta_before": qtext(theta0), "gradient": qtext(grad), "step": qtext(step),
        "theta_after": qtext(theta1), "full_support_delta": qtext(target), "moments": moments,
    }


def write_new_atomic(path, text):
    """Do not overwrite an earlier run, and never leave a truncated final JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                         dir=path.parent, prefix=".v2-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    out = Path(args.output_dir)
    require(not (out / "RESULT_V2.json").exists() and not (out / "RUN_RECEIPT_V2.json").exists(),
            "refuse to overwrite an existing run")
    source_bytes = Path(__file__).read_bytes()
    input_bytes = Path(args.input).read_bytes()
    data = json.loads(input_bytes)
    validate_input(data)
    started_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    wall0, cpu0 = time.perf_counter_ns(), time.process_time_ns()
    algebra = algebraic_update_check(data)
    threshold = rational_threshold_proof()
    enumeration = exact_finite_enumeration(data)
    policy = exact_fixture_policy_check(data)
    counterexamples = exact_counterexamples(data)
    elapsed_ns, cpu_ns = time.perf_counter_ns() - wall0, time.process_time_ns() - cpu0
    result = {
        "schema": "hepta.paired-risk-independent-finite-result.v2",
        "new_independent_execution_not_old_result_recovery": True,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "input_sha256": hashlib.sha256(input_bytes).hexdigest(),
        "method_source": data["method_source"], "arithmetic": {
            "scientific_float_operations": 0, "square_root_method": "integer isqrt outward dyadic enclosure",
            "sqrt_calls": SQRT_CALLS, "threshold_comparison": "rational exponential-series proof",
        },
        "algebraic_update_check": algebra, "threshold_proof": threshold,
        "finite_enumeration": enumeration, "fixture_policy_check": policy,
        "counterexamples": counterexamples,
        "execution_counts": {
            "finite_enumeration_runs": 1, "unique_count_vectors": enumeration["unique_count_vectors"],
            "action_count_classifications": enumeration["action_count_classifications"],
            "random_sampling_runs": 0, "model_training_runs": 0, "native_calls": 0,
            "HIA_calls": 0, "four_arm_admission_runs": 0,
        },
        "limits": [
            "Fixed declared four-state physical laws and complete known terminal labels.",
            "Exact upper probability for the original xi event, not exact original-xi tail probability.",
            "No claim of a fresh statistical sample: the count fixture is declared historical data.",
            "No natural-input training, adaptive selection experiment, production adoption or general RSI claim.",
            "Old missing result/receipt/manifest bytes were not reconstructed.",
        ],
    }
    result_text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    receipt = {
        "schema": "hepta.paired-risk-independent-finite-run-receipt.v2",
        "new_execution": True, "started_utc": started_utc,
        "wall_elapsed_ns": elapsed_ns, "cpu_elapsed_ns": cpu_ns,
        "python": sys.version, "platform": platform.platform(), "argv": sys.argv,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "input_sha256": hashlib.sha256(input_bytes).hexdigest(),
        "result_sha256": hashlib.sha256(result_text.encode("utf-8")).hexdigest(),
        "result_bytes": len(result_text.encode("utf-8")),
        "execution_counts": result["execution_counts"],
        "checks_completed": True,
        "host_note": "Process metadata and supervisor completion are recorded separately.",
    }
    write_new_atomic(out / "RESULT_V2.json", result_text)
    write_new_atomic(out / "RUN_RECEIPT_V2.json",
                     json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": "passed",
        "wall_elapsed_ns": elapsed_ns, "cpu_elapsed_ns": cpu_ns,
        "result_sha256": receipt["result_sha256"], "result_bytes": receipt["result_bytes"],
        "tail_upper": enumeration["original_xi_tail_upper_via_stricter_r"],
        "unresolved_union_mass_upper": enumeration["unresolved_union_mass_upper"],
        "strict_improvement_admission": False,
        "execution_counts": result["execution_counts"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
