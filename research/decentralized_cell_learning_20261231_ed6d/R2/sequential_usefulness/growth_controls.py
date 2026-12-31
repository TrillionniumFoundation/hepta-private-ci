#!/usr/bin/env python3
"""Exact analytic controls. The existing ledger is read as bytes, never imported."""

from __future__ import annotations

from fractions import Fraction as Q
import hashlib
import json
from math import factorial, isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def wire(value):
    if isinstance(value, Q):
        return [value.numerator, value.denominator]
    if isinstance(value, dict):
        return {key: wire(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(item) for item in value]
    return value


def ceiling_sqrt(integer):
    root = isqrt(integer)
    return root if root * root == integer else root + 1


def predictable_floor(count, score_sum):
    # Mathematical specialization, not a source import or a new ledger.
    if count == 0:
        return Q(0), 2
    target = min(Q(1, 2), max(Q(0), Q(score_sum) / (2 * count)))
    denominator = 1 << (count + 1).bit_length()
    scaled = target * denominator
    return Q(scaled.numerator // scaled.denominator, denominator), denominator


def main():
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    source_raw = (ROOT / "source/dev_clustered_usefulness.py").read_bytes()
    assert len(source_raw) == protocol["source_bytes"]
    assert hashlib.sha256(source_raw).hexdigest() == protocol["source_sha256"]
    assert hashlib.sha1(
        b"blob " + str(len(source_raw)).encode() + b"\0" + source_raw
    ).hexdigest() == protocol["source_git_blob"]
    delta = Q(*protocol["fixed_inputs"]["weak_score_mean"])
    bets = tuple(Q(*value) for value in protocol["fixed_inputs"]["fixed_bets"])
    groups = []

    fixed_rows = []
    for bet in bets:
        upper = -bet * bet / 2 + 2 * delta * bet
        assert bet > 4 * delta and upper < 0
        fixed_rows.append({"bet": bet, "expected_log_growth_upper_bound": upper})
    assert delta * delta / 4 > 0
    groups.append({
        "id": protocol["groups"][0],
        "passed": True,
        "iid_score_law": {"minus_one_probability": (1 - delta) / 2,
                         "plus_one_probability": (1 + delta) / 2},
        "fixed_rows": fixed_rows,
        "adaptive_uncapped_asymptotic_log_growth_lower_bound": delta * delta / 4,
        "empirical_or_finite_cap_growth_claim": False,
    })

    quantization = []
    for count in (0, 20, 4096, 20000, 1000000):
        bet, denominator = predictable_floor(count, count * delta)
        if count:
            error = delta / 2 - bet
            assert 0 <= error < Q(1, denominator) <= Q(1, count + 1)
        else:
            error = None
        quantization.append({
            "previous_count": count, "constructed_score_sum": count * delta,
            "bet": bet, "denominator": denominator, "rounding_error": error,
        })
    assert quantization[2]["bet"] == 0
    assert quantization[3]["bet"] > 0
    groups.append({
        "id": protocol["groups"][1], "passed": True, "rows": quantization,
        "constructed_history_only": True,
        "claim_actual_random_histories_cannot_cross_by_4096": False,
    })

    alpha = Q(*protocol["fixed_inputs"]["first_candidate_alpha"])
    beta = Q(*protocol["fixed_inputs"]["power_failure_beta"])
    mean, bet = Q(1, 16), Q(1, 32)
    # Positive Taylor sums certify log(20)<3 and log(320)<6.
    e3_lower = sum((Q(3**k, factorial(k)) for k in range(15)), Q(0))
    e6_lower = sum((Q(6**k, factorial(k)) for k in range(15)), Q(0))
    assert e3_lower > 1 / beta and e6_lower > 8 / alpha
    drift = bet * mean - bet * bet
    assert drift == Q(1, 1024)
    power_rows = []
    for count in (4096, 16384):
        sqrt_upper = ceiling_sqrt(6 * count)
        assert sqrt_upper * sqrt_upper >= 6 * count
        log_capital_lower = count * drift - bet * sqrt_upper
        power_rows.append({
            "clusters": count, "sqrt_upper": sqrt_upper,
            "fixed_account_log_capital_lower": log_capital_lower,
            "sufficient_for_mixture_threshold": log_capital_lower >= 6,
        })
    assert power_rows[0]["fixed_account_log_capital_lower"] == Q(-29, 32)
    assert power_rows[1]["fixed_account_log_capital_lower"] == Q(99, 16)
    assert not power_rows[0]["sufficient_for_mixture_threshold"]
    assert power_rows[1]["sufficient_for_mixture_threshold"]
    groups.append({
        "id": protocol["groups"][2], "passed": True,
        "mean_lower_bound": mean, "fixed_bet": bet, "alpha": alpha, "beta": beta,
        "exp_3_partial_lower": e3_lower, "exp_6_partial_lower": e6_lower,
        "rows": power_rows, "source_cap_changed": False,
        "failure_of_sufficient_bound_is_not_empirical_power_failure": True,
    })

    count = protocol["fixed_inputs"]["source_maximum_clusters"]
    nx = count * delta * delta
    assert 0 < nx < 1
    # E_0(R-1)^2=(1+delta^2)^N-1 <= N*delta^2/(1-N*delta^2).
    variance_upper = nx / (1 - nx)
    total_variation_upper = Q(3201, 1000000)
    assert 4 * total_variation_upper**2 >= variance_upper
    power_upper = alpha + total_variation_upper
    assert power_upper == Q(28201, 1000000) < Q(3, 100)
    groups.append({
        "id": protocol["groups"][3], "passed": True, "clusters": count,
        "null_sign_mean": Q(0), "alternative_sign_mean": delta,
        "null_rejection_probability_upper": alpha,
        "likelihood_ratio_variance_upper": variance_upper,
        "total_variation_upper": total_variation_upper,
        "any_valid_test_power_upper": power_upper,
        "exact_analytic_upper_bound_not_a_simulation": True,
    })

    total_alpha = Q(*protocol["fixed_inputs"]["total_alpha"])
    allocations = [{"ordinal": j, "alpha": total_alpha / (j * (j + 1))}
                   for j in (1, 2, 8, 64, 1000000)]
    allocated_64 = sum((total_alpha / (j * (j + 1)) for j in range(1, 65)), Q(0))
    assert allocated_64 == total_alpha * Q(64, 65) < total_alpha
    independent_eight_rejection = 1 - (1 - alpha)**8
    assert independent_eight_rejection > alpha
    groups.append({
        "id": protocol["groups"][4], "passed": True, "allocations": allocations,
        "allocated_64": allocated_64,
        "eight_independent_exact_alpha_tests_union_probability": independent_eight_rejection,
        "restart_probability_is_a_statistical_example_not_a_ledger_execution": True,
        "global_risk_owner_implemented": False,
    })

    first_n, later_n = 20, 100
    early_capital = Q(3, 2)**first_n
    assert early_capital > 1 / alpha
    final_mean = Q(first_n - later_n, first_n + later_n)
    assert final_mean == Q(-2, 3)
    groups.append({
        "id": protocol["groups"][5], "passed": True,
        "early_count": first_n, "early_score": Q(1), "fixed_bet": Q(1, 2),
        "early_capital": early_capital, "threshold": 1 / alpha,
        "later_count": later_n, "later_score": Q(-1), "combined_mean": final_mean,
        "not_a_counterexample_to_the_conditional_null_theorem": True,
        "future_distribution_stability_established": False,
    })

    assert len(groups) == 6 and all(group["passed"] for group in groups)
    result = {
        "schema": "hepta-sequential-usefulness-growth-result-v1",
        "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
        "program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_sha256": protocol["source_sha256"],
        "groups_passed": len(groups), "groups": groups,
        "source_executions": 0, "model_calls": 0, "training_runs": 0,
        "new_cluster_observations": 0, "database_writes": 0,
        "production_usefulness_proven": False,
    }
    print(json.dumps(wire(result), ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
