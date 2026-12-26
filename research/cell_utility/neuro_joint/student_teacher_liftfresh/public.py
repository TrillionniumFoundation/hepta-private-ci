"""Pre-sample, finite-law verification at the original price, without any seed file."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from . import generator as y
from prefix import encoded,root

l,a,check,HERE=y.l,y.a,y.check,y.HERE
g=y.g


def build(repo):
    model,heads,env=a.t.build(repo)
    check(json.loads(encoded(model))==json.loads((a.HERE/"lock.json").read_bytes()))
    frozen=json.loads((a.HERE/"actions.json").read_bytes())
    check(a.identity()==frozen["files"])
    names=a.strategy(heads)
    check(list(names)==frozen["candidates"] and len(names)==l.OLD)
    policies,law=l.certify()
    return heads,env,(*names,*l.MODES),policies,law


def pack(out,n):
    check(out.profile in (0,1) and out.limit==out.profile*n)
    check(out.used==tuple(range(len(out.used))) and len(out.used)<=out.limit)
    check(set(out.selected)<=set(out.used) and tuple(sorted(set(out.selected)))==out.selected)
    return (out.profile<<6)|(len(out.used)<<4)|sum(1<<j for j in out.selected)


def unpack(b,n):
    selected=tuple(x for x in range(n) if b&(1<<x))
    used=tuple(range((b>>4)&3))
    out=a.Outcome(selected,used,b>>6,n*(b>>6))
    check(pack(out,n)==b)
    return out


def finite(methods,heads,tables,n,projected):
    verb,hints,scope,rows=projected
    codes=[]
    for arm in methods:
        reads=[]
        def take(j):
            check(j==len(reads)<n)
            reads.append(j)
            return rows[j]
        if arm in l.MODES:
            selected=l.play(arm,tables[arm,n],verb,hints,scope,take)
        else:
            selected=a.predict(arm,heads,verb,hints,n,take)
        active=int(arm!="skip")
        decision=a.Outcome(selected,tuple(reads),active,n*active)
        codes.append(pack(decision,n))
    return bytes(codes)


def integral(methods,heads,tables,law):
    cache={}
    schedule=[]
    summary={}
    for n in a.BUDGET:
        totals={k:Counter() for k in methods}
        wins=losses=0
        for w in l.worlds():
            query=w.projection()
            if (n,query) not in cache:
                cache[n,query]=finite(methods,heads,tables,n,query)
            codes=cache[n,query]
            schedule.append(codes.hex())
            hits={}
            for method,c in zip(methods,codes,strict=True):
                out=unpack(c,n)
                ok=int(out.selected==w.target())
                hits[method]=ok
                totals[method].update(dict(exact=ok,details=len(out.used),profiles=out.profile))
            wins+=int(hits["anchor_4"]>hits["air_4"])
            losses+=int(hits["anchor_4"]<hits["air_4"])
        for method,t in totals.items():
            units=50*t["exact"]-t["profiles"]-t["details"]
            t["net"]=str(Q(units,50*l.TOTAL))
            tag=method if method in l.MODES else "prefix"
            cap=law[f"{tag}/{n}/1"]
            check(Q(t["net"])<=Q(cap["net"]))
            if method in l.MODES:
                check(t["net"]==cap["net"] and t["exact"]==cap["hits"])
        summary[n]=dict(measures=totals,prior=dict(wins=wins,losses=losses,
                ties=l.TOTAL-wins-losses,delta=str(Q(wins-losses,l.TOTAL))))
    return cache,dict(law=law,worlds=l.TOTAL,integral=summary,distinct=len(cache),
                      digest=root(schedule),methods=methods)


def main(repo):
    start=a.tick()
    heads,_,methods,tables,law=build(repo)
    timing=dict(restore=a.elapsed(start))
    stamp=a.tick()
    _,report=integral(methods,heads,tables,law)
    timing["integrate"]=a.elapsed(stamp)
    timing["total"]=a.elapsed(start)
    return report,timing


def emit(report,timing,path):
    with path.open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    emit(*main(Path(sys.argv[2])),Path(sys.argv[1]))
