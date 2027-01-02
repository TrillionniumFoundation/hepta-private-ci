"""Exact six-state filter for the fixed source law; no family or label input."""

STATES = ("static+", "static-", "markov+", "markov-", "switch+", "switch-")
INITIAL = (1, 1, 1, 1, 1, 1)


def validate(weights, observed):
    if (type(observed) is not int or not 0 <= observed <= 64
            or type(weights) is not tuple or len(weights) != 6
            or any(type(v) is not int or not 1 <= v <= 1 << (5 * observed) for v in weights)):
        raise ValueError("six positive bounded exact weights at the owner frontier required")
    if observed == 0 and weights != INITIAL:
        raise ValueError("fresh owner requires the uniform six-state prior")


def update(weights, observation, owner_cursor):
    validate(weights, owner_cursor)
    if owner_cursor == 64 or type(observation) is not int or observation not in (-1, 1):
        raise ValueError("one binary emission at an observation frontier required")
    static = (13, 7) if observation == 1 else (7, 13)
    emission = (4, 1) if observation == 1 else (1, 4)
    markov = ((8 * weights[2], 8 * weights[3]) if owner_cursor == 0 else
              (7 * weights[2] + weights[3], weights[2] + 7 * weights[3]))
    switch = ((weights[5], weights[4]) if owner_cursor == 48 else (weights[4], weights[5]))
    result = (2 * static[0] * weights[0], 2 * static[1] * weights[1],
              emission[0] * markov[0], emission[1] * markov[1],
              8 * emission[0] * switch[0], 8 * emission[1] * switch[1])
    validate(result, owner_cursor + 1)
    return result


def signed_mass(weights):
    difference = weights[0] + weights[2] + weights[4] - weights[1] - weights[3] - weights[5]
    return difference, sum(weights)


def decision(weights):
    difference, _ = signed_mass(weights)
    return (difference > 0) - (difference < 0)
