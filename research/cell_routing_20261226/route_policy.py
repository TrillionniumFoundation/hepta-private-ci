"""Use only the request and the old training dictionary to choose a representation."""
from math import factorial
import json
from pathlib import Path
import sys

from open_decoder import BASE,body,require
from open_tasks import examples,extract,features
from transfer_inputs import data,digest,pack

METHODS = ("raw_23","q_plain_bp")
WIDTH = 64


def support(text,terms):
    raw = extract(text)
    return 100*len(raw&terms)//len(raw) if raw else 0


def vocab():
    terms,_ = features(list(examples()))
    require(len(terms)==245,"dictionary")
    return set(terms)


def worth(y,p,remote):
    w = 24//factorial(y.bit_count())
    good = w*(p==y)
    calls = w*p.bit_count()
    charge = w*remote
    return [100*good-calls-5*charge,good,calls,charge,int(p==y),p.bit_count(),remote]


def blend(x,y,sign=1):
    return [a+sign*b for a,b in zip(x,y,strict=True)]


def sum_rows(rows):
    return list(map(sum,zip(*rows,strict=True)))


def choose(h,t):
    require(type(h) is int and 0<=h<=100 and type(t) is int and 0<=t<=101,"score")
    return int(h<t)


def route(supports,a,b,t):
    return [remote if choose(h,t) else local
            for h,local,remote in zip(supports,a,b,strict=True)]


def sweep(rows,a,b):
    terms = vocab()
    h = [support(s,terms) for k,s,g in rows]
    targets = [pack(v) for k,s,v in rows]
    require(len(rows)==len(a)==len(b)==512 and all(type(t) is int and 0<=t<16 for t in a+b),"suite")
    stats = [[0]*7 for i in range(8)]
    delta = [[] for v in range(101)]
    for i,y in enumerate(targets):
        first = worth(y,a[i],0)
        stats[i//WIDTH] = blend(stats[i//WIDTH],first)
        delta[h[i]].append((i//WIDTH,blend(worth(y,b[i],1),first,-1)))
    table = []
    for t in range(102):
        if t:
            for j,d in delta[t-1]:
                stats[j] = blend(stats[j],d)
        plan = route(h,a,b,t)
        rebuilt = [sum_rows([worth(targets[i],plan[i],int(h[i]<t)) for i in range(j,j+WIDTH)])
                   for j in range(0,512,WIDTH)]
        require(rebuilt==stats,"integer prefix proof")
        total = sum_rows(stats)
        table.append(dict(threshold=t,overall=total,worst=min(v[0] for v in stats),actions=digest(plan)))
    return table,h


def select(table):
    require(len(table)==102 and all(i==v["threshold"] for i,v in enumerate(table)),"all thresholds")
    out = {}
    for name,metric in (("priced",lambda r:r["overall"][0]),
                        ("accuracy",lambda r:r["overall"][1]),("robust",lambda r:r["worst"])):
        v = max(table,key=lambda r:(metric(r),-r["overall"][-1],-r["threshold"]))
        out[name] = v["threshold"]
    return {**out,"half":50,"lexical":0,"semantic":101}


def calibrate(plans):
    proof = json.loads((BASE/"transfer_tools.json").read_bytes())
    require(set(plans)==set(METHODS) or digest(plans)==proof["plan"],"calibration plans")
    a,b = [plans[m] for m in METHODS]
    for m,p in zip(METHODS,(a,b),strict=True):
        require(digest(p)==proof["results"][m]["plan"],"reader")
    rows = data()[64:]
    table,h = sweep(rows,a,b)
    chosen = select(table)
    return dict(source=proof["plan"],methods=METHODS,support=digest(h),thresholds=chosen,
                rows={k:table[i] for k,i in chosen.items()},all=digest(table))


if __name__=="__main__":
    print(body(calibrate(json.loads(Path(sys.argv[1]).read_bytes()))).decode())
