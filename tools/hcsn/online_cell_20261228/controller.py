"""One writer per workflow. All priors and update equations are directly specified."""
from math import log
import numpy as np
from ..renewal_evidence_20261228.program import FAST,SLOW,AMPLITUDE,CONTRAST
from ..renewal_evidence_20261228.runtime import scan


def hazard(y,h):
    # Each index denotes a possible run length before the next observation.
    w = np.ones(1)
    a = np.zeros(1)
    result = np.empty(len(y))
    for i,obs in enumerate(y):
        p = (a+.5)/(np.arange(len(w))+1)
        post = w*(p if obs else 1-p)
        w = np.r_[h,(1-h)*post/post.sum()]
        a = np.r_[0.,a+obs]
        result[i] = w@((a+.5)/(np.arange(len(w))+1))
    return result


def basic(y):
    beta = (np.cumsum(y)+.5)/(np.arange(len(y))+2)
    rows = np.zeros((2,2))
    markov = np.empty(len(y))
    ema = np.empty(len(y))
    last = .5
    for t,obs in enumerate(y):
        if t:
            rows[y[t-1],obs] += 1
        markov[t] = (rows[obs,1]+.5)/(rows[obs].sum()+1)
        last = .8*last+.2*obs
        ema[t] = last
    return dict(half=np.full(len(y),.5),constant=beta,markov=markov,ema=ema,
                rare=hazard(y,1/128),frequent=hazard(y,1/16),repeat=.01+.98*y)


def belief(experts,y):
    # At t, y[t] may only score forecasts that were issued at t-1.
    # First event establishes the first forecast. Clip for the likelihood only.
    n,k = experts.shape
    result = np.empty_like(experts)
    result[0] = 1/k
    for t in range(1,n):
        p = experts[t-1].clip(.001,.999)
        post = result[t-1]*(p if y[t] else 1-p)
        switch = 1/(t+8)
        result[t] = (1-switch)*post/post.sum()+switch/k
    return result


def compact(y):
    outputs = []
    signal = AMPLITUDE*(2*y.astype(float)-1)[None,:,None]
    for duration in (FAST,SLOW):
        clock = np.full_like(signal,log((duration-.05)/(1-duration)))
        b = scan(signal,clock)[0]-scan(-signal,clock)[0]
        outputs.append(.5+.25*b.ravel()/CONTRAST)
    return np.column_stack(outputs)


def propose(obs,hidden,mem,learn):
    # Fast and slow model experts have a shared intercept 1/2.
    # Other experts enter only through an intercept. Parents are immutable.
    experts = basic(obs)
    base = np.column_stack([experts[k] for k in ('constant','markov','ema','rare','frequent','repeat')])
    small = compact(obs)
    fused = np.column_stack([base,small])
    experts['no_stem'] = np.sum(base*belief(base,obs),axis=1)
    experts['compact_mix'] = np.sum(fused*belief(fused,obs),axis=1)
    experts['compact'] = small.mean(axis=1)
    rows = np.stack([.5*(mem+learn),.5*mem]).astype('<f4')
    traces = hidden@rows.T+.5
    panel = np.column_stack([base,traces])
    a = belief(panel,obs)
    experts['outside'] = np.sum(a*panel,axis=1)
    w = (a[:,-2:]@rows).astype('<f4')
    b = (np.sum(a[:,:-2]*base,axis=1)+.5*a[:,-2:].sum(axis=1)).astype('<f4')
    # Each row is a replacement for one Cell prediction lane at this time.
    experts['inside'] = np.sum(hidden*w,axis=1)+b
    if (not np.isfinite(w).all() or not np.isfinite(b).all() or
            abs(experts['outside']-experts['inside']).max()>1.e-5):
        raise ArithmeticError('proposal differs from independent mixture')
    return experts,w,b,a[:,-2:]
