"""R18 independent CPU reconstruction, no imported study functions."""
import os

for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS']:
    os.environ[name] = '1'
if __name__ == '__main__' and hasattr(os, 'sched_getaffinity'):
    available = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {6 if 6 in available else min(available)})

from hashlib import sha256
from pathlib import Path
from dataclasses import dataclass
import json

import numpy as np
from scipy.linalg import lstsq, solve, svd
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]/'optical_study'
ARMS = ('global','local','globalWeighted','localWeighted')
STEPS = (1,5,20)
ORDER = ['direct']+[tag+str(i) for tag in ARMS for i in STEPS]
INPUT = '87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'


def digest(data):
    return sha256(data).hexdigest()


def peak(data):
    return float(np.max(abs(data)))


def dictionary(x, y, seed):
    rng = np.random.default_rng(seed)
    banks = []
    for i in range(10):
        rows = x[y == i]
        c = rows[rng.choice(len(rows), 5, replace=False)].copy()
        for _ in range(8):
            sq = np.subtract(rows[:, None], c)**2
            indices = np.add.accumulate(sq, axis=2)[:, :, -1].argmin(axis=1)
            for j in range(5):
                subset = rows[indices == j]
                if len(subset):
                    c[j] = np.add.accumulate(subset, axis=0)[-1]/len(subset)
        banks.append(c)
    return np.concatenate(banks)


def h(x, p):
    # Direct sums of squared coordinate differences avoid the study's norm expansion.
    return np.exp(-cdist(x, p, 'sqeuclidean')/16)


@dataclass
class State:
    P: np.ndarray
    H: np.ndarray
    m: np.ndarray
    s: np.ndarray
    Z: np.ndarray
    W: np.ndarray
    R: np.ndarray
    loss: float


def profile(x, t, p):
    H = h(x, p)
    m = H.mean(0)
    z = H-m
    s = np.linalg.norm(z, axis=0)/np.sqrt(len(x))
    assert s.min() > 1e-14
    z /= s
    # Full augmented problem via pivoted QR, no inverse of an output normal matrix.
    A = np.vstack([z, np.sqrt(.001*len(x))*np.eye(50)])
    B = np.vstack([t, np.zeros((50, 10))])
    W, _, rank, _ = lstsq(A, B, lapack_driver='gelsy', check_finite=False)
    assert rank == 50
    r = t-z@W
    f = (r*r).sum()/len(x)+.001*(W*W).sum()
    return State(p,H,m,s,z,W,r,float(f))


def tangent(z, q):
    proj = q-q.mean(0)
    return proj-z*(np.einsum('ij,ij->j', proj, z)/(z*z).sum(0))


def negative_gradient(x, state):
    # Diagnostic only. Never an input to choices of candidates or step lengths.
    g = tangent(state.Z, state.R@state.W.T)*state.H/state.s
    return (g.T@x-state.P*g.sum(0)[:, None])/(4*len(x))


def update(x, state, tag, plain):
    w = state.W
    if tag.startswith('global'):
        U, s, Vt = svd(w, full_matrices=False, check_finite=False)
        q = ((state.R@Vt.T)*(s/(s*s+.01)))@U.T
    else:
        q = (state.R@w.T)/(.01+np.einsum('ij,ij->i', w, w))
    d = tangent(state.Z, q)
    ratio = np.arcsinh(state.s*d/state.H)
    clip = int((abs(ratio) > 1.).sum())
    np.clip(ratio, -1., 1., out=ratio)
    if not tag.endswith('Weighted'):
        dp = (plain@ratio).T
    else:
        dp = np.empty_like(state.P)
        penalty = (.01*len(x))*np.eye(x.shape[1])
        for j in range(50):
            # Form explicit weighted centered rows. No subtraction of outer moments.
            weights = state.H[:,j]/state.H[:,j].sum()
            root = np.sqrt(len(x)*weights)
            a = (x-weights@x)*root[:,None]
            response = (ratio[:,j]-weights@ratio[:,j])*root
            dp[j] = solve(a.T@a+penalty, a.T@response, assume_a='pos', check_finite=False)
    return 8*dp, clip


def angle(u,v):
    return float(np.sum(u*v)/np.linalg.norm(u)/np.linalg.norm(v))


def trial(X, y, ix, seed):
    mask = np.ones(len(X), bool)
    mask[ix] = False
    x = X[mask]
    y0 = y[mask]
    p0 = dictionary(x, y0, seed)
    signed = 2*np.eye(10)[y0]-1
    c = signed.mean(0)
    t = signed-c
    start = profile(x, t, p0)
    xc = x-x.mean(0)
    plain = solve(xc.T@xc+.01*len(x)*np.eye(64), xc.T, assume_a='pos', check_finite=False)
    models, tracks, held = {}, {}, []
    checks = dict(kkt=0., derivative=0., log_ratio=0., min_sd=float(start.s.min()))
    def record(name, state):
        ztest = (h(X[ix],state.P)-state.m)/state.s
        pred = (ztest@state.W+c).argmax(1).astype('u1')
        held.append(pred)
        models[name] = dict(correct=int(sum(pred == y[ix])), loss=state.loss,
                             sha=digest(pred.tobytes()), drift=int(sum(pred != held[0])),
                             displacement=float(np.linalg.norm(state.P-p0)))
        checks['kkt'] = max(checks['kkt'], peak(state.Z.T@state.R/len(x)-.001*state.W))
        checks['min_sd'] = min(checks['min_sd'], float(state.s.min()))
    def finite(state):
        direction = np.random.default_rng(seed+int(ix[0])).normal(size=p0.shape)
        direction /= np.linalg.norm(direction)
        step = 1.e-4
        plus, minus = [profile(x,t,state.P+i*step*direction).loss for i in (1,-1)]
        error = (plus-minus)/(2*step)+np.sum(negative_gradient(x,state)*direction)
        checks['derivative'] = max(checks['derivative'], float(abs(error)))
    record('direct', start)
    finite(start)
    for tag in ARMS:
        state = start
        track = dict(choices=[], losses=[], cosine=[], clipped_cosine=[], clipped_counts=[],
                     nearest_tie=[], full_step_bad=0)
        for j in range(1,21):
            dp, clipped = update(x, state, tag, plain)
            state0 = state
            costs = [state.loss]
            for i in range(5):
                p = np.clip(state0.P+(2.**-i)*dp, -1., 1.)
                candidate = profile(x,t,p)
                costs.append(candidate.loss)
                if candidate.loss < state.loss:
                    state = candidate
            pick = int(np.argmin(costs))
            assert costs[pick] == state.loss <= state0.loss
            # Subsequent quantities are diagnostics computed after the choice.
            dg = negative_gradient(x, state0)
            track['choices'].append(pick)
            track['losses'].append(state.loss)
            track['cosine'].append(angle(dp, dg))
            track['clipped_cosine'].append(angle(np.clip(state0.P+dp,-1.,1.)-state0.P, dg))
            track['clipped_counts'].append(clipped)
            track['full_step_bad'] += int(costs[1] > state0.loss)
            track['nearest_tie'].append(float(np.diff(np.sort(costs)[:2])[0]))
            if j in STEPS:
                record(tag+str(j), state)
                offset = (np.sum(state0.P**2-state.P**2,1))/16.
                diff = np.log(state.H/state0.H)-offset-x@((state.P-state0.P)/8).T
                checks['log_ratio'] = max(checks['log_ratio'],peak(diff))
        finite(state)
        tracks[tag] = track
    assert list(models) == ORDER and max(checks[k] for k in ('kkt','derivative','log_ratio')) < 1.e-8
    row = dict(seed=seed, start=int(ix[0]), n=len(ix), center_sha=digest(p0.tobytes()),
               models=models, tracks=tracks, checks=checks)
    return row, np.stack(held,axis=1)


def main():
    assert all(t['num_threads']==1 for t in threadpool_info())
    if hasattr(os, 'sched_getaffinity'):
        assert len(os.sched_getaffinity(0)) == 1
    X,y = load_digits(return_X_y=True)
    assert digest(X.astype('u1').tobytes()+y.astype('u1').tobytes()) == INPUT
    X = X/8.-1.
    rows, predicts = [], []
    for seed in (271,577,911):
        for ix in np.array_split(np.arange(len(X)), 5):
            row, pred = trial(X,y,ix,seed)
            rows.append(row)
            predicts.append(pred)
            print(seed, row['start'], [q['correct'] for q in row['models'].values()], flush=True)
    output = HERE/'HELD.npz'
    np.savez_compressed(output, labels=y.astype('u1'), predictions=np.concatenate(predicts))
    data = dict(input_sha=INPUT, order=ORDER, held_sha=digest(output.read_bytes()), folds=rows)
    (HERE/'CPU.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':'))+'\n')


if __name__ == '__main__':
    main()

