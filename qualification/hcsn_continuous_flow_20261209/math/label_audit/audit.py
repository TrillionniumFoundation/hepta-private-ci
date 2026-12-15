"""Post-fit archive audit. No training code is imported."""
import argparse, hashlib, json, math, sys, traceback
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, erfc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LB = ROOT / 'label_boundary'
sys.path.insert(0, str(ROOT))

PINS = {
    'training/inputs.bin': 'd4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8',
    'training/labels.u8': '05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7',
    'public_test/inputs.bin': '6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81',
    'public_test/labels.u8': 'd7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1',
}
SRC = {
    'hx_exact_reference.py': '076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18',
    'hx_cost_boundary/cases.json': 'be16bf9bf4090bd55baf284722161382afbef9e65fafacf195d2459355d002a6',
    'hx_direct_gain_edit/ROSTER.json': 'a82f8a0f8f2fc01216cb93af81f8852e1707988b98b555120035c663832210b7',
}
DIGEST = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
MAXABS = lambda a: float(np.max(np.abs(a)))
DICTS = ('raw', 'rbf', 'hit', 'renewal')
ARMS = ('RIDGE', 'QP', 'BCE', 'FY')


def require(condition, note):
    if not condition:
        raise ValueError(note)


def raw_data(folder):
    blocks = {}
    for filename, pin in PINS.items():
        data = (folder / filename).read_bytes()
        require(hashlib.sha256(data).hexdigest() == pin, filename)
        blocks[filename] = np.frombuffer(data, np.uint8)
    X, Y = [], []
    for part, n in [('training', 7494), ('public_test', 3498)]:
        X.append(blocks[part + '/inputs.bin'][12:].reshape(n, 16))
        Y.append(blocks[part + '/labels.u8'].reshape(n))
    split = np.r_[np.arange(7494) % 5 == 0, np.full(3498, 2)]
    x = np.vstack(X)
    y = np.concatenate(Y)
    require(x.max() <= 100 and y.max() < 10, 'data domain')
    return x, y.astype(np.int64), split


def designs(raw, fit, centers):
    expected = np.random.Generator(np.random.PCG64(20261210)).choice(np.flatnonzero(fit), 192, replace=False)
    require(np.array_equal(expected, centers) and np.all(fit[centers]), 'centers')
    x = raw.astype(np.int32)
    distances = np.empty((len(x), len(centers)))
    for start in range(0, len(x), 256):
        block = slice(start, start+256)
        diff = x[block, None, :]-x[centers]
        distances[block] = (diff**2).sum(-1)/160000
    yield 'raw', raw/100.
    yield 'rbf', np.column_stack([raw/100., np.exp(-6*distances)])
    total = np.zeros_like(distances)
    for k in range(5):
        z, t = distances+.04+k/5, (5-k)/10
        factor = math.sqrt(2*t)/4
        total += .5*(erfc((z-t/64)/factor) + np.exp(z/2)*erfc((z+t/64)/factor))
        if not k:
            yield 'hit', np.column_stack([raw/100., total])
    yield 'renewal', np.column_stack([raw/100., total])


def independent_fields(x):
    from hx_exact_reference import Parameters, boundary, equity
    roster = json.loads((ROOT/'hx_direct_gain_edit/ROSTER.json').read_text())
    cases = json.loads((ROOT/'hx_cost_boundary/cases.json').read_text())
    spec = roster['frozen_cost_cell']
    cfg = next(z for z in cases['configurations'] if z['name'] == spec['configuration_name'])
    p = Parameters(**dict(cases['base_parameters'], maturity=cfg['maturity'], liquidity=cfg['liquidity'],
                          r=3/32, delta=5/64, sigma=.25, recovery=.1))
    b, g, e = boundary(p), p.gamma, p.eta
    reset, disc = cfg['reset_gap'], math.exp(-p.r*cfg['delay'])
    xgrid, invx = np.unique(x.ravel(), return_inverse=True)
    Ex = np.array([equity(t, p, b) for t in xgrid])[invx, None]
    Ea = equity(reset, p, b)
    C = (p.recovery*b/p.maturity - (1-p.tax)*p.coupon-p.p)/p.r
    A = ((1-e)*b-e*C)/(g+e)
    D = (-(1+g)*b-g*C)/(g+e)

    def state(c):
        B, M, P = b*np.exp(c), A*np.exp(-g*c), D*np.exp(e*c)
        ext, der = B+C+M+P, B-g*M+e*P
        rho = 1-disc*np.exp(-g*(reset-c))
        return disc*Ea-ext-rho*der/g, der, rho

    lo, hi = spec['cost_threshold_interval']
    L = state(hi)[0]
    d = state(lo)[0]-L
    midpoint = brentq(lambda c: state(c)[0]-L-d/2, lo, hi, xtol=1e-16)
    wl, wh = spec['padded_bound_threshold_interval']
    S = spec['bound_safety_factor']
    qmin = ((1+g)*b*math.exp(wl)+min(0, e*(e+g)*D)*math.exp(e*wh))/S
    rho_min = state(wh)[2]
    Nmax = S*math.exp(-g*(spec['active_x_interval'][0]-wh))/rho_min
    Mmax = S*g*g*Nmax/(qmin*rho_min**2)
    scale = roster['q_max']*4/d
    require(d > 0 and qmin > 0 and rho_min > 0 and x.min() > wh, 'branch')
    info = dict(b=b, g=g, e=e, A=A, D=D, L=L, d=d, N_max=Nmax, M_N=Mmax,
                x_count=len(xgrid), x_min=x.min(), x_max=x.max(), midpoint=midpoint)

    def features(c, rows):
        cost, der, rho = state(c)
        hit = np.exp(g*(c-x[rows]))
        return cost, rho, np.stack([scale*(Ex[rows]+hit*der/g)/Nmax, -scale*(hit/rho)/Mmax])

    def evaluate(c, u):
        cost, _, channels = features(c, slice(None))
        return cost, (u[:, None, :]*channels).sum(0)

    def optimality(head, H, y, fit, w, u, a, c, v):
        out = {}
        lam = .001
        Y = np.eye(10)[y[fit]]
        if head in ('RIDGE', 'QP'):
            target = 2*Y-1
            err = a[fit]-target
            if head == 'QP':
                cuts = [brentq(lambda t: state(t)[0]-L-d*expit(z), lo, hi, xtol=1e-16)
                        for z in (-1., 1.)]
                B0 = features(np.where(Y>0, cuts[1], cuts[0]), fit)[2]
                err += (u[:, None, :]*B0).sum(0)
                grad = (B0*err).mean(axis=1)+lam*u
                vertices = np.array([[1,1],[1,14],[14,1]])/16
                out['triangle_violation'] = max(0., float(((u-vertices[:, :, None])*grad).sum(1).max()))
        else:
            err = v[fit]-Y
            if head == 'FY':
                cy, cv = np.where(Y>0, lo, hi), c[fit]
                half, center = (cv-cy)/2, (cv+cy)/2
                def gain_gradient(order):
                    grad = lam*u
                    for node, weight in zip(*np.polynomial.legendre.leggauss(order)):
                        cut = center+node*half
                        _, rho, fields = features(cut, fit)
                        Q = (1+g)*b*np.exp(cut)+e*(e+g)*D*np.exp(e*cut)
                        grad += weight*(fields*half*(-rho*Q/(g*d))).mean(axis=1)
                    return grad
                grad = gain_gradient(16)
                out['gain_quadrature_difference'] = MAXABS(grad-gain_gradient(8))
                out['box_projected'] = MAXABS(np.clip(u-grad, 1/16, 7/16)-u)
        out['weight_gradient'] = MAXABS(H[fit].T@err/len(Y)+lam*w)
        return out

    def audit(v, affine, mid, c, u, arm):
        if arm in ('RIDGE', 'BCE'):
            return dict(response_error=MAXABS(v-expit(affine)), mid_error=MAXABS(mid-affine),
                        gain_violation=MAXABS(u))
        require(c.min() > wl and c.max() < wh, 'padded threshold')
        eps = roster['epsilon']
        violations = [0., eps-u.min(), u.sum(axis=0).max()-(1-eps)]
        if arm == 'FY':
            violations.append(u.max()-7/16)
        cost, correction = evaluate(c, u)
        v_err = np.abs(v-expit(affine+correction))
        k_err = np.abs(cost-L-d*v)
        q = roster['q_max']*u.sum(axis=0)
        require(q.max() < 1 and u.min() >= 0., 'gain contractivity')
        uncertainty = float(((v_err+q*k_err/d)/(1-q)).max())
        top2 = np.partition(v, -2, axis=1)[:, -2:]
        return dict(response_error=float(v_err.max()), cost_error=float(k_err.max()),
                    mid_error=MAXABS(mid-affine-evaluate(midpoint, u)[1]),
                    threshold_violation=max(0., lo-float(c.min()), float(c.max())-hi),
                    gain_violation=float(max(violations)), q_bound=float(q.max()),
                    residual_estimate=uncertainty, near_ties=int(np.sum(top2[:,1]-top2[:,0] <= 2*uncertainty)))
    return info, audit, optimality


def replay(archive, centers, x, y, split, names, arrays, optimality, result):
    fit = split == 0
    result['center_count'] = len(centers)
    result['features'], result['stationarity'] = {}, {}
    for d, X in designs(x, fit, centers):
        moments = X[fit].astype(np.longdouble)
        mean, sd = [op(moments, axis=0).astype(float) for op in (np.mean, np.std)]
        require(sd.min() > 0, 'standard deviation')
        H = np.column_stack([(X-mean)/sd, np.ones(len(X))])
        info = {}
        for key, value in [('mean', mean), ('sd', sd)]:
            stored = archive[key+'_'+d]
            require(stored.shape == value.shape and np.isfinite(stored).all(), key)
            info[key+'_error'] = gap = MAXABS(stored-value)
            if gap > 2e-12:
                result['errors'].append([d, key, gap])
        for head in ARMS:
            name = d+'_'+head
            w = archive['W_'+name]
            require(w.shape == (H.shape[1], 10) and w.dtype == np.float64 and np.isfinite(w).all(), name)
            i = names.index(name)
            logits = np.einsum('ij,jk->ik', H, w, optimize=False)
            info[head+'_logit_error'] = gap = MAXABS(logits-arrays['a'][i])
            if gap > 5e-9:
                result['errors'].append([name, 'affine', gap])
            result['stationarity'][name] = optimality(
                head, H, y, fit, w, arrays['u'][i], logits, arrays['c'][i], arrays['v'][i])
        result['features'][d] = info


def pair(a, b, y):
    ac, bc = a == y, b == y
    win, loss = int(np.sum(ac & ~bc)), int(np.sum(~ac & bc))
    n = win + loss
    numerator = min(2**n, 2*sum(math.comb(n, k) for k in range(min(win, loss)+1)))
    with localcontext() as context:
        context.prec = 16
        p = Decimal(numerator) / Decimal(2**n)
    return dict(different=int(np.sum(a != b)), both_wrong_different=int(np.sum((a != b) & ~ac & ~bc)),
                win=win, loss=loss, discordant=n, net=win-loss,
                delta_accuracy=(win-loss)/len(y), p_exact=str(p))


def metrics(v, a, m, y):
    pred, aff, mid = [np.argmax(s, axis=1) for s in (v, a, m)]
    cm = np.zeros((10, 10), dtype=int)
    np.add.at(cm, (y, pred), 1)
    denom = cm.sum(0)+cm.sum(1)
    require(np.min(denom) > 0, 'class support')
    f1 = math.fsum(2*int(n)/int(d) for n,d in zip(cm.diagonal(), denom))/10
    error = v.copy()
    error[np.arange(len(y)), y] -= 1
    scores = dict(correct=int(cm.trace()), macro_f1=f1, brier=math.fsum((error**2).ravel())/len(y),
                  affine_disagree=int(np.sum(pred != aff)), middle_disagree=int(np.sum(pred != mid)))
    return scores, pred, dict(affine=pair(pred, aff, y), midpoint=pair(pred, mid, y))


def inspect(folder, result):
    errors = result['errors']
    for name, pin in SRC.items():
        require(DIGEST(ROOT/name) == pin, name)
    x, y, split = raw_data(folder)
    result.update(inputs=PINS, reference=SRC, split_counts=np.bincount(split).tolist(),
                  evidence={str(p.relative_to(ROOT)): DIGEST(p) for p in
                             (Path(__file__).resolve(), HERE/'PROTOCOL.md', LB/'PROTOCOL.md',
                              LB/'saved.npz', LB/'RESULT.json', LB/'SOURCE_MANIFEST.json')})
    reported_run = json.loads((LB/'RESULT.json').read_text())
    require(reported_run['saved_sha256'] == result['evidence']['label_boundary/saved.npz'], 'archive pin')
    require(reported_run['protocol_sha256'] == result['evidence']['label_boundary/SOURCE_MANIFEST.json'],
            'source manifest pin')
    source_pins = json.loads((LB/'SOURCE_MANIFEST.json').read_text())['files']
    for path, expected in source_pins.items():
        require(DIGEST(ROOT/path) == expected, path)
    result['manifest_checks'] = len(source_pins)
    metrics_record = reported_run['models']
    with np.load(LB/'saved.npz', allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in ('y', 'split', 'names', 'a', 'mid', 'u', 'c', 'v')}
    require(np.array_equal(arrays['split'], split) and np.array_equal(arrays['y'], y), 'rows')
    names = arrays['names'].astype(str).tolist()
    models = {d+'_'+a for d in DICTS for a in ARMS}
    require(len(names) == len(models) and set(names) == set(metrics_record) == models, 'roster')
    for key in ('a', 'mid', 'u', 'c', 'v'):
        data = arrays[key]
        shape = (len(names), 2 if key == 'u' else len(y), 10)
        require(data.shape == shape and data.dtype == np.float64 and np.isfinite(data).all(), key)
    require(0 <= arrays['v'].min() <= arrays['v'].max() <= 1, 'probability domain')
    result['physics'], fields, optimality = independent_fields(.03+.001*x[:, :1])
    with np.load(LB/'saved.npz', allow_pickle=False) as archive:
        replay(archive, reported_run['centers'], x, y, split, names, arrays, optimality, result)
    result['self_consistency'] = details = {}
    result['metrics'] = scores = {}
    result['pairs'] = pairs = {}
    max_gap = 0.
    for i, name in enumerate(names):
        require(np.array_equal(arrays['u'][i], metrics_record[name]['gains']), name+' gains')
        row = fields(*(arrays[key][i] for key in ('v', 'a', 'mid', 'c', 'u')), name.split('_')[-1])
        details[name] = row
        for key, tol in dict(response_error=5e-11, cost_error=5e-10, mid_error=5e-10,
                             threshold_violation=1e-12, gain_violation=1e-12).items():
            if row.get(key, 0) > tol:
                errors.append([name, key, row[key], tol])
    for split_id, part in enumerate(['training','validation','public']):
        rows = split == split_id
        scores[part], pairs[part], predictions = {}, {}, {}
        for i, name in enumerate(names):
            require(metrics_record[name][part]['n'] == int(rows.sum()), part+' count')
            got, pred, comparison = metrics(*(arrays[key][i, rows] for key in ('v', 'a', 'mid')), y[rows])
            predictions[name] = pred
            scores[part][name] = {**got, 'vs_scores': comparison}
            for key, value in got.items():
                reported = metrics_record[name][part][key]
                diff = abs(value-reported)
                max_gap = max(max_gap, diff)
                if not math.isfinite(diff) or diff > (0 if isinstance(value, int) else 1e-12):
                    errors.append([part, name, key, value, reported])
        for d in DICTS:
            for arm, baseline in [('FY','BCE'), ('QP','RIDGE'), ('FY','RIDGE'), ('QP','BCE'), ('BCE','RIDGE')]:
                a, b = d+'_'+arm, d+'_'+baseline
                pairs[part][a+' vs '+b] = pair(predictions[a], predictions[b], y[rows])
    result.update(max_metric_gap=max_gap, checked_metrics=len(names)*15,
                  total_scores=int(arrays['v'].size), feedback_scores=int(arrays['v'].size//2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('data_dir', type=Path)
    parser.add_argument('--out', type=Path, default=HERE/'AUDIT.json')
    args = parser.parse_args()
    result = dict(schema='hepta.label-readout.audit.v1', errors=[])
    with args.out.open('x') as fp:
        try:
            inspect(args.data_dir, result)
        except Exception:
            result['errors'].append(traceback.format_exc())
        result['passed'] = not result['errors']
        json.dump(result, fp, allow_nan=False, sort_keys=True, separators=(',', ':'))
        fp.write('\n')
    print(dict(passed=result['passed'], errors=result['errors'][:3]))
    return int(not result['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
