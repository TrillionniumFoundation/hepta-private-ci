"""Prospective static scores, prequential replay, and five exact subtree comparators."""
from fractions import Fraction as F
import math
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import Q
from bikes_native import pin
from niche_native import Engine,P
from niche_stream import ARMS,State,children,evidence,freeze,marginal,parts,rational,warm


def nats(p):
    return math.log(p.denominator)-math.log(p.numerator)


def alternatives(words,h):
    def stop(i):
        return marginal(*parts(words[i]))
    def options(i):
        a,b = children(i)
        return [stop(i),stop(a)*stop(b)]
    x,y = children(h)
    return [stop(h)/2]+[a*b/8 for a in options(x) for b in options(y)]


def compare(old,new,h):
    a,b = alternatives(old,h),alternatives(new,h)
    check(sum(a)==evidence(old,h) and sum(b)==evidence(new,h),"tree expansion")
    ratio = [v/u for u,v in zip(a,b,strict=True)]
    best = max(range(5),key=ratio.__getitem__)
    prior = a[best]/sum(a)
    achieved = sum(b)/sum(a)
    check(achieved>=prior*ratio[best] and achieved<=ratio[best],"posterior penalty")
    return dict(hour=h,choice=best,best_nats=nats(ratio[best]),exact_nats=nats(achieved),
                excess_nats=nats(achieved/ratio[best]),penalty=nats(prior))


def stats(values,y):
    bins = [[F(0),0] for _ in range(10)]
    loss = F()
    logs = []
    for x,t in zip(values,y,strict=True):
        check(0<=x<=1,"probability")
        loss += (x-t)**2
        bucket = bins[min(9,int(10*x))]
        bucket[0] += x
        bucket[1] += t
        logs.append(nats(x if t else 1-x) if 0<x<1 else (0.0 if x==t else math.inf))
    n = len(values)
    return dict(brier=float(loss/n),ece=float(sum(abs(a-b) for a,b in bins)/n),
                nats=math.fsum(logs) if all(map(math.isfinite,logs)) else "infinite",
                mean=float(sum(values)/n))


def panel(streams,y):
    columns = {k:[F(v[j],P) for v,_ in streams] for j,k in enumerate(ARMS)}
    columns["exact"] = [F(*t) for _,t in streams]
    return {k:stats(x,y) for k,x in columns.items()}


def assess(lock,y,trend,niche,leaf):
    check(len(y)==len(trend)==350 and set(y)<={0,1},"task")
    check(all(digest((HERE/f).read_bytes())==v for f,v in lock["source"].items()),"source")
    check(list(ARMS)==lock["arms"],"columns")
    static = panel(lock["streams"],y)
    static["trend"] = stats([F(x,Q) for x in trend],y)
    # Exact comparisons rescaled to Q24, independent of displayed precision.
    sq = {name:sum((v[j]*(Q//P)-t*Q)**2 for (v,_),t in zip(lock["streams"],y,strict=True))
          for j,name in enumerate(ARMS)}
    sq["trend"] = sum((x-t*Q)**2 for x,t in zip(trend,y,strict=True))
    margins = {k:v-sq["mixture"] for k,v in sq.items() if k!="mixture"}
    check(len(margins)==6,"comparators")
    state = State(Engine(niche,leaf))
    initial = lock["training"]
    state.words = initial["words"][:]
    state.prob = initial["posterior"][:]
    state.shadow = [list(parts(w)) for w in state.words]
    state.evidence = [evidence(state.words,h) for h in range(24)]
    before = state.snapshot()
    online = []
    for (h,j,k),t in zip(lock["paths"],y,strict=True):
        path = (h,j,k)
        answer = state.forecast(path)
        online.append([answer[0],rational(answer[1])])
        state.settle(path,answer,t)
    end = state.snapshot()
    check(online[0]==lock["streams"][0],"same start")
    series = panel(online,y)
    logproof = [compare(before["words"],end["words"],i) for i in range(24)]
    totals = {k:math.fsum(v[k] for v in logproof) for k in
              ("exact_nats","best_nats","excess_nats","penalty")}
    check(abs(totals["exact_nats"]-series["exact"]["nats"])<1.e-10,"evidence ratio")
    totals["quantized_excess"] = series["mixture"]["nats"]-totals["best_nats"]
    return dict(freeze=pin(lock),labels=pin(y),trend=pin(trend),static=static,
                primary_margins_q48=margins,passed=all(v>0 for v in margins.values()),
                online=series,online_stream=pin(online),terminal=end,proof=logproof,totals=totals)


if __name__=="__main__":
    lock = read(HERE/"niche_freeze.json")
    check(pin(lock)==sys.argv[3],"locked predictions")
    result = read(HERE/"bikes_results.json")
    control = read(HERE/"bikes_transfer.json")
    check(pin(control)==result["freeze"] and control["inputs"]==lock["inputs"],"same rows")
    report = assess(lock,result["outcomes"],control["controls"]["scores"]["trend"],*sys.argv[1:3])
    sys.stdout.buffer.write(encode(report))
