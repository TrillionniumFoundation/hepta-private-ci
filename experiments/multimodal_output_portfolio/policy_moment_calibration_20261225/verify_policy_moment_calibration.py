"""Independent finite-support checks; no benchmark or training data are read."""
import json
import math
from pathlib import Path
import time

from policy_moment_calibration import (
    EvaluationSession, FrozenProtocol, calibrate_frozen_critic, evaluate_moments, net_return,
    normalized_moment,
)


def protocol(n, method="empirical_bernstein", **changes):
    values = dict(candidate_ids=("baseline", "candidate", "alternate"),
                  baseline_id="baseline", eta=4.0, lower=0.0, upper=1.0,
                  alpha=0.05, sample_sizes=(n,), method=method)
    values.update(changes)
    return FrozenProtocol(**values)


def binomial_mass(n, k, q):
    return math.comb(n, k) * q ** k * (1.0 - q) ** (n - k)


def enumerate_coverage():
    tables = []
    counted = 0
    for method in ("hoeffding", "empirical_bernstein"):
        for n in (2, 8, 32, 128, 512):
            p = protocol(n, method)
            for q in (0.05, 0.25, 0.5, 0.8, 0.95):
                mu = (0.1 + 0.8*q, 0.9 - 0.8*q, 0.4 + 0.2*q)
                true_ce = tuple(-math.log(x)/p.eta for x in mu)
                event_mass, false_adoption_mass = [], []
                for k in range(n + 1):
                    rows = [(0.9, 0.1, 0.6)]*k + [(0.1, 0.9, 0.4)]*(n-k)
                    result = evaluate_moments(p, rows)
                    covered = True
                    for j, candidate in enumerate(result["candidates"]):
                        lo, hi = candidate["moment_interval"]
                        covered &= lo - 1e-14 <= mu[j] <= hi + 1e-14
                        if j:
                            covered &= mu[j]-mu[0] <= candidate["paired_difference_upper"] + 1e-14
                    selected = p.candidate_ids.index(result["selected_id"])
                    if covered:
                        assert max(true_ce)-true_ce[selected] <= result["selected_class_regret_upper"] + 1e-13
                        event_mass.append(binomial_mass(n, k, q))
                    if selected and true_ce[selected] <= true_ce[0]:
                        false_adoption_mass.append(binomial_mass(n, k, q))
                    counted += 1
                coverage = math.fsum(event_mass)
                false_adoption = math.fsum(false_adoption_mass)
                assert coverage >= 1-p.alpha-1e-12
                assert false_adoption <= p.alpha+1e-12
                tables.append({"method": method, "n": n, "q": q,
                               "simultaneous_coverage": coverage,
                               "false_strict_adoption_probability": false_adoption})
    return {"configurations": len(tables), "count_outcomes": counted,
            "minimum_numerical_coverage": min(t["simultaneous_coverage"] for t in tables),
            "maximum_false_adoption_probability": max(t["false_strict_adoption_probability"] for t in tables),
            "tables": tables}


def paired_advantage():
    n, p = 4096, protocol(4096)
    rows = [(0.2, 0.18, 0.22), (0.8, 0.78, 0.82)]*(n//2)
    result = evaluate_moments(p, rows)
    assert result["selected_id"] == "candidate"
    baseline, candidate = result["candidates"][:2]
    overlap = candidate["ce_interval"][0] <= baseline["ce_interval"][1]
    assert overlap
    true_gain = math.log(0.5/0.48)/p.eta
    assert candidate["paired_difference_upper"] < 0.0
    return {"true_ce_gain": true_gain,
            "paired_difference_upper": candidate["paired_difference_upper"],
            "separate_value_intervals_overlap": overlap, "result": result}


def counterexamples():
    eta = 4.0
    truth = ((0.2, 0.8), (0.8, 0.2))
    prediction = ((0.8, 0.2), (0.2, 0.8))
    aggregate_residuals = [sum(prediction[i][j]-truth[i][j] for i in range(2))/2
                           for j in range(2)]
    selected = [min(range(2), key=lambda j: prediction[i][j]) for i in range(2)]
    deployed_moment = sum(truth[i][selected[i]] for i in range(2))/2
    oracle_moment = sum(min(row) for row in truth)/2
    assert aggregate_residuals == [0.0, 0.0]
    assert deployed_moment > oracle_moment
    gross, costs = 0.83, (0.0, 0.4)
    returns = [net_return(gross, cost) for cost in costs]
    actual_ce = -math.log(sum(math.exp(-eta*r) for r in returns)/2)/eta
    after_mean_cost = gross-sum(costs)/2
    baseline_ce = 0.6
    assert actual_ce < baseline_ce < after_mean_cost
    n, domain = 1024, 100000
    p = protocol(n)
    leaked = [(0.4, p.floor, 0.8)]*n
    invalid_result = evaluate_moments(p, leaked)
    population_lower = 1.0 - n/domain*(1.0-p.floor)
    estimated_upper = invalid_result["candidates"][1]["moment_interval"][1]
    assert invalid_result["selected_id"] == "candidate"
    assert population_lower > estimated_upper
    assert invalid_result["assumptions_checked_by_api"] is False
    return {
        "aggregate_critic_calibration": {"per_action_mean_residual": aggregate_residuals,
            "selected_moment": deployed_moment, "best_visible_moment": oracle_moment,
            "ce_regret": math.log(deployed_moment/oracle_moment)/eta},
        "mean_cost_shortcut": {"actual_ce": actual_ce, "baseline_ce": baseline_ce,
            "incorrect_mean_cost_ce": after_mean_cost},
        "adaptively_constructed_policy_invalidates_guarantee": {
            "deliberate_assumption_violation": True,
            "population_moment_lower": population_lower,
            "invalid_empirical_upper": estimated_upper,
            "purpose": "IDs and output intervals do not authenticate data independence"},
    }


def admission_checks():
    rejected = 0
    def reject(call):
        nonlocal rejected
        try:
            call()
        except (ValueError, TypeError, ArithmeticError):
            rejected += 1
        else:
            raise AssertionError("invalid statistical contract was accepted")
    reject(lambda: protocol(2, candidate_ids=("x", "x"), baseline_id="x"))
    reject(lambda: protocol(2, baseline_id="missing"))
    reject(lambda: protocol(2, eta=0.0))
    reject(lambda: protocol(2, eta=701.0))
    reject(lambda: protocol(2, eta=1e-20))
    reject(lambda: protocol(2, lower=1.0, upper=1.0))
    reject(lambda: protocol(2, alpha=0.0))
    reject(lambda: protocol(2, sample_sizes=(2, 2)))
    reject(lambda: protocol(2, sample_sizes=(4, 2)))
    reject(lambda: protocol(2, score_kind="sampled_terminal_return_as_general_recursive_value"))
    reject(lambda: normalized_moment(protocol(2), float("nan")))
    reject(lambda: normalized_moment(protocol(2), 1.1))
    reject(lambda: net_return(0.5, -0.1))
    reject(lambda: evaluate_moments(protocol(2), [[0.4, 0.5, 0.6]]))
    reject(lambda: evaluate_moments(protocol(2), [[0.4, 0.5]]*2))
    reject(lambda: evaluate_moments(protocol(2), [[0.4, 0.5, float("nan")]]*2))
    reject(lambda: evaluate_moments(protocol(2), [[0.4, 0.5, 0.0]]*2))
    p = protocol(2, sample_sizes=(2, 4, 8))
    session = EvaluationSession(p)
    reject(session.inspect)
    session.add(["request0", "request1"], [[0.4, 0.5, 0.6]]*2)
    first = session.inspect()
    assert math.isclose(first["inspection_failure_probability"], p.alpha/len(p.sample_sizes), rel_tol=1e-15)
    reject(lambda: session.add(["request0"], [[0.4, 0.5, 0.6]]))
    reject(lambda: session.add(["same", "same"], [[0.4, 0.5, 0.6]]*2))
    reject(lambda: session.add(["request2"], [[0.4, 0.5]]))
    first["selected_id"] = "mutated"
    assert session.inspect()["selected_id"] == "baseline"
    session.add(["request2"], [[0.4, 0.5, 0.6]])
    reject(session.inspect)
    single = evaluate_moments(protocol(2, candidate_ids=("baseline",)), [[0.4], [0.6]])
    assert single["selected_id"] == "baseline"
    assert single["selection_reason"] == "retain_baseline"
    tiny = protocol(2, eta=6e-17)
    assert tiny.width >= 1.0-tiny.floor
    assert tiny.width == 1.1102230246251565e-16
    endpoint_check = evaluate_moments(tiny, [[tiny.floor]*3, [1.0]*3])
    assert endpoint_check["selected_id"] == "baseline"
    return {"rejections": rejected, "inspection_alpha_sum": p.alpha,
            "cached_receipt_copy_checked": True, "single_policy_checked": True,
            "numerical_width_covers_admitted_endpoints": True}


def critic_bound_checks():
    checks = []
    counted = 0
    for method in ("hoeffding", "empirical_bernstein"):
        for n in (8, 32, 128):
            p = protocol(n, method)
            observations = ((0.1, 0.9, 0.4), (0.9, 0.1, 0.6))
            predictions = ((0.8, 0.2, 0.5), (0.55, 0.45, 0.6))
            squared = [sum((a-b)**2 for a, b in zip(o, h))
                       for o, h in zip(observations, predictions)]
            for q in (0.1, 0.5, 0.9):
                true_squared = (1-q)*squared[0]+q*squared[1]
                true_regret = 0.8*(1-q)  # Only the first visible state is misclassified.
                mass = []
                for k in range(n+1):
                    obs = [observations[1]]*k+[observations[0]]*(n-k)
                    pred = [predictions[1]]*k+[predictions[0]]*(n-k)
                    result = calibrate_frozen_critic(p, obs, pred, 0.05)
                    if true_squared <= result["population_squared_residual_upper"]+1e-14:
                        assert true_regret <= result["greedy_gate_moment_regret_upper"]+1e-14
                        mass.append(binomial_mass(n, k, q))
                    counted += 1
                coverage = math.fsum(mass)
                assert coverage >= 0.95-1e-12
                checks.append({"method": method, "n": n, "q": q, "coverage": coverage})
    # A noisy target makes residual MSE larger, never smaller in expectation.
    prediction, conditional_mean = 0.4, 0.5
    squared_bias = (prediction-conditional_mean)**2
    target_mse = ((prediction-0.2)**2+(prediction-0.8)**2)/2
    assert math.isclose(target_mse, squared_bias+0.09, rel_tol=1e-14)
    return {"configurations": len(checks), "count_outcomes": counted,
            "minimum_numerical_coverage": min(x["coverage"] for x in checks),
            "squared_bias": squared_bias, "noisy_target_residual_mse": target_mse}


def main():
    start = time.perf_counter()
    results = {"scope": "finite-distribution statistical-formula qualification",
               "benchmark_loaded": False, "training_performed": False,
               "natural_media_gain_claimed": False,
               "coverage": enumerate_coverage(),
               "paired_case": paired_advantage(),
               "counterexamples": counterexamples(),
               "critic_bound": critic_bound_checks(),
               "admission": admission_checks()}
    results["elapsed_seconds"] = time.perf_counter()-start
    target = Path(__file__).with_name("qualification.json")
    target.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"output": str(target), "coverage": {
        key: value for key, value in results["coverage"].items() if key != "tables"},
        "admission": results["admission"], "elapsed_seconds": results["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
