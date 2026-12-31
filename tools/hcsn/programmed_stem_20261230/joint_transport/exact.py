"""Small exact witnesses over the rationals. This changes no fitted coefficients."""
from fractions import Fraction as F
from dataclasses import dataclass
from coordinates import require
import numpy as np

def reduce_rows(table):
    # Lexicographically first pivot columns. For a tall input we can stop once full.
    m,n=table.shape
    pivot={}
    selected=[]
    for idx,row in enumerate(table.tolist()):
        a=list(map(F,row))
        for j in sorted(pivot):
            if a[j]:
                z=a[j]
                a=[w-z*v for w,v in zip(a,pivot[j])]
        if not any(a):continue
        j=next(i for i,f in enumerate(a) if f)
        z=a[j]
        a=[f/z for f in a]
        for k,b in list(pivot.items()):
            if b[j]:
                z=b[j]
                pivot[k]=[w-z*v for w,v in zip(b,a)]
        pivot[j]=a
        selected.append(idx)
        if len(pivot)==n:break
    keys=sorted(pivot)
    return keys,[pivot[k] for k in keys],selected

def determinant(a):
    # Fraction-free Bareiss determinant on a small square minor.
    x=a.tolist()
    n=len(x)
    prev=1
    sign=1
    for i in range(n-1):
        j=next((j for j in range(i,n) if x[j][i]),None)
        if j is None:return 0
        if i!=j:
            x[j],x[i]=x[i],x[j]
            sign=-sign
        p=x[i][i]
        for j in range(i+1,n):
            for k in range(i+1,n):
                num=x[j][k]*p-x[j][i]*x[i][k]
                require(num%prev==0,"inexact")
                x[j][k]=num//prev
        prev=p
    return sign*x[-1][-1]

def rank_certificate(x,y):
    e=y-x
    active=np.any(e,axis=1)
    common=x[~active]
    keep,_,basis=reduce_rows(common)
    require(len(keep)==x.shape[1],"old common rank")
    a=determinant(common[basis])
    require(a!=0)
    cols,v,rows=reduce_rows(e[active])
    b=determinant(e[active][rows][:,cols])
    require(b!=0)
    for orig in e[active].tolist():
        for k in range(len(orig)):
            require(sum(orig[j]*v[i][k] for i,j in enumerate(cols))==orig[k],"factor")
    v64=np.asarray(v,dtype="f8").T
    u=e[:,cols]
    require(np.max(abs(u@v64.T-e))<1e-12)
    c=dict(changed_bits=int((e!=0).sum()),active_rows=int(active.sum()),
           touched_columns=int(np.any(e,axis=0).sum()),unchanged_rows=len(common),
           common_rank=len(keep),common_minor_determinant=str(a),
           residual_rank=len(cols),residual_minor_determinant=str(b),
           joint_rank=len(cols)+len(keep),drift_basis=cols,
           largest_denominator=max(z.denominator for r in v for z in r))
    return active,u,v64,c

@dataclass(frozen=True)
class Values:
    gram:np.ndarray
    cross:np.ndarray
    target:int
    def __add__(self,b):
        return Values(self.gram+b.gram,self.cross+b.cross,self.target+b.target)
    def __sub__(self,b):
        return Values(self.gram-b.gram,self.cross-b.cross,self.target-b.target)
    def same(self,b):
        return (np.array_equal(self.gram,b.gram) and np.array_equal(self.cross,b.cross)
                and self.target==b.target)
    def cost(self,B):
        return int((B*(self.gram@B-2*self.cross)).sum())+self.target

def local(x,d):
    require(x.dtype==d.dtype==np.int64 and np.max(abs(x))<=2 and np.max(abs(d))<=2)
    require(x.shape[0]==d.shape[0]<=2560 and x.shape[1]<=56 and d.shape[1]<=56)
    require(not d.sum(axis=1).any(),"centered")
    return Values(x.T@x,x.T@d,int((d*d).sum()))

def pair(x):
    return np.column_stack((x,-x))

def patch(x,y,active):
    # Active must be certified from the original and new observation pairs.
    d=pair(x)
    f=pair(y)
    prior=local(x,d)
    frozen=local(y,d)
    both=local(y,f)
    before=local(x[active],d[active])
    updated=prior-before+local(y[active],d[active])
    relabeled=prior-before+local(y[active],f[active])
    require(updated.same(frozen) and relabeled.same(both),"moment transport")
    rolled=updated-local(y[active],d[active])+before
    require(rolled.same(prior))
    a=pair(np.eye(x.shape[1],dtype="i8"))
    bad=active.copy()
    bad[np.flatnonzero(bad)[0]]=False
    skipped=prior-local(x[bad],d[bad])+local(y[bad],d[bad])
    require(skipped.cost(a)!=updated.cost(a),"incomplete delta")
    wrong=updated-before+local(y[active],d[active])
    require(wrong.cost(a)!=updated.cost(a),"duplicate")
    return dict(old=prior.cost(a),fixed_target=updated.cost(a),new_target=both.cost(a),
                skipped_one_row=skipped.cost(a),applied_twice=wrong.cost(a),
                rows_visited_after_support_check=int(active.sum()),
                restored_all_moments=rolled.same(prior),relabel_exact=relabeled.same(both),
                stale_target_cross_l1=int(abs(frozen.cross-both.cross).sum()),
                numeric_bytes=prior.gram.nbytes+prior.cross.nbytes+8)

def collision(x,y):
    # Two centered target worlds agree on all old objective coefficients.
    active=np.any(x!=y,axis=1)
    found=0;pair_index=None
    unchanged=np.flatnonzero(~active)
    for i in np.flatnonzero(active):
        match=unchanged[np.all(x[unchanged]==x[i],axis=1)]
        if match.size:
            found+=1
            if pair_index is None:pair_index=i,match[0]
    require(pair_index is not None)
    i,j=pair_index
    d=np.zeros((len(x),2),dtype="i8")
    d[i]=[1,-1]
    d[j]=[-1,1]
    col=np.flatnonzero(y[i]!=y[j])[0]
    probe=np.zeros((x.shape[1],2),dtype="i8")
    probe[col]=[1,-1]
    require(local(x,d).same(local(x,-d)),"old information leak")
    old=local(x,d).cost(probe)
    new=[local(y,k*d).cost(probe) for k in [1,-1]]
    require(abs(new[0]-new[1])==16,"separation")
    return d,probe,dict(changed_rows_matching_an_unchanged_input=found,old_both=old,
                  new_two_worlds=sorted(new),separation=abs(new[0]-new[1]))
