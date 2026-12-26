"""A coordinate set must meet each nonnegative strict combination of forced comparisons."""
from fractions import Fraction
from functools import lru_cache
from math import lcm
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from ..student_teacher_headvisible import linear as x

m,b,check=x.m,x.b,x.check
HERE=Path(__file__).parent
N=m.WIDTH


def task(cases,mode):
    keys=[]
    for n in (1,2,3):
        keys.extend(sorted(b.assemble(cases[mode,n]).items()))
    blocks=x.comparisons(keys)
    by_delta=x.collapse(item for choices in blocks if len(choices)==1 for item in choices[0])
    order=sorted((d,r) for d,r,*_ in by_delta)
    return keys,blocks,np.array([list(d)+[r] for d,r in order],dtype=np.int64)


def indices(mask):
    while mask:
        v=mask&-mask
        yield v.bit_length()-1
        mask-=v


def terms(mask):
    return sum(1<<i for i in mask)


def compact(rows):
    keep={}
    for group in sorted(rows,key=lambda k:(k.bit_count(),k)):
        check(group>0)
        if not any((test&group)==test for test in keep):
            keep[group]=rows[group]
    return keep


def initial(matrix):
    raw={}
    h=matrix[:,-1]
    body=matrix[:,:-1]
    # Seed the cuts with two-row combinations, including pairs of identical rows.
    for i in np.flatnonzero(h):
        sums=body+body[i]
        chosen=np.flatnonzero(np.count_nonzero(sums,axis=1)<=7)
        for j,mask in zip(chosen,np.packbits(sums[chosen]!=0,axis=1,bitorder="little"),strict=True):
            key=int.from_bytes(mask.tobytes(),"little")
            raw.setdefault(key,[[int(i),1],[int(j),1]])
    return compact(raw)


def cover(cuts):
    # Masks encode coordinate sets. A state is a bitset of remaining proof obligations.
    edges=sorted(cuts,key=lambda k:(k.bit_count(),k))
    contain=[terms(i for i,edge in enumerate(edges) if edge>>j&1) for j in range(N)]
    @lru_cache(maxsize=250000)
    def solve(todo):
        if not todo:
            return 0
        pivot=edges[(todo&-todo).bit_length()-1]
        choices=sorted(indices(pivot),key=lambda i:-(contain[i]&todo).bit_count())
        reduced=[]
        options=[]
        for j in choices:
            rest=todo&~contain[j]
            # A coordinate covering a superset always suffices in a minimum cardinality cover.
            if any(prev&rest==prev for prev in reduced):
                continue
            reduced.append(rest)
            options.append((1<<j)|solve(rest))
        return min(options,key=lambda z:(z.bit_count(),z))
    return solve((1<<len(edges))-1)


def witness(matrix,support):
    selected=list(indices(support))
    a=matrix[:,selected]
    h=matrix[:,-1]
    result=linprog(np.ones(len(matrix)),A_eq=np.vstack([a.T,h]),b_eq=[0]*len(selected)+[1],method="highs")
    if not result.success:
        return None
    coeff=[(i,Fraction(float(t)).limit_denominator(10**6)) for i,t in enumerate(result.x) if t>1e-10]
    scale=lcm(*(f.denominator for i,f in coeff))
    proof=[[i,int(f*scale)] for i,f in coeff]
    check(all(k>0 for _,k in proof))
    # Recompute using signed arbitrary-precision integers. No reliance on floating infeasibility.
    v=[sum(weight*int(matrix[i,j]) for i,weight in proof) for j in range(N+1)]
    check(v[-1]>0 and all(v[j]==0 for j in selected))
    mask=terms(i for i,t in enumerate(v[:-1]) if t)
    check(mask and not mask&support)
    return mask,proof


def possible(pairs,subset):
    active=list(indices(subset))
    if not active:
        return [0]*N if all(rhs==0 for delta,rhs in pairs) else None
    rows=np.array([[delta[i] for i in active] for delta,rhs in pairs],dtype=np.int64)
    rhs=np.array([rhs for delta,rhs in pairs],dtype=np.int64)
    r=linprog(np.ones(2*len(active)),A_ub=np.c_[-rows,rows],b_ub=-rhs,method="highs")
    if not r.success:
        return None
    w=r.x[:len(active)]-r.x[len(active):]
    for j in range(1,257):
        rounded=np.rint(j*w)
        if max(abs(rounded))>m.LIMIT:
            break
        u=rounded.astype(np.int64)
        if (rows@u>=rhs).all():
            proposal=[0]*N
            for k,v in zip(active,u,strict=True):
                proposal[k]=int(v)
            return proposal
    return None


def fit(keys,blocks,matrix,support,mode):
    structural=m.minimal(mode)
    def score(item):
        _,_,j,a,_=item[0]
        return m.r.dot(keys[j][0][1][a],structural),-a
    for option in ("mandatory","structural","first","last"):
        if option=="mandatory":
            pairs=[(row[:-1],row[-1]) for row in matrix]
        else:
            def pick(choices):
                if option=="structural":
                    return max(choices,key=score)
                return choices[0 if option=="first" else -1]
            pairs=[(v,r) for v,r,*_ in x.collapse(rule for block in blocks for rule in pick(block))]
        head=possible(pairs,support)
        if head is not None and x.accepts(head,keys):
            return head
    return None
