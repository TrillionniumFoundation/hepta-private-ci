"""Exact expectation of a refractory event-and-hold process, with exogenous hazards."""
import argparse
import json
from pathlib import Path
import review as r
import numpy as np


def moment(f, y, p, delay):
    w = p*y
    unavailable = np.zeros_like(p)
    for lag in range(1, delay+1):
        unavailable[..., lag:] += w[..., :-lag]
    return r.scan(1.-f, w+f*unavailable)


def enumerate_paths(f, y, delay):
    histories = [(0, 1., 0.)]
    events, means, n = [], [], []
    for a, v in zip(f, y):
        following = []
        prob = 0.
        for remaining, mass, state in histories:
            if remaining:
                following.append((remaining-1, mass, state))
            else:
                following.append((0, mass*(1.-a), state))
                following.append((delay, mass*a, v))
                prob += mass*a
        histories = following
        assert abs(1.-sum(h[1] for h in histories))<1.e-12
        events.append(prob)
        means.append(sum(h[1]*h[2] for h in histories))
        n.append(len(histories))
    return np.array(events), np.array(means), n[-1]


def cases():
    rng = np.random.default_rng(736)
    out = {}
    f = rng.uniform(.06, .7, (64, 10))
    y = rng.uniform(-1., 1., f.shape)
    for D in [0, 1, 2, 3, 5, 8]:
        p = r.wait(f, D)
        m = moment(f, y, p, D)
        h = r.scan(1.-p, p*y)
        obs = [enumerate_paths(a, b, D) for a,b in zip(f,y)]
        p0, m0 = [np.stack([a[k] for a in obs]) for k in range(2)]
        assert max(r.absmax(p-p0),r.absmax(m-m0))<1e-12
        if D==0:
            assert r.absmax(m-h)==0.
        else:
            assert r.absmax(m[:, 1]-h[:, 1]-p[:, 1]*p[:, 0]*y[:, 0])<1e-14
        ones = moment(f, np.ones_like(f), p, D)
        assert r.absmax(ones-(1.-np.cumprod(1.-f, axis=1)))<1.e-14
        out[str(D)]=dict(n_paths_each=obs[0][2], event_absmax=r.absmax(p-p0),
                         expectation_absmax=r.absmax(m-m0), gate_gap_absmax=r.absmax(m-h))
    return out


def run(inputs, folder):
    X, labels, split = r.audit.load_data(inputs)
    prior = r.audit.read(folder/'RESULT.json')
    data = folder/'bank.npz'
    assert prior['weights_sha']==r.audit.digest(data)
    bank = np.load(data, allow_pickle=False)
    tab = bank['table']
    res = dict(bank_sha=prior['weights_sha'], synthetic=cases(), fixed_head={})
    for seed in r.SEEDS:
        P = bank[f'{seed}_proto'].reshape(-1,8,2)
        name = f'Flow_{seed}'
        A = bank[name+'_score']
        W = bank[name+'_W']
        b = bank[name+'_b']
        results = []
        gap, amin, amax, n, err = 0., np.inf, 0., 0, 0.
        for i in range(0, len(X), 128):
            x = X[i:i+128]
            d = np.cumsum(np.sum((x[:,None]-P)**2, axis=-1), axis=-1)/(2*r.TIME)
            j = np.minimum((4096*d).astype(int), 16383)
            t = 4096*d-j
            pair = tab[:, :2]
            y,f = (pair[j]+t[...,None]*(pair[j+1]-pair[j])).transpose(3,0,1,2)
            p = r.scan(-f,f)
            h = r.scan(1.-p,p*y)[..., -1]
            m = moment(f, y, p, 1)[..., -1]
            diff = np.abs(h-m)
            err = max(err,r.absmax(h@W+b-A[i:i+128]))
            gap += float(diff.sum())
            n += int(diff.size)
            amin = min(amin, float(diff.min()))
            amax = max(amax, float(diff.max()))
            results.append(m@W+b)
        assert err<1.e-11
        B = np.concatenate(results)
        res['fixed_head'][str(seed)] = dict(replay_absmax=err, max_abs_h_minus_m=amax,
            mean_abs_h_minus_m=gap/n, entries=n, min_abs_h_minus_m=amin,
            changed_public_top1=int(np.sum(A[split==2].argmax(1)!=B[split==2].argmax(1))),
            deterministic_gate=r.metrics(A, labels, split), exact_moment=r.metrics(B, labels, split))
        print(seed,flush=True)
    return res


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    result = run(a.inputs, a.archive)
    with a.output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)

