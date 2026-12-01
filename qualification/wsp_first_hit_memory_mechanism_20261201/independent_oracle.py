"""Exact physical-history/event atom law and a complete finite policy oracle.

This module neither imports the event filter nor consumes its posteriors. It
uses the ordinary two-state CTMC transition and the no-jump survival law.
"""
from fractions import Fraction
from itertools import product


def pair(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def physical_history_law():
    u = Fraction(1, 2)  # exp(-log(2)), a symbolic exact identity.
    same, changed = (1 + u * u) / 2, (1 - u * u) / 2
    transition = ((same, changed), (changed, same))
    no_jump_through_both_intervals = u * u
    atoms = {}
    for first, last in product((0, 1), repeat=2):
        probability = transition[0][first] * transition[first][last]
        unhit = no_jump_through_both_intervals if (first, last) == (0, 0) else Fraction()
        atoms[first, last] = (unhit, probability - unhit)
    if sum((a + b for a, b in atoms.values()), Fraction()) != 1 or any(min(v) < 0 for v in atoms.values()):
        raise ArithmeticError("independent physical-history atom law")
    return atoms, transition


def expectation(atoms, use_read, outputs, cost):
    """Outputs are signs for NO/YES; cost is paid only for the early READ."""
    keys = tuple(product((0, 1), repeat=2)) if use_read else (0, 1)
    if len(outputs) != len(keys) or any(type(x) is not int or x not in (-1, 1) for x in outputs):
        raise ValueError("complete deterministic binary policy")
    policy = dict(zip(keys, outputs))
    gross = sum((policy[history if use_read else history[1]] * (hit - unhit)
                 for history, (unhit, hit) in atoms.items()), Fraction())
    return gross - cost if use_read else gross


def enumerate_all(atoms, costs, work, budget):
    records = []
    for cost in costs:
        policies = []
        for use_read, width in ((False, 2), (True, 4)):
            for outputs in product((-1, 1), repeat=width):
                budget()
                value = expectation(atoms, use_read, outputs, cost)
                work["independent_exact_policy_expectations"] = work.get("independent_exact_policy_expectations", 0) + 1
                policies.append(dict(early_action="READ" if use_read else "SKIP",
                                     outputs=list(outputs), value=pair(value)))
        values = [Fraction(int(x["value"]["numerator"]), int(x["value"]["denominator"])) for x in policies]
        best = max(values)
        # List order supplies SKIP before READ and lexicographic NO before YES.
        winner = next(i for i, value in enumerate(values) if value == best)
        records.append(dict(cost=pair(cost), policies=policies, maximum=pair(best),
                            winner_index=winner, winner=policies[winner]))
    if len(records) != 2 or work["independent_exact_policy_expectations"] != 40:
        raise ArithmeticError("exactly two costs and all40 finite policy values required")
    return records
