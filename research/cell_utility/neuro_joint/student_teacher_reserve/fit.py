"""Optimize 2,141 early-stop thresholds alongside every prior mask. No new sample inputs."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import mass
from ..student_teacher_masks import envelope as old
from ..student_teacher_masks import verify as proof

HERE,check,t=mass.HERE,mass.check,mass.t
G,S=old.G,old.PREC
LAYERS=("cut32","early")
FILES=("PLAN.md","mass.py","mass.json","direct.cc","direct.py","audit.json","fit.py","test_fit.py",
       "../student_teacher_masks/envelope.py","../student_teacher_masks/verify.py",
       "../student_teacher_masks/prior.json","../student_teacher_masks/prior_audit.json",
       "../student_teacher_masks/history.json","../student_teacher_pilot/price.json",
       "../student_teacher_invariance/transfer.json","../student_teacher_renewal/results.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def name(i):
    return "M"+str(i) if i<256 else "T"+str(i-256-3*mass.K)


def digest(lines):
    return sha256(json.dumps(lines,separators=(",",":")).encode()).hexdigest()


def schedule(curves,cases,law,price):
    prior,flows=old.payment(cases,law,price)
    startup=price.deployment(255)+2*price.wire/price.periods
    bill=old.ceil(startup*G*S)
    for row,case,(lo,hi) in zip(prior,cases,flows,strict=True):
        data=curves[case.first+"_to_"+case.second][min(case.cut,mass.N)]
        side=int(lo<0)
        row.extend(lo*entry[side]-bill for entry in data)
        check(len(row)==256+mass.HISTORY and row[256]==-bill and lo<=hi)
    return prior,flows


def candidate(lines,domain):
    have=[(old.threshold(lines[j]),j) for j in domain]
    passed=[(Q(x),j) for x,j in have if x is not None and x!="all"]
    if any(x=="all" for x,j in have):
        return ["all",name(min(j for x,j in have if x=="all"))]
    if not passed:
        return None
    x,j=min(passed)
    return [str(x),name(j)]


def intervals(cases,values,flows,price,wide,anchor):
    flags=[s.good(wide) for s in cases]
    lines=old.coefficients(values,flags)
    check([list(z) for z in lines[:256]]==anchor["lines"])
    fixed,oracle,pairs=old.bounds(cases,flags,flows,price)
    ranks=old.hull(lines)
    board=proof.verify(ranks,lines,values,flags)
    witnesses={}
    active=set(ranks["between"])|{j for _,j in ranks["points"]}
    for j in active:
        witnesses[name(j)]=lines[j]
    locations=[[a,name(b)] for a,b in ranks["points"]]
    ownership=list(map(name,ranks["between"]))
    upper={}
    for pct in old.PROBES:
        p=Q(pct,100)
        k=old.best(lines,p)
        m=old.best(lines[:256],p)
        z=256+old.best(lines[256:],p)
        status=old.evaluate(lines[k],p)
        base=old.evaluate(lines[m],p)
        candidate_score=old.evaluate(lines[z],p)
        check(status==max(base,candidate_score) and base>=0)
        top=max(0,old.evaluate(oracle,p)-fixed)
        shared=max(0,min(old.evaluate(line,p) for line in pairs)-fixed)
        check(status<=min(top,shared))
        prior=anchor["examples"][str(pct)]
        check(m==prior["mask"] and old.lower_price(base)==prior["worst"])
        upper[pct]=dict(policy=name(k),worst=old.lower_price(status),
                        mask=name(m),base=old.lower_price(base),threshold=name(z),
                        threshold_score=old.lower_price(candidate_score),
                        oracle=old.upper_price(top),shared=old.upper_price(shared))
    return dict(lines=digest(lines),survey=upper,segments=ownership,knots=locations,winning=witnesses,
                masks=candidate(lines,range(256)),thresholds=candidate(lines,range(256,len(lines))),
                first=candidate(lines,range(len(lines))),paired=board)


def run(path):
    start=t.start()
    files=identity()
    active=old.prior.b.read("reserve","audit")
    check(active["source"]==files["mass.json"] and active["terminal"]==mass.HISTORY*52)
    record=old.prior.b.read("reserve","mass")
    prob=mass.pieces(path.read_bytes(),record)
    cases=old.scenarios(old.prior.b.read("masks","history"))
    law,conf,fresh=old.sources("prior")
    check(fresh is None and conf=="19/20")
    fees=old.prior.b.read("pilot","price")
    previous=old.prior.b.read("masks","prior")
    check(previous["files"]==old.identity() and previous["scenarios"]==[case.key() for case in cases])
    check(old.prior.b.read("masks","prior_audit")["source"]==files["../student_teacher_masks/prior.json"])
    check(previous["independent"] is None and previous["proof"]=={k:str(x) for k,x in law.items()})
    clock=dict(setup=t.elapsed(start),prices={})
    output={}
    for key,(b,c,k) in old.PRICES.items():
        before=t.start()
        price=old.Price(Q(b,10**6),Q(c,100),k,Q(fees["tree"]),Q(fees["extra_choice"]))
        rows,flows=schedule(prob,cases,law,price)
        controls=previous["results"][key]
        output[key]={label:intervals(cases,rows,flows,price,bool(i),controls[label])
                     for i,label in enumerate(LAYERS)}
        del rows
        clock["prices"][key]=t.elapsed(before)
        print(key,clock["prices"][key],file=sys.stderr,flush=True)
    check(identity()==files)
    clock["total"]=t.elapsed(start)
    return dict(files=files,confidence=conf,summary_grid=S,coefficient_grid=S*G*64,
                expected=520*len(old.PRICES)*(256+mass.HISTORY),results=output),clock


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
