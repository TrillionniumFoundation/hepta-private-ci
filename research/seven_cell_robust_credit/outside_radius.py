"""Prune Q24 rates with a deterministic, instance-dependent integer bound."""
from collections import Counter
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import random
import sys

from outside_fit import H,Q,K,features,hash_file,Modules,check,inputs,dot,trunc,rounded
from outside_inputs import locked

DEN=1<<32


def interval(rows,seed_loss):
    # Once Lhat(seed) is known, every integer minimizer belongs to this interval.
    n=len(rows)
    a=sum(g*g for g,_ in rows)
    if not a:
        return 0,0  # flat, return the smallest tied rate
    b=sum(g*y for g,y in rows)*DEN
    c=sum(y*y for _,y in rows)*DEN**2
    upper=(seed_loss+n)*DEN**2+isqrt(4*n*seed_loss*DEN**4)
    h=isqrt(b*b+a*(upper-c))
    return max(0,-((h-b)//a)),min(K,(b+h)//a)


def exact(rows,seed,score):
    known=score(seed)
    lo,hi=interval(rows,known)
    flat=not any(g for g,_ in rows)
    check(lo<=seed<=hi or flat,"pruning")
    pairs=[(known if u==seed else score(u),u) for u in range(lo,hi+1)]
    optimum,rate=min(pairs)
    return rate,optimum,known-optimum,len(pairs)+int(not lo<=seed<=hi),sum(v==optimum for v,_ in pairs) if not flat else K+1


def checks():
    rng=random.Random(31670)
    tests=[[(0,3)],[(1,1)],[(-1,1)],[(DEN,0)],[(DEN,4096)],[(DEN*2,1)],
           [(-2*Q*Q,16*Q)]*31,[(2*Q*Q,16*Q)]*31]
    for i in range(120):
        n=(1,2,31,63)[i%4]
        tests.append([(rng.randint(-2*Q*Q,2*Q*Q),rng.randint(-16*Q,16*Q)) for _ in range(n)])
    for idx,row in enumerate(tests):
        def score(u):
            return sum((trunc(u*g,DEN)-y)**2 for g,y in row)
        rate,loss,_,_,ties=exact(row,(idx*307)%4097,score)
        gold=[score(j) for j in range(4097)]
        check((min(gold),gold.index(min(gold)),gold.count(min(gold)))==(loss,rate,ties),"enumeration")
    return len(tests)


def improve(api,tables,grid):
    fixed=[]
    moves=[]
    widths=Counter()
    changed_gate=[]
    alternate={}
    for group,models in tables.items():
        for j in range(len(models)):
            name=group[0]+str(j+1)
            model=models[name]
            history=model["history"]
            params=model["fit"]
            d=params["d"]
            seed=params["rate"]
            phi=[]
            rows=[]
            old=4*Q
            def clip(x):
                return max(-H,min(H,x))
            for i in range(16,47):
                x=clip(history[i])
                z=inputs(x,old)
                phi.append(z)
                rows.append((dot(z,d),clip(history[i+1])-x))
                old=trunc(x+old,2)
            check(old==params["trace"],"predecessor")
            def loss(u):
                return sum((api.read(z,d,u)-target)**2 for z,(_,target) in zip(phi,rows,strict=True))
            u,best,drop,pulses,ties=exact(rows,seed,loss)
            widths[pulses]+=1
            if drop:
                moves.append([len(fixed),seed,u,drop])
            fixed.append([u,ties])
            check(best<=sum(r*r for _,r in rows),"no worse than abstention on A")
            b=0
            for i in range(47,79):
                x=clip(history[i])
                forecast=history[i]+api.read(inputs(x,old),d,u)
                b+=(forecast-history[i+1])**2
                old=trunc(old+x,2)
            check(old==model["old"],"post selection trace")
            if u==seed:
                check(b==model["B"]["routed"],"B unchanged")
            threshold=model["B"][model["base"]]
            adopted=b<threshold and 20*b<=19*threshold
            if adopted!=model["adopt"]:
                changed_gate.append(name)
            alternate[name]=[u,adopted]
    pins=sha256(json.dumps(fixed).encode()).hexdigest()
    check(pins==grid["argmins"] and moves==grid["deviations"],"all exhaustive optima including ties")
    tested=sum(k*v for k,v in widths.items())
    check(api.counts["correction"]==31*tested+32*len(fixed),"no uncharged model invocation")
    return dict(argmins=pins,search=sorted(widths.items()),evaluated=tested,exhaustive=K*len(fixed)+len(fixed),
                probes=dict(api.counts),changed_gate=changed_gate,alternate=alternate,exact=True)


if __name__=="__main__":
    package,credit,extension,directory,grid,dest=map(Path,sys.argv[1:])
    tests=checks()
    api=Modules(package.resolve(),credit.resolve(),extension.resolve())
    try:
        result=improve(api,locked(directory),json.loads(grid.read_bytes()))
        with dest.open("x") as f:
            json.dump(result.pop("alternate"),f,sort_keys=True)
        print(json.dumps(dict(**result,boundary_tests=tests,selection=hash_file(dest),
                              code=hash_file(Path(__file__)),grid=hash_file(grid)),sort_keys=True,indent=2))
    finally:
        api.close()
