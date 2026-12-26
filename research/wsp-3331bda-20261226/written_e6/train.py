"""Finite truth table, shared-weight backprop and exhaustive post-write checks."""
from __future__ import annotations
from circuit import (PRICES, encode, score, reference, decide, eligible, write, save, load,
                     sha256, json, HERE)
from itertools import product
from time import process_time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.special import expit

SEEDS = tuple(range(53419987300,53419987308))
ARMS = ('written','bp','bp_bias','hard_bp')
STEPS = 1024


def cases():
    return product(PRICES,PRICES,(1,2),(1,2),range(6),range(6),
                   (False,True),(False,True),range(4),(False,True))


def domain():
    """Compression is exact because the target and eligibility factor through x."""
    t = process_time()
    unique, counts = {},Counter()
    digest = sha256()
    for row in cases():
        x = encode(*row)
        meta = (reference(*row),eligible(*row),row[0] == row[1])
        assert unique.setdefault(x,meta) == meta
        counts[x] += 1
        digest.update(bytes([int((v+1)*64) for v in x]+list(map(int,meta))))
    features = tuple(unique)
    X = np.asarray(features,dtype=float)
    raw = np.stack([X[:,[0,1,2,3,4,5,8,9,10,11]],X[:,[1,0,2,3,6,7,8,9,10,11]]],axis=1)
    both = np.ascontiguousarray(raw.reshape(-1,10))
    truth,valid,equal = np.asarray(list(unique.values()),dtype=bool).T
    n = np.array([counts[x] for x in features],dtype=np.int64)
    assert len(X)==20736 and n.sum()==165888 and n@truth==90 and n@valid==216
    weights = n*np.where(truth,.5/(n@truth),.5/(n@~truth))
    return dict(features=features,both=both,y=truth.astype(float),truth=truth,valid=valid,
                equal=equal,n=n,weights=weights,pos=np.flatnonzero(truth),neg=np.flatnonzero(~truth),
                summary=dict(rows=int(n.sum()),unique=len(X),positives=int(n@truth),
                             eligible=int(n@valid),table_sha256=digest.hexdigest(),
                             compile_cpu_s=process_time()-t))


def forward(w,data):
    pre = (data['both']@w[:10]+w[10]).reshape(-1,2)
    hidden = np.maximum(pre,0).sum(axis=1)
    return pre,hidden,w[11]*hidden+w[12]


def bp(w,d,hard):
    pre,h,z = forward(w,d)
    if hard:
        pos,neg = d['pos'],d['neg']
        i,j = pos[np.argmin(z[pos])],neg[np.argmax(z[neg])]
        dy = np.zeros_like(z)
        dy[i] = .5*(expit(z[i])-1.)
        dy[j] = .5*expit(z[j])
    else:
        dy = d['weights']*(expit(z)-d['y'])
    dh = ((dy*w[11])[:,None]*(pre>0)).ravel()
    return np.r_[dh@d['both'],dh.sum(),dy@h,dy.sum()]


def loss(w,d,hard):
    z = forward(w,d)[2]
    if hard:
        return .5*(np.logaddexp(0,-z[d['pos']].min())+np.logaddexp(0,z[d['neg']].max()))
    return d['weights']@np.logaddexp(0.,z*(1-2*d['y']))


def learn(seed,d,hard):
    rng = np.random.default_rng(seed)
    w = np.r_[rng.standard_normal(10)*.15,.4,1.,0.]
    m,v = np.zeros((2,13))
    for i in range(1,STEPS+1):
        g = bp(w,d,hard and i>STEPS//2)
        m = .9*m+.1*g
        v = .999*v+.001*g*g
        w -= .025*(m/(1-.9**i))/(np.sqrt(v/(1-.999**i))+1.e-8)
    return tuple(map(float,w))


def shift(weights,d):
    values = np.fromiter((score(weights,x) for x in d['features']),float)
    lo,hi = values[d['pos']].min(),values[d['neg']].max()
    return (*weights[:-1],weights[-1]-float((lo+hi)/2))


def certify(weights,d):
    """Exhaustive compressed check against the actual scalar serving arithmetic."""
    t = process_time()
    blob = save(weights)
    w = load(blob)
    z = np.fromiter((score(w,x) for x in d['features']),float)
    X = np.asarray(w)
    error = np.max(np.abs(z-forward(X,d)[2]))
    assert error < 1.e-10
    y,n,valid,equal = d['truth'],d['n'],d['valid'],d['equal']
    b = z>0
    low,high = float(z[y].min()),float(z[~y].max())
    failures = int(n@(b!=y))
    result = dict(saved=list(w),words=len(w),sha256=sha256(blob).hexdigest(),
                  wrong=failures,accepted=failures==0,min_positive=low,max_negative=high,
                  gap=low-high,min_margin=min(low,-high),
                  miss=int(n@(y&~b)),illegal=int(n@(~valid&b)),
                  expensive=int(n@(valid&~y&b&~equal)),equal=int(n@(valid&~y&b&equal)),
                  balanced_CE=float(loss(X,d,False)),max_class_CE=float(loss(X,d,True)),
                  max_scalar_batch_difference=float(error),verify_cpu_s=process_time()-t)
    assert result['wrong'] == sum(result[k] for k in ('miss','illegal','expensive','equal'))
    return result


def worker_init():
    global TABLE
    TABLE = domain()


def worker(seed):
    out = {}
    for k in ('bp','hard_bp','bp_bias'):
        t = process_time()
        if k == 'bp_bias':
            w = shift(tuple(out['bp']['saved']),TABLE)
            assert w[:-1] == tuple(out['bp']['saved'][:-1])
        else:
            w = learn(seed,TABLE,k=='hard_bp')
        elapsed = process_time()-t
        out[k] = dict(certify(w,TABLE),solve_cpu_s=elapsed,
                      steps=0 if k=='bp_bias' else STEPS)
    return dict(seed=seed,results=out)


def train():
    data = domain()
    t = process_time()
    w = write()
    elapsed = process_time()-t
    written = dict(certify(w,data),solve_cpu_s=elapsed,steps=0)
    assert written['accepted'] and written['min_margin']==1/128
    with ProcessPoolExecutor(3,initializer=worker_init) as workers:
        rows = list(workers.map(worker,SEEDS))
    # Expand every obligation again for the models entering closed-loop evaluation.
    first = rows[0]['results']
    deployed = {'written':written,**first}
    candidates = {k:tuple(v['saved']) for k,v in deployed.items()}
    hard = Counter()
    for args in cases():
        target = reference(*args)
        for k,w in candidates.items():
            hard[k] += int(decide(w,args)!=target)
    assert all(x==deployed[k]['wrong'] for k,x in hard.items())
    return dict(summary=data['summary'],written=written,seeds=rows,expanded_recheck=dict(hard),
                sources={name:sha256((HERE/name).read_bytes()).hexdigest()
                         for name in ('circuit.py','train.py','PROTOCOL.md')})


if __name__ == '__main__':
    print(json.dumps(train(),sort_keys=True,indent=2,allow_nan=False))
