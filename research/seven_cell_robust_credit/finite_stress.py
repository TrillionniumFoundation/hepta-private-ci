"""Independent CPU check of cost information. No cloud request or data I/O."""
from hashlib import sha256
import json

import numpy as np

from finite import require, stop

SAMPLES = 4096
SEED = 731958


def pools(n):
    for name, k, win, loss in (
            ("balanced",n//2,17,-17), ("loss",15*n//16-1,1,-15), ("edge",9*n//16,17,-17),
            ("saving",n,1,-15), ("rare",15*n//16,1,-15)):
        yield name, np.array([win]*k+[loss]*(n-k),dtype="i1")


def routes(x, mode):
    # Compute all prefix statistics. Exact stopping decisions supersede any
    # crossing in the unreachable suffix. The scalar check uses big integers.
    n = x.shape[1]
    after = np.arange(n-1,-1,-1)
    r = after+1
    offset = 0
    width = 17
    y = x.astype(np.int64)
    if mode.startswith("cost"):
        width = 1
        costs = np.where(y%16==1,1,-1)
        offset = -((-costs.sum(1,keepdims=True))//16)
        y = (y-costs)//16
    total = np.cumsum(y,1)+offset
    c = np.minimum(width*r,y-total)
    den = width*r+c
    payoff = np.zeros_like(y,dtype=float)
    np.divide(y*r-c,den,out=payoff,where=den>0)
    wealth = sum(np.cumprod(1+payoff*(j/4),axis=1) for j in (1,2,3,4))
    plus = total>width*after
    minus = total<=-width*after
    for level in (20,92160):
        flags = plus if mode.endswith("exact") else (plus | (wealth>=4*level)) & ~minus
        idx = np.argmax(flags|minus,axis=1)
        accepted = flags[np.arange(len(x)),idx]
        yield level, (idx+1)*np.where(accepted,1,-1)


def main():
    checked = 0
    result = {}
    for n in (64,256):
        for j,(case,population) in enumerate(pools(n)):
            rng = np.random.default_rng([SEED,n,j])
            rows = rng.permuted(np.tile(population,(SAMPLES,1)),axis=1)
            key = f"{n}_{case}"
            report = {"order":sha256(rows.tobytes()).hexdigest(),"total":int(population.sum())}
            for mode in ("exact","finite","cost_exact","cost"):
                for level,t in routes(rows,mode):
                    if mode.endswith("exact") and level!=20:
                        continue
                    for values,actual in zip(rows[:64].tolist(),t[:64].tolist(),strict=True):
                        require(actual==stop(values,level,mode),f"exact check {key} {mode} {level}")
                        checked += 1
                    if report["total"]>0:
                        require((t>0).all(),"missed positive")
                    if mode.endswith("exact"):
                        require(((t>0)==(population.sum()>0)).all(),"determinism")
                    report[f"{mode}/{level}"] = [[k,int(np.sum((t>0)&(t<=k))),int(np.minimum(k,abs(t)).sum())]
                                                  for k in (n//4,n//2,n)]
            result[key]=report
    return dict(backend="CPU-numpy",seed=SEED,per_pool=SAMPLES,checked=checked,rows=result)


if __name__=="__main__":
    print(json.dumps(main(),indent=2,sort_keys=True))
