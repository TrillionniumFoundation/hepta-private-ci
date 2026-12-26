"""Paired account diagnostics. Explicitly distinguish an inapplicable conditional rate."""
from collections import defaultdict
from fractions import Fraction

import numpy as np

from ..amplitude.signals import check
from ..student_memory.live import summary

COSTS=(0,.1,.5,1)
FIELDS=("complete","covered","wrong_proposal","eligible","effects","refused","refused_completed",
        "confirmations","other_errors")


def account_rows(records):
    stats,_=summary(records)
    by_account=defaultdict(list)
    for uid,status,length,writes,queries,eligible,refused,abstained in records:
        check(status in ("complete","wrong_proposal","wrong_action") and
              (not abstained or status=="wrong_action") and 1<=length<=3)
        by_account[uid].append((status=="complete",not abstained,status=="wrong_proposal",
                               eligible,writes,refused,status=="complete" and refused,queries,
                               status=="wrong_action" and not abstained))
    names=sorted(by_account)
    rows=np.asarray([by_account[key] for key in names],dtype=np.int64).sum(axis=1)
    check(stats["unauthorized"]==0 and stats["attempts"]==len(names)*14)
    for key in set(FIELDS)-{"covered","other_errors"}:
        check(stats[key]==rows[:,FIELDS.index(key)].sum())
    return names,rows


def summarize(rows,denom,draws):
    counts={k:int(v) for k,v in zip(FIELDS,rows.sum(axis=0),strict=True)}
    n=len(rows)*denom
    successes,covered,wrong=rows[:,:3].sum(axis=0).tolist()
    check(np.all(rows[:,1]==rows[:,0]+rows[:,2]+rows[:,-1]))
    check(np.all((rows>=0)&(rows<=denom)))
    abstain=n-covered
    return dict(counts,attempts=n,accounts=len(rows),abstained=abstain,
                completion=successes/n,coverage=covered/n,unauthorized=0,
                conditional_completion=successes/covered if covered else None,
                zero_coverage_draws=int((rows[draws,1].sum(axis=1)==0).sum()),
                net={str(c):(successes-wrong-c*abstain)/n for c in COSTS})


def compare(after,before,denom,draws):
    check(after.shape==before.shape)
    change=(after[:,:3]-before[:,:3])/denom
    x=change[draws].mean(axis=1)
    return {name:dict(delta=float(col.mean()),ci=np.quantile(x[:,j],[.025,.975]).tolist(),
                      gains=int((col>0).sum()),losses=int((col<0).sum()),ties=int((col==0).sum()))
            for j,(name,col) in enumerate(zip(FIELDS[:3],change.T,strict=True))}


def crossover(after,before):
    """The change in utility is (gain - c * extra) / attempts."""
    extra=after["abstained"]-before["abstained"]
    gain=(after["complete"]-before["complete"])-(after["wrong_proposal"]-before["wrong_proposal"])
    check(extra>=0)
    return dict(gain=gain,extra_abstained=extra,
                equal_cost=str(Fraction(gain,extra)) if extra else "all" if not gain else "none")


def evaluate(panel,denom,main):
    n=len(panel[main][0])
    draws=np.random.default_rng(24122542).integers(0,n,size=(4000,n))
    out={}
    for name,(bare,guard) in panel.items():
        a,b=[summarize(row,denom,draws) for row in (bare,guard)]
        out[name]=dict(bare=a,guard=b,guard_minus_bare=compare(guard,bare,denom,draws),
                       crossover=crossover(b,a))
    for key in ("bare","guard"):
        j=int(key=="guard")
        for name,item in out.items():
            item[key]["primary_minus_this"]=compare(panel[main][j],panel[name][j],denom,draws)
    return out
