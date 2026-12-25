"""Run the registered finite feature comparison. Outputs are create-only."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import math
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def features(f, arm):
    t = f[:, 0]
    z = np.exp(-1.5*(1+t/2))
    if arm == 'base':
        extra = np.empty((len(t), 0))
    elif arm == 'repeat':
        extra = np.tile(t[:, None], (1, 5))
    elif arm == 'fp_raw':
        extra = np.exp(-1.5*(1+t/2)[:, None]*np.arange(1, 6))
    else:
        v = 2*(z-math.exp(-2.25))/(math.exp(-.75)-math.exp(-2.25))-1
        extra = np.polynomial.chebyshev.chebvander(v if arm == 'fp_cheb' else t, 5)[:, 1:]
    return np.column_stack((f, extra, np.ones(len(t))))


def fit(H, B, y, lam, eps):
    if lam is not None:
        edit = solve_gain_qp(H, B, y, lam, eps)
        return np.array(edit['w']), np.array(edit['u'])
    W, _, rank, _ = np.linalg.lstsq(H, np.column_stack((y, B)), rcond=None)
    if rank != len(y):
        raise ArithmeticError('Observed deficient equality design')
    v0, M = W[:, 0], W[:, 1:]
    edit = solve_gain_qp(np.zeros((len(v0), 1)), M, v0, 1., eps)
    u = np.array(edit['u'])
    return v0-M@u, u


def predict(fb, ref, Hrow, x, c, w, gains):
    row = Hrow.tolist()
    actual = fb.solve_record(row, x, w, gains)
    exact = ref.solve_fixed_point(row, w, gains, x)
    state = actual['final']['state']
    expected = exact['final']['state']
    target = ref.state(mp.mpf(c), mp.mpf(x))
    cost, bound = actual['returned_cost'], state['solution']['physical_boundary']
    dk = abs(mp.mpf(cost)-expected['cost'])/(1+abs(expected['cost'])+ref.delta)
    db = abs(mp.mpf(bound)-expected['physical_boundary'])/(1+abs(expected['physical_boundary']))
    passed = bool(actual['root_converged'] and exact['converged']
                  and actual['root_residual_normalized'] <= 2e-12
                  and exact['residual_normalized'] <= mp.mpf('1e-55')
                  and dk <= 2e-9 and db <= 2e-9
                  and all(abs(v['actual_controller_derivative']) <= fb.bounds['q_bar']+1e-12
                          and v['state']['state_minus_threshold'] >= fb.minimum_gap for v in actual['trace']))
    return dict(K=cost, B=bound, c=state['solution']['threshold'], K_ref=float(expected['cost']),
                B_ref=float(expected['physical_boundary']), K_target=float(target['cost']),
                B_target=float(target['physical_boundary']), K_error=float(abs(mp.mpf(cost)-target['cost'])),
                B_error=float(abs(mp.mpf(bound)-target['physical_boundary'])),
                K_vs_ref_scaled=float(dk), B_vs_ref_scaled=float(db),
                residual=actual['root_residual_normalized'], ref_residual=float(exact['residual_normalized']),
                calls=len(actual['trace']), ref_calls=exact['function_evaluations'], passed=passed)


def run_fold(fb, ref, design, training_B, training_y, spec, lam, held, out):
    ids = [i for i in range(6) if i != held]
    H = design[ids]
    B, y = training_B[ids], training_y[ids]
    rank = int(np.linalg.matrix_rank(H))
    sv = np.linalg.svd(H, compute_uv=False)
    start = time.perf_counter()
    w, u = fit(H, B, y, lam, fb.epsilon)
    elapsed = time.perf_counter()-start
    gains = fb.materialize_gains(u)
    q_mp = ref.q_materialized(gains, fb.bounds)
    qsafe = math.nextafter(max(fb.bounds['q_bar'], float(q_mp)), math.inf)
    residual = H@w+B@u-y
    dmax = float(np.max(np.abs(residual)))
    obj = .5*((w@w+u@u) if lam is None else residual@residual+lam*(w@w+u@u))
    theta, obj_ref, kkt, active = reference(H.tolist(), B.tolist(), y.tolist(), lam, fb.epsilon)
    perp = max(abs(mp.mpf(float(v))-r)/(1+abs(r)) for v, r in zip(np.r_[w, u], theta))
    oerr = abs(mp.mpf(float(obj))-obj_ref)/(1+abs(obj_ref))
    out.update(train=ids, held=held, rank=rank, sv=sv.tolist(), cond_retained=float(sv[0]/sv[rank-1]),
               w=w.tolist(), u=u.tolist(), w_norm=float(np.linalg.norm(w)), u_norm=float(np.linalg.norm(u)),
               design_max=dmax, objective=float(obj), kkt_scaled=float(kkt), active=active,
               coeff_vs_ref_scaled=float(perp), objective_vs_ref_scaled=float(oerr),
               q_materialized=str(q_mp), qsafe=qsafe, fit_seconds=elapsed, predictions=[])
    for i in range(6):
        if held is None or held == i:
            prediction = predict(fb, ref, design[i], spec['active_states'][i], spec['target_thresholds'][i],
                                 w.tolist(), gains)
            out['predictions'].append(dict(i=i, **prediction))
    out['passed'] = bool(kkt <= mp.mpf('1e-55') and perp <= 2e-9 and oerr <= 2e-10
                         and q_mp <= fb.bounds['q_bar']+1e-12 and q_mp <= qsafe < 1
                         and (lam is not None or (dmax <= 2e-10 and rank == len(ids)))
                         and all(p['passed'] for p in out['predictions']))


def metrics(rows, window):
    v = [r['K_error'] for r in rows]
    return dict(max_K=max(v), mae_K=math.fsum(v)/len(v), rms_K=math.sqrt(math.fsum(x*x for x in v)/len(v)),
                max_fraction=max(v)/window, max_B=max(r['B_error'] for r in rows))


def execute(report):
    global mp, np, solve_gain_qp, reference
    import mpmath as mp
    import numpy as np
    import scipy
    from hx_direct_gain_edit.feedback import FixedFeedback
    from hx_direct_gain_edit.qp import solve_gain_qp
    from hx_direct_gain_edit.oracle_physical import PhysicalOracle
    from oracle import reference
    mp.mp.dps = 80
    report['versions'] = [sys.version.split()[0], np.__version__, scipy.__version__, mp.__version__]
    roster = json.loads((ROOT/'hx_direct_gain_edit/ROSTER.json').read_bytes())
    cases = json.loads((ROOT/'hx_cost_boundary/cases.json').read_bytes())
    fb = FixedFeedback(cases, roster)
    ref = PhysicalOracle(fb.parameters, fb.config, fb.bounds)
    domain = ref.analytic_domain(fb.bounds)
    names = ['q_raw_exact_shape','rho_lower_exact_shape','binary_sigmoid_low_margin',
             'binary_sigmoid_high_margin','returned_Q_min_slack','returned_N_max_slack',
             'returned_M_N_slack','returned_M_b_slack']
    report['margins'] = {k:float(domain[k]) for k in names}
    report['window'] = fb.delta_cost
    if min(report['margins'].values()) <= 0:
        raise ArithmeticError('Invalid physical domain')
    for spec in roster['controller_data_sets']:
        targets = fb.prepare_targets(spec)
        B, y = np.array(targets['B']), np.array(targets['z'])
        label = spec['name'].split('_')[0]
        report['designs'][label] = dict(B=B.tolist(), y=y.tolist(), H={})
        for arm in ['base','repeat','fp_raw','fp_cheb','poly_cheb']:
            H = features(np.array(spec['features'], float), arm)
            report['designs'][label]['H'][arm] = H.tolist()
            for lam in roster['controller_lambdas']+([None] if arm == 'fp_cheb' else []):
                item = dict(data=label, arm=arm, ridge=lam, folds=[], passed=False)
                report['results'].append(item)
                for held in [None, *range(6)]:
                    fold = dict(held=held, passed=False)
                    item['folds'].append(fold)
                    try:
                        run_fold(fb, ref, H, B, y, spec, lam, held, fold)
                    except Exception:
                        fold['exception'] = traceback.format_exc()
                if all(f['passed'] for f in item['folds']):
                    item['full'] = metrics(item['folds'][0]['predictions'], fb.delta_cost)
                    item['loo'] = metrics([f['predictions'][0] for f in item['folds'][1:]], fb.delta_cost)
                    item['passed'] = lam is not None or (item['full']['max_K'] < 1e-8 and item['full']['max_B'] < 1e-8)
    report['actual_ops'] = fb.operation_receipt()['operations']
    report['reference_ops'] = ref.operations
    report['passed'] = bool(len(report['results']) == 22 and all(a['passed'] for a in report['results'])
                            and fb.operations['outer_root_solves'] == 264 and ref.operations['fixed_point_bisections'] == 264)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    path = HERE/'SOURCE_MANIFEST.json'
    if sha(path) != args.manifest:
        raise ValueError('Wrong manifest')
    for name, expected in json.loads(path.read_bytes())['sources'].items():
        if sha(ROOT/name) != expected:
            raise ValueError(name)
    report = dict(manifest=args.manifest, start=datetime.now(timezone.utc).isoformat(), designs={}, results=[], passed=False)
    start = time.perf_counter()
    try:
        execute(report)
    except Exception:
        report['fatal'] = traceback.format_exc()
    report['seconds'] = time.perf_counter()-start
    with args.out.open('x') as file:
        json.dump(report, file, separators=(',', ':'), allow_nan=False)
    print(report['passed'], sha(args.out), report['seconds'])
    return 0 if report['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
