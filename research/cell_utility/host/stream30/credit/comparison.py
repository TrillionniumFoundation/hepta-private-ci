"""Post-run diagnosis of method hit differences across the complete six-entry population."""
from collections import Counter
from itertools import product

from .finite import DELAYED, IMMEDIATE, one


def gaps(times):
    out = Counter()
    for values in product(range(6), repeat=6):
        difference = one(values, times, "B")[0]-one(values, times, "S")[0]
        out[difference] += 1
    assert sum(k*v for k, v in out.items()) == 0
    assert sum(out.values()) == 6**6
    return sorted(out.items())


if __name__ == "__main__":
    print("immediate", gaps(IMMEDIATE))
    print("delay", gaps(DELAYED))
