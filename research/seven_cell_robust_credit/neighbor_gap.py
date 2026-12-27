"""Test the smallest moves from all saved endpoints before extending a search."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

from archive_gap import ARMS, POP, UNIT
from pair_risk import W, M, PIN, check, mapped, measure, table

HERE = Path(__file__).resolve().parent
REF = "0bf224b50746997e37339f940f8d4a3ee7c4d8fbd721ff8fc09186dceea17a3d"


def run(lib):
    raw = (HERE/"archive_gap.json").read_bytes()
    check(sha256(raw).hexdigest()==REF)
    prior = json.loads((HERE/"catalog_prior.json").read_bytes())["families"]
    rows = json.loads(raw)["families"]
    result = []
    checks = midpoints = 0
    for family,rule in zip(rows,prior,strict=True):
        v,best = table(dict(r=rule["r"],den=rule["q_denominator"],gamma=rule["gamma"]))
        goal = best(POP)
        check(goal==rule["optimum"]==family["prior"])
        w = family["observed"]
        for arm in ARMS:
            record = family["arms"][arm]
            old = record["t"]
            direction = 1 if goal>old else -1
            end = abs(goal-old)
            check(end>0)
            def probe(t):
                nonlocal checks
                lo,hi = zip(*[(x[0]-y[1],x[1]-y[0]) for x,y in zip(v(t),v(old),strict=True)])
                losses,bad = measure(lo,hi)
                p = M*M-(M-losses)**2
                ok = lib["pair_gate"](losses,bad,0)
                check(ok==int(100*p<=M*M))
                checks += 1
                return p,ok,lo,hi
            adj = [probe(old+i) for i in (-1,1)]
            risk,ok,_,_ = probe(goal)
            check(risk==int(record["risk_to_prior"]))
            left,right = 0,end
            while left<right:
                step = lib["risk_mid"](left,right)
                midpoints += 1
                check(step==(left+right+1)//2)
                if probe(old+step*direction)[1]:
                    left = step
                else:
                    right = step-1
            final = old+left*direction
            if left:
                risk,ok,lo,hi = probe(final)
                check(ok and sum(lo)>0)
                obs = [sum(n*z for n,z in zip(w,a,strict=True)) for a in (lo,hi)]
                check(obs[0]>0 or obs[1]<0)
                observed = [obs[0]*UNIT//(32*W),-((-obs[1]*UNIT)//(32*W))]
                gain = [sum(lo)*UNIT//(3*W),-((-sum(hi)*UNIT)//(3*W))]
            else:
                risk = 0
                gain = observed = [0,0]
            if left<end:
                check(not probe(final+direction)[1])
            result.append(dict(seed=family["seed"],arm=arm,at=old,goal=goal,chosen=final,
                               neighbor_loss=[str(a[0]) for a in adj],
                               allowed=[a[1] for a in adj],loss=str(risk),observed=observed,gain=gain))
        v.cache_clear()
    check(len(result)==72)
    return dict(checks=checks,midpoints=midpoints,denom=str(M*M),units="1e-24",rows=result)


if __name__=="__main__":
    fds = []
    try:
        print(json.dumps(run(mapped(Path(sys.argv[1]),PIN,"pairrisk",fds)),sort_keys=True,separators=(",",":")))
    finally:
        for fd in fds:
            os.close(fd)
