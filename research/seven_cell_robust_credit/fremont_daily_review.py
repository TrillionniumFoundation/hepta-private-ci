"""Rebuild scores, calls, labels, fees and resource summaries from raw paired inputs."""
import copy
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
from statistics import median
import sys

from fremont_daily import NAMES, STARTS, YEARS, check, direct, fingerprint, wire

HERE = Path(__file__).resolve().parent


def read(file):
    return json.loads((HERE/file).read_bytes())


def calendar(root, year, letter):
    rows = sorted(t for group in direct(root, year, letter)[0] for t in group)
    periods = defaultdict(list)
    for stamp, x, y in rows:
        d, h = stamp.split("T")
        key = 24 * int(date.fromisoformat(d).weekday() >= 5) + int(h)
        periods[d].append((int(h), key, x, y))
    return list(periods.items())


def visible(period):
    return [(d, [t[:3] for t in rows], [t[3] for t in rows]) for d, rows in period]


def model(known):
    series = defaultdict(list)
    for _, rows in known:
        for h, key, x, y in rows:
            series[key].append((x, y))
    check(len(series) == 48)
    return series


def record(series):
    stats = []
    for k in range(48):
        pairs = series[k]
        values = sorted(y for x, y in pairs)
        stats.append([sum(20+x for x, y in pairs), sum(abs(x-y) for x, y in pairs),
                      values, [sum(values[:i]) for i in range(len(values)+1)]])
    return stats


def rate(pairs, x):
    # No binary search, prefix sums or arithmetic reuse from the ranking implementation.
    d = sum(abs(a-b) for a, b in pairs)
    u = sum(a+20 for a, b in pairs)
    m = len(pairs)
    r = sum(abs(b-x) for a, b in pairs)
    z = abs(sum(b-x for a, b in pairs))
    w = (x+20)*d
    return [4096*x, (w<<12)//u, (r<<12)//m, (z<<12)//m, (d<<12)//m,
            ((w*m+r*u)<<11)//(m*u)]


def full(series, period):
    marks = [[rate(series[k], x) for h, k, x, _ in rows] for d, rows in period]
    book = {}
    for i, name in enumerate(NAMES):
        decisions = []
        total = hits = labels = fees = 0
        by_day = []
        for (d, rows), scores in zip(period, marks, strict=True):
            # Ties preserve the earliest hour, including in partial days.
            order = sorted(range(len(rows)), key=lambda j: scores[j][i], reverse=True)
            chosen = set(order[:len(rows)//4])
            decisions.append((d, sorted(rows[j][0] for j in chosen)))
            deltas = [abs(x-y) for h, k, x, y in rows]
            incurred = sum(deltas) + sum(20-deltas[j] for j in chosen)
            by_day.append(incurred)
            total += incurred
            hits += len(rows) - len(chosen.symmetric_difference(j for j, v in enumerate(deltas) if v>20))
            labels += len(rows)
            fees += 20*len(chosen)
        book[name] = (dict(loss=total, hits=hits, fees=fees, labels=labels,
                           actions=fingerprint(decisions)), by_day, decisions)
    return book


def replay(z, b, trained, start, chosen):
    n = len(b)
    parts = [slice(i*n//10, (i+1)*n//10) for i in range(10)]
    over = z["evidence"]
    scores = {k: [sum(trained[k][1][p]) for p in parts] for k in NAMES}
    log = iter(over["trace"])
    calls = labels = fees = 0
    cnt = [0]*10
    def call(k, selected):
        nonlocal calls, labels, fees
        name, indexes, costs = next(log)
        check(name == k and sorted(indexes) == list(selected))
        check(costs == [scores[k][j] for j in indexes])
        for j in indexes:
            calls += 1
            cnt[j] += 1
            for _, rows in b[parts[j]]:
                labels += len(rows)
                fees += 20*(len(rows)//4)
        return sum(costs)
    order = [start]
    tried = {start}
    call(start, range(6,10))
    for parent, new in over["moves"]:
        check(parent in order and new not in tried)
        s = scores[parent][:6]
        direction = (-1 if sum(s[1::2]) > sum(s[::2]) else 1)
        i = NAMES.index(parent)
        while NAMES[i] in tried:
            i = (i + direction) % len(NAMES)
        check(NAMES[i] == new)
        tried.add(new)
        base = call(parent, range(6))
        if call(new, range(6)) < base:
            order.append(new)
            call(new, range(6,10))
    check(tried == set(NAMES) and next(log, None) is None and order == over["accepted"])
    check(over["start"] == start and over["panel"] == {k:scores[k] for k in order})
    check(calls == 60 + 4*len(order))
    check(z["bill"] == dict(calls=calls, repeated_labels=labels, fees=fees,
                            unique_labels=sum(len(r) for _, r in b), per_block=cnt))
    check(over["external"] == chosen["E"] == min(order, key=lambda k: sum(scores[k][6:])))
    check(chosen["H"] == min(order, key=lambda k: sum(scores[k])))
    return order


def timing(lock, outputs, phase, host):
    data = read("daily_"+phase+"_"+host+".json")
    run = lock if phase == "ab" else outputs
    check(data["digest"] == fingerprint(run) and data["phase"] == phase)
    meters = iter(data["meters"])
    all_rows = {s:{r:[] for r in "EH"} for s in STARTS}
    for i in range(4):
        for j, start in enumerate(STARTS):
            order = "EH" if (i+j)%2 == 0 else "HE"
            for rule in order:
                rec = next(meters)
                check([rec[k] for k in ("trial","order","rule","start")] == [i,order,rule,start])
                if phase == "ab":
                    years = copy.deepcopy(lock["runs"][start])
                    for y in years:
                        years[y]["choice"] = lock["choices"][start][rule][y]
                    doc = dict(gepa=lock["image"], years=years, rule=rule, start=start)
                else:
                    doc = outputs[start][rule]
                check(fingerprint(doc) == rec["digest"] and len(wire(doc)) == rec["output_bytes"])
                values = [rec["user_us"]+rec["system_us"],rec["wall_ns"],rec["rss_kib"]]
                check(all(type(v) is int and v > 0 for v in values))
                all_rows[start][rule].append(values)
    check(next(meters, None) is None)
    result = {}
    for start, item in all_rows.items():
        values = {r:list(map(median, zip(*item[r], strict=True))) for r in "EH"}
        values["matches"] = [h*20 <= e*21 for e,h in zip(values["E"],values["H"],strict=True)]
        result[start] = values
    return result


def inspect(root):
    lock, outputs = read("daily_lock.json"), read("daily_c.json")
    fixed, pairs = {}, {s:{} for s in STARTS}
    for year in YEARS:
        y = str(year)
        a, b, c = (calendar(root, year, p) for p in "ABC")
        p, q = model(a), model(a+b)
        trained, used = full(p,b), full(q,c)
        fixed[y] = {n:used[n][0] for n in NAMES}
        for start in STARTS:
            z = lock["runs"][start][y]
            check(z["fit"] == fingerprint([record(p),record(q)]))
            check(z["ab"] == dict(A=sum(len(r) for _,r in a),B=sum(len(r) for _,r in b),
                                  A_hash=fingerprint(visible(a)),B_hash=fingerprint(visible(b))))
            chosen = {r:lock["choices"][start][r][y] for r in "EH"}
            order = replay(z,b,trained,start,chosen)
            for rule, n in chosen.items():
                check(outputs[start][rule][y] == dict(choice=n,C_hash=fingerprint(visible(c)),**used[n][0]))
            e,h = (used[chosen[r]] for r in "EH")
            changes = sum(len(set(t[1]) ^ set(u[1])) for t,u in zip(e[2],h[2],strict=True))
            check(changes or e[0] == h[0])
            best = min(used[n][0]["loss"] for n in order)
            low = min(v[0]["loss"] for v in used.values())
            pairs[start][y] = dict(changes=changes, loss=h[0]["loss"]-e[0]["loss"],
                                  hits=h[0]["hits"]-e[0]["hits"],
                                  admitted_best=best, any_best=low, room=best<e[0]["loss"])
    times = {h:{p:timing(lock,outputs,p,h) for p in ("ab","c")} for h in ("rog","pocket4")}
    return dict(timing=times, fixed=fixed, paired=pairs)


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(inspect(Path(sys.argv[1]))))
