"""Integer sufficient statistics for finite equality selectors and local receipt reversal."""
from itertools import permutations
from fractions import Fraction as F

from ..student_slots import learner as l

check = l.check
ACTIONS = tuple(sorted(l.SCHEMA))
FIELDS = ("contact.mail", "contact.given", "contact.family", "contact.postcode",
          "request.reference", "request.why", *(f"new.{k}" for k in l.ADDRESS),
          "receipt.entries", "receipt.tender")
PARAMS = tuple((a, k) for a in ACTIONS for k in l.SCHEMA[a])
SIZE = len(ACTIONS) + len(PARAMS)*len(FIELDS)
ZERO = (0,) * SIZE


def count(rows):
    values = list(ZERO)
    for a, fields, expected in rows:
        check(set(fields) <= set(FIELDS) and set(expected) == set(l.SCHEMA[a]))
        values[ACTIONS.index(a)] += 1
        for arg, target in expected.items():
            idx = len(ACTIONS) + PARAMS.index((a, arg))*len(FIELDS)
            if isinstance(target, list):
                target = tuple(target)
            for j, name in enumerate(FIELDS):
                vals = fields.get(name, [])
                ok = len(vals) == 1 and l.shape(arg, vals[0]) and vals[0] == target
                values[idx+j] += int(not ok)
    return tuple(values)


def validate(vector):
    check(type(vector) is tuple and len(vector) == SIZE)
    check(all(type(x) is int and 0 <= x < 2**63 for x in vector))
    for j, (a, _) in enumerate(PARAMS):
        start = len(ACTIONS) + j*len(FIELDS)
        check(max(vector[start:start+len(FIELDS)]) <= vector[ACTIONS.index(a)])
    return vector


def combine(a, b, sign=1):
    check(sign in (-1, 1))
    return validate(tuple(x + sign*y for x, y in zip(validate(a), validate(b), strict=True)))


def select(vector):
    validate(vector)
    result = {a: {} for a in ACTIONS}
    for j, (a, arg) in enumerate(PARAMS):
        start = len(ACTIONS) + j*len(FIELDS)
        words = [k for i, k in enumerate(FIELDS) if vector[start+i] == 0]
        result[a][arg] = words[0] if vector[ACTIONS.index(a)] >= 2 and len(words) == 1 else None
    return result


class Store:
    """Local issuance only. This counter cannot prove real ownership or veracity."""
    def __init__(self):
        self.seen = set()
        self.active = {}
        self.total = ZERO

    def accept(self, receipt, vector):
        check(receipt not in self.seen and sum(vector[:len(ACTIONS)]) > 0)
        next_total = combine(self.total, vector)
        self.seen.add(receipt)
        self.active[receipt] = vector
        self.total = next_total

    def remove(self, receipt):
        check(receipt in self.active)
        next_total = combine(self.total, self.active[receipt], -1)
        del self.active[receipt]
        self.total = next_total


def shapley(names, val):
    """Exact small-game allocation, including interaction and redundant evidence."""
    check(len(names) == len(set(names)) and 1 <= len(names) <= 7)
    payments = {i: F(0) for i in names}
    count = 0
    for order in permutations(names):
        played = frozenset()
        before = val(played)
        for i in order:
            played = played | {i}
            after = val(played)
            payments[i] += after - before
            before = after
        count += 1
    out = {k: x/count for k, x in payments.items()}
    check(sum(out.values()) == val(frozenset(names)) - val(frozenset()))
    return out
