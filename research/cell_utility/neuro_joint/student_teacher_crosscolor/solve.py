"""Exact witnesses. No trajectory, query or score influences the coloring."""
from pathlib import Path
from hashlib import sha256
from time import process_time_ns, perf_counter_ns
from itertools import combinations
import sys
import json

from .graph import RULES, V, graph, maximal, partition, conditions

ROOT = Path(__file__).parent


def require(v):
    if not v:
        raise ArithmeticError("invalid palette")


def colors(g, clique):
    # DSATUR backtracking, initially assigning distinct colors to the clique.
    selected = dict(zip(clique, range(len(clique)), strict=True))
    choices = set(range(len(clique)))
    attempts = 0

    def visit():
        nonlocal attempts
        if len(selected) == len(V):
            return True
        remaining = set(V)-set(selected)
        free = {x: choices-{selected[v] for v in g[x] if v in selected} for x in remaining}
        x = min(remaining, key=lambda k: (len(free[k]), -len(g[k]&remaining), k))
        for y in sorted(free[x]):
            selected[x] = y
            attempts += 1
            if visit():
                return True
            del selected[x]
        return False

    require(visit())
    return [[v for v in V if selected[v] == c] for c in sorted(choices)], attempts


def prove(name, g, words, witness):
    require(sorted(item for group in words for item in group) == list(V))
    require(len(witness) == len(words))
    for a, b in combinations(witness, 2):
        require(a in g[b])
    for visible, absent in conditions(name):
        for group in words:
            output = {}
            for v in group:
                value = bool(v & absent)
                require(output.setdefault(v & visible, value) == value)
    return dict(code=words, clique=witness, conditions=len(conditions(name)),
                edges=sum(map(len, g.values()))//2, width=(len(words)-1).bit_length())


def main():
    start = process_time_ns(), perf_counter_ns()
    g = graph("independent")
    common = graph("common")
    # Every clique of the weaker graph is also a lower bound on the stronger one.
    witness = max(maximal(common), key=len)
    table, tries = colors(g, witness)
    seven = graph("none")
    larger = max(maximal(seven), key=len)
    isolated = graph("isolated")
    data = {
        "common": prove("common", common, table, witness),
        "independent": prove("independent", g, table, witness),
        "none": prove("none", seven, partition(), larger),
        "isolated": prove("isolated", isolated, [[x] for x in V], V)
    }
    require(tuple(data) == RULES)
    files = {k: sha256((ROOT/k).read_bytes()).hexdigest() for k in ("PLAN.md", "graph.py", "solve.py")}
    return dict(results=data, files=files, attempts=tries), dict(
        total=[process_time_ns()-start[0], perf_counter_ns()-start[1]])


if __name__ == "__main__":
    require(len(sys.argv) == 2)
    result, costs = main()
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(costs), file=stream)
    print(json.dumps(result, sort_keys=True, indent=2))
