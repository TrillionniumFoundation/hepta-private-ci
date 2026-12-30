"""One finite signed-Q24 readout followed by exact integer masks. No truth argument."""
import numpy as np

BOUND = 384*(1<<48)


def require(ok,label):
    if not ok:
        raise ValueError(label)


def top_margin(score):
    require(score.ndim==2 and score.shape[1]>=2 and score.dtype==np.int64,'score shape')
    require(np.max(score)<=BOUND and np.min(score)>=-BOUND,'score domain')
    two = np.partition(score,-2,axis=1)[:,-2:]
    return two[:,1]-two[:,0]


def scores(x,w,y):
    require(x.ndim==2 and w.ndim==2 and w.shape[1]==x.shape[1]==384
            and x.dtype.kind==w.dtype.kind=='i','vectors')
    require(y.shape==(len(w),) and y.dtype.kind=='i' and set(y.tolist())==set(range(10)),'labels')
    for z in (x,w):
        require(np.max(z)<=1<<24 and np.min(z)>=-(1<<24),'Q24 domain')
    table = x.astype('i8',copy=False)@w.astype('i8',copy=False).T
    return np.stack([table[:,y==d].max(1) for d in range(10)],1)


def high(score,threshold=0):
    return np.where(top_margin(score)>threshold,score.argmax(1),-1)


def agree(parts):
    votes = np.stack(parts)
    return np.where((votes==votes[0]).all(0),votes[0],-1)


def or_gate(a,b):
    # Independent predicates must never vote for two different classes.
    require(not np.any((a>=0)&(b>=0)&(a!=b)),'incompatible admission')
    return np.maximum(a,b)


def evidence(p,q,tau):
    # Deficits are relative to the old maximum. No expansion labels enter this mask.
    block = np.logical_or.reduce([(u.max(1,keepdims=True)-u)>t
                                  for u,t in zip(p,tau,strict=True)])
    chosen = agree([high(v,t) for v,t in zip(q,tau,strict=True)])
    rivals = np.arange(block.shape[1])!=chosen[:,None]
    return np.where((chosen>=0)&(block|~rivals).all(1),chosen,-1)


def fuse(p,q,tau):
    require(len(p)==len(q)==len(tau)>0 and all(u.shape==p[0].shape for u in [*p,*q]),
            'shape')
    require(all(type(t) is int and 0<=t<=BOUND for t in tau),'threshold')
    a = agree([high(u) for u in p])
    child = agree([high(v) for v in q])
    b = evidence(p,q,tau)
    stronger = evidence(p,q,[2*t for t in tau])
    safe = or_gate(a,b)
    require(np.all((stronger<0)|(stronger==b)),'erosion')
    require(np.all((a<0)|(a==safe)),'legacy')
    return dict(parent=a,plain=child,priority=np.where(a>=0,a,child),
                selective=safe,double=or_gate(a,stronger))


def abstaining_pen(p,q,tau):
    # A distinct, explicitly thresholded single-sensor parent. An old unique
    # competitor of any positive strength blocks the new class.
    require(type(tau) is int and 0<=tau<=BOUND,'threshold')
    old_confident = high(p,tau)
    old_winner = high(p)
    new_confident = high(q,tau)
    b = np.where((old_winner<0)|(old_winner==new_confident),new_confident,-1)
    final = or_gate(old_confident,b)
    require(np.all((old_winner<0)|(final<0)|(final==old_winner)),'old sign')
    return dict(parent=old_confident,selective=final)
