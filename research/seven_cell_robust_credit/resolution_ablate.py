"""Diagnose sparse-column scaling. Separately change the features and change the scoring rule."""
import json
import os
from pathlib import Path
import sys

import numpy as np

from panel_run import HERE,PHASES,check,digest,matrix,pin,tasks
from quarter_bare import mapped
from specialization import proposals,spend
from year_clock import outcome
from year_data import LOCK


def oracle(g):
    # Independent sign gates: u in {0,b}, v in {u,max(u,1)} (D>0) or {u,min(u,0)} (D<0).
    _,b,c,d,e = g.transpose(2,0,1).astype(np.int64)
    early = np.maximum(c,0)
    late = np.maximum(e,0)
    zero = late*(d>0)
    one = c+np.where(d<0,late,e)
    best = np.where(b>0,np.maximum(zero,one),zero)
    # Enumerate all four pairs for the entire stream.
    brute = np.zeros_like(c)
    for p in (0,1):
        for q in (0,1):
            u = p*(b>0)
            v = np.where((q-u)*d>0,q,u)
            brute = np.maximum(brute,u*c+v*e)
    check(np.array_equal(best,brute),"clairvoyant menu")
    return dict(free=int((early+late).sum()),gated=int(best.sum()),
                profitable=int((best>0).sum()),none=int((best.max(axis=0)==0).sum()))


def track(payoff,features):
    # Score and admission on B,D always use payoff. Only a,c are permitted to change.
    n = payoff.shape[1]
    hist = np.zeros((n,2,2,2,4),dtype=np.int64)
    cash = np.full((n,1),4096,dtype=np.int64)
    i = np.arange(n)
    count = 0
    for row,signals in zip(payoff.astype(np.int32),features,strict=True):
        _,bv,m,d,e = row.T
        a,b,c = [(z>0).astype(np.int32) for z in (signals[:,0],bv,signals[:,2])]
        plans = proposals(hist,a,b,c)[:,3:4,:]
        pay = spend(cash,plans,b,m,d,e)
        count += int(np.count_nonzero(pay))
        cash += pay
        hist[i,a,b,c,0] += m
        hist[i,a,b,c,2+np.sign(d)] += e
    return dict(net=int((cash-4096).sum()),nonzero=count,exhausted=int((cash<1088).sum())),cash[:,0]


def reprice(x,g,kernel):
    adjusted = g.copy()
    n = diff = calls = 0
    for j,col in enumerate(x.T):
        values = col.tolist()
        nonzero = sorted(u for t in range(1,168) if (u:=abs(values[t]-values[t-1]))>0)
        if len(nonzero)>83 or not nonzero:
            continue
        n += 1
        scale = nonzero[(len(nonzero)-1)//2]
        if scale==1:
            continue
        diff += 1
        for k,t in enumerate(range(168,len(col)-15,17)):
            for q,lag in enumerate((0,2,4,12,14)):
                step = t+lag
                old,now,truth = values[step-1:step+2]
                word = kernel(abs(truth-old),abs(truth-now),scale)
                a,b = divmod(word,2048)
                check((a,b,a-b-64)==outcome(old,now,truth,scale),"HIA price")
                adjusted[k,j,q] = a-b-64
                calls += 1
    return adjusted,dict(zero_changed=n,raised=diff,calls=calls)


def study(repo,kernel):
    groups = {}
    for phase,names in PHASES.items():
        ref = json.loads((HERE/f"panel_{phase}.json").read_bytes())
        for name in names:
            x,_ = matrix(repo,name)
            old = tasks(x)
            prior = ref["groups"][name]
            check(pin(old.tobytes())==prior["tasks"],"fixed tasks")
            g,changes = reprice(x,old,kernel)
            observations = {}
            for label,pay,sig in (("original",old,old),("signals",old,g),("prices",g,old),("both",g,g)):
                result,capital = track(pay,sig)
                if label=="original":
                    check(result["net"]==prior["totals"]["reserve"]["net"],"frozen payoff")
                    before = capital
                elif label=="signals":
                    result.update(wins=int((capital>before).sum()),losses=int((capital<before).sum()),
                                  ties=int((capital==before).sum()))
                observations[label] = result
            groups[name] = dict(scales=changes,trials=prior["trials"],original_oracle=oracle(old),
                    adjusted_oracle=oracle(g),identical_loss=int((g==-64).sum()),gains=int((g>0).sum()),
                    shifted_bits=int(((g>0)!=(old>0)).sum()),updated=pin(g.tobytes()),cases=observations)
    return dict(groups=groups,code={k:digest(HERE/k) for k in
        ("resolution_ablate.py","specialization.py","year_kernel.json","panel_run.py","panel_B.json","panel_C.json")})


if __name__=="__main__":
    fds = []
    try:
        op = mapped(Path(sys.argv[2]),LOCK,"year",fds)["year_credit"]
        print(json.dumps(study(Path(sys.argv[1]),op),sort_keys=True,indent=2))
    finally:
        while fds:
            os.close(fds.pop())
