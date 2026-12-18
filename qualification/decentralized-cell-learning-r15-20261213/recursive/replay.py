"""Fixed-design streaming ridge. Recorded-label access is limited to update events."""
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

for key in ['BLIS_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[key]='1'
import numpy as np
from scipy.linalg import cho_factor, cho_solve

if not __debug__:
    raise RuntimeError('run with assertions')
HERE = Path(__file__).resolve().parent
R15 = Path(os.environ.get('R15',HERE.parent)).resolve()
DATA = R15.parent/'decentralized-cell-learning-r13-20261212'/'wsp'/'cases.npz'
SHA = '118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
assert hashlib.sha256(DATA.read_bytes()).hexdigest()==SHA
with np.load(DATA,allow_pickle=False) as data:
    x = data['X']
    y,owners = data['Z'][:,:2].T
assert x.shape==(15607,61) and x.max()==1 and y.min()==0 and y.max()==26
N = len(x)
X = np.column_stack((x,np.ones(N)))
Y = np.eye(27)[y]
I = np.eye(62)
RIDGE = 16.
EPS = 1e-8
WIDTHS = (1,8,64,256)
clock = time.process_time_ns


def stream(width):
    alive = np.zeros(N,dtype=bool)
    groups = np.unique(owners)
    assert len(groups)==87
    np.random.default_rng(8315).shuffle(groups)
    for sign,rows in [(1,np.arange(N))]+[(-1,np.flatnonzero(owners==k)) for k in groups]:
        for i in range(0,len(rows),width):
            ids = rows[i:i+width]
            assert np.all(alive[ids]==(sign==-1)) and len(ids)==len(np.unique(ids))
            alive[ids] = sign==1
            yield sign,ids,i+width>=len(rows)
    assert not np.any(alive)


def solve(g,t):
    return cho_solve(cho_factor(g,check_finite=False),t,check_finite=False)


def add_stats(g,t,u,v,sign):
    g += sign*(u.T@u)
    t += sign*(u.T@v)


def recur(p,w,u,v,sign):
    if len(u)==1:
        a = p@u[0]
        denom = 1+sign*(u[0]@a)
        assert denom>0
        k = (sign/denom)*a
        w += np.outer(k,v[0]-u[0]@w)
        p -= np.outer(k,a)
    else:
        a = p@u.T
        h = np.eye(len(u))+sign*(u@a)
        k = sign*solve(h,a.T).T
        w += k@(v-u@w)
        p -= k@a.T
        p[:] = .5*(p+p.T)


def output(u,w,guard=False,g=None,t=None):
    z = u@w
    raw = z.argmax(1)
    if guard:
        uncertain = ((z>=z.max(1,keepdims=True)-EPS).sum(1)>1)
        if uncertain.any():
            exact = (u@solve(g,t)).argmax(1)
            return raw,exact,True
    return raw,raw,False


def run(events,kind):
    # All three measured programs receive the identical prepared list of events.
    # Diagnostic work runs outside measured programs.
    stats = kind!='raw'
    recursive = kind!='resolve'
    guard = kind=='guard'
    pred = np.empty((2,N),dtype='u1')
    started = clock()
    if stats:
        g,t = RIDGE*I,np.zeros((62,27))
    if recursive:
        p = I/RIDGE
    w = np.zeros((62,27))
    def issue(u):
        if guard:
            return output(u,w,True,g,t)[1]
        return output(u,w)[1]
    for sign,ids,boundary in events:
        u = X[ids]
        if sign==1:
            pred[0,ids] = issue(u)
        v = Y[ids]
        if stats:
            add_stats(g,t,u,v,sign)
        if recursive:
            recur(p,w,u,v,sign)
        else:
            w = solve(g,t)
        if sign==-1:
            pred[1,ids] = issue(u)
        elif boundary:
            middle = clock()
    stop = clock()
    return pred,[middle-started,stop-middle]


def maxabs(a):
    return float(np.abs(a).max())


def audit(events):
    alive = np.zeros(N,dtype=bool)
    g,t = RIDGE*I,np.zeros((62,27))
    p,w = I/RIDGE,np.zeros((62,27))
    ref = w.copy()
    direct = np.zeros((2,N),dtype='u1')
    raw = np.zeros_like(direct)
    results = [dict(versions=0,fallbacks=0,fallback_rows=0,weight=0.,normal=0.,inverse=0.,
                    direct_normal=0.,probe_difference=0.,probe_gap=0.) for _ in range(2)]
    def check(ids,j,r):
        u = X[ids]
        a,b,fallback = output(u,w,True,g,t)
        target = output(u,ref)[0]
        assert np.array_equal(b,target)
        direct[j,ids],raw[j,ids] = target,a
        r['fallbacks'] += int(fallback)
        r['fallback_rows'] += len(ids)*int(fallback)
        r['probe_difference'] = max(r['probe_difference'],maxabs(u@(w-ref)))
        if np.any(a!=target):
            row = np.flatnonzero(a!=target)
            z = u@ref
            r['probe_gap'] = max(r['probe_gap'],maxabs(z[row,target[row]]-z[row,a[row]]))
    checkpoints = []
    midpoint = {}
    for sign,ids,end in events:
        j = int(sign<0)
        r = results[j]
        if not j:
            check(ids,j,r)
        alive[ids] = sign==1
        add_stats(g,t,X[ids],Y[ids],sign)
        ref = solve(g,t)
        recur(p,w,X[ids],Y[ids],sign)
        if j:
            check(ids,j,r)
        r['versions'] += 1
        r['weight'] = max(r['weight'],maxabs(w-ref))
        r['normal'] = max(r['normal'],maxabs(g@w-t))
        r['direct_normal'] = max(r['direct_normal'],maxabs(g@ref-t))
        r['inverse'] = max(r['inverse'],maxabs(g@p-I))
        if end:
            # Independent reconstruction from live rows after full fit and each owner removal.
            rows = X[alive]
            assert np.array_equal(g,rows.T@rows+RIDGE*I)
            assert np.array_equal(t,rows.T@Y[alive])
            checkpoints.append([int(alive.sum()),maxabs(w-ref)])
            if alive.all():
                initial = (X@ref).argmax(1)
            if len(checkpoints)==44:
                # In-sample retention probe after removing the first 43 owners.
                a,b,_ = output(X,w,True,g,t)
                target = output(X,ref)[0]
                assert np.array_equal(target,b)
                midpoint = dict(retained=int(alive.sum()),
                                policy_changes=int(((target!=initial)&alive).sum()),
                                raw_full_diff=int((a!=target).sum()),guard_full_diff=0)
            if not alive.any() or alive.all():
                a,b,_ = output(X,w,True,g,t)
                target = output(X,ref)[0]
                assert np.array_equal(target,b)
                r['endpoint_full_raw_diff'] = int((target!=a).sum())
                r['endpoint_full_guard_diff'] = int((target!=b).sum())
                r['endpoint_weight'] = maxabs(w-ref)
                r['endpoint_inverse'] = maxabs(p-solve(g,I))
    assert len(checkpoints)==88 and np.array_equal(g,RIDGE*I) and not np.any(t)
    for j,r in enumerate(results):
        r['raw_changes'] = int((direct[j]!=raw[j]).sum())
        r['guard_changes'] = 0
        r['hash'] = hashlib.sha256(direct[j].tobytes()).hexdigest()
        r['raw_hash'] = hashlib.sha256(raw[j].tobytes()).hexdigest()
        assert r['weight']<1e-8 and r['normal']<1e-7 and r['inverse']<1e-7
    results[0]['correct'] = int((direct[0]==y).sum())
    results[0]['false_send'] = int(((direct[0]!=0)&(y==0)).sum())
    results[0]['active_hits'] = int(((direct[0]==y)&(y!=0)).sum())
    assert midpoint
    return dict(add=results[0],remove=results[1],rebuild_checks=len(checkpoints),
                after43=midpoint),raw,direct


def two_rows():
    u = np.zeros((1,62))
    u[0,-2:] = 1
    g,t = RIDGE*I,np.zeros((62,27))
    p,w = I/RIDGE,np.zeros((62,27))
    for label in (1,0):
        v = np.eye(27)[label:label+1]
        add_stats(g,t,u,v,1)
        recur(p,w,u,v,1)
    a,b,triggered = output(u,w,True,g,t)
    target = output(u,solve(g,t))[0]
    assert triggered and b[0]==target[0]==0
    low,high = (u@w)[0,:2]
    return dict(raw=int(a[0]),guard=int(b[0]),difference=float(high-low))


def collect(repeats):
    result = dict(sha256=SHA,rows=N,ridge=RIDGE,tie_guard=EPS,empty_hits=int((y==0).sum()),
                  nonempty_tie=two_rows())
    rng = random.Random(15013)
    for width in WIDTHS:
        events = list(stream(width))
        report,raw,ref = audit(events)
        times = {name:[] for name in ('raw','guard','resolve')}
        for _ in range(repeats):
            order = list(times)
            rng.shuffle(order)
            for name in order:
                pred,ns = run(events,name)
                assert np.array_equal(pred,raw if name=='raw' else ref)
                times[name].append(ns)
        if repeats:
            report['cpu_ns'] = times
        result[str(width)] = report
        print(width,report['add']['correct'],report['add']['raw_changes'],
              report['remove']['raw_changes'],flush=True)
    return result


if __name__=='__main__':
    if '--verify' in sys.argv:
        recorded = json.loads((HERE/'results.json').read_text())
        for width in WIDTHS:
            times = recorded[str(width)].pop('cpu_ns')
            assert set(times)=={'raw','guard','resolve'}
            assert all(np.array(t).shape==(3,2) and np.min(t)>0 for t in times.values())
        assert collect(0)==recorded
        print('OK: event replay, withdrawals and direct rebuilds')
    else:
        dest = Path(sys.argv[1]) if len(sys.argv)>1 else HERE
        (dest/'results.json').write_text(json.dumps(collect(3),indent=2,sort_keys=True)+'\n')
