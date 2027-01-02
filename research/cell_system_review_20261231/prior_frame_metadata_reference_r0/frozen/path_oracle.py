"""Independent enumeration of every hidden sign path, exact arithmetic."""
from fractions import Fraction as F
from itertools import product


def posterior_from_paths(atoms, weights, history):
    if not history:
        return tuple((w / 2, w / 2) for w in weights), F(1), len(atoms) * 2
    raw, visited = [], 0
    for (p, h), weight in zip(atoms, weights):
        terminal = {-1: F(), 1: F()}
        for hidden in product((-1, 1), repeat=len(history)):
            visited += 1
            probability = weight / 2
            for index, (sign, observation) in enumerate(zip(hidden, history)):
                probability *= p if sign == observation else 1 - p
                if index:
                    probability *= h if sign != hidden[index - 1] else 1 - h
            terminal[hidden[-1]] += probability
        raw.append((terminal[-1], terminal[1]))
    evidence = sum(sum(pair) for pair in raw)
    if evidence == 0:
        return None, F(), visited
    return tuple((a / evidence, b / evidence) for a, b in raw), evidence, visited
