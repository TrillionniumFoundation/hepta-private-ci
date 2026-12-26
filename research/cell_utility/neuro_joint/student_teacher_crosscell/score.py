"""Rebuild all locked actions first. Only then evaluate private simulation choices."""
from collections import Counter
from hashlib import sha256
import json
from math import log,sqrt
from pathlib import Path
import sys

import numpy as np

from . import act

u=act.u
check=u.check
CONTROLS=("gpt/routed","claude/routed","o4/routed","pool","equal")


def compare(hits):
    check(hits.ndim==2 and hits.shape[1]==len(act.METHODS))
    def by(k):
        return hits[:,act.METHODS.index(k)].astype(np.int64)
    def phases(policy):
        return sum(by(f"phase{phase}/{policy}") for phase in range(3))
    candidate=phases("routed")
    result={}
    n=len(hits)
    half=sqrt(2*log(10/0.05)/n)
    for arm in CONTROLS:
        against=3*by(arm) if "/" in arm else phases(arm)
        delta=candidate-against
        check(abs(delta).max()<=3)
        gap=float(delta.sum())/(3*n)
        result[arm]=dict(numerator=int(delta.sum()),denominator=3*n,
                    wins=int((delta>0).sum()),ties=int((delta==0).sum()),losses=int((delta<0).sum()),
                    gap=gap,lower=gap-half)
    return result


def known(repo):
    # Historical simulations contribute only a diagnostic set of observable matrices.
    found=set()
    archive=u.material(repo)
    for cell in archive["gpt"]+archive["claude"]+archive["o4"]:
        for owner,rows in cell:
            if len(rows)==11:
                found.add(rows[-7:,:85].tobytes())
    cases=act.old.b.groups(repo)
    old={np.array(x,np.uint8).tobytes() for mode in u.m.MODES
         for (_,x),_ in act.old.keys_for(cases,mode) if len(x)==7}
    return found,old


def projected(matrix,mass,archives):
    data={}
    counts=Counter()
    for x,row in zip(matrix,mass,strict=True):
        key=x.tobytes()
        if key not in data:
            data[key]=np.zeros(8,np.int64)
        data[key]+=row
        counts[key]+=1
    duplicate=sum(counts[k] for k,total in data.items() if np.count_nonzero(total[:7])>1)
    # In-sample ceiling on expected successes given the projected matrix. Not a deployable head.
    return dict(unique=len(data),multi_target=duplicate,
        projected_ceiling60=sum(int(max(v[:7])) for v in data.values()),
        old_rows=[sum(counts[k] for k in prior) for prior in archives],
        old_distinct=[len(set(data)&prior) for prior in archives])


def price(key,domain,table,archives,judge):
    x,votes=table
    n=len(votes)
    questions,gold,weight,ambiguous=zip(*(judge.reveal(key,domain,j) for j in range(n)),strict=True)
    group=np.array(questions)
    truth=np.array(gold)
    mass=np.array(weight)
    ideal=mass[:,:7].max(axis=1)
    hits=votes==truth[:,None,None]
    expected=mass[np.arange(n)[:,None,None],votes]
    expert=act.METHODS.index("grammar")
    check((expected[:,:,expert]==ideal[:,None]).all())
    check((votes[:,0,expert]==votes[:,1,expert]).all())
    rows=[]
    for k in range(2):
        panel=hits[:,k]
        rows.append(dict(success=panel.sum(axis=0).tolist(),expected60=expected[:,k].sum(axis=0).tolist(),
            per_template=[panel[group==t].sum(axis=0).tolist() for t in range(8)],
            paired=compare(panel),support=projected(x[:,k],mass,archives),
            routing_classes=np.bincount([u.signature(v) for v in x[:,k]],minlength=4).tolist()))
    return dict(requests=n,unreachable=int((truth==7).sum()),ambiguous=sum(ambiguous),
        expected_unreachable60=int(mass[:,7].sum()),grammar_ceiling60=int(ideal.sum()),
        template_counts=np.bincount(group,minlength=8).tolist(),fees_per_account="2/25",
        matrix_changed=int((x[:,0]!=x[:,1]).any(axis=(1,2)).sum()),
        action_changed=(votes[:,0]!=votes[:,1]).sum(axis=0).tolist(),variants=rows)


def run(repo,dry):
    start=u.now()
    seed=act.seed(dry)
    content=(u.HERE/("dry.json" if dry else "actions.json")).read_bytes()
    repeated,table=act.produce(seed,16 if dry else act.gen.N)
    check(repeated==json.loads(content))
    clocks=dict(replay=u.elapsed(start))
    from . import judge
    tick=u.now()
    archives=known(repo)
    clocks["old"]=u.elapsed(tick)
    results={}
    for name in act.gen.SERVICES:
        tick=u.now()
        results[name]=price(seed,name,table[name],archives,judge)
        clocks[name]=u.elapsed(tick)
    all_pass=all(v["lower"]>0 for outcome in results.values() for v in outcome["variants"][0]["paired"].values())
    clocks["total"]=u.elapsed(start)
    return dict(source=sha256(content).hexdigest(),archives=list(map(len,archives)),
        accepted=None if dry else all_pass,methods=act.METHODS,results=results),clocks


if __name__=="__main__":
    check(len(sys.argv) in (3,4) and (len(sys.argv)==3 or sys.argv[3]=="--dry"))
    u.m.p.emit(*run(Path(sys.argv[2]),len(sys.argv)==4),Path(sys.argv[1]))
