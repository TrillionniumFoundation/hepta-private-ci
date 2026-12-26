"""Only this local child has the mock data. Test references are opened after all commitments."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from .fixture import Fixtures
from .model import (ARMS, QUERIES, MENU, MISSING, DONE, NTEST, PERMUTATIONS,
                    PRICE, reads, points)


def total(ys, zs):
    h = f = u = 0
    for y, z in zip(ys, zs, strict=True):
        a, b, c = points(y, z)
        h, f, u = h+a, f+b, u+c
    return dict(hits=h, sum_f=f, utility=u)


def limits(ys, groups):
    """Post hoc information ceilings, independently enumerating every prediction."""
    table = defaultdict(Counter)
    for key, y in zip(groups, ys, strict=True):
        table[key][y] += 1
    h = u = mixed = pairs = 0
    for cell in table.values():
        h += max(cell.values())
        u += max(sum(n*points(y, z)[2] for y, n in cell.items()) for z in MENU)
        mixed += int(len(cell) > 1)
        pairs += sum(i*j for a, i in cell.items() for b, j in cell.items() if a < b)
    return dict(groups=len(table), ambiguous=mixed, conflicting_pairs=pairs, hits=h, utility=u)


def paired(ys, zs, xs):
    both = left = right = neither = 0
    for y, z, x in zip(ys, zs, xs, strict=True):
        both += int(z == y == x)
        left += int(z == y and x != y)
        right += int(z != y and x == y)
        neither += int(z != y and x != y)
    return dict(both=both, gained=left, lost=right, neither=neither)


def assess(ys, keys, estimates, controls):
    totals, pairs, ceilings = {}, {}, {}
    for arm in ARMS:
        ceilings[arm] = limits(ys, keys[arm])
        totals[arm] = {}
        pairs[arm] = {}
        for i, mode in enumerate(("utility", "mode")):
            current = [p[i] for p in estimates[arm]]
            baseline = [p[i] for p in estimates["none"]]
            totals[arm][mode] = total(ys, current)
            pairs[arm][mode] = paired(ys, current, baseline)
    raw = [total(ys, stream) for stream in zip(*controls, strict=True)]
    permutation = {}
    for k in ("hits", "sum_f", "utility"):
        values = sorted(z[k] for z in raw)
        permutation[k] = dict(minimum=values[0], maximum=values[-1], total=sum(values),
                              p025=values[24], p975=values[974],
                              ge_primary=sum(x >= totals["C"]["utility"][k] for x in values))
    require(len(raw) == PERMUTATIONS and len(ys) == NTEST, "frozen controls")
    require(ceilings["none"]["hits"] == 22 and ceilings["none"]["utility"] == 313302
            and PRICE == 3332, "independent recheck ceiling")
    return dict(totals=totals, limits=ceilings, paired=pairs, permutation=permutation)


def run(repo, split, receive, send):
    t = wall()
    data = Fixtures(repo, split)
    stamp = wall()
    tests = split == "test"
    keys, estimates = defaultdict(list), defaultdict(list)
    controls = []
    calls = Counter()
    cost = Counter()
    decisions = {}
    for task in data.items:
        start = wall()
        r, site = data.sample(task)
        cost["init_ns"] += wall()-start
        send(bytes((r,)))
        results = {}
        for arm in (ARMS if tests else ("UD",)):
            site.start()
            query = QUERIES[receive(1)[0]]
            if arm == "C":
                require(query in QUERIES[:4] and query == decisions.setdefault(r, query),
                        "one frozen reading per reason")
            else:
                require(query == ("U" if arm == "deny" else arm), "registered branch")
            expected = list(reads(query)) if arm != "deny" else []
            observed, n = (MISSING if arm == "deny" else 0), 0
            while True:
                op, = receive(1)
                if op == DONE:
                    break
                require(expected and op == expected.pop(0), "consented sequential read")
                n += 1
                t0 = wall()
                try:
                    code = site.observe(op, query)
                except (ValueError, KeyError):
                    code = MISSING
                cost["read_ns"] += wall()-t0
                if code == MISSING:
                    observed = MISSING
                    expected.clear()
                else:
                    observed |= code
                send(bytes([code]))
            entered, denied = receive(2)
            require(not expected and n == entered and denied == int(arm == "deny"), "both sides agree")
            calls[arm] += n
            site.unchanged()
            if tests:
                pair = receive(2)
                require(all(z in MENU for z in pair), "registered menu")
                keys[arm].append((r, observed))
                estimates[arm].append(pair)
                results[arm] = pair
                if arm == "C":
                    control = receive(PERMUTATIONS)
                    require(all(z in MENU for z in control), "permutation predictions")
                    controls.append(control)
                    require(results[query] == pair, "same prediction as fixed arm with same read")
                if arm == "deny":
                    require(results[arm] == results["none"], "refusal is offline reason baseline only")
                send(b"K")
            else:
                # Public supervision only after this approved observation.
                send(bytes([data.label(task)]))
    t1 = wall()
    report = dict(calls=dict(calls), unchanged=len(data.items)*(len(ARMS) if tests else 1))
    if tests:
        # No evaluation label has been extracted before this point.
        report.update(assess([data.label(t) for t in data.items], keys, estimates, controls))
    cost.update(load_ns=stamp-t, audit_ns=wall()-t1)
    return dict(report=report, timing=cost)


def main(repo, split):
    def receive(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "ordered local payload")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "local response")
        sys.stdout.buffer.flush()
    output = run(repo, split, receive, send)
    send(json.dumps(output, sort_keys=True, separators=(",", ":")).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
