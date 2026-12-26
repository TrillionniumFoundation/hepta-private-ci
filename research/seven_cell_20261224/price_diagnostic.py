"""Post-panel sensitivity. Do not pool with the frozen primary comparison."""
from fractions import Fraction as F
from functools import cache
import json
from pathlib import Path
import sys

from pilot import H, Native, ending, expect, histories, values


def study(folder):
    native = Native(folder)
    seeds = set()
    dist = {}
    for k, counts in histories():
        seeds.update(counts)
        dist[k] = counts
    states = seeds.copy()
    for _ in range(H):
        states = states.union(*(native.children(m) for m in states))
    expect(states == states.union(*(native.children(m) for m in states)), "closure")
    diff = []
    for c in range(65):
        for m in sorted(states):
            short = native.dynamic(m, 1, c)[2]
            for h in range(2, H+1):
                if short != native.dynamic(m, h, c)[2]:
                    diff.append([m, c, h])
    expect(not diff, "integer price diagnosis", diff[:3])

    @cache
    def gain(m):
        return F(15*ending(m)[0] - native.fixed(m,1), 15*len(values(m)))

    edges = [(m, t) for m in sorted(states) for t in native.children(m)]
    rises = [(m, t) for m, t in edges if gain(m) < gain(t)]
    latent = (-6, 6, 7, 8)
    sub = sum(1 << (8+x) for x in latent)
    parent = sum(1 << (8+x) for x in (-8,-7,-6,6,7,8))
    expect(parent in dist[4] and native.observe(parent, 16) == sub, "unreachable example")
    plus = [(m, w) for m, w in native.children(sub).items() if gain(m) > gain(sub)]
    threshold = (60*gain(sub) + sum(w*len(values(m))*gain(m) for m, w in plus)) / (
        60 + sum(w*len(values(m)) for m, w in plus))
    expect(gain(sub) == F(401,15) and threshold == F(1747,65), "two-step thresholds")
    expect(all(gain(m) > threshold for m, _ in plus), "region")
    examples = []
    for c in (gain(sub), F(134,5), threshold):
        @cache
        def cost(m, h, one_step):
            stop = ending(m)[0]*15**h
            if not h or (one_step and c >= gain(m)):
                return stop
            buy = c*len(values(m))*15**h
            buy += sum(w*cost(t, h-1, one_step) for t, w in native.children(m).items())
            return min(stop, buy)

        def saving(m, h):
            return cost(m, h, True)-cost(m, h, False)

        advantage = F(saving(sub, 2), 4*15**2)
        expect(advantage == (1747-65*c)/60, "analytic formula")
        examples.append({"price": str(c), "two_step_conditional_gain": str(advantage),
                         "k4_h8_ex_ante_gain": str(F(sum(w*saving(m,H) for m,w in dist[4].items()),
                                                    16*15**(4+H)))})
    return {"states": len(states), "initial_supports": len(seeds), "edges": len(edges),
            "increased_one_step_values": len(rises), "integer_price_decision_mismatches": len(diff),
            "integer_price_comparisons": len(states)*65*(H-1), "checks": dict(native.checks),
            "fractional_price_python_diagnostic": examples}


if __name__ == "__main__":
    print(json.dumps(study(Path(sys.argv[1])), indent=2))
