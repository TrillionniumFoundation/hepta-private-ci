"""Decide a fixed sequence of prefix prefetches from nonnegative stop-count weights."""
from itertools import product
from pathlib import Path
import json
import sys


def charges(stops):
    """Cumulative directory bytes if access stops after frame 1, 2, 3 or 4."""
    if not stops:
        return (660,)*4
    prev = 0
    total = 64
    result = []
    for end in stops:
        total += 76 + (244 if prev == 0 else 0) + 96*(end-prev) + (32 if end < 4 else 0)
        result.extend([total]*(end-prev))
        prev = end
    return tuple(result)


def choose(weights):
    """Minimize total metadata bytes under the supplied histogram. Prefer flat on ties."""
    if len(weights) != 4 or any(type(x) is not int or x < 0 for x in weights) or sum(weights) == 0:
        raise ValueError("four nonnegative stop counts with positive sum")
    options = [()] + [tuple(i+1 for i,w in enumerate(bits) if w)+(4,)
                      for bits in product((0,1), repeat=3)]
    def score(ends):
        return sum(c*w for c,w in zip(charges(ends), weights)), len(ends), ends
    cost,_,selected = min(map(score,options))
    return dict(ends=selected, flat=not selected, cumulative_B=charges(selected),
                cost_B=cost, flat_minus_cost_B=660*sum(weights)-cost, runs=sum(weights))


def replay():
    report = json.loads(Path(__file__).with_name("results417.json").read_bytes())
    grid = report["full_partitions"]
    if len(grid) != 8:
        raise ValueError("coverage")
    for key,events in grid.items():
        ends = tuple(map(int,key.split("-")))
        if charges(ends) != tuple(t["metadata_B"] for t in events):
            raise ValueError("wire accounting")
    decisions = {}
    for full in range(92):
        result = choose([91-full,0,0,full])
        if (full >= 37) != result["flat"]:
            raise ValueError("full-fetch probability cut")
        if full in (0,36,37,38,91):
            decisions[full] = result
    return dict(cost_traces=len(grid), compared_histograms=92,
                stop_counts="91 runs, either the first or all four frames",
                examples_by_full_count=decisions)


if __name__ == "__main__":
    print(json.dumps(choose(list(map(int,sys.argv[1:]))) if len(sys.argv)>1 else replay(),
                     indent=2,sort_keys=True))
