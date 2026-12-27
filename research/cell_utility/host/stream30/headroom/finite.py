"""Enumerate exogenous readiness with and without the absolute-time host gate."""
from collections import Counter
from itertools import product
import json


def path(truth, status, crossover, gate=None):
    # 0 fails the host floor, 1 passes at host, 2 can be used at the consumer.
    due = (1, 2, 5, 7, 5, 6)
    picks = []
    for j, (y, state) in enumerate(zip(truth, status, strict=True)):
        live = [i for i in range(j) if due[i] <= j]
        free = 2-sum(a is not None for a, h in picks)+sum(picks[i][1] for i in live)
        loans = [i for i, (a, h) in enumerate(picks) if a]
        credit = 1-sum(int(truth[i] == 0)-picks[i][1] if i in live else 1 for i in loans)
        assert min(credit, free) >= 0
        allowed = (state > 0 if gate is True else gate[j] if isinstance(gate, tuple) else True)
        if free == 0 or not allowed:
            a = None
        elif crossover and credit and live:
            a = truth[live[-1]]
        else:
            a = 0
        picks.append((a, int(a == y and state == 2)))
    return picks


def compare(truth, status, crossover, gate=True):
    base = path(truth, status, crossover)
    front = path(truth, status, crossover, gate)
    delta = 0
    minimum = 0
    for (a, h), (b, t) in zip(base, front, strict=True):
        delta += t-h
        minimum = min(minimum, delta)
    return minimum, delta


def census(crossover):
    peaks = Counter()
    missed = 0
    for truth in product(range(2), repeat=6):
        for status in product(range(3), repeat=6):
            low, delta = compare(truth, status, crossover)
            missed += int(low < 0)
            peaks[delta] += 1
    return dict(paths=sum(peaks.values()), differences=dict(sorted(peaks.items())),
                any_prefix_loss=missed)


if __name__ == "__main__":
    print(json.dumps(dict(R=census(False), U=census(True))))
