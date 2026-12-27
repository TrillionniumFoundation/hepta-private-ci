"""Independent high-precision qualification of finite recursive utility."""

import hashlib
import itertools
import json
import math
from pathlib import Path
import random
import time

import mpmath as mp

from recursive_driver import Action, Driver, Outcome, entropic_count_value, plan


mp.mp.dps = 80


def mp_root(q, driver):
    h, c, rho, gamma = (mp.mpf(getattr(driver, name)) for name in ("dt", "c", "rho", "gamma"))
    a, b, d = 1 + h * rho, h * gamma, mp.mpf(q) + h * c
    low, high = (d - b) / a, (d + b) / a
    for _ in range(280):
        middle = (low + high) / 2
        if a * middle + b * mp.tanh(middle) < d:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def mp_ce(values, counts, eta):
    mass = mp.fsum(mp.mpf(count) * mp.exp(-mp.mpf(eta) * value)
                   for count, value in zip(counts, values)) / sum(counts)
    return -mp.log(mass) / mp.mpf(eta)


def mp_policy(stages, terminal, eta, policy):
    """Recursive evaluation of a fully specified policy, independent of plan()."""
    memo = {}

    def value(t, state):
        if t == len(stages):
            return mp.mpf(terminal[state])
        if (t, state) not in memo:
            action = stages[t][state][policy[t][state]]
            outcomes = [mp.mpf(o.reward) + value(t + 1, o.successor) for o in action.outcomes]
            memo[t, state] = mp_root(mp_ce(outcomes, [o.count for o in action.outcomes], eta), action.driver)
        return memo[t, state]

    return [[value(t, state) for state in range(len(layer))] for t, layer in enumerate(stages)]


def all_policies(stages):
    widths = [len(layer) for layer in stages]
    for choices in itertools.product(*(range(len(actions)) for layer in stages for actions in layer)):
        cursor, policy = 0, []
        for width in widths:
            policy.append(list(choices[cursor:cursor + width]))
            cursor += width
        yield policy


def root_checks(rng):
    rows, derivative_errors = [], []
    for index in range(120):
        driver = Driver(rng.choice((0.0, 0.1, 1.0, 4.0)), rng.uniform(-2, 2),
                        rng.choice((0.0, 0.1, 2.0, 20.0)), rng.choice((0.0, 0.2, 3.0, 30.0)))
        q = rng.uniform(-10, 10)
        actual, reference = driver.solve(q), mp_root(q, driver)
        error = abs(mp.mpf(actual["value"]) - reference)
        if error > mp.mpf("2e-12") * max(1, abs(reference)):
            raise AssertionError("Implicit root differs from independent bisection")
        derivative = 1 + mp.mpf(driver.dt) * (mp.mpf(driver.rho) +
                      mp.mpf(driver.gamma) * (1 - mp.tanh(reference)**2))
        exact = {
            "d_value_d_continuation_ce": 1 / derivative,
            "d_value_d_c": mp.mpf(driver.dt) / derivative,
            "d_value_d_rho": -mp.mpf(driver.dt) * reference / derivative,
            "d_value_d_gamma": -mp.mpf(driver.dt) * mp.tanh(reference) / derivative,
        }
        errors = {key: float(abs(mp.mpf(actual[key]) - number)) for key, number in exact.items()}
        derivative_errors.extend(errors.values())
        if max(errors.values()) > 2e-11:
            raise AssertionError("Implicit derivative failed high-precision comparison")
        above = driver.solve(q + 0.03125)["value"]
        if not 0 <= above - actual["value"] <= 0.03125 / (1 + driver.dt * driver.rho) + 2e-12:
            raise AssertionError("Monotonicity or contraction inequality failed")
        rows.append({"index": index, "driver": driver.__dict__, "q": q, "computed": actual,
                     "reference_80_digit": str(reference), "absolute_error": float(error),
                     "derivative_absolute_errors": errors})
    return {"cases": rows, "max_derivative_absolute_error": max(derivative_errors)}


def law_gradient_checks(rng):
    rows = []
    for _ in range(32):
        counts = [rng.randint(1, 11) for _ in range(4)]
        values = [rng.uniform(-2, 3) for _ in counts]
        eta = rng.choice((0.001, 0.2, 2.0, 10.0))
        actual = entropic_count_value(values, counts, eta)
        logits = list(map(mp.log, counts))

        def objective(v, log_weights):
            weights = [mp.exp(z) for z in log_weights]
            return -mp.log(mp.fsum(p * mp.exp(-eta * payoff) for p, payoff in zip(weights, v)) /
                           mp.fsum(weights)) / eta

        value_derivatives, logit_derivatives = [], []
        for j in range(len(counts)):
            value_derivatives.append(mp.diff(lambda v: objective(values[:j] + [v] + values[j+1:], logits), values[j]))
            logit_derivatives.append(mp.diff(lambda z: objective(values, logits[:j] + [z] + logits[j+1:]), logits[j]))
        error = max(abs(mp.mpf(a) - b) for key, reference in
                    (("d_value_d_payoff", value_derivatives), ("d_value_d_logit", logit_derivatives))
                    for a, b in zip(actual[key], reference))
        value_error = abs(mp.mpf(actual["value"]) - objective(values, logits))
        if error > mp.mpf("2e-11") or value_error > mp.mpf("2e-11"):
            raise AssertionError("Joint-law gradient or CE value mismatch")
        rows.append({"counts": counts, "payoffs": values, "eta": eta,
                     "gradient_max_absolute_error": float(error), "value_absolute_error": float(value_error),
                     "omitted_law_gradient_l2": math.sqrt(sum(float(x)**2 for x in logit_derivatives))})
    return rows


def finite_policy_checks(rng):
    rows = []
    for model_index in range(8):
        widths = [1, 2, 1, 2]
        stages = []
        for t, width in enumerate(widths[:-1]):
            layer = []
            for state in range(width):
                actions = []
                for a in range(3 if t == 1 and state == 1 else 2):
                    driver = Driver(rng.choice((0.1, 0.5, 2.0)), rng.uniform(-0.2, 0.2),
                                    rng.choice((0.1, 0.2, 1.0)), rng.choice((0.0, 0.5, 1.2)))
                    outcomes = tuple(Outcome(rng.randint(1, 7), s, rng.uniform(-0.3, 0.7))
                                     for s in range(widths[t + 1]))
                    actions.append(Action(f"action_{a}", driver, outcomes))
                layer.append(tuple(actions))
            stages.append(tuple(layer))
        stages, terminal = tuple(stages), (rng.uniform(-0.5, 1.5), rng.uniform(-0.5, 1.5))
        actual = plan(stages, terminal)
        exhaustive = [(p, mp_policy(stages, terminal, 2.0, p)[0][0]) for p in all_policies(stages)]
        best_value = max(value for _, value in exhaustive)
        selected_reference = mp_policy(stages, terminal, 2.0, actual["policy"])[0][0]
        if abs(selected_reference - best_value) > mp.mpf("1e-65"):
            raise AssertionError("Dynamic program did not select an exhaustive policy optimum")
        error = abs(mp.mpf(actual["values"][0]["values"][0]) - best_value)
        if error > mp.mpf("2e-11"):
            raise AssertionError("Optimal value mismatch")
        old_policy = [[0] * len(layer) for layer in stages]
        old = plan(stages, terminal, policy=old_policy)
        improved_policy = [[max(range(len(items)), key=lambda j: items[j]["implicit"]["value"])
                            for items in layer["all_actions"]] for layer in old["values"]]
        new = plan(stages, terminal, policy=improved_policy)
        changes = [b - a for old_layer, new_layer in zip(old["values"], new["values"])
                   for a, b in zip(old_layer["values"], new_layer["values"])]
        if min(changes) < -2e-12:
            raise AssertionError("All-state greedy policy improvement failed")
        epsilon = 0.03125
        perturbed = plan(stages, [number + epsilon for number in terminal])
        factor = math.prod(max(1 / (1 + action.driver.dt * action.driver.rho)
                               for actions in layer for action in actions) for layer in stages)
        shift = perturbed["values"][0]["values"][0] - actual["values"][0]["values"][0]
        if not -2e-12 <= shift <= factor * epsilon + 2e-12:
            raise AssertionError("Terminal perturbation contraction failed")
        rows.append({"model_index": model_index, "policy_count": len(exhaustive),
                     "exhaustive_values": [{"policy": p, "value_80_digit": str(v)} for p, v in exhaustive],
                     "model": [[[{"name": a.name, "driver": a.driver.__dict__,
                                  "outcomes": [o.__dict__ for o in a.outcomes]} for a in actions]
                                 for actions in layer] for layer in stages],
                     "terminal": terminal, "result": actual, "max_root_error": float(error),
                     "old_policy": old_policy, "improved_policy": improved_policy,
                     "all_state_improvement": changes, "terminal_shift": shift,
                     "terminal_shift_bound": factor * epsilon})
    return rows


def gaussian_consistency():
    rho, c, sigma, terminal_slope, terminal_offset, horizon, eta = 0.7, 0.2, 0.4, 1.3, -0.1, 1.0, 2.0
    decay = math.exp(-rho * horizon)
    exact_a = terminal_slope * decay
    exact_b = (terminal_offset * decay + c * (1 - decay) / rho -
               eta * sigma**2 * terminal_slope**2 * (decay - decay**2) / (2 * rho))
    rows = []
    for steps in (8, 16, 32, 64, 128, 256, 512):
        h, a, b = horizon / steps, terminal_slope, terminal_offset
        driver = Driver(h, c, rho, 0.0)
        for _ in range(steps):
            next_a = a / (1 + h * rho)
            b = driver.solve(b - eta * sigma**2 * a**2 * h / 2)["value"]
            a = next_a
        error = max(abs(a - exact_a), abs(b - exact_b))
        rows.append({"steps": steps, "slope": a, "offset": b, "max_error": error})
    if not all(b["max_error"] < a["max_error"] for a, b in zip(rows, rows[1:])):
        raise AssertionError("Registered affine-Gaussian consistency errors did not decrease")
    return {"analytic_slope": exact_a, "analytic_offset": exact_b, "refinements": rows,
            "scope": "Analytically solvable linear-driver Brownian special case; not general BSDE convergence proof"}


def main():
    started, rng = time.perf_counter(), random.Random(2026122708)
    roots = root_checks(rng)
    gradients = law_gradient_checks(rng)
    policies = finite_policy_checks(rng)
    counterexample = {"q": [0.0, 1.0], "explicit_euler_values": [0.0, -1.0],
                      "implicit_values": [Driver(1, 0, 2, 0).solve(q)["value"] for q in (0, 1)],
                      "driver": "f(y)=-2y, h=1; explicit order reverses, implicit order is preserved"}
    nonlinear = Driver(0.5, 0.2, 0.3, 1.0)
    one = nonlinear.solve(1.0)["value"]
    two = nonlinear.solve(one)["value"]
    negative = []
    for description, call in (
        ("negative rho", lambda: Driver(1, 0, -1, 0)),
        ("negative gamma", lambda: Driver(1, 0, 0, -1)),
        ("negative dt", lambda: Driver(-1, 0, 0, 0)),
        ("NaN driver", lambda: Driver(1, math.nan, 0, 0)),
        ("nonpositive eta", lambda: entropic_count_value([0], [1], 0)),
        ("boolean count", lambda: entropic_count_value([0], [True], 1)),
        ("oversized count", lambda: entropic_count_value([0], [2**63], 1)),
        ("infinite terminal", lambda: plan([[[Action("a", Driver(1, 0, 0, 0), (Outcome(1, 0, 0),))]]], [math.inf])),
        ("missing successor", lambda: plan([[[Action("a", Driver(1, 0, 0, 0), (Outcome(1, 1, 0),))]]], [0])),
    ):
        try:
            call()
        except (ValueError, ArithmeticError):
            negative.append(description)
        else:
            raise AssertionError("Invalid profile was accepted: " + description)
    result = {"schema": "hepta.ndu.recursive-driver.qualification.v1", "root_checks": roots,
              "joint_law_gradient_checks": gradients, "finite_policy_checks": policies,
              "explicit_nonmonotone_counterexample": counterexample,
              "nonlinear_recursion_not_root_terminal_ce": {"terminal": 1.0, "after_one": one, "after_two": two,
                                                            "root_terminal_only_ce": 1.0},
              "affine_gaussian_consistency": gaussian_consistency(), "rejected_profiles": negative,
              "all_checks_passed": True, "wall_seconds": time.perf_counter() - started,
              "source_sha256": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                for name in ("recursive_driver.py", "qualify_recursive_driver.py")},
              "scope": "Frozen synthetic correctness and analytical-special-case qualification; no new training or population claim"}
    output = Path(__file__).with_name("QUALIFICATION.json")
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(output), "passed": True, "root_cases": len(roots["cases"]),
                      "gradient_cases": len(gradients), "finite_models": len(policies),
                      "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    main()
