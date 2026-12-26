"""Exhaust all real B thresholds, decompose missed credit, and bound what validation can recover."""
from collections import defaultdict
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
from signed_panel import rows,digest,reference,check,HERE
from signed_full import LOCK


def score(rows):
    return dict(net=sum(x for x,q in rows),reads=sum(q for x,q in rows),size=len(rows))


def total(cases):
    return score([(x,q) for (b,x,q,g,m) in cases])


def sweep(cases,signal):
    groups=defaultdict(list)
    for row in cases:
        groups[signal(row)].append(row)
    running=avg=best=reads=keep=0
    boundary=None
    for mark in sorted(groups,reverse=True):
        amount=total(groups[mark])
        running+=amount["net"]
        reads+=amount["reads"]
        if running>best:
            boundary=mark
            best=running
            keep=reads
        if amount["net"]>0:
            avg+=amount["net"]
    check(running==total(cases)["net"],"nested")
    return dict(bands=len(groups),best_net=best,lowest_included=str(boundary),orders=keep,
                best_unconstrained_per_value=avg)


def results(cases):
    active=[u for u in cases if u[0]>0]
    silent=[u for u in cases if u[0]<=0]
    gain=total(silent)
    fixed=total(active)
    check(gain["net"]+fixed["net"]==total(cases)["net"],"identity")
    difference=sum(max(0,x) for b,x,q,g,m in silent)
    missed=sum(min(0,x) for b,x,q,g,m in silent)
    check(difference+missed==gain["net"],"selection")
    return dict(on=fixed,rejected=gain,missed=difference,prevented=-missed,
                remove_gate=total(cases),always=sum(u[3] for u in cases),
                gain_per_extra_read=str(Q(gain["net"],gain["reads"])) if gain["reads"] else None,
                best_per_case=sum(max(0,u[1]) for u in cases))


def run(repo):
    check(digest(HERE/"signed_panel.json")==LOCK,"lock")
    panel=json.loads((HERE/"signed_panel.json").read_bytes())
    trace=sha256()
    cases=[]
    for i,(history,future) in enumerate(zip(rows(repo,"Train"),rows(repo,"Test"),strict=True),1):
        _,o,v,g,c=reference(history[-16:]+future)
        trace.update(struct.pack("<I16B16h",i,*o,*v))
        base=sum(g[8:])
        proposal=sum(cj*gj for cj,gj in zip(c,g[8:],strict=True))
        reads=sum(c)
        mask=sum(t<<j for j,t in enumerate(c[:4]))
        check(reads==2*sum(o[4:8]) and (sum(v[8:])==proposal if sum(v[4:8])>0 else sum(v[8:])==0),
              "proposed path")
        cases.append((sum(v[4:8]),proposal,reads,base,mask))
    check(trace.hexdigest()==panel['all_trace'],"same episodes")
    summary=results(cases)
    check(summary["on"]["net"]==panel["full"]["C_net"],"on")
    check(summary["remove_gate"]["net"]==panel["full"]["C_without_B"],"ungated")
    reads=[results([u for u in cases if u[2]==num]) for num in range(0,9,2)]
    separate={str(j):sweep([v for v in cases if v[4]==j],lambda u:u[0]) for j in range(16)}
    per=sum(r["best_net"] for r in separate.values())
    return dict(all=summary,posthoc=True,quartets=reads,by_mask=separate,by_mask_ceiling=per,
                groups=[results(cases[i:i+3000]) for i in range(0,len(cases),3000)],
                global_gate=sweep(cases,lambda u:u[0]),average_gate=sweep(cases,lambda u:Q(2*u[0],u[2] or 1)),
                source=digest(Path(__file__)),evidence=LOCK)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
