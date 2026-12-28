"""Finite-model nonlinear NDU credit, with a separate Bellman sensitivity check."""
from fractions import Fraction
import random


def policy(theta):
    if len(theta) != 2 or any(not -1 < x < 1 for x in theta):
        raise ValueError("Two interior policy parameters required")
    return [[(1 - x) / 2, (1 + x) / 2] for x in theta]


def evaluate(theta, world, horizon):
    pi = policy(theta)
    values = [None] * horizon + [list(world["terminal"])]
    factors = [None] * horizon
    for t in range(horizon - 1, -1, -1):
        current, current_factors = [], []
        for state in range(2):
            c = sum(pi[state][a] * world["reward"][state][a] for a in range(2))
            z = sum(pi[state][a] * world["transition"][state][a][n]
                    * values[t + 1][n] for a in range(2) for n in range(2))
            current.append(c + world["beta"] * z + world["gamma"] * z * z)
            current_factors.append(world["beta"] + 2 * world["gamma"] * z)
        values[t], factors[t] = current, current_factors
    value = sum(world["initial"][s] * values[0][s] for s in range(2))
    return value, values, factors


def credit_gradient(theta, world, horizon, method):
    if method not in {"recursive", "fixed_discount", "unit", "shared_broadcast"}:
        raise ValueError("Unknown propagation rule")
    value, values, factors = evaluate(theta, world, horizon)
    pi = policy(theta)
    weights = list(world["initial"])
    gradient = [theta[0] * 0, theta[1] * 0]
    for t in range(horizon):
        for state in range(2):
            direct = (world["reward"][state][1] - world["reward"][state][0]) / 2
            continuation = sum((world["transition"][state][1][n]
                                - world["transition"][state][0][n])
                               * values[t + 1][n] for n in range(2)) / 2
            gradient[state] += weights[state] * (direct + factors[t][state] * continuation)
        if method == "unit":
            gains = [1, 1]
        elif method == "fixed_discount":
            gains = [world["beta"], world["beta"]]
        else:
            gains = factors[t]
        weights = [sum(weights[s] * gains[s] * pi[s][a]
                       * world["transition"][s][a][n]
                       for s in range(2) for a in range(2)) for n in range(2)]
    if method == "shared_broadcast":
        gradient = [sum(gradient) / 2] * 2
    return value, gradient


def bellman_sensitivity(theta, world, horizon):
    """Differentiate each scalar Bellman expression before aggregating states."""
    pi = policy(theta)
    zero = theta[0] * 0
    next_values = list(world["terminal"])
    next_gradients = [[zero, zero], [zero, zero]]
    for _ in range(horizon):
        values, gradients = [], []
        for state in range(2):
            c, z = zero, zero
            dc, dz = [zero, zero], [zero, zero]
            for action in range(2):
                probability = pi[state][action]
                derivative = (1 if action else -1) / Fraction(2)
                reward = world["reward"][state][action]
                c += probability * reward
                dc[state] += derivative * reward
                for n in range(2):
                    transition = world["transition"][state][action][n]
                    z += probability * transition * next_values[n]
                    for j in range(2):
                        dz[j] += probability * transition * next_gradients[n][j]
                    dz[state] += derivative * transition * next_values[n]
            k = world["beta"] + 2 * world["gamma"] * z
            values.append(c + world["beta"] * z + world["gamma"] * z * z)
            gradients.append([dc[j] + k * dz[j] for j in range(2)])
        next_values, next_gradients = values, gradients
    return (sum(world["initial"][s] * next_values[s] for s in range(2)),
            [sum(world["initial"][s] * next_gradients[s][j]
                 for s in range(2)) for j in range(2)])


def family(seed):
    rng = random.Random(seed)
    return {"intercept": [rng.uniform(-0.08, 0.08) for _ in range(2)],
            "preference": [rng.uniform(-0.08, 0.08) for _ in range(2)],
            "transition_centers": [[rng.uniform(0.15, 0.85) for _ in range(2)]
                                   for _ in range(2)],
            "gamma": 0.15 if seed % 2 else -0.15}


def worlds(spec, seed, count):
    rng = random.Random(seed)
    result = []
    for _ in range(count):
        reward = [[spec["intercept"][s] + (1 if a else -1) * spec["preference"][s]
                   + rng.uniform(-0.04, 0.04) for a in range(2)] for s in range(2)]
        transition = []
        for s in range(2):
            row = []
            for a in range(2):
                p = spec["transition_centers"][s][a] + rng.uniform(-0.1, 0.1)
                row.append([p, 1 - p])
            transition.append(row)
        p = rng.uniform(0.1, 0.9)
        result.append({"reward": reward, "transition": transition,
                       "terminal": [rng.uniform(-0.2, 0.2) for _ in range(2)],
                       "initial": [p, 1 - p], "beta": 0.6, "gamma": spec["gamma"]})
    return result


def exact_checks():
    f = Fraction
    base = {"reward": [[f(1, 10), f(-1, 5)], [f(1, 20), f(3, 20)]],
            "transition": [[[f(3, 4), f(1, 4)], [f(1, 3), f(2, 3)]],
                           [[f(2, 5), f(3, 5)], [f(4, 5), f(1, 5)]]],
            "terminal": [f(1, 5), f(-1, 5)], "initial": [f(1, 3), f(2, 3)],
            "beta": f(3, 5)}
    records = []
    for gamma in (f(-3, 20), f(0), f(3, 20)):
        for theta in ((f(0), f(0)), (f(1, 3), f(-1, 2))):
            for horizon in (1, 2, 4):
                world = {**base, "gamma": gamma}
                value, gradient = credit_gradient(theta, world, horizon, "recursive")
                reference_value, reference = bellman_sensitivity(theta, world, horizon)
                if value != reference_value or gradient != reference:
                    raise AssertionError("Exact credit differs from Bellman sensitivity")
                records.append({"gamma": str(gamma), "theta": list(map(str, theta)),
                                "horizon": horizon, "value": str(value),
                                "gradient": list(map(str, gradient)), "equal": True})
    return {"exact_cases": records, "all_equal": True, "training_run": False}
