"""Post-hoc decomposition of continuous FY gradients at the saved training responses."""
import argparse, json, math
from pathlib import Path

import numpy as np

from audit import HERE, ROOT, LB, DIGEST, require, raw_data
from order import INITIAL, Parameters, equity


def run(folder):
    require(DIGEST(HERE/'AUDIT.json') == INITIAL, 'initial score audit')
    audit = json.loads((HERE/'AUDIT.json').read_text())
    require(DIGEST(LB/'saved.npz') == audit['evidence']['label_boundary/saved.npz'], 'archive')
    for file, sha in audit['reference'].items():
        require(DIGEST(ROOT/file) == sha, file)
    raw, labels, split = raw_data(folder)
    fit = split == 0
    Y = np.eye(10)[labels[fit]]
    x = .03+.001*raw[fit, :1]
    source = json.loads((ROOT/'hx_cost_boundary/cases.json').read_text())
    cfg = next(v for v in source['configurations'] if v['name'] == 'baseline')
    roster = json.loads((ROOT/'hx_direct_gain_edit/ROSTER.json').read_text())
    lo, hi = roster['frozen_cost_cell']['cost_threshold_interval']
    p = Parameters(**dict(source['base_parameters'], maturity=cfg['maturity'], liquidity=cfg['liquidity'],
                          r=3/32, delta=5/64, sigma=.25, recovery=.1))
    info = audit['physics']
    b, D, d, g, e = (info[k] for k in ('b','D','d','g','e'))
    T = math.exp(-p.r*cfg['delay']-g*cfg['reset_gap'])
    sE, sN = [4*roster['q_max']/(d*info[k]) for k in ('N_max', 'M_N')]
    E = np.array([equity(.03+.001*j, p, b) for j in range(101)])[raw[fit, :1]]
    h = np.exp(-g*x)
    # Z(c) is the coefficient multiplying h in the field U.
    Z = [(0., -(b+e*D)/g), (1+g, b/g), (e+g, e*D/g)]
    K = [(1., -(1+g)*b/g), (e, -(e+g)*D/g), (1+g, T*b/g), (e+g, T*e*D/g)]
    def integral(c):
        z = sum(u*math.exp((j+k)*hi)*k*w*np.expm1((j+k)*(c-hi))/(j+k)
                for j,u in Z for k,w in K)
        n = -sum(u*math.exp(j*hi)*np.expm1(j*(c-hi)) for j,u in Z)
        return z/d, n/d
    barZ, barN = integral(lo)
    rho = 1-T*math.exp(g*lo)
    Q = (1+g)*b*math.exp(hi)+e*(e+g)*D*math.exp(e*hi)
    m = np.array([sE*d*math.exp(g*lo)/rho, sN*d*g*g*math.exp(g*lo)/(rho**3*Q)])
    plus = np.stack([sE*(E+h*barZ), -sN*h*barN])
    details = {}
    with np.load(LB/'saved.npz', allow_pickle=False) as ar:
        names, us, vs, cs = [ar[k] for k in ('names','u','v','c')]
    for i, name in enumerate(names.tolist()):
        if not name.endswith('_FY'):
            continue
        u, v, c = us[i], vs[i, fit], cs[i, fit]
        require(np.all(u[0] == 1/16) and np.all(u[1] == 7/16), name)
        z, n = integral(c)
        r = ((v-Y)*plus).mean(axis=1)
        correction = np.stack([sE*h*(z-v*barZ), -sN*h*(n-v*barN)]).mean(axis=1)
        floor = m[:,None]*(h*v*(1-v)).mean(axis=0)/2
        penalty = .001*u
        grad = r+correction+penalty
        lower = np.array([[1],[-1]])*(r+penalty)+floor
        details[name] = dict(residual=r.tolist(), curvature=correction.tolist(),
                             penalty=penalty.tolist(), gradient=grad.tolist(),
                             signed_gradient_lower=lower.tolist(), positive_lower=int((lower>0).sum()),
                             lower_min=float(lower.min()), signed_min=float(min(grad[0].min(), -grad[1].max())),
                             curvature_slack_min=float((np.abs(correction)-floor).min()))
    return dict(first_audit=INITIAL, source=DIGEST(Path(__file__)), m=m.tolist(), details=details)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('data_dir', type=Path)
    parser.add_argument('--out', type=Path, default=HERE/'GAIN_BIAS.json')
    args = parser.parse_args()
    with args.out.open('x') as fp:
        obj = run(args.data_dir)
        json.dump(obj, fp, sort_keys=True, separators=(',',':'), allow_nan=False)
        fp.write('\n')
    for k,v in obj['details'].items():
        print(k, v['positive_lower'], v['lower_min'], v['signed_min'], v['curvature_slack_min'])
