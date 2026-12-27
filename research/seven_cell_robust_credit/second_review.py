"""Independent calendar pass, direct sums, action hashes and exact paired billing."""
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import sys

from daycenter import Kernel
from daycenter_review import NAMES, model, recompute, statistics, table
from fremont_daily import check, fingerprint, wire
from fremont_daily_review import visible

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def inspect(file,year,phase,pin,expected):
    raw = file.read_bytes()
    check(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"])
    head,*lines = raw.decode("ascii").splitlines()
    check(head.startswith('"date",') or head.startswith("date,"))
    check(len(lines) == pin["rows"])
    months = "ABC".index(phase)*4
    lo = datetime(year,months+1,1)
    end = datetime(year+(phase=="C"),(months+4)%12+1,1)
    grid = [[] for _ in range((end-lo).days*24)]
    for row in lines:
        t,value = row.replace('"','').split(",")
        date = datetime.strptime(t,"%Y-%m-%dT%H:%M:%S.%f")
        hour = (date-lo).days*24+date.hour
        check(0<=hour<len(grid) and date==lo+timedelta(hours=hour))
        try:
            y = Decimal(value)
            ok = 0<=y<=10**6 and int(y)==y
        except InvalidOperation:
            ok = False
        grid[hour].append(int(y) if ok else None)
    data = [g[0] if len(g)==1 else None for g in grid]
    out, counts, calendar = [], Counter(), set()
    for t in range(168,len(data),24):
        start = lo+timedelta(hours=t)
        batch = []
        for h in range(24):
            x,y = data[t+h-168],data[t+h]
            if None in (x,y):
                continue
            j = h + 24*(start.isoweekday()>5)
            batch.append((h,j,x,y))
            counts[j] += 1
            calendar.add(start.month)
        if batch:
            out.append((start.strftime("%Y-%m-%d"),batch))
    n=sum(counts.values())
    check(expected == dict(bytes=len(raw),sha256=pin["sha256"],pairs=n,days=len(out),
          valid=sum(x is not None for x in data),months=sorted(calendar),groups=[counts[j] for j in range(48)],
          duplicates=sum(len(g) for g in grid if len(g)>1),missing=grid.count([]),invalid=grid.count([None]),
          complete=n>=2000 and len(counts)==48 and len(calendar)==4 and len(out)>=10,
          tasks=fingerprint(visible(out))))
    check(expected["complete"])
    return out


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
    return order


def run(ab,c,native):
    pins = {**read("second_ab.json"),**read("second_c.json")}
    lock, use = read("second_lock.json"),read("second_score.json")
    check(use["lock"]==fingerprint(lock))
    checked = Kernel(native)
    pre_calls = use_calls = 0
    contrasts = {}
    for item in ["street"+str(y) for y in range(2017,2026)] + ["bridge2025"]:
        rec = lock["cases"][item]
        answer = use["cases"][item]
        check(rec["available"] and answer["available"])
        data = []
        for phase, folder, meta in zip("ABC",[ab,ab,c],[rec["a"],rec["b"],answer["c"]],strict=True):
            name = item+phase
            data.append(inspect(folder/(name+".csv"),int(item[-4:]),phase,pins[name],meta))
        a,b,test = data
        pa,pb = model(a),model(a+b)
        before,after = ([statistics(p[j]) for j in range(48)] for p in (pa,pb))
        check(rec["fit"] == fingerprint([before,after]))
        observed = recompute(before,b,table(before),checked,True)
        strategy = table(after)
        pre_calls += 48*6
        for start in ("gap","auto"):
            ext = rec["search"][start]
            replay(ext,b,observed,start,{"E":ext["name"]})
            strategy["E_"+start] = strategy[ext["name"]]
            pre_calls += ext["bill"]["repeated_labels"]
        for tag,w,z in [("transfer",1005,1567),("shared",1415,1415),("keep",0,1567),("free",2069,1567)]:
            strategy[tag] = [w]*24 + [z]*24
        check(strategy == rec["policy"])
        outputs = recompute(after,test,strategy,checked,False)
        use_calls += 48*6 + len(outputs)*answer["c"]["pairs"]
        check({key:value[0] for key,value in outputs.items()} == answer["scores"])
        t,_,actions = outputs["transfer"]
        report = {}
        for name,(base,_,other) in outputs.items():
            swaps = 0
            for (day,one),(d,two) in zip(actions,other,strict=True):
                check(day==d and len(one)==len(two))
                swaps += len(set(one)-set(two))
            check(t["fees"]==base["fees"])
            report[name]=dict(swaps=swaps,loss=t["loss"]-base["loss"],hits=t["hits"]-base["hits"])
        contrasts[item]=report
    check(pre_calls==lock["calls"] and use_calls==use["calls"])
    return dict(contrasts=contrasts,recheck=checked.calls,search=pre_calls,deployment=use_calls)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
