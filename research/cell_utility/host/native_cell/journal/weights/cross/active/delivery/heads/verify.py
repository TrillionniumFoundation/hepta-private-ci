"""Secondary price proof for the non-tight lower bound. No SDK or service records."""
from functools import lru_cache
from time import perf_counter_ns
import json

from ..prices import Reuse


def indices(bits):
    while bits:
        last = bits.bit_length()-1
        yield last
        bits ^= 1 << last


def total(a, b, reads, questions):
    return (a[0]+b[0]+reads, a[1]+b[1], a[2]+b[2]+questions)


def verify():
    start = perf_counter_ns()
    triples = [m for m in range(64) if m.bit_count() == 3]
    # The previous unconstrained majority engine supplies only a lower bound.
    engine = Reuse(6)
    offers = list(range(64))
    panels = [(m, pattern) for m in triples for pattern in range(16)]
    truth = [sum(((pattern >> (m & x).bit_count()) & 1) << x for x in offers)
             for m, pattern in panels]
    env = [sum((b ^ int((m & x).bit_count() in toggles)) << x for x in offers)
           for m in triples for b in (0, 1) for toggles in ((1, 2, 3), (1,), (1, 3))]
    targets = sum(1 << x for x in offers if x.bit_count() in (3, 4, 5))
    distance = [tuple(((p ^ e) & targets).bit_count() for p in truth) for e in env]
    legal = [(sum(((e >> x) & 1) << j for j, e in enumerate(env)),
              sum(((p >> x) & 1) << j for j, p in enumerate(truth)))
             for x in offers if x.bit_count() in (0, 1, 2, 6)]
    if [m for m, _ in legal] != [engine.yes[q] for q in engine.menu]:
        raise ValueError("environment mismatch")

    @lru_cache(maxsize=40000)
    def bound(state, depth):
        p = engine.cost(engine.canonical(state), depth, (1, 1))
        return (p.errors+p.reads, p.errors, p.demos)

    @lru_cache(maxsize=4000)
    def penalties(state):
        by_price = {}
        rows = [distance[i] for i in indices(state)]
        for i, column in enumerate(zip(*rows)):
            value = sum(column)
            by_price[value] = by_price.get(value, 0) | (1 << i)
        return sorted(by_price.items())

    @lru_cache(maxsize=None)
    def exact(state, allowed, depth):
        # A single surviving state has at least its own table remaining.
        if state.bit_count() == 1:
            return (0, 0, 0)
        stop = next(price for price, masks in penalties(state) if allowed & masks)
        best = (stop, stop, 0)
        if not depth or stop == 0:
            return best
        size = state.bit_count()
        queries = []
        for replies, heads in legal:
            yes = state & replies
            no = state ^ yes
            if not yes or not no:
                continue
            charge = size+yes.bit_count()
            cost = total(bound(yes, depth-1), bound(no, depth-1), charge, size)
            if cost < best:
                queries.append((cost, heads, yes, no, charge))
        for minimum, heads, yes, no, charge in sorted(queries):
            if minimum >= best:
                break
            a = exact(yes, allowed & heads, depth-1)
            if total(a, bound(no, depth-1), charge, size) >= best:
                continue
            b = exact(no, allowed & ~heads, depth-1)
            best = min(best, total(a, b, charge, size))
        return best

    value = exact((1 << len(env))-1, (1 << len(truth))-1, 7)
    return dict(price=value[0], errors=value[1], demos=value[2],
                visited=exact.cache_info().currsize, elapsed_ns=perf_counter_ns()-start)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
