"""Independent small-orbit exhaustive reference using dense rational elimination.

This qualification-only module imports no production field or solver helpers.
"""

from fractions import Fraction
from itertools import product


def posterior(prior, accuracy, index):
    if prior in (0, 1):
        return Fraction(prior)
    odds = prior / (1 - prior) * (accuracy / (1 - accuracy)) ** index
    return odds / (1 + odds)


def stop_value(prior, accuracy, index):
    q = posterior(prior, accuracy, index)
    return max(q, 1 - q)


def dense_solve(matrix, rhs):
    rows = [list(row) + [value] for row, value in zip(matrix, rhs)]
    n = len(rows)
    for col in range(n):
        pivot = next((i for i in range(col, n) if rows[i][col]), None)
        if pivot is None:
            raise ArithmeticError("singular independent absorbing-policy system")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [x / divisor for x in rows[col]]
        for index in range(n):
            if index == col:
                continue
            multiplier = rows[index][col]
            rows[index] = [x - multiplier*y for x, y in zip(rows[index], rows[col])]
    return tuple(row[-1] for row in rows)


def independent_interior(prior, accuracy, cost):
    if prior in (0, 1) or cost >= Fraction(1, 2):
        return ()
    # This fixed reference domain is separately checked, never silently clipped.
    if not (posterior(prior, accuracy, -128) <= cost
            and posterior(prior, accuracy, 128) >= 1 - cost):
        raise ValueError("orbit exceeds the independent reference extent")
    return tuple(k for k in range(-128, 129)
                 if cost < posterior(prior, accuracy, k) < 1 - cost)


def evaluate_policy(prior, accuracy, cost, indices, policy, steps=False):
    n = len(indices)
    location = {k: i for i, k in enumerate(indices)}
    matrix = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    rhs = []
    for i, index in enumerate(indices):
        if not policy[i]:
            rhs.append(Fraction(0) if steps else stop_value(prior, accuracy, index))
            continue
        q = posterior(prior, accuracy, index)
        a = q*accuracy + (1 - q)*(1 - accuracy)
        value = Fraction(1) if steps else -cost
        for child, probability in ((index - 1, 1 - a), (index + 1, a)):
            if child in location:
                matrix[i][location[child]] -= probability
            elif not steps:
                value += probability*stop_value(prior, accuracy, child)
        rhs.append(value)
    return dense_solve(matrix, rhs)


def exhaustive_optimum(prior, accuracy, cost, max_states=8):
    indices = independent_interior(prior, accuracy, cost)
    if len(indices) > max_states:
        raise ValueError("exhaustive reference has too many states")
    best = [stop_value(prior, accuracy, k) for k in indices]
    count = 0
    for policy in product((False, True), repeat=len(indices)):
        values = evaluate_policy(prior, accuracy, cost, indices, policy)
        best = [max(x, y) for x, y in zip(best, values)]
        count += 1
    value_map = dict(zip(indices, best))
    def value(index):
        return value_map.get(index, stop_value(prior, accuracy, index))
    policy = []
    for index in indices:
        q = posterior(prior, accuracy, index)
        a = q*accuracy + (1 - q)*(1 - accuracy)
        observe = -cost + (1 - a)*value(index - 1) + a*value(index + 1)
        if max(stop_value(prior, accuracy, index), observe) != value(index):
            raise ArithmeticError("exhaustive reference Bellman mismatch")
        policy.append(observe > stop_value(prior, accuracy, index))
    attained = evaluate_policy(prior, accuracy, cost, indices, policy)
    if attained != tuple(best):
        raise ArithmeticError("pointwise maximum is not attained by the greedy policy")
    steps = evaluate_policy(prior, accuracy, cost, indices, policy, steps=True)
    return dict(indices=indices, values=tuple(best), expected_steps=steps,
                policy=tuple(policy), enumerated_policies=count)
