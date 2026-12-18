"""Exact minimum prefix budget for reproducing a full positive STRIPS fit."""
from solver import collect, fit, lift


def frontier(logs, exact):
    full = fit(collect(e for seq in logs for e in seq))
    symbols = set()
    rows = []
    for seq in logs:
        stream = []
        for (a, args), before, end in seq:
            facts = lift(before, args)
            symbols.update((a, t) for t in facts)
            stream.append((a, facts, lift(end-before, args), lift(before-end, args)))
        rows.append(stream)
    dp = {frozenset(): ()}
    target = set()
    for seq in rows:
        edges = {frozenset(): 0}
        observed = set()
        for n,(a, facts, add, delete) in enumerate(seq,1):
            observed.add(('action',a))
            if exact:
                observed.update(('up',a,x) for x in add)
                observed.update(('down',a,x) for x in delete)
                observed.update(('absent',a,x) for k,x in symbols if k == a and x not in facts)
            edges.setdefault(frozenset(observed), n)
        target.update(observed)
        nxt = {}
        for known, counts in dp.items():
            for seen, cost in edges.items():
                candidate = counts + (cost,)
                key = known | seen
                if key not in nxt or sum(candidate) < sum(nxt[key]):
                    nxt[key] = candidate
        dp = nxt
    counts = dp[frozenset(target)]
    selected = fit(collect(e for seq,n in zip(logs,counts) for e in seq[:n]))
    assert (selected == full if exact else set(selected) == set(full))
    return sum(counts)
