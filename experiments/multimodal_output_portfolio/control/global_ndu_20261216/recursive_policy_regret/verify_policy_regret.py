"""Finite recursive-control witnesses using exact rational arithmetic.

One CE endpoint is displayed using Decimal; its strict sign is proved in the
README. There are no random draws, training updates, or scientific law calls.
"""
import argparse
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
import hashlib
import itertools
import json
from math import comb, prod
from pathlib import Path
import platform
import time


getcontext().prec = 80
PROFILES = [tuple([b] * h) for b in (F(0), F(1, 2), F(9, 10), F(1), F(6, 5))
            for h in (1, 2, 4)] + [(F(1, 2), F(6, 5), F(7, 10)), ()]


def encoded(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator),
                "decimal_display_only": float(value)}
    if isinstance(value, D):
        return str(value)
    if isinstance(value, dict):
        return {str(k): encoded(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(v) for v in value]
    return value


def norm_difference(left, right):
    return max(abs(a-b) for a, b in zip(left, right))


def qvalue(k, state, action, continuation, lipschitz):
    probability_one = F(1+state+action, 4)
    immediate = F((k+1)*(action+1)+state, 30)
    return immediate+lipschitz*((1-probability_one)*continuation[0]+probability_one*continuation[1])


def finite_control(profile):
    horizon = len(profile)
    terminal = (F(0), F(1, 3))
    terminal_error = F(1, 20)
    w = [None]*horizon + [(terminal[0]+terminal_error, terminal[1]-terminal_error)]
    optimal, policy_value = [None]*horizon+[terminal], [None]*horizon+[terminal]
    rows = [None]*horizon
    optimal_error_bound = policy_error_bound = terminal_error
    for k in reversed(range(horizon)):
        lip, b, zeta, requested_epsilon = profile[k], F(k+1, 40), F(k+1, 100), F(1, 20)
        exact_at_w = [[qvalue(k, s, a, w[k+1], lip) for a in range(2)] for s in range(2)]
        estimates = [[exact_at_w[s][a]+(b if (s+a+k) % 2 == 0 else -b)
                      for a in range(2)] for s in range(2)]
        actions = [next(a for a in range(2) if estimates[s][a] >= max(estimates[s])-requested_epsilon)
                   for s in range(2)]
        epsilon = max(max(estimates[s])-estimates[s][actions[s]] for s in range(2))
        w[k] = tuple(estimates[s][actions[s]]+(zeta if (s+k) % 2 == 0 else -zeta)
                     for s in range(2))
        optimal[k] = tuple(max(qvalue(k, s, a, optimal[k+1], lip) for a in range(2)) for s in range(2))
        policy_value[k] = tuple(qvalue(k, s, actions[s], policy_value[k+1], lip) for s in range(2))
        e_star, e_policy = norm_difference(w[k], optimal[k]), norm_difference(w[k], policy_value[k])
        star_rhs = lip*norm_difference(w[k+1], optimal[k+1])+b+epsilon+zeta
        policy_rhs = lip*norm_difference(w[k+1], policy_value[k+1])+b+zeta
        assert e_star <= star_rhs and e_policy <= policy_rhs
        assert all(abs(v) <= 4 for v in (*w[k], *optimal[k], *policy_value[k]))
        assert all(a >= b0 for a, b0 in zip(optimal[k], policy_value[k]))
        optimal_error_bound = lip*optimal_error_bound+b+epsilon+zeta
        policy_error_bound = lip*policy_error_bound+b+zeta
        rows[k] = {"step": k, "L": lip, "local_value_error_b": b, "critic_residual_zeta": zeta,
                   "requested_epsilon": requested_epsilon, "actual_greedy_epsilon": epsilon,
                   "chosen_actions": actions, "critic": w[k], "optimal_value": optimal[k],
                   "executed_policy_value": policy_value[k], "error_to_optimal": e_star,
                   "error_to_policy": e_policy, "optimal_recurrence_rhs": star_rhs,
                   "policy_recurrence_rhs": policy_rhs}
    weight, propagated = F(1), F(0)
    for row in rows:
        propagated += weight*(2*row["local_value_error_b"]+2*row["critic_residual_zeta"]+row["actual_greedy_epsilon"])
        weight *= row["L"]
    bound = 2*weight*terminal_error+propagated
    regret = max(a-b for a, b in zip(optimal[0], policy_value[0]))
    assert bound == optimal_error_bound+policy_error_bound and F(0) <= regret <= bound
    return {"H": horizon, "L_profile": profile, "terminal_error": terminal_error,
            "rows": rows, "true_policy_regret_sup": regret, "theorem_bound": bound,
            "two_recurrences_bound_sum": optimal_error_bound+policy_error_bound}


def sharp_interfaces():
    b = F(1, 4)
    q, estimate = (F(0), 2*b), (b, b)
    action = max(range(2), key=lambda a: (estimate[a], -a))
    regret = max(q)-q[action]
    assert action == 0 and regret == 2*b
    epsilon = F(1, 3)
    return {
        "value_sampling_or_model_error": {"true_Q": q, "estimated_Q": estimate,
            "tie_break_action": action, "b": b, "regret": regret, "bound_2b": 2*b},
        "critic_residual_at_next_step": {"true_child_values": q, "critic_child_values": estimate,
            "L0": F(1), "zeta1": b, "regret": regret, "bound_2L0zeta1": 2*b},
        "terminal_value_error": {"terminal_true": q, "terminal_approximation": estimate,
            "L0": F(1), "terminal_delta": b, "regret": regret, "bound_2L0delta": 2*b},
        "action_optimization": {"true_Q": (F(0), epsilon), "chosen_action": 0,
            "epsilon": epsilon, "regret": epsilon, "bound_epsilon": epsilon},
    }


def ustat(z, degree, eta):
    total = F(0)
    for k in range(1, degree+1):
        moment = sum((prod((z[i] for i in ids), start=F(1))
                      for ids in itertools.combinations(range(len(z)), k)), F(0))/comb(len(z), k)
        total += F((-1)**k, k)*moment/eta
    return total


def bounded_difference():
    radius, eta, samples = F(1, 3), F(7, 10), 4
    rows = []
    for degree in (1, 2, 3, 4):
        geometric = sum((radius**j for j in range(degree)), F(0))
        upper = 2*radius*geometric/(eta*samples)
        maximum, expectation, comparisons = F(0), F(0), 0
        for z in itertools.product((-radius, radius), repeat=samples):
            value = ustat(z, degree, eta)
            expectation += value/F(16)
            for coordinate in range(samples):
                replaced = list(z)
                replaced[coordinate] *= -1
                difference = abs(value-ustat(replaced, degree, eta))
                maximum = max(maximum, difference)
                assert difference <= upper
                comparisons += 1
        assert expectation == 0 and comparisons == 64
        rows.append({"degree": degree, "M": samples, "r": radius, "eta": eta,
            "A_d": geometric, "replacement_bound": upper, "maximum_over_all_cube_vertices": maximum,
            "fixed_law_expectation_c0_omitted": expectation, "replacement_comparisons": comparisons})
    return rows


def adaptive_reuse():
    rows, reused, independent = [], F(0), F(0)
    for training in itertools.product((F(-1), F(1)), repeat=2):
        mean = sum(training)/2
        chosen = F(1) if mean >= 0 else F(-1)
        reused += chosen*mean/4
        heldout_mean = F(0)
        for fresh in itertools.product((F(-1), F(1)), repeat=2):
            heldout_mean += chosen*sum(fresh)/2/4
        assert heldout_mean == 0
        independent += heldout_mean/4
        rows.append({"training": training, "fitted_sign": chosen, "reused_estimate": chosen*mean,
                     "conditional_fresh_target": F(0), "conditional_independent_estimate_mean": heldout_mean})
    assert reused == F(1, 2) and independent == 0
    return {"worlds": rows, "expected_reused_estimate": reused, "expected_independent_estimate": independent,
            "scope": "eta=0; data-selected critic; value bias, not a nonzero policy-regret claim"}


def unbiased_greedy():
    rows, expected_q1, regret, maximum = [], F(0), F(0), F(0)
    truth = (F(0), F(-1, 2))
    for noise in (F(-1), F(1)):
        estimate = (F(0), truth[1]+noise)
        action = max(range(2), key=lambda a: (estimate[a], -a))
        loss = max(truth)-truth[action]
        expected_q1 += estimate[1]/2
        regret += loss/2
        maximum += max(estimate)/2
        rows.append({"noise": noise, "estimate": estimate, "selected_action": action, "true_regret": loss})
    assert expected_q1 == truth[1] and regret == maximum == F(1, 4)
    return {"worlds": rows, "true_Q": truth, "expected_estimate_Q1": expected_q1,
            "expected_greedy_regret": regret, "expected_empirical_max": maximum,
            "empirical_optimization_error": F(0)}


def stationary_counterexample():
    critical = (F(-1), F(-1, 2), F(0), F(1, 2), F(1))
    rows = [{"a": a, "Q": 2*a**4-a*a, "gradient": 8*a**3-2*a, "hessian": 24*a*a-2}
            for a in critical]
    assert rows[2]["gradient"] == 0 and rows[2]["hessian"] < 0 and max(v["Q"] for v in rows) == 1
    return {"function": "2*a^4-a^2 on [-1,1]", "critical_points_and_endpoints": rows,
            "chosen_a": F(0), "gradient_estimation_MSE": F(0), "true_control_regret": F(1)}


def ce_domain_counterexample():
    eta, midpoint, t = D(1), D(".5"), D(".5")
    c = (t.exp()+(-t).exp())/2
    radius = (t.exp()-(-t).exp())/(t.exp()+(-t).exp())
    approximate = midpoint-c.ln()/eta-radius/eta
    assert approximate < 0
    return {"eta": eta, "bounds": [D(0), D(1)], "degree": 1, "all_rewards": D(0),
            "true_CE": D(0), "polynomial_Ustat_value": approximate,
            "sign_proof": "f(t)=t-logcosh(t)-tanh(t); f(0)=0, f'(t)=r*(r-1)<0",
            "decimal_precision": 80, "scope": "deterministic endpoint; no stochastic draws"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    cases = [finite_control(p) for p in PROFILES]
    assert len(cases) == 17
    result = {"schema": "hepta-recursive-policy-regret-finite-witnesses-v1", "complete": True,
              "groups_passed": 7, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python_version": platform.python_version(), "finite_control_cases": cases,
              "sharpness_interfaces": sharp_interfaces(), "Ustat_bounded_differences": bounded_difference(),
              "adaptive_same_batch_critic": adaptive_reuse(), "unbiased_actions_greedy_selection": unbiased_greedy(),
              "zero_gradient_nonoptimal_action": stationary_counterexample(),
              "CE_critic_domain_failure": ce_domain_counterexample(),
              "scope": "exact finite algebra and Decimal endpoint display; not a learned control or modality experiment",
              "ledger": {"random_draws": 0, "model_forward_calls": 0, "training_updates": 0,
                         "reset_law_calls": 0, "scientific_trials": 0},
              "elapsed_seconds_before_output_write": time.perf_counter()-started}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(encoded(result), indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"complete": True, "groups_passed": 7, "finite_control_cohorts": 17,
                      "source_sha256": result["source_sha256"], "output_bytes": args.output.stat().st_size,
                      "elapsed_seconds": time.perf_counter()-started}))


if __name__ == "__main__":
    main()
