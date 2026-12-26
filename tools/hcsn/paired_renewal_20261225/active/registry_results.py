"""Standard library reconstruction from lexical matches and all physically replayed endpoints."""

from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json, sys
from relation_results import check, read, decode


def cover(edges):
    # Exact branching on an uncovered edge. The returned set gives a feasible complement.
    @lru_cache(None)
    def rec(rem):
        if not rem:
            return ()
        i, j = rem[0]
        return min(
            (
                (v,) + rec(tuple(pair for pair in rem if v not in pair))
                for v in sorted({i, j})
            ),
            key=lambda t: (len(t), t),
        )

    return sorted(rec(tuple(sorted(edges))))


def bound(groups, base, targets):
    edges = set()
    collisions = []
    for ids in groups:
        expected = [targets[i // 16] if i % 16 < 3 else base[i] for i in ids]
        if len(set(expected)) > 1:
            collisions.append(dict(indices=ids, labels=expected))
            for i, j in combinations(range(len(ids)), 2):
                if expected[i] != expected[j]:
                    edges.add(tuple(sorted((ids[i] // 16, ids[j] // 16))))
    drop = cover(edges)
    assert all(i in drop or j in drop for i, j in edges)
    return dict(
        contradictions=collisions,
        edges=sorted(edges),
        remove=drop,
        upper=len(targets) - len(drop),
    )


def choices(row, kind, n, i):
    hits = [h for h in row if (h[0] == i // 16 if n == 1 else h[0] < n)]
    priority = [h[0] for h in hits if h[1]]
    if kind == "entity":
        return [h[0] for h in hits if h[2]]
    if kind == "template" or priority:
        return priority
    return [h[0] for h in hits if h[2] and h[3 if kind == "full" else 4]]


def trial(base, rows, y, n, kind):
    limit = len(y) if n == 1 else n
    options = [choices(r, kind, n, i) for i, r in enumerate(rows)]
    conflict = sum(len({y[k] for k in q}) > 1 for q in options)
    info = {}
    for rule in ("abstain", "first", "last"):
        affected = []
        word = []
        candidate = []
        for i, q in enumerate(options):
            if not q or (rule == "abstain" and len({y[k] for k in q}) > 1):
                who = -1
                pred = base[i]
            else:
                who = q[-1 if rule == "last" else 0]
                pred = y[who]
            candidate.append(who)
            word.append(pred)
            if pred != base[i]:
                affected.append(i)
        passed = []
        failed = []
        for i in range(limit):
            raw = 16 * i
            bad = [
                p
                for p in range(raw, raw + 16)
                if word[p] != (y[i] if p % 16 < 3 else base[p])
            ]
            if bad:
                failed += bad
            else:
                passed.append(i)
        info[rule] = dict(
            strict=len(passed),
            passed=passed,
            main=sum(i % 16 == 0 for i in failed),
            para=sum(0 < i % 16 < 3 for i in failed),
            neighbor=sum(3 <= i % 16 < 13 for i in failed),
            same=sum(i % 16 >= 13 for i in failed),
            unregistered=sum(i >= 16 * limit for i in affected),
            off_subject=[i for i in affected if i // 16 != candidate[i]],
            extras=sum(i // 16 != candidate[i] for i in affected if i < 16 * limit),
            mistakes=failed,
        )
    return dict(
        conflict=conflict,
        order_dependent=any(q and y[q[0]] != y[q[-1]] for q in options),
        order_positions=sum(1 for q in options if q and y[q[0]] != y[q[-1]]),
        info=info,
    )


def summarize(base, block, groups):
    rows = block["candidates"]
    y = block["targets"]
    assert len(base) == len(rows) == len(y) * 16
    current = bound(groups, base, y)
    conflict_positions = {j for v in current["contradictions"] for j in v["indices"]}
    report = {}
    for k in ("template", "entity", "full", "half"):
        x = {}
        passed = None
        for n in (1, len(y) // 4, len(y) // 2, len(y)):
            run = trial(base, rows, y, n, k)
            a = run["info"]["abstain"]
            if n == 1:
                passed = set(a["passed"])
            both = sorted(passed - set(a["passed"])) if n == len(y) else []
            x[n] = dict(
                main=n - a["main"] if n != 1 else len(y) - a["main"],
                para=2 * (n if n != 1 else len(y)) - a["para"],
                near_loss=a["neighbor"],
                same_loss=a["same"],
                strict=a["strict"],
                unregistered=a["unregistered"],
                other_enabled=a["extras"],
                order_difference=run["order_dependent"],
                order_positions=run["order_positions"],
                conflict=run["conflict"],
                resolution=[
                    run["info"][p]["strict"] for p in ("abstain", "first", "last")
                ],
            )
            if n == len(y):
                x[n].update(
                    lost=both,
                    gained=sorted(set(a["passed"]) - passed),
                    foreign=a["off_subject"],
                    overlapping_failure=[
                        j for j in a["mistakes"] if j in conflict_positions
                    ],
                    count_lost_with_conflict=sum(
                        any(
                            j in conflict_positions and j // 16 == i
                            for j in a["mistakes"]
                        )
                        for i in both
                    ),
                )
        report[k] = x
    return dict(feasible=current, variants=report)


def original(mode):
    path = Path(f"registry_{mode}.json")
    if mode == "pilot":
        p = read("relation_physical.json")
        return [v for row in p["rows"] for v in row["original"]], {}
    d = read(path)
    check(d["sources"])
    assert d["model"] == mode
    reg = read("relation_ids.json")
    assert [i for g in d["groups"] for i in g["cases"]] == [
        a[0] for a in reg["dev"] + reg["test"]
    ]
    records = [v for g in d["groups"] for v in g["original"]]
    stats = {k: sum(g[k] for g in d["groups"]) for k in ("enabled", "other_actions")}
    stats.update(min_margin=min(g["min_margin"] for g in d["groups"]))
    assert stats["min_margin"] >= 0.25
    if mode == "small":
        assert original("pilot")[0] == records
    return records, stats


def run(modes):
    splits = read("registry_routes.json")
    equal = read("registry_identity.json")
    check(splits["sources"])
    check(equal["sources"])
    candidates = [
        row for s in ("dev", "test") for row in splits["splits"][s]["candidates"]
    ]
    refs = read("relation_fit.json")["modes"]
    for k in ("full", "half"):
        original_gate = [
            bool(choices(r, k, 1, i % (64 * 16) if i < 1024 else i - 1024))
            for i, r in enumerate(candidates)
        ]
        assert original_gate == [
            z
            for line in decode(refs[k]["arms"]["directed_ridge"]["triggers"])
            for z in line
        ]
    result = {}
    for mode in modes:
        base, proof = original(mode)
        data = {}
        for sl, raw in (("dev", base[:1024]), ("test", base[1024:])):
            gr = equal["splits"][sl]["groups"]
            data[sl] = summarize(raw, splits["splits"][sl], gr)
        result[mode] = dict(proof=proof, **data)
    return result


if __name__ == "__main__":
    print(
        json.dumps(run(sys.argv[1:] or ["small", "large"]), indent=1, allow_nan=False)
    )
