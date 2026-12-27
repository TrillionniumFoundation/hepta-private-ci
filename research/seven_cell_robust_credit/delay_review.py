"""Independent calendar pass, direct sums, action hashes and exact paired billing."""
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import sys

from datetime import date
from daycenter import Kernel,scalar
from daycenter_review import model, statistics
from delay_source import CASES,SITES,key
from fremont_daily import IMAGE
from fremont_daily import check, fingerprint, wire
from fremont_daily_review import visible

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def inspect(file,year,phase,pin,expected):
    raw = file.read_bytes()
    check(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"])
    head,*lines = raw.decode("ascii").splitlines()
    check(head.replace('"','')=="date,"+SITES[file.name[:9]][1])
    check(len(lines) == pin["rows"])
    months = "ABC".index(phase)*4
    lo = datetime(year,months+1,1)
    end = datetime(year+(phase=="C"),(months+4)%12+1,1)
    grid = [[] for _ in range((end-lo).days*24)]
    mixed=Counter()
    for row in lines:
        t,value = row.replace('"','').split(",")
        date = datetime.strptime(t,"%Y-%m-%dT%H:%M:%S.%f")
        hour = (date-lo).days*24+date.hour
        check(lo<=date<end and 0<=hour<len(grid))
        if date!=lo+timedelta(hours=hour):
            mixed[hour]+=1
        try:
            y = Decimal(value)
            ok = 0<=y<=10**6 and int(y)==y
        except InvalidOperation:
            ok = False
        grid[hour].append(int(y) if ok else None)
    data = [g[0] if len(g)==1 and not mixed[h] else None for h,g in enumerate(grid)]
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
          duplicates=sum(len(g) for g in grid if len(g)>1),missing=grid.count([]),
          invalid=sum(len(g)==1 and data[h] is None for h,g in enumerate(grid)),
          mixed_hours=len(mixed),subhour=sum(mixed.values()),
          complete=n>=2000 and len(counts)==48 and len(calendar)==4 and len(out)>=10,
          tasks=fingerprint(visible(out))))
    return out


def replay(z, b, trained, start):
    n = len(b)
    parts = [slice(i*n//10, (i+1)*n//10) for i in range(10)]
    over = z["trace"]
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
    check(over["external"] == min(order, key=lambda k: sum(scores[k][6:])))
    chosen = over["external"]
    robust = {}
    for k in order:
        gains = [x-y for x,y in zip(scores[chosen],scores[k],strict=True)]
        robust[k] = min(sum(v for j,v in enumerate(gains) if j!=skip) for skip in range(-1,10))
    best = max(order, key=robust.get)
    high = best if robust[best]>0 else chosen
    check(z["result"]==dict(E=NAME[chosen],H=NAME[high],R=NAME[min(order,key=lambda k:sum(scores[k]))],
                            margins={NAME[k]:robust[k] for k in order}))
    return calls


NAMES=("cache","relative","absolute","level","gap","mix")
NAME=dict(zip(NAMES,("auto.28.16","auto","half.14.16","gap","shared.14.4","auto.56.4"),strict=True))
PROFILES=((4097,28,16),(4097,0,0),(2048,14,16),(0,0,0),(1415,14,4),(4097,56,4))


def repeat(native,table,period):
    # Reconstruct every possible lag join using calendar membership. No queues.
    known={(date.fromisoformat(d).toordinal(),g):x for d,rows in period for _,g,x,_ in rows}
    trials={name:[{},[],0] for name in NAMES}
    def score(s,x,w):
        m,d,t,old,_=s
        cost=sum(abs(x-v) for v in old)
        val=scalar(m,d,cost,t,w)
        check(native(m,d,cost,t,w)==val)
        return val & 0xffffffff
    sizes=Counter()
    for day,rows in period:
        end=date.fromisoformat(day).toordinal()
        ranks={n:[] for n in NAMES}
        for h,g,x,_ in rows:
            check(known[end,g]==x)
            hist={}
            for n,(rate,length,w) in zip(NAMES,PROFILES,strict=True):
                points=score(table[g],x,rate)
                if length:
                    if length not in hist:
                        seq=[(known[t-7,g],known[t,g]) for t in range(end-length+1,end+1)
                             if (t-7,g) in known and (t,g) in known]
                        hist[length]=statistics(seq) if seq else None
                        sizes[length]+=bool(seq)
                    current=hist[length]
                    if current:
                        m=current[0]
                        points=(score(current,x,rate)*m+points*w)//(m+w)
                ranks[n].append(points)
        for n in NAMES:
            chosen=sorted(range(len(rows)),key=ranks[n].__getitem__,reverse=True)[:len(rows)//4]
            action,cost,_=trials[n]
            action[day]=[rows[i][0] for i in sorted(chosen)]
            truth=[abs(x-y) for _,_,x,y in rows]
            cost.append(sum(20 if j in chosen else u for j,u in enumerate(truth)))
            trials[n][2]+=sum((j in chosen)==(u>20) for j,u in enumerate(truth))
    return trials,dict(sizes)


def combine(part):
    chunks=[read(f"delay_{part}_{i}.json") for i in range(1,6)]
    group={}
    common={}
    for item in chunks:
        digest=item.pop("digest")
        cases=item.pop("cases")
        check(not set(group).intersection(cases))
        group.update(cases)
        if not common:
            common=item
        check(common==item)
    check(set(group)=={key(s,y,"") for s,y in CASES})
    out=dict(cases=group,**common)
    tag=fingerprint(out)
    check(all(read(f"delay_{part}_{i}.json")["digest"]==tag for i in range(1,6)))
    return out


def run(native,source,target=None):
    before=combine("lock")
    check(before["gepa"]==IMAGE)
    ab=read("delay_ab.json")
    cb=read("delay_c.json") if target else {}
    after=combine("score") if target else None
    if after:
        check(after["lock"]==fingerprint(before))
    first,last=Kernel(native),Kernel(native)
    checks={}
    total=Counter()
    for s,y in CASES:
        n=key(s,y,"")
        plan=before["cases"][n]
        a,b=[inspect(source/(n+p+".csv"),y,p,ab[n+p],plan[p.lower()]) for p in "AB"]
        used=plan["a"]["complete"] and plan["b"]["complete"]
        check(plan["available"]==used)
        row=checks[n]=dict(ab=used)
        if used:
            pre,post=([statistics(t[j]) for j in range(48)] for t in [model(a),model(a+b)])
            check(fingerprint([pre,post])==plan["fit"])
            picks,row["recent_b"]=repeat(first,pre,b)
            check(fingerprint({NAME[k]:picks[k][0] for k in NAMES})==plan["b_moves"])
            check(set(plan["search"])=={"M","L"})
            for label,start in [("M","cache"),("L","relative")]:
                item=plan["search"][label]
                total["blocks"]+=replay(item,b,picks,start)
                total["b_fees"]+=item["bill"]["fees"]
                total["b_queries"]+=item["bill"]["repeated_labels"]
                total["searches"]+=1
        else:
            check(set(plan)=={"a","b","available"})
        if not after:
            continue
        item=after["cases"][n]
        c=inspect(target/(n+"C.csv"),y,"C",cb[n+"C"],item["c"])
        row["test"]=used and item["c"]["complete"]
        check(item["available"]==row["test"])
        if not row["test"]:
            check(set(item)=={"c","available"})
            continue
        picks,row["recent_c"]=repeat(last,post,c)
        scores={}
        for token,(actions,cost,hits) in picks.items():
            scores[NAME[token]]=dict(loss=sum(cost),hits=hits,labels=sum(len(v) for _,v in c),
                                     fees=sum(20*len(v) for v in actions.values()),
                                     actions=fingerprint(list(actions.items())))
        for label,z in plan["search"].items():
            for rule in "ERH":
                scores[rule+"_"+label]=scores[z["result"][rule]]
        check(scores==item["scores"])
        total["c_fees"]+=scores["auto"]["fees"]
        total["c_labels"]+=scores["auto"]["labels"]
        total["test_sets"]+=1
    check(first.calls==before["calls"])
    if after:
        check(last.calls==after["calls"])
    return dict(checks=checks,total=total,b=first.calls,c=last.calls,lock=fingerprint(before),
                outcome=fingerprint(after) if after else None)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
