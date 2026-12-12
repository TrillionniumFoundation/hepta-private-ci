"""Check margins for a conditional fixed-corner stability argument. No fitting."""
import argparse, json, math
from pathlib import Path
import numpy as np
from audit import HERE, ROOT, DIGEST, require
from order import Parameters, equity, INITIAL


def run():
    require(DIGEST(HERE/'AUDIT.json') == INITIAL, 'first audit')
    audit = json.loads((HERE/'AUDIT.json').read_text())
    data = json.loads((HERE/'GAIN_BIAS.json').read_text())
    require(data['first_audit'] == INITIAL and DIGEST(HERE/'gain_bias.py') == data['source'], 'bias audit')
    for path, sha in audit['reference'].items():
        require(DIGEST(ROOT/path) == sha, path)
    source = json.loads((ROOT/'hx_cost_boundary/cases.json').read_text())
    cfg = next(v for v in source['configurations'] if v['name'] == 'baseline')
    p = Parameters(**dict(source['base_parameters'], maturity=cfg['maturity'], liquidity=cfg['liquidity'],
                          r=3/32, delta=5/64, sigma=.25, recovery=.1))
    info = audit['physics']
    b, D, d, g, e = (info[k] for k in ('b','D','d','g','e'))
    T = math.exp(-p.r*cfg['delay']-g*cfg['reset_gap'])
    Eminmax = np.array([equity(.03+.001*j, p, b) for j in range(101)])
    Zlo = (b*math.expm1(-(1+g)*.016)+e*D*math.expm1(-(e+g)*.016))/g
    Emax = 3*max(Eminmax.max(), -Zlo)/(d*info['N_max'])
    Nmax = 3*math.exp(-g*.004)/(1-T*math.exp(-g*.004))/(d*info['M_N'])
    require(Eminmax.min() > 0 and max(Emax,Nmax) < 2.1, 'channel bound')
    rows = {}
    for arm, details in data['details'].items():
        dim = 17 if arm == 'raw_FY' else 209
        eps = audit['stationarity'][arm]['weight_gradient']+1e-9
        q = audit['self_consistency'][arm]['q_bound']
        shift = 2.1*dim*eps/(4*(1-q)*.001)
        margin = details['lower_min']-1e-6-shift
        rows[arm] = dict(dim=dim, q=q, epsilon=eps, gradient_shift=shift, remaining=margin)
    return dict(first_audit=INITIAL, bias_sha=DIGEST(HERE/'GAIN_BIAS.json'), source=DIGEST(Path(__file__)),
                absE=Emax, absN=Nmax, assumed_max=2.1, assumed_grad_error=1e-9,
                assumed_gain_error=1e-6, conditional=True, rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=HERE/'STABILITY.json')
    args = parser.parse_args()
    with args.out.open('x') as fp:
        obj = run()
        json.dump(obj, fp, sort_keys=True, allow_nan=False, indent=2)
        fp.write('\n')
    print(obj)
