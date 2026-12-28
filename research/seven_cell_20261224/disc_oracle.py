"""Independent scalar checks of policies, controls, choices and proposal probabilities."""
from collections import Counter
from fractions import Fraction
from itertools import combinations,product
from pathlib import Path
import sys

import numpy as np

from disc_data import NAMES,check,h,js,panel
from disc_rule import CHOICES,Update,paths,index
from disc_score import random_law


def round_to(x,prior):
    lo=int(x)
    return min((lo,lo+1),key=lambda k:(abs(x-k),abs(k-prior)))


def simple(task):
    a=task.a.tolist()
    b=task.b.tolist()
    top=task.top.tolist()
    gap=task.margin.tolist()
    far=task.far.tolist()
    Q=4194304
    half=2097152
    def value(dec):
        return sum(int(k)*(16*s-1) for k,s in zip(dec[:64],b,strict=True))
    none=[False]*160
    every=[True]*160
    constant=max((none,every),key=value)
    threshold=max(([z<=k for z in top[96:]] for k in range(8)),key=value)
    result=[ds[64:] for ds in (none,every,constant,threshold)]
    kept=[]
    priors=(half,round_to(Fraction(sum(x+1 for x in a)*half,len(a)),half))
    for mask in range(8):
        def field(i):
            return tuple(v[i] for k,v in enumerate((top,gap,far)) if (mask>>k)&1)
        keys=[field(j) for j in range(256)]
        groups=Counter(keys[:96])
        mass=Counter()
        for key,t in zip(keys[:96],a,strict=True):
            mass[key]+=half*(1+t)
        for rate,prior in product((0,1,2,4,8,16,32,64),priors):
            votes={}
            for k in set(keys):
                n=groups[k]
                target=Fraction(mass[k]+rate*prior,n+rate) if n else prior
                votes[k]=round_to(target,prior)*32>17*Q
            action=[votes[k] for k in keys[96:]]
            accept=value(action)>value(constant)
            result.append((action if accept else constant)[64:])
            kept.append(accept)
    return np.array(result),np.array(kept)


def flat(index0,scores,ops):
    m,level,prior=CHOICES[index0-4]
    edits=(16*(m^1)+2*level+prior,16*(m^2)+2*level+prior,16*(m^4)+2*level+prior,
           16*m+2*max(level-1,0)+prior,16*m+2*min(level+1,7)+prior,16*m+2*level+1-prior)
    return max((index0,*(4+edits[j] for j in ops)),key=lambda j:scores[j])


def all_ties():
    # For a nonboundary parent all six edits are distinct. Exhaust every
    # negative / equal / positive pattern, then every distinct ordering.
    from itertools import permutations
    parent=(3,4,1)
    i=index(parent)
    direct=(i-16,i-32,i+64,i-2,i+2,i-1)
    grids=list(combinations(range(6),3))
    trace=[]
    for batch in (product((-1,0,1),repeat=6),permutations(range(1,7))):
        for outcome in batch:
            scores=[0]*132
            for j,v in zip(direct,outcome,strict=True):
                scores[j]=v
            actual=[flat(i,scores,ops) for ops in grids]
            check(Counter(actual)==random_law(parent,scores),"tie weights")
            trace.append(actual)
    return dict(rankings=len(trace),choices=20*len(trace),trace=h(js(trace)))


def run(libs,dev=None,target=None):
    api=Update(libs)
    rng=np.random.default_rng(7634)
    class Draw:
        pass
    tested=0
    for _ in range(16):
        t=Draw()
        t.a=rng.integers(-1,2,96)
        t.b=rng.integers(-1,2,64)
        t.top=rng.integers(1,8,256)
        t.margin=rng.integers(0,8,256)
        t.far=rng.integers(0,2,256).astype(bool)
        for j,k in zip(paths(api,t),simple(t),strict=True):
            check(np.array_equal(j,k),"synthetic decisions")
        tested+=1
    fits={}
    for name in NAMES if target else (NAMES[:3] if dev else ()):
        folder=dev if name in NAMES[:3] else target
        tasks=panel(folder,name)[3]
        for pair in tasks:
            for t in pair:
                for x,y in zip(paths(api,t),simple(t),strict=True):
                    check(np.array_equal(x,y),"public decision")
        fits[name]=len(tasks)*2
    return dict(synthetic=tested,public=fits,actions=(sum(fits.values())+tested)*132*96,
                proposals=all_ties(),native=api.report())


if __name__=="__main__":
    sys.stdout.buffer.write(js(run(*map(Path,sys.argv[1:]))))
