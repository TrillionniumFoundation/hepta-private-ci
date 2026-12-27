"""Lift checked source histories to the finite joint state and count effective differences."""
from collections import Counter
from hashlib import sha256
from itertools import product, permutations
from math import prod
from pathlib import Path
import json
import sys
from time import process_time_ns, perf_counter_ns

from .logic import NAMES, CASES, CODES, RESERVED, check, race, position

ROOT = Path(__file__).parent
K = len(CASES)
ALL = K**3
ORDERS = tuple(permutations(range(3)))


def now():
    return process_time_ns(), perf_counter_ns()


def elapsed(t):
    return [b-a for a, b in zip(t, now(), strict=True)]


def digest(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def bound():
    # Emit different data sets for any two different occupancy/version vectors.
    # A zero represents a possible cache miss with no live bytes held.
    results = {}
    for versions in (7, 8):
        space = list(product(range(versions+1), repeat=2))
        difference = 0
        collisions = 0
        for j, x in enumerate(space):
            for y in space[:j]:
                current = [max(a, b, 1) for a, b in zip(x, y, strict=True)]
                a = [i for i in range(2) if x[i] != current[i]]
                b = [i for i in range(2) if y[i] != current[i]]
                check(a != b)
                difference += 1
                collisions += int([position(k) if k else 0 for k in x] ==
                                  [position(k) if k else 0 for k in y])
        results[versions] = dict(pairs=difference, slots=len(space), distinct_codes=3*len(space),
                                 cyclic_collisions=collisions)
    check(results[7]["cyclic_collisions"] == 0 < results[8]["cyclic_collisions"])
    check(results[7]["distinct_codes"] <= len(CODES) < results[8]["distinct_codes"])
    return dict(room=len(CODES), reserved=len(RESERVED), tests=results)


def patterns(rows):
    counts = [Counter(x[0] for x in block) for block in rows]
    results = Counter()
    for triple in product(*(d.items() for d in counts)):
        (a, b, c), n = zip(*triple, strict=True)
        amount = prod(n)
        complete = a[0] and b[0] and c[0]
        active = sum(x[1][0] for x in (a, b, c))
        votes = sum(x[1][1] for x in (a, b, c))
        target = sum(x[2][0] for x in (a, b, c))
        vetoes = sum(x[2][1] for x in (a, b, c))
        actual = bool(active and not votes)
        goal = bool(target and not vetoes)
        if complete:
            check((active, votes) == (target, vetoes))
            results["ready"] += amount
            results["yes"] += int(goal)*amount
        else:
            results["stopped"] += amount
            results["changed_counts"] += int((active, votes) != (target, vetoes))*amount
            results["would_enable"] += int(actual and not goal)*amount
            results["would_suppress"] += int(goal and not actual)*amount
        results["target"] += int(goal)*amount
    check(results["ready"] + results["stopped"] == ALL)
    return dict(classes=list(map(len, counts)), combined=results)


def money(records):
    return [sum(x[0] for x in row[1:]) for row in records]


def distribution(rows):
    pool = Counter({0: 1})
    for row in rows:
        current = Counter(row)
        projected = Counter()
        for x, a in pool.items():
            for y, b in current.items():
                projected[x+y] += a*b
        pool = projected
    check(sum(pool.values()) == ALL)
    charge = sum(x*y for x, y in pool.items())
    return dict(total=charge, low=min(pool), high=max(pool),
                fewer=sum(y for x, y in pool.items() if x < 0),
                same=pool[0], more=sum(y for x, y in pool.items() if x > 0),
                support=len(pool), digest=digest(pool))


def summary(records):
    result = {}
    for method, rows in records.items():
        fee = [money(block) for block in rows]
        bills = distribution(fee)
        parts = []
        for i in (1, 2):
            parts.append([sum(z[i][col] for block in rows for z in block)*K*K for col in range(4)])
        check(bills["total"] == parts[0][0]+parts[1][0])
        result[method] = dict(both=bills, first=parts[0], retry=parts[1])
        if method != "hint":
            compare = [[h-v for h, v in zip(money(r), f, strict=True)]
                       for r, f in zip(records["hint"], fee, strict=True)]
            result[method]["hint_minus_method"] = distribution(compare)
    return result


def execute():
    top = now()
    times = {}
    data = {}
    common = None
    simulated = 0
    # A coprime pair of strides covers every local condition at every source.
    selected = [(i, (37*i+11)%K, (73*i+7)%K) for i in range(K)]
    check(all(len({x[j] for x in selected}) == K for j in range(3)))
    for reboot in (False, True):
        t = now()
        table = {}
        for mode in NAMES:
            records = []
            for s in range(3):
                records.append([race(mode, {s: c}, [s], reboot, True)[s] for c in CASES])
            table[mode] = records
        key = "cold" if reboot else "warm"
        times[key] = dict(local=elapsed(t))
        t = now()
        for mode, records in table.items():
            status = [[z[0] for z in block] for block in records]
            if common is None:
                common = status
            check(status == common)
            for mix in selected:
                group = [CASES[j] for j in mix]
                needed = {s: records[s][mix[s]] for s in range(3)}
                for order in ORDERS:
                    check(race(mode, group, order, reboot) == needed)
                    simulated += 1
        times[key]["direct"] = elapsed(t)
        t = now()
        data[key] = dict(summary=summary(table), local={k: digest(v) for k, v in table.items()})
        times[key]["aggregate"] = elapsed(t)
    files = {k: sha256((ROOT/k).read_bytes()).hexdigest() for k in
             ("PLAN.md", "logic.py", "solve.py", "test_logic.py")}
    for src in ("student_teacher_crosssync/state.py", "student_teacher_crossvacancy/node.py"):
        files[src] = sha256((ROOT.parent/src).read_bytes()).hexdigest()
    output = dict(codes=bound(), assignments=ALL, direct=simulated, marginal=K*3*2*len(NAMES),
                  occupancy=patterns(table["hint"]), results=data, files=files,
                  columns=["wire", "reports", "explicit_get", "discarded_bytes"])
    times["total"] = elapsed(top)
    return output, times


if __name__ == "__main__":
    check(len(sys.argv) == 2)
    report, costs = execute()
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(costs, sort_keys=True, indent=2), file=stream)
    print(json.dumps(report, sort_keys=True, indent=2))
