"""Only price the simulated outcomes after all prior decisions and receipts have matched."""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

import numpy as np

from . import replay as r

HERE=r.HERE
check=r.check
ALL=r.ORDER+r.EXTRA


def compare(hits,left,right):
    delta=hits[...,left].astype(np.int64)-hits[...,right]
    paired=delta.sum(axis=(1,2))
    n=len(paired)
    wins=int((paired>0).sum())
    losses=int((paired<0).sum())
    numerator=sum(comb(n,i) for i in range(wins,n+1))
    denominator=1<<n
    gain=int(paired.sum())
    return dict(wins=wins,ties=n-wins-losses,losses=losses,sign_numerator=numerator,
                sign_denominator=denominator,passes=numerator*120<=denominator,
                gap=gain/delta.size,additional=gain,per_device=delta.sum(axis=(0,2)).tolist(),
                stage=delta.reshape(n,3,4,128).sum(axis=(0,1,3)).tolist(),
                worst=int(paired.min()),best=int(paired.max()))


def summarize(data):
    n=len(data)
    method=data[...,:11]
    classes=data[...,11]
    sides=data[...,12]
    target=data[...,13]
    choices=data[...,14:]
    check(method.max()<7 and target.max()<=7 and choices.max()<7)
    hits=method==target[...,None]
    offer=choices==target[...,None]
    size=n*3*512
    groups=np.stack([(offer&(classes[...,None]==j)).reshape(n,3,4,128,8).sum(axis=3)
                       for j in range(4)],axis=-2)
    check(groups.shape==(n,3,4,4,8))
    fixed=int(groups.sum(axis=(1,2)).max(axis=-1).sum())
    private=int(groups.sum(axis=2).max(axis=-1).sum())
    timely=int(groups.sum(axis=1).max(axis=-1).sum())
    flexible=int(groups.max(axis=-1).sum())
    check(fixed<=min(private,timely)<=max(private,timely)<=flexible)
    count=hits.sum(axis=(0,1,2))
    check(int(count[4])<=fixed and int(count[5])<=fixed and int(count[6])<=fixed)
    base=dict(fixed_shared=fixed,fixed_private=private,restart_shared=timely,restart_private=flexible)
    baseline=np.array([private,fixed,flexible,timely],np.int64)
    static=int((choices==choices[...,:1]).all(axis=-1).sum())
    multiplicity=1+(np.diff(np.sort(choices.astype(int),axis=-1),axis=-1)>0).sum(axis=-1)
    disagreements=np.bincount(multiplicity.reshape(-1),minlength=8)
    check(disagreements[1]==static and disagreements.sum()==size)
    if n>2:
        check((np.bincount(sides.reshape(-1))==size//4).all())
    secondary={}
    for left,right in ((1,5),(1,6),(1,7),(1,8),(3,1),(3,2),(2,0),(3,4)):
        key=ALL[left]+"_minus_"+ALL[right]
        secondary[key]=compare(hits,left,right)
    return dict(cases=size,hits=count.tolist(),net=(count/size-0.08).tolist(),
                by_device=hits.sum(axis=(0,2)).tolist(),
                by_stage=hits.reshape(n,3,4,128,11).sum(axis=(0,1,3)).tolist(),
                by_endpoint=[hits[sides==j].sum(axis=0).tolist() for j in range(4)],
                regret=(baseline-count[:4]).tolist(),hindsight=base,disagreement=disagreements.tolist(),
                target_outside=int((target==7).sum()),any_path=int(offer.any(axis=-1).sum()),
                primary=dict(local=compare(hits,1,0),frozen=compare(hits,1,4)),secondary=secondary)


def evaluate(dry):
    clock=process_time_ns(),perf_counter_ns()
    source=(HERE/("dry.json" if dry else "actions.json")).read_bytes()
    sealed=json.loads(source)
    check(sealed["campaigns"]==(2 if dry else 128))
    for k,digest in sealed["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==digest)
    seed=bytes(32) if dry else bytes.fromhex((HERE/"seed.txt").read_text())
    if not dry:
        check(any(seed))
    episodes,optimum=r.reapply(seed,sealed)
    elapsed=[process_time_ns()-clock[0],perf_counter_ns()-clock[1]]
    cases={key:summarize(panel) for key,panel in zip(sealed["schedules"],episodes,strict=True)}
    ref=cases["aligned"]
    for row in cases.values():
        check(ref["hits"][4:]==row["hits"][4:] and ref["target_outside"]==row["target_outside"])
        check(ref["disagreement"]==row["disagreement"] and ref["any_path"]==row["any_path"])
    success=all(test["passes"] for report in cases.values() for test in report["primary"].values())
    total=[process_time_ns()-clock[0],perf_counter_ns()-clock[1]]
    return dict(action=sha256(source).hexdigest(),verified=True,campaigns=sealed["campaigns"],
                accepted=None if dry else success,methods=ALL,known=optimum,results=cases),dict(replay=elapsed,total=total)


if __name__=="__main__":
    check(len(sys.argv)==2 or len(sys.argv)==3 and sys.argv[2]=="--dry")
    result,clocks=evaluate(len(sys.argv)==3)
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clocks,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
