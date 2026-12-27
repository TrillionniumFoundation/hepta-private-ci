"""Rebuild B and C with brute force distances and validate both native deployment records."""
from daycenter import Kernel, SLOPES, scalar
from daycenter_choose import START as STARTS
from fremont_daily_review import calendar, model, visible
NAMES = tuple(SLOPES)

import copy
import json
from pathlib import Path
from statistics import median
import sys

from fremont_daily import YEARS, check, fingerprint, wire

HERE = Path(__file__).resolve().parent


def read(file):
    return json.loads((HERE/file).read_bytes())


def statistics(pairs):
    m = len(pairs)
    d = sum(abs(x-y) for x,y in pairs)
    t = sum(abs(x-y) for x,_ in pairs for _,y in pairs)
    y = sorted(y for x,y in pairs)
    return [m,d,t,y,[sum(y[:i]) for i in range(m+1)]]


def table(stats):
    return {name:[scalar(m,d,0,t,w)>>32 for m,d,t,*_ in stats] for name,w in SLOPES.items()}


def recompute(stats, period, menu, native, training):
    totals = {k:[] for k in menu}
    moves = {k:[] for k in menu}
    hits = dict.fromkeys(menu,0)
    n = fees = 0
    for date, rows in period:
        n += len(rows)
        fees += 20*(len(rows)//4)
        distances = [sum(abs(x-v) for v in stats[g][3]) for h,g,x,_ in rows]
        losses = [abs(x-y) for h,g,x,y in rows]
        for k,weights in menu.items():
            scores = []
            for (_,g,_,_),s in zip(rows,distances,strict=True):
                m,d,t = stats[g][:3]
                w = weights[g]
                raw = SLOPES[k] if training else w
                expect = scalar(m,d,s,t,raw)
                got = native(m,d,s,t,raw)
                check(expect == got and expect>>32 == w)
                scores.append(expect & 0xffffffff)
            keep = sorted(range(len(rows)),key=lambda i:scores[i],reverse=True)[:len(rows)//4]
            moves[k].append([date,sorted(rows[i][0] for i in keep)])
            truth = {i for i,v in enumerate(losses) if v>20}
            hits[k] += len(rows) - len(truth ^ set(keep))
            totals[k].append(sum(losses)+20*len(keep)-sum(losses[i] for i in keep))
    return {k:(dict(loss=sum(totals[k]),hits=hits[k],fees=fees,labels=n,
                    actions=fingerprint(moves[k])),totals[k],moves[k]) for k in menu}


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
    for i in range(10):
        check(chosen["H"][i] == min(order,key=lambda k:sum(v for j,v in enumerate(scores[k]) if j!=i)))
    return order


def timing(lock, outputs, phase, host):
    data = read("daycenter_"+phase+"_"+host+".json")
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
                    doc = dict(native=lock["native"][start], image=lock["image"], years=years, rule=rule, start=start)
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


def inspect(root, native):
    lock, outputs = read("daycenter_lock.json"), read("daycenter_c.json")
    prior = read("daily_check.json")
    fixed, paired = {}, {s:{} for s in STARTS}
    k = Kernel(native)
    training = dict.fromkeys(STARTS,0)
    use = 0
    for year in YEARS:
        y = str(year)
        a,b,c = (calendar(root,year,p) for p in "ABC")
        pa,pb = model(a),model(a+b)
        before,after = ([statistics(p[j]) for j in range(48)] for p in (pa,pb))
        slopes = table(after)
        fit = dict(A=fingerprint(visible(a)),B=fingerprint(visible(b)),fit=fingerprint([before,after]))
        evaluated = recompute(before,b,table(before),k,True)
        menu = dict(slopes)
        for start in STARTS:
            record = lock["runs"][start][y]
            check(record["input"] == fit)
            chosen = {}
            for rule in "EH":
                policy = lock["choices"][start][rule][y]
                names = policy["names"]
                check(len(names) == (1 if rule=="E" else 10))
                chosen[rule] = names[0] if rule=="E" else names
                votes = [slopes[n] for n in names]
                weights = [sum(w)//len(votes) for w in zip(*votes,strict=True)]
                check(weights == policy["weights"])
                menu[start+rule] = weights
            replay(record,b,evaluated,start,chosen)
            training[start] += 48*len(NAMES) + record["bill"]["repeated_labels"]
        used = recompute(after,c,menu,k,False)
        fixed[y] = {n:used[n][0] for n in NAMES}
        check(fixed[y]["gap"] == prior["fixed"][y]["gap"])
        use += 48*len(NAMES) + used["gap"][0]["labels"]
        for start in STARTS:
            for rule in "EH":
                check(used[start+rule][0] == outputs[start][rule]["years"][y])
            e,h = [used[start+r] for r in "EH"]
            changed = sum(len(set(p[1]) ^ set(q[1])) for p,q in zip(e[2],h[2],strict=True))
            check(changed or e[0] == h[0])
            order = lock["runs"][start][y]["evidence"]["accepted"]
            best = min(used[n][0]["loss"] for n in order)
            paired[start][y] = dict(loss=h[0]["loss"]-e[0]["loss"], hits=h[0]["hits"]-e[0]["hits"],
                                    changes=changed, admitted_best=best,
                                    any_best=min(used[n][0]["loss"] for n in NAMES),
                                    gap_delta=h[0]["loss"]-used["gap"][0]["loss"])
    check(lock["native"] == training)
    check({row["native"] for g in outputs.values() for row in g.values()} == {use})
    times = {h:{p:timing(lock,outputs,p,h) for p in ("ab","c")} for h in ("rog","pocket4")}
    return dict(training=training, use=use, recheck=k.calls, fixed=fixed, paired=paired, timing=times)


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(inspect(Path(sys.argv[1]),Path(sys.argv[2]))))
