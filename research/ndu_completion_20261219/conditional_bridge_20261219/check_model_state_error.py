"""Known finite kernels: state aliasing, model error, critic error, and tail risk."""
import hashlib
import importlib.util
import itertools
import json
import math
from functools import lru_cache
from pathlib import Path
from time import perf_counter

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("finite_portfolio_fixture", HERE / "check_dynamic_portfolio.py")
FIXTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FIXTURE)
ROOT = FIXTURE.ROOT
STATES = sorted(FIXTURE.reachable_states(ROOT), reverse=True)
MENUS = [FIXTURE.actions(state) for state in STATES]
POLICIES = [dict(zip(STATES, choices)) for choices in itertools.product(*MENUS)]
LOWER, UPPER = -3 * math.log(1.25), 3 * math.log(2.)


def ce(moment, rho):
    return -math.log(moment) / rho


def bound_tv(rho, distance, span):
    return math.log1p(distance * math.expm1(rho * span)) / rho


def terminal_reward(state):
    FIXTURE.terminal(state)  # Reject an uncompleted required output contract.
    return FIXTURE.power(state) * math.log(2.) - (ROOT[0] - state[0]) * math.log(1.25)


def transition(state, action, public_bit, delta):
    base = FIXTURE.kernel(state, action)
    sign = (1 if public_bit else -1) * (1 if action.endswith("text") else -1)
    success = float(base[0][0]) + sign * delta
    assert 0 < success < 1
    return ((success, base[0][1]), (1 - success, base[1][1]))


def solve(rho, delta, public_bit):
    @lru_cache(None)
    def value(state):
        choices = {action: (math.exp(-rho * terminal_reward(state)) if action == "stop" else
                   sum(p * value(nxt)[0] for p, nxt in transition(state, action, public_bit, delta)))
                   for action in FIXTURE.actions(state)}
        selected = min(choices, key=choices.get)
        return choices[selected], selected, choices
    for state in STATES:
        value(state)
    return value


def evaluate(policy, rho, delta, public_bit):
    @lru_cache(None)
    def value(state):
        action = policy[state]
        if action == "stop":
            return math.exp(-rho * terminal_reward(state))
        return sum(p * value(nxt) for p, nxt in transition(state, action, public_bit, delta))
    return value(ROOT)


def enumerate_plans(rho, delta, public_bit):
    @lru_cache(None)
    def plans(state):
        values = []
        for action in FIXTURE.actions(state):
            if action == "stop":
                values.append(math.exp(-rho * terminal_reward(state)))
            else:
                branches = transition(state, action, public_bit, delta)
                for continuation in itertools.product(*(plans(nxt) for _, nxt in branches)):
                    values.append(sum(p * w for (p, _), w in zip(branches, continuation)))
        return tuple(values)
    return plans(ROOT)


def relative_step_error(delta):
    errors = []
    for state in STATES:
        for action in FIXTURE.actions(state):
            if action != "stop":
                base = FIXTURE.kernel(state, action)
                for bit in (0, 1):
                    for (p, _), (q, _) in zip(transition(state, action, bit, delta), base):
                        errors.append(abs(math.log(p / float(q))))
    return max(errors)


def model_cases():
    rows = []
    for rho, delta in itertools.product((.25, 1., 4.), (0., .04, .08)):
        model = solve(rho, 0., 0)
        real = [solve(rho, delta, bit) for bit in (0, 1)]
        plan_values = [enumerate_plans(rho, delta, bit) for bit in (0, 1)]
        for bit in (0, 1):
            assert len(plan_values[bit]) == 28
            assert abs(min(plan_values[bit]) - real[bit](ROOT)[0]) < 1e-13
        full_moment = sum(value(ROOT)[0] for value in real) / 2
        complete_joint_minimum = min((a + b) / 2 for a, b in itertools.product(*plan_values))
        assert abs(full_moment - complete_joint_minimum) < 1e-13
        full_value, model_value = ce(full_moment, rho), ce(model(ROOT)[0], rho)
        encoded_values = [ce(sum(evaluate(policy, rho, delta, bit) for bit in (0, 1)) / 2, rho)
                          for policy in POLICIES]
        encoded_best = max(encoded_values)
        assert full_value + 1e-13 >= encoded_best
        distance = 1 - (1 - delta)**3
        tv_bound = bound_tv(rho, distance, UPPER - LOWER)
        log_error = 3 * relative_step_error(delta)
        joint_bound = min(tv_bound, log_error / rho)
        assert abs(full_value - model_value) <= joint_bound + 1e-12
        policy_discrepancies = [abs(real_value - ce(evaluate(policy, rho, 0., 0), rho))
                                for policy, real_value in zip(POLICIES, encoded_values)]
        assert max(policy_discrepancies) <= joint_bound + 1e-12
        critics = []
        for epsilon in (0., .06):
            policy = {}
            for state in STATES:
                values = model(state)[2]
                # Frozen perturbation, not tuned against a true-kernel outcome.
                def estimated(action):
                    direction = 1 if action.endswith("text") or action == "stop" else -1
                    return ce(values[action], rho) + epsilon * direction
                policy[state] = max(values, key=estimated)
            model_deployed = ce(evaluate(policy, rho, 0., 0), rho)
            actual = ce(sum(evaluate(policy, rho, delta, bit) for bit in (0, 1)) / 2, rho)
            critic_bound = 2 * 3 * epsilon
            regret_bound = min(UPPER - LOWER, 2 * joint_bound + critic_bound)
            assert model_value - model_deployed <= critic_bound + 1e-12
            assert full_value - actual <= regret_bound + 1e-12
            critics.append({"uniform_critic_error": epsilon, "true_deployed_ce": actual,
                            "model_policy_loss": model_value - model_deployed,
                            "true_full_information_regret": full_value - actual,
                            "regret_bound": regret_bound})
        rows.append({"rho": rho, "one_step_tv": delta, "fiber_kernel_tv_diameter": 2 * delta,
                     "path_tv_bound": distance, "tv_value_bound": tv_bound,
                     "cumulative_log_likelihood_bound": log_error,
                     "combined_value_bound": joint_bound, "true_full_information_ce": full_value,
                     "best_memoryless_encoded_ce": encoded_best,
                     "irreducible_encoded_policy_gap": full_value - encoded_best,
                     "model_optimal_ce": model_value,
                     "maximum_96_policy_true_model_discrepancy": max(policy_discrepancies),
                     "critic_deployments": critics})
    return rows


def counterexamples():
    # Public input bit is discarded. An encoded critic can be perfectly calibrated.
    rho = 1.
    encoded = ce((1 + math.exp(-rho)) / 2, rho)
    full_values = [ce(sum(math.exp(-rho * (choices[bit] == bit)) for bit in (0, 1)) / 2, rho)
                   for choices in itertools.product((0, 1), repeat=2)]
    assert max(full_values) == 1. and encoded < 1.
    rare = []
    for risk in (.25, 1., 4.):
        epsilon, gain, failure = .01, 1., -5.
        actual = ce((1 - epsilon) * math.exp(-risk * gain) + epsilon * math.exp(-risk * failure), risk)
        bound = bound_tv(risk, epsilon, gain - failure)
        assert abs((gain - actual) - bound) < 1e-12
        rare.append({"rho": risk, "learned_risky_ce": gain, "true_risky_ce": actual,
                     "safe_ce": 0., "critic_error_in_learned_model": 0.,
                     "true_regret_of_model_choice": max(0., -actual), "tight_tv_value_error": bound})
    assert rare[0]["true_risky_ce"] > 0 > rare[-1]["true_risky_ce"]
    paired = ce((1 + math.exp(-1.)) / 2, 1.)
    assert paired > .2 > 0
    n = math.ceil(math.log(.05) / math.log(.99))
    assert (1 - .01)**n <= .05 < (1 - .01)**(n - 1)
    return {"discarded_public_bit": {"encoded_critic_error": 0., "encoded_policy_ce": encoded,
                                      "full_information_ce": max(full_values),
                                      "regret": 1 - encoded, "full_information_policies_enumerated": 4},
            "rare_semantic_failure": rare,
            "correct_marginals_wrong_joint": {"each_marginal_tv": 0., "joint_tv": 1.,
                "true_joint_success_ce": paired, "model_joint_success_ce": 0.,
                "safe_alternative_ce": .2, "regret_of_model_choice": paired - .2},
            "finite_data_tail_detection": {"bad_event_probability": .01,
                "miss_probability_in_100_iid_trials": .99**100,
                "iid_trials_for_95_percent_detection": n},
            "hard_budget_nonimplication": {"one_step_tv": .01, "budget": 1,
                "model_cost": 0, "real_cost_with_probability_one_percent": 2,
                "budget_violation_probability": .01,
                "conclusion": "A TV bound alone does not preserve a hard budget; structural admission is required."}}


def main():
    started = perf_counter()
    rows = model_cases()
    assert any(row["irreducible_encoded_policy_gap"] > 1e-5 for row in rows)
    result = {"scope": "Known synthetic kernels, no natural targets, guide weights, or model calls.",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "fixture_sha256": hashlib.sha256((HERE / "check_dynamic_portfolio.py").read_bytes()).hexdigest(),
              "public_contract": "Shared budget three; required text/audio synthetic payloads; stop only when both exist.",
              "synthetic_full_state_extra_information": "A public task bit known initially; encoder intentionally drops it.",
              "terminal_net_reward_range": [LOWER, UPPER],
              "encoded_policy_maps_enumerated_per_model": len(POLICIES),
              "full_information_contingent_plan_pairs_per_model": 28**2,
              "known_joint_kernel_models": len(rows), "models": rows,
              "counterexamples": counterexamples(), "elapsed_seconds": perf_counter() - started}
    destination = HERE / "model_state_error_checks.json"
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(destination), "models": len(rows), "encoded_maps": len(POLICIES),
                      "largest_encoder_gap": max(row["irreducible_encoded_policy_gap"] for row in rows),
                      "elapsed_seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
