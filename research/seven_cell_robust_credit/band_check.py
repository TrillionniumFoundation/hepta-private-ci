"""Independently build probe-equivalent cuts, check every action, and bound total loss."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import chain
import json
import math
from pathlib import Path
import sys

from scale_audit import HERE,best_cut,check,choose,source

NAMES = ("original right middle lower_quarter upper_quarter common other same_hour "
         "other_hours price scale rest_scale tail constant refresh").split()
MAX = 999999


def cuts(rows,p,i):
    all_rows = list(chain.from_iterable(rows))
    rest = [t for j,row in enumerate(rows) if j!=i for t in row]
    peers = rows[(i-4)%8]
    same = [t for j,row in enumerate(rows) if j!=i and (i<4)==(j<4) for t in row]
    def cut(v):
        return best_cut(v,p)[1]
    def scaled(v):
        num = p*sum(t[1]+p for t in v)
        den = sum(abs(t[1]-t[2]) for t in v)
        return divmod(num,den)[0]-p if den else MAX
    block = rows[i]
    left = cut(block)
    keep = [x for _,x,y in block if x<=left]
    refresh = [x for _,x,y in block if x>left]
    lo = max(keep,default=-1)
    hi = min(refresh,default=MAX+1)-1
    check(lo==left)
    delta = hi-lo
    raw = [lo,hi,lo+delta//2,lo+delta//4,lo+3*delta//4,cut(all_rows),cut(rest),cut(peers),
           cut(same),p,scaled(all_rows),scaled(rest),MAX if not refresh else lo]
    values = [sorted((guess,lo,hi))[1] for guess in raw]
    values.extend([-1 if sum(abs(x-y) for _,x,y in block)>p*len(block) else MAX,-1])
    for t in values[:-2]:
        check(all((x>lo)==(x>t) for _,x,_ in block))
    return dict(zip(NAMES,values,strict=True))


def diagnostic(rows,p,low,high):
    # Increasing a cut by one distinct x replaces all such refreshes by retained values.
    initial = sum(p if x>low else abs(x-y) for _,x,y in rows)
    delta = defaultdict(int)
    uncertain = n = 0
    for _,x,y in rows:
        if low<x<=high:
            delta[x] += abs(y-x)-p
            uncertain += 1
            n += int(abs(y-x)>p)
    arms = [(initial,low)]
    for x,v in sorted(delta.items()):
        arms.append((arms[-1][0]+v,x))
    check(arms[-1][0]==sum(p if x>high else abs(x-y) for _,x,y in rows))
    return dict(ambiguous=uncertain,worth_reading=n,policies=len(arms),original=initial,
                best=min(arms),worst=max(arms))


def review(archive,folder,city,p,config,runs):
    old = json.loads((HERE/"scale_audit.json").read_bytes())[city]
    (a,b,c),_ = source(archive,city)
    groups = [choose(x,3)+choose(y,5) for x,y in zip(a,b,strict=True)]
    rows = list(chain.from_iterable(groups))
    raw = (json.dumps(rows,separators=(",",":"))+"\n").encode()
    check(config["training"]==sha256(raw).hexdigest() and config["price"]==p)
    model = [cuts(groups,p,j) for j in range(8)]
    check(model==[block["thresholds"] for block in config["slots"]])
    trace = (folder/"online").read_bytes()
    check(trace==(folder/"cold").read_bytes() and sha256(trace).hexdigest()==runs["trace"])
    tape = iter(trace.splitlines())
    metrics = {name:Counter() for name in NAMES}
    ranges = []
    n = 0
    for j,test in enumerate(c):
        s = model[j]
        ranges.append(diagnostic(test,p,s["original"],s["right"]))
        for stamp,x,y in test:
            i,t,v,actions = json.loads(next(tape))
            check((i,t,v)==(j,stamp,x))
            n += 1
            for name,result in zip(NAMES,actions,strict=True):
                read = int(x>s[name])
                check((type(result) is int and result==y) if read else result is None)
                metrics[name].update(hits=int(read==(abs(y-x)>p)),reads=read,loss=p if read else abs(y-x))
    check(next(tape,None) is None and n==runs["n"] and len(NAMES)*n==runs["native"])
    counts = {k:v["reads"] for k,v in metrics.items()}
    check(counts==runs["reads"] and sum(counts.values())*4==runs["bytes"])
    for k,v in (("original","threshold"),("constant","loss"),("refresh","always")):
        check(metrics[k]==old["metrics"][v])
    best = old["metrics"][old["best"][0]]
    def better(row):
        return row["loss"]<best["loss"] and row["hits"]>=best["hits"] and row["reads"]<=best["reads"]
    ambiguous = sum(v["ambiguous"] for v in ranges)
    check(ambiguous==counts["original"]-counts["right"])
    return dict(metrics=metrics,ambiguous=ambiguous,ranges=ranges,
                policies=math.prod(v["policies"] for v in ranges),
                floor=sum(v["best"][0] for v in ranges),ceiling=sum(v["worst"][0] for v in ranges),
                reference=best,improving=[k for k,v in metrics.items() if better(v)])


def run(dc,seoul,folder):
    calls = json.loads((HERE/"band_calls.json").read_bytes())
    params = (HERE/"band_fit.json").read_bytes()
    check(calls["cold"] and sha256(params).hexdigest()==calls["plan"])
    return {k:review(path,folder/k,k,p,json.loads(params)[k],calls["runs"][k])
            for path,k,p in ((dc,"washington",20),(seoul,"seoul",100))}


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
