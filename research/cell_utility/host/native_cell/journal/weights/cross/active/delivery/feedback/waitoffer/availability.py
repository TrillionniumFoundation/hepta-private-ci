"""Additional bounds using only the frozen finite task family and consent histories."""
from collections import Counter
from fractions import Fraction
import json

from ..option.ordinary import candidates, charge
from ..option.planner import primary


def realized_counts(groups):
    options = {0: (0, 0)}
    for size, gain in groups:
        now = dict(options)
        for n, (low, high) in options.items():
            count = n+size
            a, b = now.get(count, (low+gain, high+gain))
            now[count] = min(a, low+gain), max(b, high+gain)
        options = now
    return [dict(active=n, low=low, high=high) for n, (low, high) in sorted(options.items())]


def fractional(groups):
    weights = sorted(Fraction(y, n) for n, y in groups for _ in range(n))
    return [dict(active=k, low=str(sum(weights[:k])), high=str(sum(weights[len(weights)-k:])))
            for k in range(len(weights)+1)]


def analyze():
    groups = []
    values = Counter()
    slots = []
    for plan in primary():
        by_position = Counter()
        xs = plan.inputs
        for support, selected, _, gains in candidates(xs, plan):
            if selected is None:
                continue
            start, _ = selected
            slot = max(range(start, len(xs)), key=gains.get)
            by_position[str(slot+1)] += len(support)
            row = charge(xs, support, slot, None)
            if sum(row.values()) != gains[slot]:
                raise ValueError("not a legitimate post-service response")
            groups.append((len(support), gains[slot]))
            values.update(str(delta) for delta in row.values())
        slots.append(by_position)
    return dict(at=slots, group_count=len(groups), individual=values,
                deterministic=realized_counts(groups), random=fractional(groups))


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
