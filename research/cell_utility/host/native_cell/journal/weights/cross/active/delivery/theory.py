"""Exact prices plus per-leaf model restrictions. No service results needed."""
from collections import Counter
import json
from time import perf_counter_ns as clock

from .model import choose, parse
from .prices import Reuse


def expression(engine, leaves, line):
    counts = Counter()
    worlds = Counter()
    kind_count = Counter()
    width_count = Counter()
    total = Counter()
    for state, path in leaves:
        size = state.bit_count()
        raw, kind, stats, cost = choose(engine.n, engine.candidates(state), path,
                                       engine.targets, audit=True)
        width, _ = parse(raw)
        counts.update({k: int(v) for k, v in stats.items()})
        worlds.update({k: size*int(v) for k, v in stats.items()})
        kind_count[kind] += size
        width_count[width] += size
        total.update(worlds=size, leaves=1, weights=len(raw)*size,
                     full_sum=cost["sum_bytes"]*size, fixed3=74*size,
                     **{k: v for k, v in cost.items() if k != "sum_bytes"})
        total["largest_leaf"] = max(total["largest_leaf"], size)
        total["largest_sum"] = max(total["largest_sum"], cost["sum_bytes"])
    if total["errors"] != line.errors or total["worlds"] != len(engine.hypotheses):
        raise ValueError("unexpected support")
    return dict(leaves=counts, worlds=worlds, selected=kind_count, widths=width_count,
                total=total)


def analyze(n):
    engine = Reuse(n)
    response = {}
    for depth in sorted({7, 6 if n == 5 else 8, len(engine.menu)}):
        start = clock()
        frontier, stats = engine.envelope(depth)
        rows = []
        for h, line in frontier:
            measured, _, leaves = engine.tree(depth, h)
            if measured != line:
                raise ValueError("unexpected boundary price")
            row = dict(start=str(h), **line._asdict())
            if depth == 7 or (n == 6 and depth == 8):
                row["models"] = expression(engine, leaves, line)
            rows.append(row)
        response[depth] = dict(segments=rows, **stats, total_ns=clock()-start)
    return dict(base=len(engine.hypotheses)*len(engine.targets), horizons=response)


if __name__ == "__main__":
    print(json.dumps({n: analyze(n) for n in (5, 6)}, sort_keys=True, separators=(",", ":")))
