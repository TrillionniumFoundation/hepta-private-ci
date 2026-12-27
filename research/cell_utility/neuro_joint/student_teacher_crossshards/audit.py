"""Independent set calculations. Read only the frozen fixture and saved reports."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from math import factorial
from pathlib import Path
from struct import unpack
import json
import sys
from time import process_time_ns, perf_counter_ns

import numpy as np

HERE = Path(__file__).parent
OLD = HERE.parent/"student_teacher_crossedits"
F = (1, 2, 4, 8)
DEPLOY = 2808
EPOCHS = 6*DEPLOY


def check(ok):
    if not ok:
        raise ValueError("inconsistent saved outputs")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def keys(ledger):
    table = np.zeros(145, dtype=np.uint8)
    vetoes = set()
    for _, key, veto in ledger:
        table[key] = 1
        if veto:
            vetoes.add(key)
    table[list(vetoes)] = 2
    return table


def predictions(table, requests):
    # Build from the coarsest key. Every deeper nonempty key replaces it.
    codes = table[requests]
    values = codes[:, 0]
    for k in range(1, 6):
        values = np.where(codes[:, k] == 0, values, codes[:, k])
    return values == 1


def differences(x, requests, saved, totals):
    ahead, late = {}, {}
    for degree in F:
        ahead[degree] = [set() for _ in range(3)]
        late[degree] = [set() for _ in range(3)]
        for actor in range(3):
            for i in range(8):
                *row, veto = map(int, x[actor, i])
                block = ahead if i < 4 else late
                block[degree][actor].update(((actor, i%degree), k, veto) for k in row)
    tables = []
    for subset in range(8):
        original = set()
        for s in range(3):
            if subset & (1 << s):
                original |= ahead[8][s] | late[8][s]
        desired = ((saved >> subset) & 1).astype(bool)
        check(np.array_equal(predictions(keys(original), requests), desired))
        remainder = set.union(*late[8])
        for s in range(3):
            if not subset & (1 << s):
                remainder |= ahead[8][s]
        tables.append(keys(remainder))
    impacted = 0
    changes = 0
    for order in permutations(range(3)):
        last = 0
        for s in order:
            now = last | (1 << s)
            count = int(np.count_nonzero(tables[now] != tables[last]))
            changes += count
            impacted += int(count > 0)
            last = now
    for degree in F:
        totals[degree].update(undelivered_keys=changes, undelivered_impact=impacted)
    for subset in range(1, 8):
        # In these three-agent orders there are k! (3-k)! equivalent states.
        weight = factorial(subset.bit_count()) * factorial(3 - subset.bit_count())
        correct = predictions(tables[subset], requests)
        for degree in F:
            total = totals[degree]
            active = set.union(*late[degree])
            touched = set()
            for s in range(3):
                if subset & (1 << s):
                    touched |= {(owner, key) for owner, key, _ in ahead[degree][s]}
                else:
                    active |= ahead[degree][s]
            missing = {item for item in active if item[:2] in touched}
            veto = sum(item[2] for item in missing)
            total["lost_permit"] += weight * (len(missing)-veto)
            total["lost_veto"] += weight * veto
            if not missing:
                continue
            bad = keys(active - missing)
            wrong = predictions(bad, requests)
            total["wrong_keys"] += weight * int(np.count_nonzero(bad != tables[subset]))
            total["wrong_predictions"] += weight * int(np.count_nonzero(wrong != correct))
            total["false_on"] += weight * int(np.count_nonzero(wrong & ~correct))
            total["false_off"] += weight * int(np.count_nonzero(~wrong & correct))


def fixture(path):
    old = json.loads((OLD/"input.json").read_bytes())
    check(path.stat().st_size == old["bytes"] and digest(path) == old["packet"])
    running = {f: Counter() for f in F}
    groups = unique = 0
    with path.open("rb") as stream:
        check(stream.read(4) == b"HED1")
        for _ in range(6):
            n, u, m = unpack("<IIH", stream.read(10))
            check(m == 468 and n >= u)
            stream.seek(4*n, 1)
            for _ in range(m):
                width = stream.read(1)[0]
                cells = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(3, 8, 7)
                check(0 < min(cells[:, :, :6].flat) and np.max(cells[:, :, :6]) <= width)
                request = np.frombuffer(stream.read(6*u), dtype=np.uint8).reshape(u, 6)
                target = np.frombuffer(stream.read(u), dtype=np.uint8)
                differences(cells, request, target, running)
                groups += 1
                unique += u
        check(stream.read(1) == b"" and groups == DEPLOY and unique*8 == 30116736)
    return running, unique


def expected(kind, slots, count, unique):
    record = Counter()
    if kind == "base":
        record.update(applied=2*slots*EPOCHS, request=(8*slots+168)*EPOCHS, distinct=8*unique)
    else:
        record.update(applied=3*slots*EPOCHS, restored=EPOCHS, distinct=6*unique)
        if kind == "split":
            record.update(request=(24*slots+588)*EPOCHS, repeat=3*slots*EPOCHS//2,
                          stale=slots*EPOCHS, reject=slots*EPOCHS//2, partial=3*EPOCHS,
                          partial_queries=18*unique)
            record.update(count)
        else:
            record.update(request=(24*slots+504)*EPOCHS, stale=3*slots*EPOCHS)
    record["response"] = sum(record[k] for k in ("applied", "repeat", "stale", "reject"))
    record["key_checks"] = record["response"] * 145
    return record

def measured(item, slots, traces):
    methods = ("mask", "counts", "tables", "cold")
    units = {3: 1, 6: 2, 12: 4, 24: 8}
    def align(n, a):
        return ((n+a-1)//a)*a
    registry = align(168+2*slots, 4)+4
    check(item["registry"] == registry)
    expected_size = {"cold": align(145, 4) + registry, "tables": align(slots*145, 4) + registry,
                     "counts": align(290, 4) + registry,
                     "mask": align(align(units[slots]*145, 4)+registry, max(4, units[slots]))}
    check(item["sizes"] == expected_size)
    table = {}
    check(len(item["runs"]) == 96)
    for idx, (queue, copies, rep, rev, name, row) in enumerate(item["runs"]):
        check(queue == idx//48 and copies == 16*(idx//24%2) and rep == idx//8%3
              and rev == idx//4%2 and name == methods[(3-idx%4) if rev else idx%4])
        check(row[:3] == [2*EPOCHS*slots, copies*6*EPOCHS, traces[queue, copies]])
        check(min(row[3:]) > 0)
        table.setdefault((queue*2+rev, copies, name), []).append(row[3:])
    winners = []
    for copies in (0, 16):
        record = item["summary"][str(copies)]
        values = {}
        for name in methods:
            values[name] = [[sorted(x[col] for x in table[j, copies, name])[1] for col in (0, 1)]
                            for j in range(4)]
        check(values == record["medians"])
        leaders = set(methods)
        for i in range(4):
            for col in range(2):
                order = sorted((values[k][i][col], k) for k in methods)
                if order[0][0] == order[1][0]:
                    leaders.clear()
                leaders &= {order[0][1]}
        check(sorted(leaders) == record["ahead"])
        winners.append(sorted(leaders))
    return winners


def main(path):
    reports = []
    for file in ("check.json", "cost.json"):
        report = json.loads((HERE/file).read_bytes())
        for name, d in report["source"].items():
            check(digest(HERE/name) == d)
        check(report["reader"] == digest(OLD/"compare.cc") and report["packet"] == digest(path))
        check(report["boundary"] == dict(two_directions=True, receivers=4, version_limit=65535))
        check([(it["f"], it["two"]) for it in report["test"]] ==
              [(f, t) for f in F for t in (0, 1)])
        reports.append(report)
    check(reports[1]["reference"] == digest(OLD/"audit.json"))
    traces = {(q, n): d for q, n, d in json.loads((OLD/"audit.json").read_bytes())["traces"]}
    totals, unique = fixture(path)
    layouts = []
    frames = keys_checked = 0
    for counters, item in zip(*[r["test"] for r in reports], strict=True):
        f, two = item["f"], item["two"]
        slots = 3*min(8, f*(two+1))
        for name in ("base", "split", "early") if two else ("base",):
            ref = expected(name, slots, totals[f], unique)
            check(Counter(counters[name]) == ref)
            frames += ref["response"]
            keys_checked += ref["key_checks"]
        choices = measured(item, slots, traces)
        layouts.append(dict(f=f, two=two, slots=slots, winners=choices,
                            bytes_per_cycle=168+10*slots))
    return dict(unique=unique, counters=totals, layouts=layouts, events=frames, checks=keys_checked,
                inputs={name: digest(HERE/name) for name in ("audit.py", "check.json", "cost.json")})


if __name__ == "__main__":
    check(len(sys.argv) == 3)
    clocks = process_time_ns(), perf_counter_ns()
    result = main(Path(sys.argv[2]))
    times = process_time_ns()-clocks[0], perf_counter_ns()-clocks[1]
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(dict(total=times)), file=file)
    print(json.dumps(result, indent=2, sort_keys=True))
