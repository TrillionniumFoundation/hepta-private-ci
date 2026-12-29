"""Local checkpoint test. Use the original F32 Local reader and an independent F64 P19 pass."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform

import numpy as np
from scipy.special import expit

import flow
from tools.hcsn.internal_edit_20261228.local import Local
from tools.hcsn.renewal_evidence_20261228.program import encode

S = 2**24


def require(cond, what):
    if not cond:
        raise ValueError(what)


def ceil_sqrt(n):
    return 1 + math.isqrt(n-1) if n else 0


def norm_bound(A, preactivation):
    """Integer enclosure of 2^24 times the spectral norm, via 1 and infinity norms."""
    require(A.ndim == 2 and A.dtype == np.float32 and np.max(np.abs(A)) < 128, 'bound domain')
    q = np.ceil(np.abs(A.astype(np.float64))*S)
    require(max(q.shape) <= 2560, 'integer sum')
    spectral = ceil_sqrt(int(q.sum(axis=1).max())*int(q.sum(axis=0).max()))
    if not preactivation:
        return spectral, None
    require(q.max() <= S, 'row square bound')
    exact = q.astype(np.int64)
    radius = ceil_sqrt(A.shape[1]*int((exact*exact).sum(axis=1).max()))
    return spectral, radius


def clock_margin(W, b):
    """All fast rows against all slow rows in each lane; identical RMS input only."""
    d = len(b)
    require(W.shape == (d, d) and d % 16 == 0 and d <= 2560, 'width')
    require(max(abs(b)) < 16 and np.max(np.abs(W)) < 1, 'clock profile')
    q = np.rint(W.astype(np.float64)*S).astype(np.int64)
    lanes = (np.arange(d)//2) % 4
    fast = np.arange(d) % 16 < 8
    results = []
    for lane in range(4):
        ix = np.flatnonzero(lanes == lane)
        delta = np.abs(q[ix]-q[2*lane])+1
        require(int(delta.max()) < S, 'safe squares')
        radii = np.array([ceil_sqrt(d*int(x)) for x in (delta*delta).sum(axis=1)])
        lower = np.floor(S*b[ix].astype(np.float64)).astype(np.int64)-radii
        upper = np.ceil(S*b[ix].astype(np.float64)).astype(np.int64)+radii
        results.append(int(lower[fast[ix]].min())-int(upper[~fast[ix]].max()))
    require(min(results) > 0, 'clock order')
    return min(results)


def inputs():
    outcome = np.array([[[1,-1,0,1],[0,0,0,0],[-1,1,1,0],[1,0,-1,-1]]], np.float32)
    return encode(outcome, abs(outcome), np.arange(16).reshape(1, 4, 4)/15,
                  np.array([[[1,0,1,1],[0,0,1,1],[1,1,1,0],[0,1,1,1]]]))


def replay(model, x):
    h32, heads, end = model.forward(x)
    require(set(model.tensors) == model.used and model.modified == {'blocks.0.drive.weight'}, 'F32 access')
    model.used.clear()
    model.modified.clear()
    d, L = model.cfg.width, model.cfg.layers
    require(model.cfg.dt_min == .05 and model.cfg.dt_max == 1.
            and model.cfg.rms_eps == 1.e-6 and model.cfg.effective_residual_scale == L**-.5,
            'profile drift')
    bounds, radii = {}, {}

    def linear(name, z):
        A, b = model.pair(name)
        kind = name.rsplit('.',1)[-1]
        bounds[name], radius = norm_bound(A, kind in ('drive','time','gate'))
        if radius is not None:
            radii[name] = radius + int(np.ceil(S*abs(b.astype(np.float64)).max()))
        if name.endswith('.time'):
            clocks.append(clock_margin(A, b))
        elif not name.startswith('heads.'):
            require(np.count_nonzero(b) == 0, 'nonzero bias')
        else:
            require(np.abs(b).max() <= 4, 'head bias bound')
        return z @ A.astype(np.float64).T + b

    h = linear('input_projection', x[0].astype(np.float64))
    clocks, gains = [], []
    smallest, largest, min_switch = 1., 0., 1.
    err = 0.
    lo, hi = np.full(2, 1.), np.zeros(2)
    for i in range(L):
        p = f'blocks.{i}.'
        z, _ = flow.normalize(h, np.zeros_like(h))
        drive, t, gate = [linear(p+n, z) for n in ('drive','time','gate')]
        state, _ = flow.scan(drive, t, (np.full(d,.5), np.full(d,.5)))
        smallest, largest = min(smallest,float(state.min())), max(largest,float(state.max()))
        err = max(err,float(abs(state[-1]-np.stack(end[i])[:, 0]).max()))
        dt = .05+.95*expit(t)
        v = (flow.fields(drive)[2]-.25)*dt
        min_switch = min(min_switch, float(np.min(abs(abs(v)-1.e-4))))
        by_band = dt.reshape(-1, 2, 8)
        lo = np.minimum(lo, by_band.min(axis=(0,2)))
        hi = np.maximum(hi, by_band.max(axis=(0,2)))
        mixed = 6*(state[:,0]-.375)*expit(gate)
        h = h+L**-.5*linear(p+'out', mixed)
        gains.append(flow.gain(*(bounds[p+k]/S for k in ('drive','time','gate','out')), L**-.5))
    head_err = {k:float(abs(linear('heads.'+k, h)-v[0]).max()) for k,v in heads.items()}
    hidden_err = float(abs(h-h32[0]).max())
    require(set(model.tensors) == model.used and model.modified == {'blocks.0.drive.weight'}, 'P19 access')
    require(0 <= smallest <= largest <= 1 and max(hidden_err,err,*head_err.values()) < .0001,
            'physical error')
    # Keep the bound intentionally loose: absolute input <= 1, sqrt(32) <= 6.
    hidden_scaled = 6*bounds['input_projection']
    for j in range(L):
        hidden_scaled += math.ceil(15*ceil_sqrt(d)*bounds[f'blocks.{j}.out']/(4*math.isqrt(L)))
    head = max(bounds['heads.'+k] for k in heads)
    head_ceiling = (hidden_scaled*head + S*S-1)//(S*S) + 8
    maxima = {name:max(v for k,v in radii.items() if k.endswith('.'+name))/S
              for name in ('drive','time','gate')}
    require(maxima['drive'] < 4 and maxima['time'] < 32 and maxima['gate'] < 2, 'preactivation bounds')
    return dict(width=d, layers=L, tensors=len(model.used), altered=sorted(model.modified),
                manifest=model.identity, drive=model.m['edited'][0]['post'],
                input_sha256=sha256(x.tobytes()).hexdigest(), event_count=x.shape[1],
                error_hidden=hidden_err, error_heads=head_err, error_state_end=err,
                sampled_p19_range=[smallest,largest], sampled_p19_min_switch_distance=min_switch,
                sampled_dt_fast_slow_min=lo.tolist(), sampled_dt_fast_slow_max=hi.tolist(),
                exact_bound_scale=S, clock_margin_scaled=clocks, matrix_upper_scaled=bounds,
                preactivation_abs_upper=maxima, preactivation_abs_upper_scaled=radii,
                all_head_norm_ceiling=head_ceiling, hidden_norm_ceiling=(hidden_scaled+S-1)//S,
                max_beta_mu_nu_numerical=np.max(gains, axis=0).tolist())


def main():
    p = argparse.ArgumentParser()
    p.add_argument('models', type=Path)
    p.add_argument('internal', type=Path)
    p.add_argument('pins', type=Path)
    args = p.parse_args()
    runs = {}
    for x in map(json.loads, args.pins.read_text().splitlines()):
        key = x['size']
        with Local(args.models/key, args.internal/key, x['manifest']) as model:
            require(model.identity == x['parent'], 'parent')
            runs[key] = replay(model, inputs())
            runs[key]['edit_manifest'] = x['manifest']
    require(len(runs) == 3 and sum(r['tensors'] for r in runs.values()) == 784, 'tier count')
    print(json.dumps(dict(runs=runs, checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          flow_sha256=sha256(Path(flow.__file__).read_bytes()).hexdigest(),
                          python=platform.python_version(), numpy=np.__version__),
                     indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
