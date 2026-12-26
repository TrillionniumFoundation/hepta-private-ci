"""Exact random-subset tail counts for paired savings. No independence assumption for bounds."""
from collections import Counter
import json
from math import comb
from pathlib import Path


def conditional(items, paid):
    n = sum(items.values())
    sums = [Counter({0: 1})]+[Counter() for _ in range(n)]
    seen = 0
    for value, count in items.items():
        for _ in range(count):
            seen += 1
            for k in range(seen, 0, -1):
                for low, weight in sums[k-1].items():
                    sums[k][low+int(value)] += weight
    result = []
    for k, ways in enumerate(sums):
        if sum(ways.values()) != comb(n, k):
            raise ValueError("missing choices")
        result.append(dict(active=k, better=sum(w for v, w in ways.items() if v > paid),
                           ties=ways[paid], total=comb(n, k), low=min(ways), high=max(ways)))
    return result


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("availability.json").read_text())
    print(json.dumps(conditional(data["individual"], 88), sort_keys=True, separators=(",", ":")))
