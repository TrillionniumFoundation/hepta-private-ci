"""All pairwise signs, including original ties. All arithmetic up to the last division is integer."""
import numpy as np

from . import graph as g

c,check=g.c,g.check
DIVISORS=tuple(range(1,17))+(32,64,128,256,512,1024,2048,4096)
COMPARE=("strict","reversed","collapsed","ties","split","changed_winners","same_all_strict","same_winners")


def divide(w,by):
    check(by>0 and np.issubdtype(w.dtype,np.signedinteger) and w.min()>-(1<<60) and w.max()<1<<60)
    base,rem=np.divmod(w,by)
    return base+((rem*2>by)|((rem*2==by)&(base%2==1)))


def project(keys):
    index=[]
    matrix=[]
    shifts=[]
    bounds=[]
    for (_,x),_ in keys:
        columns=[]
        for j,y in enumerate(x):
            columns.append(len(matrix))
            matrix.append(y)
            shifts.append(j)
        index.append(columns+[-1]*(7-len(columns)))
        for i in range(len(columns)):
            bounds.extend((columns[i],jj) for jj in columns[i+1:])
    return (np.asarray(index),np.asarray(matrix,np.int64),np.asarray(shifts),np.asarray(bounds).T)


def predict(table,w,penalty=None,potential=None):
    ids,x,shift,(i,j)=table
    check(4*85*int(abs(w).max())<1<<55)
    scores=w@x.T
    if penalty is not None:
        scores-=penalty[:,None]*shift
    if potential is not None:
        scores+=potential[:,shift]
    check(max(abs(scores.max()),abs(scores.min()))<1<<56)
    bins=np.c_[scores,np.full(len(scores),-(1<<60),dtype=np.int64)]
    return np.sign(scores[:,i]-scores[:,j]).astype("i1"),bins[:,ids].argmax(axis=2)


def compare(old,new):
    a,votes=old
    b,chosen=new
    check(a.shape==b.shape and votes.shape==chosen.shape)
    strict=a!=0
    ties=~strict
    change=votes!=chosen
    measures=(strict.sum(),((a*b)<0).sum(),(strict&(b==0)).sum(),ties.sum(),(ties&(b!=0)).sum(),
              change.sum(),(~(strict&(a!=b)).any(axis=1)).sum(),(~change.any(axis=1)).sum())
    return list(map(int,measures))


def scaled(base,d,system):
    needed=g.deficits(base,system)
    i,j,gain=system[1].T
    slope=7*gain+j-i
    check((slope>0).all())
    t=np.maximum(0,(-((-needed)//slope)).max(axis=1))
    return t,t<=c.bound(base,7*d)
