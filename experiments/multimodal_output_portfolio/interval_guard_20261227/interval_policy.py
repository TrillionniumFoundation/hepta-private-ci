"""Exact finite-law policy improvement and a three-action integer guard."""

from fractions import Fraction
import itertools

U64_MAX = (1 << 64) - 1


def exact_scalar(value):
    """Only native exact arithmetic types may enter a certificate calculation."""
    if type(value) not in (int, Fraction):
        raise TypeError("Expected a Python int or Fraction; bool and floating scalars are excluded")
    return value


def exact_vector(values):
    for value in values:
        exact_scalar(value)


def choose(intervals):
    """Action zero is the incumbent; improving-action ties favor one."""
    if len(intervals) != 3:
        raise ValueError("Exactly three action intervals are required")
    for lower, upper in intervals:
        if type(lower) is not int or type(upper) is not int:
            raise TypeError("Unsigned native guard endpoints must be Python integers")
        if not 0 <= lower <= upper <= U64_MAX:
            raise ValueError("Malformed unsigned moment interval")
    eligible = [action for action in (1, 2) if intervals[action][1] < intervals[0][0]]
    return min(eligible, key=lambda action: (intervals[action][1], action)) if eligible else 0


def upper_advantage(old, proposed, intervals):
    """Exact supremum of (proposed-old).Q over a rectangular Q enclosure."""
    if len(old) != len(proposed) or len(old) != len(intervals) or not old:
        raise ValueError("Policy and interval dimensions differ")
    exact_vector(old)
    exact_vector(proposed)
    if sum(old) != 1 or sum(proposed) != 1 or min(old) < 0 or min(proposed) < 0:
        raise ValueError("Policies must be exact probability vectors")
    total = Fraction(0)
    for before, after, (lower, upper) in zip(old, proposed, intervals):
        exact_scalar(lower)
        exact_scalar(upper)
        if lower < 0 or lower > upper:
            raise ValueError("Moment bounds must be nonnegative and ordered")
        difference = after - before
        total += difference * (upper if difference >= 0 else lower)
    return total


def backward_values(kernels, policy, terminal):
    """Positive kernels include transitions and exponential rewards."""
    horizon, states = len(kernels), len(terminal)
    exact_vector(terminal)
    if not horizon or states < 1 or len(policy) != horizon or min(terminal) <= 0:
        raise ValueError("Expected a positive finite terminal moment")
    values = [None] * horizon + [list(terminal)]
    action_values = [None] * horizon
    for time in reversed(range(horizon)):
        action_values[time], values[time] = [], []
        if len(kernels[time]) != states or len(policy[time]) != states:
            raise ValueError("State dimensions differ")
        for state in range(states):
            actions, probabilities = kernels[time][state], policy[time][state]
            exact_vector(probabilities)
            if not probabilities or len(actions) != len(probabilities) or min(probabilities) < 0 or sum(probabilities) != 1:
                raise ValueError("Malformed policy")
            q_values = []
            for row in actions:
                exact_vector(row)
                if len(row) != states or min(row) < 0 or sum(row) <= 0:
                    raise ValueError("Kernels must be nonnegative with positive row mass")
                q_values.append(sum(weight * value for weight, value in zip(row, values[time + 1])))
            action_values[time].append(q_values)
            values[time].append(sum(probability * q for probability, q in zip(probabilities, q_values)))
    return values, action_values


def occupancy_difference(kernels, old, proposed, terminal, initial):
    """Exact positive-kernel performance-difference telescoping terms."""
    old_values, old_q = backward_values(kernels, old, terminal)
    new_values, _ = backward_values(kernels, proposed, terminal)
    exact_vector(initial)
    if len(initial) != len(terminal) or min(initial) < 0 or sum(initial) != 1:
        raise ValueError("Malformed initial probability law")
    occupancy, terms = list(initial), []
    for time in range(len(kernels)):
        residual = [sum((after - before) * q for before, after, q in
                        zip(old[time][state], proposed[time][state], old_q[time][state]))
                    for state in range(len(initial))]
        terms.append(sum(weight * value for weight, value in zip(occupancy, residual)))
        occupancy = [sum(occupancy[state] * proposed[time][state][action]
                         * kernels[time][state][action][next_state]
                         for state in range(len(initial))
                         for action in range(len(proposed[time][state])))
                     for next_state in range(len(initial))]
    difference = sum(weight * (after - before) for weight, before, after
                     in zip(initial, old_values[0], new_values[0]))
    return difference, terms


def exhaustive_moment(kernels, policy, terminal, initial):
    """Separate full state/action path expansion on small exact laws."""
    horizon, states = len(kernels), len(initial)
    exact_vector(initial)
    exact_vector(terminal)
    if (horizon == 0 or states == 0 or len(terminal) != states or len(policy) != horizon
            or min(initial) < 0 or sum(initial) != 1 or min(terminal) <= 0):
        raise ValueError("Malformed positive finite law")
    for time in range(horizon):
        if len(kernels[time]) != states or len(policy[time]) != states:
            raise ValueError("State dimensions differ")
        for state in range(states):
            probabilities, rows = policy[time][state], kernels[time][state]
            exact_vector(probabilities)
            if not probabilities or len(rows) != len(probabilities) or min(probabilities) < 0 or sum(probabilities) != 1:
                raise ValueError("Malformed policy")
            for row in rows:
                exact_vector(row)
                if len(row) != states or min(row) < 0 or sum(row) <= 0:
                    raise ValueError("Malformed positive kernel")
    total = Fraction(0)
    for state_path in itertools.product(range(states), repeat=horizon + 1):
        choices = [range(len(policy[time][state_path[time]])) for time in range(horizon)]
        for action_path in itertools.product(*choices):
            weight = initial[state_path[0]] * terminal[state_path[-1]]
            for time, action in enumerate(action_path):
                state, next_state = state_path[time:time + 2]
                weight *= policy[time][state][action] * kernels[time][state][action][next_state]
            total += weight
    return total
