"""Finite confusability graphs for the permitted query information."""
from itertools import product

V = tuple(range(1, 64))
RULES = ("common", "independent", "none", "isolated")


def conditions(kind):
    one = [(63^(1<<j), 1<<j) for j in range(6)]
    if kind == "isolated":
        return one + [(0, 1<<j) for j in range(6)]
    configs = []
    for s in range(3):
        missing = 3 << (2*s)
        others = [j for j in range(3) if s != j]
        for a, b in product((0, 1), repeat=2):
            if a != b and kind == "common":
                continue
            seen = (1 << (2*others[0]+a)) + (1 << (2*others[1]+b))
            configs.append((seen, missing))
        if kind == "none":
            configs.append((0, missing))
    return one+configs


def graph(kind):
    cases = conditions(kind)
    return {u: {v for v in V if any(not ((u^v)&seen) and bool(u&mask) != bool(v&mask)
                                   for seen, mask in cases)} for u in V}


def partition():
    words = [[] for _ in range(14)]
    for x in V:
        seen = sum(1<<s for s in range(3) if x & (3 << (2*s)))
        words[2*(seen-1)+x.bit_count()%2].append(x)
    return words


def maximal(g):
    # Bron-Kerbosch with a pivot. Enumerate maximal cliques.
    def visit(items, possible, excluded):
        if not possible:
            if not excluded:
                yield tuple(sorted(items))
            return
        pivot = max(possible|excluded, key=lambda x: len(g[x]&possible))
        for x in sorted(possible-g[pivot]):
            yield from visit(items+[x], possible&g[x], excluded&g[x])
            possible.remove(x)
            excluded.add(x)
    return visit([], set(g), set())


def independent(g):
    inv = {u: set(V)-{u}-g[u] for u in V}
    return sorted(maximal(inv))
