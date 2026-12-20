"""Check finite CE transfer bounds; uses synthetic probabilities only."""
import hashlib
import itertools
import json
import math
from pathlib import Path
from time import perf_counter


def ce(probability, values, risk):
    scaled = [-risk * value for value in values]
    shift = max(scaled)
    return -(shift + math.log(sum(p * math.exp(z - shift) for p, z in zip(probability, scaled)))) / risk


def tv(p, q):
    return sum(abs(a - b) for a, b in zip(p, q)) / 2


def kernel_bound(distance, span, risk):
    return math.log1p(distance * math.expm1(risk * span)) / risk


def main():
    start = perf_counter()
    grid = [(i / 4, j / 4, (4 - i - j) / 4) for i in range(5) for j in range(5 - i)]
    comparisons, tight_examples = 0, []
    for p, q, values, risk in itertools.product(grid, grid, itertools.product((-1., .25, 1.5), repeat=3), (.2, 1., 3.)):
        observed = abs(ce(p, values, risk) - ce(q, values, risk))
        bound = kernel_bound(tv(p, q), max(values) - min(values), risk)
        assert observed <= bound + 1e-13
        comparisons += 1
    for risk, distance in itertools.product((.2, 1., 3.), (.125, .5, 1.)):
        difference = abs(ce((0., 1.), (-1., 2.), risk) - ce((distance, 1 - distance), (-1., 2.), risk))
        bound = kernel_bound(distance, 3., risk)
        assert abs(difference - bound) < 1e-13
        tight_examples.append({"risk": risk, "tv": distance, "difference": difference, "bound": bound})
    value_checks = 0
    for p, signs, risk in itertools.product(grid, itertools.product((-1., 1.), repeat=3), (.2, 1., 3.)):
        values = [-.7, .2, 1.3]
        changed = [value + .03 * sign for value, sign in zip(values, signs)]
        assert abs(ce(p, values, risk) - ce(p, changed, risk)) <= .03 + 1e-13
        value_checks += 1

    # A common clock: kappa_k = rho0 * gamma**k represents one initial-time CE.
    horizon, discount, rho = 4, .8, .7
    arithmetic_error = 1 / 32  # nearest 1/16 rounding of each computed CE
    true, approximate = [[0., 0.] for _ in range(horizon + 1)], [[0., 0.] for _ in range(horizon + 1)]
    true[horizon] = approximate[horizon] = [-.5, 1.5]
    policy, bounds, stages = {}, [0.] * (horizon + 1), []

    def transition(state, action):
        success = (2 + 3 * state + 2 * action) / 10
        quantized = round(success * 4) / 4
        return (1 - success, success), (1 - quantized, quantized)

    def outcomes(state, action, continuation):
        return [.07 * (1 + state) - .1 * action + .02 * outcome + discount * continuation[outcome]
                for outcome in range(2)]

    preserved = 0
    for k in range(horizon - 1, -1, -1):
        risk, local_bound = rho * discount**k, 0.
        for state in range(2):
            exact_values, deployed_values, action_bounds = [], [], []
            for action in range(2):
                p, q = transition(state, action)
                z = outcomes(state, action, approximate[k + 1])
                exact_values.append(ce(p, outcomes(state, action, true[k + 1]), risk))
                deployed_values.append(round(16 * ce(q, z, risk)) / 16)
                local = kernel_bound(tv(p, q), max(z) - min(z), risk) + arithmetic_error
                action_bounds.append(discount * bounds[k + 1] + local)
                local_bound = max(local_bound, local)
            true[k][state], approximate[k][state] = max(exact_values), max(deployed_values)
            selected = max(range(2), key=lambda action: deployed_values[action])
            policy[k, state] = selected
            epsilon = max(action_bounds)
            assert max(exact_values) - exact_values[selected] <= 2 * epsilon + 1e-13
            if abs(exact_values[0] - exact_values[1]) > 2 * epsilon:
                assert selected == max(range(2), key=lambda action: exact_values[action])
                preserved += 1
        bounds[k] = discount * bounds[k + 1] + local_bound
        error = max(abs(a - b) for a, b in zip(true[k], approximate[k]))
        assert error <= bounds[k] + 1e-13
        stages.append({"stage": k, "risk": risk, "uniform_value_error": error, "certified_error_bound": bounds[k]})
    executed = [-.5, 1.5]
    for k in range(horizon - 1, -1, -1):
        executed = [ce(transition(state, policy[k, state])[0], outcomes(state, policy[k, state], executed),
                       rho * discount**k) for state in range(2)]
    regret = max(best - actual for best, actual in zip(true[0], executed))
    assert regret <= 2 * bounds[0] + 1e-13

    def choose(values):
        return max(range(len(values)), key=lambda index: values[index])

    for errors in itertools.product((-.1, .1), repeat=2):
        assert choose([1. + errors[0], errors[1]]) == 0
    assert choose([.15 - .1, .1]) == 1  # gap < 2*epsilon can reverse the action
    assert choose([-.1, .1]) != choose([0., 0.])  # exact tie need not preserve identity
    result = {"scope": "Synthetic finite control kernels; not an HIA runtime or speed measurement.",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "transition_tv_checks": comparisons, "sup_norm_checks": value_checks,
              "attaining_tv_bound_examples": tight_examples,
              "finite_clock_dp": {"stages": stages, "action_gap_certificates": preserved,
                                  "true_initial_values": true[0], "approximate_initial_values": approximate[0],
                                  "executed_initial_values": executed, "actual_policy_regret": regret,
                                  "policy_regret_bound": 2 * bounds[0],
                                  "arithmetic_ce_error_bound": arithmetic_error},
              "near_tie_reversal_verified": True, "exact_tie_identity_can_change": True,
              "elapsed_seconds": perf_counter() - start}
    destination = Path(__file__).with_name("hia_transfer_checks.json")
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(destination), "transition_tv_checks": comparisons,
                      "sup_norm_checks": value_checks, "actual_policy_regret": regret,
                      "policy_regret_bound": 2 * bounds[0], "elapsed_seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
