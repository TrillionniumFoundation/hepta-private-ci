"""Exact finite checks for the stated harmonic residual bounds; zero NN calls."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def g(z, income=F(0), beta=F(1)):
    require(z > 0 and income >= 0 and beta > 0, "Harmonic domain")
    return z / (income * z + beta)


def mean(probabilities, values):
    require(sum(probabilities.values()) == 1, "Non-probability row")
    return sum(p * values[state] for state, p in probabilities.items())


def stop_order():
    inverse_stop = (F(1) + F(1, 3)) / 2
    wrong_inverse_stop = 1 / ((F(1) + F(3)) / 2)
    continue_value = F(5, 8)
    require(wrong_inverse_stop < continue_value < inverse_stop, "No STOP ordering reversal")
    return {"true_stop_inverse": inverse_stop, "inverse_of_mean_utility": wrong_inverse_stop,
            "continue_inverse": continue_value, "true_optimal_action": "continue",
            "wrong_aggregation_action": "stop", "utility_loss": 1 / continue_value - 1 / inverse_stop,
            "input_root_harmonic": 1 / ((F(1, 2) + F(1)) / 2),
            "different_mean_of_input_utilities": (F(2) + F(1)) / 2}


def positive_cost_without_lower_bound():
    costs = [F(1, 2**n) for n in range(1, 9)]
    require(all(x > 0 for x in costs) and sum(costs) == F(255, 256), "Geometric cost identity")
    return {"first_eight_total": sum(costs), "remaining": 1 - sum(costs),
            "general_exact_identity": "sum(n=1..N,2^-n)=1-2^-N; every finite prefix leaves positive budget",
            "infinite_horizon_claim_basis": "analytic geometric-series identity, not eight-step enumeration"}


def noncontraction():
    original, perturbed = F(1, 2), F(1, 2) + F(1, 64)
    initial_error = perturbed - original
    for _ in range(3):
        original, perturbed = g(original, beta=F(1, 2)), g(perturbed, beta=F(1, 2))
    require(perturbed - original == 8 * initial_error, "Missing Lipschitz amplification")
    return {"depth": 3, "beta": F(1, 2), "terminal_error": initial_error,
            "root_error": perturbed - original, "amplification": (perturbed - original) / initial_error}


def mmd_constraint():
    def risk(p):
        return (p - F(1, 2)) ** 2 + ((1 - p) - F(1, 2)) ** 2

    pure, mixture = F(1, 2), (F(1, 2) + F(1)) / 2
    require(pure < mixture and risk(F(1)) > 0 and risk(F(1, 2)) == 0, "MMD restriction witness")
    return {"kernel": "two-atom identity Gram", "target_probability_of_high_utility_atom": F(1, 2),
            "cap": F(0), "local_pure_optimum_inverse": pure, "local_pure_risk": risk(F(1)),
            "feasible_mixture_inverse": mixture, "feasible_mixture_risk": risk(F(1, 2)),
            "constraint_forces_mixture": "risk(p)=2(p-1/2)^2; risk<=0 iff p=1/2"}


def finite_model():
    stops = {"root": F(2, 3), "x": F(30, 53) + F(1, 128), "y": F(3, 4),
             "u": F(1, 2), "v": F(1)}
    edges = {
        ("root", "a"): (F(1, 8), F(1), {"x": F(2, 3), "y": F(1, 3)}),
        ("root", "b"): (F(0), F(3, 4), {"x": F(1, 3), "y": F(2, 3)}),
        ("x", "go"): (F(1, 6), F(1), {"u": F(3, 4), "v": F(1, 4)}),
        ("y", "go"): (F(0), F(5, 4), {"u": F(1, 4), "v": F(3, 4)}),
    }
    layers = [("root",), ("x", "y"), ("u", "v")]
    actions = {state: ("stop",) + tuple(a for s, a in edges if s == state) for state in stops}
    return stops, edges, layers, actions


def policy_values(policy, stops, edges):
    # Literal recursive policy evaluation, independent of the backward minimizer.
    def visit(state):
        action = policy.get(state, "stop")
        if action == "stop":
            return stops[state]
        income, beta, transition = edges[state, action]
        return g(sum(probability * visit(child) for child, probability in transition.items()), income, beta)

    return {state: visit(state) for state in stops}


def backward(stops, edges, layers, actions, terminal_bias=F(0)):
    values, q, policy = {}, {}, {}
    for state in layers[-1]:
        values[state] = stops[state] + terminal_bias
    for layer in reversed(layers[:-1]):
        for state in layer:
            for action in actions[state]:
                if action == "stop":
                    q[state, action] = stops[state]
                else:
                    income, beta, transition = edges[state, action]
                    q[state, action] = g(mean(transition, values), income, beta)
            policy[state] = min(actions[state], key=lambda action: q[state, action])
            values[state] = q[state, policy[state]]
    return values, q, policy


def posterior_bounds():
    stops, edges, layers, actions = finite_model()
    optimum, _, optimal_policy = backward(stops, edges, layers, actions)
    policies = [dict(zip(("root", "x", "y"), choices, strict=True))
                for choices in itertools.product(actions["root"], actions["x"], actions["y"])]
    enumerated = [policy_values(policy, stops, edges) for policy in policies]
    require(len(policies) == 12 and min(row["root"] for row in enumerated) == optimum["root"],
            "Independent full-policy enumeration differs")

    approximate_stops = {state: value + (F(1, 512) if state not in layers[-1] else 0)
                         for state, value in stops.items()}
    first_probabilities = {("root", "a"): F(3, 4), ("root", "b"): F(1, 4),
                           ("x", "go"): F(17, 24), ("y", "go"): F(7, 24)}
    approximate_edges = {}
    for key, (income, beta, transition) in edges.items():
        children = tuple(transition)
        p = first_probabilities[key]
        approximate_edges[key] = income, beta - F(1, 64), {children[0]: p, children[1]: 1 - p}
    critic, qhat, selected = backward(approximate_stops, approximate_edges, layers, actions, F(1, 32))
    actual_policy = policy_values(selected, stops, edges)
    ranges = [(F(1, 4), F(3, 2)), (F(1, 2), F(1)), (F(1, 2), F(33, 32))]
    for depth, layer in enumerate(layers):
        lower, upper = ranges[depth]
        require(all(lower <= row[state] <= upper for row in enumerated for state in layer), "True policy range")
        require(all(lower <= critic[state] <= upper for state in layer), "Candidate critic range")

    errors, lipschitz, rows = {}, {}, []
    for depth, layer in enumerate(layers[:-1]):
        lower, upper = ranges[depth + 1]
        for state in layer:
            for action in actions[state]:
                if action == "stop":
                    real_one_step = stops[state]
                    error = abs(approximate_stops[state] - stops[state])
                    tv = kappa = lip = F(0)
                else:
                    income, beta, transition = edges[state, action]
                    approximate_income, approximate_beta, approximate_transition = approximate_edges[state, action]
                    real_one_step = g(mean(transition, critic), income, beta)
                    tv = sum(abs(transition[s] - approximate_transition[s]) for s in transition) / 2
                    lip = beta / (income * lower + beta) ** 2
                    kappa = (upper**2 * abs(income - approximate_income)
                             + upper * abs(beta - approximate_beta)) / (beta * approximate_beta)
                    error = kappa + lip * (upper - lower) * tv
                errors[state, action], lipschitz[state, action] = error, lip
                require(abs(qhat[state, action] - real_one_step) <= error, "One-step error decomposition")
                rows.append({"state": state, "action": action, "TV": tv, "aggregator_bound": kappa,
                             "L": lip, "one_step_bound": error,
                             "actual_one_step_error": abs(qhat[state, action] - real_one_step)})

    E, Fp = [F(0)] * 3, [F(0)] * 3
    E[2] = Fp[2] = max(abs(critic[s] - stops[s]) for s in layers[2])
    residual_rows = []
    for depth in (1, 0):
        layer = layers[depth]
        residual = max(abs(critic[s] - min(qhat[s, a] for a in actions[s]))
                       + max(errors[s, a] for a in actions[s]) for s in layer)
        policy_residual = max(abs(critic[s] - qhat[s, selected[s]]) + errors[s, selected[s]] for s in layer)
        L = max(lipschitz[s, a] for s in layer for a in actions[s])
        Lp = max(lipschitz[s, selected[s]] for s in layer)
        E[depth], Fp[depth] = residual + L * E[depth + 1], policy_residual + Lp * Fp[depth + 1]
        for state in layer:
            require(abs(critic[state] - optimum[state]) <= E[depth], "Optimal value residual bound")
            require(abs(critic[state] - actual_policy[state]) <= Fp[depth], "Policy residual bound")
            require(0 <= actual_policy[state] - optimum[state] <= E[depth] + Fp[depth], "Policy regret bound")
        residual_rows.append({"depth": depth, "optimality_residual": residual,
                              "policy_residual": policy_residual, "E": E[depth], "F": Fp[depth]})

    checked_actions = 0
    for depth, layer in enumerate(layers[:-1]):
        for state in layer:
            intervals = {}
            for action in actions[state]:
                if action == "stop":
                    true_optimal_q = stops[state]
                else:
                    income, beta, transition = edges[state, action]
                    true_optimal_q = g(mean(transition, optimum), income, beta)
                radius = errors[state, action] + lipschitz[state, action] * E[depth + 1]
                low, high = qhat[state, action] - radius, qhat[state, action] + radius
                require(low <= true_optimal_q <= high, "Optimal-action interval omitted continuation error")
                intervals[action] = low, high
                checked_actions += 1
            chosen = selected[state]
            if all(intervals[chosen][1] <= intervals[a][0] for a in actions[state] if a != chosen):
                require(chosen == optimal_policy[state], "Separated action intervals selected a suboptimal action")

    exact_critic, exact_q, exact_selected = backward(stops, edges, layers, actions, F(1, 32))
    require(exact_selected["x"] == "stop" and optimal_policy["x"] == "go", "Missing exact-integral wrong-critic witness")
    require(exact_q["x", "stop"] < exact_q["x", "go"], "Candidate-critic action gap")
    root_loss = actual_policy["root"] - optimum["root"]
    require(root_loss > 0, "Perturbed example should retain nonzero actual policy loss")
    utility_loss = 1 / optimum["root"] - 1 / actual_policy["root"]
    generic_bound = (E[0] + Fp[0]) / ranges[0][0] ** 2
    require(utility_loss <= generic_bound, "Utility conversion")
    posterior_conversion = None
    if critic["root"] - E[0] > 0:
        posterior_conversion = 1 / (critic["root"] - E[0]) - 1 / (critic["root"] + Fp[0])
        require(utility_loss <= posterior_conversion, "Posterior reciprocal conversion")
    require(F(1, 2) + F(1, 16) <= F(3, 4) - F(1, 16), "Simple separated action intervals")
    return {"enumerated_deterministic_policies": len(policies), "optimal_policy": optimal_policy,
            "selected_policy": selected, "true_optimal_root_inverse": optimum["root"],
            "deployed_root_inverse": actual_policy["root"], "root_inverse_regret": root_loss,
            "root_inverse_regret_bound": E[0] + Fp[0], "root_utility_regret": utility_loss,
            "root_utility_bound_from_positive_range": generic_bound,
            "root_utility_bound_from_posterior_interval": posterior_conversion,
            "one_step_checks": rows, "residual_checks": residual_rows,
            "optimal_action_interval_checks": checked_actions,
            "exact_integral_but_wrong_future_critic": {
                "all_one_step_integration_errors": F(0), "terminal_critic_error": F(1, 32),
                "candidate_critic_action": exact_selected["x"], "true_optimal_action": optimal_policy["x"],
                "candidate_stop_value": exact_q["x", "stop"], "candidate_continue_value": exact_q["x", "go"],
                "actual_inverse_loss_at_x": stops["x"] - optimum["x"]}}


def serialize(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator, "decimal": float(value)}
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize(item) for item in value]
    return value


def main():
    root = Path(__file__).resolve().parent
    result = {"schema": "hepta.harmonic-posterior-residual.exact-checks.v1", "status": "passed",
              "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                for name in ("verify_bounds.py", "PROOF.zh-CN.md")},
              "stochastic_stop": stop_order(), "positive_cost": positive_cost_without_lower_bound(),
              "noncontraction": noncontraction(), "law_constraint_exclusion": mmd_constraint(),
              "finite_posterior_bounds": posterior_bounds(), "neural_calls": 0, "random_draws": 0,
              "scope": "Exact rational implementation checks; general claims rely on the accompanying proof."}
    text = json.dumps(serialize(result), ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    (root / "RESULT.json").write_text(text)
    print(json.dumps({"status": result["status"], "enumerated_policies": 12,
                      "neural_calls": 0, "result": str(root / "RESULT.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
