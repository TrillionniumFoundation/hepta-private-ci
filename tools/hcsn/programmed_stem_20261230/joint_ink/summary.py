"""Read labels only for the aggregate comparison. A tie at the coverage boundary is weighted uniformly."""
import numpy as np


def ranks(a):
    ix=np.argsort(-a,axis=1,kind='stable')
    top=np.take_along_axis(a,ix[:,:2],axis=1)
    lead=top[:,0]-top[:,1]
    return ix[:,0],top[:,0],lead


def decisions(k,z):
    d,top,lead=ranks(z)
    cut,gap=(.55,.022) if k in ('old','old_pixel') else (.45,.25)
    return np.where((top>=cut)&(lead>=gap)&(d<10),d,-1)


def trio(pred,y):
    return [int(np.count_nonzero(pred==y)),int(np.count_nonzero((pred>=0)&(pred!=y))),
            int(np.count_nonzero(pred<0))]


def compare(prev,now,y):
    status=lambda p:np.where(p<0,2,(p!=y).astype(int))
    return np.bincount(status(prev)*3+status(now),minlength=9).reshape(3,3).tolist()


def at_coverage(z,y,ratio):
    # Rank digit-only guesses. Reject logits can reduce confidence but do not stand in as a prediction.
    d=z[:,:10].argmax(1)
    top=z[np.arange(len(z)),d]
    alt=z.copy()
    alt[np.arange(len(z)),d]=-np.inf
    lead=top-alt.max(1)
    count=int(len(z)*ratio)
    boundary=np.sort(lead)[-count]
    selected=lead>boundary
    tied=lead==boundary
    errs=d!=y
    wrong=(selected&errs).sum()+(tied&errs).sum()*(count-selected.sum())/tied.sum()
    return [count,round(float(wrong),3),int(tied.sum())]


def overview(scores,y,groups):
    desc={}
    picks={}
    for k,z in scores.items():
        picks[k]=p=decisions(k,z)
        d=z[:,:10].argmax(1)
        desc[k]=dict(gate=trio(p,y),forced=int(np.sum(d==y)),at80=at_coverage(z,y,.8),
                     at90=at_coverage(z,y,.9))
    out=dict(n=len(y),arms=desc)
    out['by_digit']={k:[trio(picks[k][y==j],y[y==j]) for j in range(10)]
                     for k in ('old','sensor','guard','guard_pixel')}
    out['by_group']={k:[trio(picks[k][groups==j],y[groups==j]) for j in np.unique(groups)]
                     for k in ('old','sensor','guard','guard_pixel')}
    out['to_guard']={k:compare(p,picks['guard'],y) for k,p in picks.items() if k!='guard'}
    return out
