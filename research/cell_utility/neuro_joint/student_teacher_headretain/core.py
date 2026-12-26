"""Original 85-feature readout, no intercept or candidate-dependent index term."""
from hashlib import sha256
from pathlib import Path

import numpy as np

from ..student_teacher_headscale import run as source

r,c,m,check=source.r,source.c,source.m,source.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","core.py","survey.py","test_survey.py","../student_teacher_headstep/results.json")
WIDTH=85
CAP=8<<24
METHODS=("full","active","tied","forward","reverse","incidence","fewest")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def table(keys,d):
    strongest={}
    same=None
    for row,((_,actions),_) in enumerate(keys):
        pay=[m.r.dot(a,d) for a in actions]
        i=pay.index(max(pay))
        for j,a in enumerate(actions):
            if i==j:
                continue
            dx=tuple(int(x)-int(y) for x,y in zip(actions[i],a,strict=True))
            strongest[dx]=max(strongest.get(dx,0),int(i>j))
        for j,a in enumerate(actions):
            if a in actions[:j] and same is None:
                same=[row,actions.index(a),j]
    matrix=np.array(sorted(strongest),dtype=np.int64)
    margin=np.array([strongest[k] for k in sorted(strongest)],dtype=np.int64)
    check((matrix@d>=margin).all() and abs(matrix).max()<=4)
    return matrix,margin,same


def support(matrix):
    return np.flatnonzero((matrix!=0).any(axis=0))


def direct(q,d):
    return np.broadcast_to(d,q.shape).copy()


def masked(q,d,ids):
    out=q.copy()
    out[:,ids]=d[ids]
    return out


def restore(q,start,a,h,order):
    # Attempt to put back original coordinates. The unused coordinates are included at no cost.
    w=start.copy()
    slack=w@a.T-h
    check(slack.min()>=0)
    for j in order:
        delta=q[:,j]-w[:,j]
        rows=np.flatnonzero(a[:,j])
        loss=a[rows,j][None,:]*delta[:,None]
        proposed=slack[:,rows]+loss
        keep=(proposed>=0).all(axis=1)
        w[keep,j]=q[keep,j]
        slack[np.ix_(keep,rows)]=proposed[keep]
    return w


def tie_anchor(q,d,a,h):
    slope=a@d
    fixed=slope==0
    check(not h[fixed].any())
    z=q.copy()
    z[:,support(a[fixed])]=0
    delta=h[~fixed]-z@a[~fixed].T
    t=np.maximum(0,(-((-delta)//slope[~fixed])).max(axis=1,initial=0))
    out=z+t[:,None]*d
    fail=np.max(abs(out),axis=1)>CAP
    out[fail]=d
    return out,t,fail


def description(q,candidate,a,h):
    check(abs(candidate).max()<=CAP and (candidate@a.T>=h).all())
    check(np.array_equal(candidate,candidate[::-1]))
    delta=abs(candidate-q)
    changes=(delta!=0).sum(axis=1)
    return dict(modified=int(changes.sum()),least=int(changes.min()),most=int(changes.max()),
                total_l1=int(delta.sum()),largest=int(delta.max()),union=len(support(delta)))


def pack(a,deficits):
    # Each initially violated constraint needs a change in its own support.
    # A disjoint list gives a per-version lower bound.
    distinct={}
    for i,bits in enumerate(np.packbits(a!=0,axis=1,bitorder="little")):
        mask=int.from_bytes(bits.tobytes(),"little")
        if mask:
            distinct.setdefault(mask,[]).append(i)
    occupied=[0]*len(deficits)
    details=[[] for _ in range(len(deficits))]
    for mask,indices in sorted(distinct.items(),key=lambda item:(item[0].bit_count(),item[0])):
        block=deficits[:,indices]>0
        for i in np.flatnonzero(block.any(axis=1)):
            if not occupied[i]&mask:
                occupied[i]|=mask
                details[i].append(indices[block[i].argmax()])
    return details
