"""Recompute the previous frozen argument reader for paired comparisons."""
from relations import *
from experiment import fit,load

def baseline(tau,folds):
    trmask,tefold,pred=folds
    old=np.zeros(N,bool)
    x,g,y=load(tau)
    for f in range(20):
        tr=np.flatnonzero(trmask[f]);te=np.flatnonzero(tefold==f)
        z=fit(x,g,y,tr,te,pred)['full']
        for i,row in z.items():old[i]=pred[i]==d.y[i] and row==y[i]
    counts=json.loads((A/'results.json').read_bytes())['totals']['bands']['all']
    assert old.sum()==counts['full']==3531
    return old
