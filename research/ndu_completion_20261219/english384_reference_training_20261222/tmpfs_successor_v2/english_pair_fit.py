"""Three fixed reference fits and same-law finite teacher; no external effects."""
from english_pair_math import (ACTIONS, HISTORIES, Q24, Q32, add, canonical, controls,
    count, f64words, greater, head, legal, mean, need, neg, nominal_budget, pin,
    quantize, r, real, rnd, sub, terminal_utility)


def visible(row, history):
    return tuple(row["sides"][side]["full" if side in history else "prefix"]
