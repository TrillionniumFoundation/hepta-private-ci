"""Search for independently verifiable, integer separations of candidate top-seven sets."""
from itertools import combinations

import numpy as np
from scipy.optimize import linprog


def proper(m):
    return int(m.sum())==1_000_000 and m.min()>=0


def round_simplex(x):
    v=np.rint(np.maximum(x,0)*1_000_000).astype(np.int64)
    v[np.argmax(x)]+=1_000_000-v.sum()
    if not proper(v):
        raise ValueError("simplex")
    return v


def separate(p,z,left,right,lo,hi):
    # Find weights for which every completion violates at least one required ordering.
    # The certificate uses integer distances and never trusts numerical LP status.
    n,d=z.shape
    indices=np.array(left+right,dtype=int)
    nr,nc=len(left),len(right)
    signs=np.array([1]*nr+[-1]*nc)
    counts=nr+nc
    objective=-np.r_[signs*p[indices]/n,np.ones(d)]
    aeq=np.zeros((2,len(objective)))
    aeq[0,:nr]=1
    aeq[1,nr:counts]=1
    blocks=[]
    values=z[indices]
    grid=[]
    for j,(l,h) in enumerate(zip(lo,hi,strict=True)):
        x=np.unique(np.clip(np.r_[values[:,j],l,h],l,h))
        grid.append(x)
        mat=np.zeros((len(x),len(objective)))
        mat[:,counts+j]=1
        mat[:,:counts]=-signs*np.abs(x[:,None]-values[:,j])
        blocks.append(mat)
    array=np.vstack(blocks)
    res=linprog(objective,A_ub=array,b_ub=np.zeros(len(array)),A_eq=aeq,b_eq=np.ones(2),
                bounds=[(0,1)]*counts+[(None,None)]*d,method="highs")
    if not res.success:
        raise ValueError("no optimizer result")
    alpha=round_simplex(res.x[:nr])
    beta=round_simplex(res.x[nr:counts])
    weights=np.r_[alpha,-beta]
    margin=int(weights@p[indices])+1_000_000
    for j,x in enumerate(grid):
        margin+=n*int(np.min(np.abs(x[:,None]-values[:,j])@weights))
    if margin>0:
        return {int(i):int(w) for i,w in zip(indices,weights,strict=True) if w},None
    probs=-res.ineqlin.marginals
    parts=np.split(probs,np.cumsum([len(g) for g in grid])[:-1])
    means=[np.sum(q*x) for q,x in zip(parts,grid,strict=True)]
    spreads=[np.sum(q*(x-u)**2) for q,x,u in zip(parts,grid,means,strict=True)]
    return None,(means,spreads)


def problem(bank,q):
    n=len(bank)
    coords=np.asarray([row for row,label in bank],dtype=np.int64)
    y=np.asarray([label for row,label in bank])
    p=np.abs(coords[:,:len(q)]-q).sum(1)*n+np.arange(n)
    z=coords[:,len(q):]
    return p,z,y


def dual(bank,q,answer,limit=200):
    p,z,y=problem(bank,q)
    n,d=z.shape
    if len(set(y.tolist()))!=2:
        raise ValueError("binary only")
    other=list(np.flatnonzero(y==answer).astype(int).tolist())
    visited=0
    splits=0
    def box(lo,hi):
        nonlocal visited,splits
        center=np.clip(z,lo,hi)
        value=p+np.abs(center[:,None,:]-z).sum(2)*n
        must=value<np.diag(value)[:,None]
        eligible=np.flatnonzero((y!=answer)&(must.sum(1)<7)&(must[:,other].sum(1)<4)).tolist()
        rules={}
        for group in combinations(eligible,4):
            left=list(group)
            forced=[other[j] for j in np.flatnonzero(must[left][:,other].any(0))]
            if len(forced)>=4:
                continue
            history={}
            def examine(exempt):
                nonlocal visited
                code=",".join(map(str,sorted(exempt)))
                if code in history:
                    return None
                if visited>=limit:
                    raise RuntimeError("LP budget")
                visited+=1
                proof,info=separate(p,z,left,[s for s in other if s not in exempt],lo,hi)
                if proof is None:
                    return info
                history[code]=proof
                if len(exempt)<3:
                    for j,weight in proof.items():
                        if weight<0:
                            result=examine(exempt|{j})
                            if result is not None:
                                return result
                return None
            info=examine(set(forced))
            if info is not None:
                means,spreads=info
                x=np.rint(means).astype(int)
                ranks=p+np.abs(z-x).sum(1)*n
                if np.count_nonzero(y[np.argsort(ranks)[:7]]!=answer)>=4:
                    raise Counterexample(x.tolist())
                j=int(np.argmax(spreads))
                if spreads[j]<1.e-8 or lo[j]>=hi[j]:
                    raise ValueError("unresolved relaxation")
                mid=max(int(lo[j]),min(int(hi[j])-1,int(means[j])))
                top=hi.copy()
                top[j]=mid
                bottom=lo.copy()
                bottom[j]=mid+1
                splits+=1
                return dict(axis=j,mid=mid,a=box(lo,top),b=box(bottom,hi))
            rules[",".join(map(str,left))]=history
        return dict(rules=rules)
    try:
        answer_box=box(np.zeros(d,dtype=int),np.full(d,255,dtype=int))
        return dict(tree=answer_box,examined=visited,splits=splits)
    except Counterexample as exc:
        return dict(other=exc.args[0],examined=visited,splits=splits)


class Counterexample(Exception):
    pass
