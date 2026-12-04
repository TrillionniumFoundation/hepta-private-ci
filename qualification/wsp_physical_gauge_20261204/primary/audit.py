"""Frozen, non-fitting physical-gauge and block-intervention diagnosis."""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import resource
import time

import numpy as np
import scipy
from scipy.linalg import expm
from scipy.special import expit, log_ndtr


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def physical(raw):
    r = np.asarray(raw, dtype=np.float64)
    b = .8 + .4 * expit(r[0])
    return dict(boundary=float(b), diffusion=float(.35 + .45 * expit(r[1])),
                gain=float(.9 * np.tanh(r[2])), drift_bias=float(.2 * np.tanh(r[3])),
                reset_plus=float(.6 * b * np.tanh(r[4])),
                reset_minus=float(.6 * b * np.tanh(r[5])),
                recovery_rate=float(.25 + 1.75 * expit(r[6])),
                reset_sd=float(b * (.06 + .06 * expit(r[7]))))


def invariant(p):
    b = p['boundary']
    return {**{k + '_over_boundary': p[k] / b for k in
               ('diffusion', 'gain', 'drift_bias', 'reset_plus', 'reset_minus', 'reset_sd')},
            'recovery_rate': p['recovery_rate']}


def stable_interval(lo, hi):
    right = lo >= 0
    a, b = np.where(right, -hi, lo), np.where(right, -lo, hi)
    small, big = log_ndtr(a), log_ndtr(b)
    return np.exp(big) * (-np.expm1(small - big))


def generator(p, drive, n=31):
    b = p['boundary']; dx = 2 * b / (n + 1)
    mu = p['drift_bias'] + p['gain'] * drive
    right = p['diffusion'] ** 2 / (2 * dx ** 2) + mu / (2 * dx)
    left = p['diffusion'] ** 2 / (2 * dx ** 2) - mu / (2 * dx)
    if min(right, left) <= 0:
        raise ValueError('positive-rate envelope')
    q = np.zeros((n + 2, n + 2), dtype=np.float64)
    for i in range(n):
        q[i, i] = -right - left
        q[i, i + 1 if i < n - 1 else n + 1] = right
        q[i, i - 1 if i else n] = left
    u = np.linspace(-1., 1., n + 2)[1:-1]
    edges = np.r_[-1., (u[:-1] + u[1:]) / 2, 1.]
    for row, key in ((n, 'reset_minus'), (n + 1, 'reset_plus')):
        z = (edges - p[key] / b) / (p['reset_sd'] / b)
        bins = stable_interval(z[:-1], z[1:]) / stable_interval(z[:1], z[-1:])
        q[row, :n] = p['recovery_rate'] * bins
        q[row, row] = -p['recovery_rate']
    return q


def gauge_lift(raw, p, c):
    out = np.array(raw, dtype=np.float64)
    z0 = (c * p['boundary'] - .8) / .4
    z1 = (c * p['diffusion'] - .35) / .45
    out[0] = math.log(z0 / (1 - z0))
    out[1] = math.log(z1 / (1 - z1))
    out[2] = math.atanh(c * p['gain'] / .9)
    out[3] = math.atanh(c * p['drift_bias'] / .2)
    return out


def norm_rows(t):
    return t / t.sum(axis=1)[:, None]


def discrepancy(a, b):
    d = np.abs(a - b)
    return dict(max_entry=float(d.max()), max_row_l1=float(d.sum(axis=1).max()))


def run(plan_path, output):
    wall = time.perf_counter(); cpu = time.process_time()
    plan = json.loads(plan_path.read_text())
    checks = []
    def check(name, ok, observed=None):
        checks.append(dict(name=name, passed=bool(ok), observed=observed))
    for item in plan['inputs']:
        if digest(item['path']) != item['sha256']:
            raise ValueError('input/source identity mismatch: ' + item['path'])
    model = json.loads(Path(plan['model']).read_text())
    reference = json.loads(Path(plan['reference']).read_text())
    spec = importlib.util.spec_from_file_location('pinned_original_joint_law', plan['law_source'])
    law_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(law_module)
    independent = law_module.IndependentLaw(reference['environment_law']['raw'], n_grid=31)
    phys = {'learned': model['core']['physical'], 'reference': reference['environment_law']['physical']}
    raws = {'learned': model['core']['raw'], 'reference': reference['environment_law']['raw']}
    q = {'learned': {int(k): np.array(v, dtype=np.float64) for k, v in model['core']['generators'].items()},
         'reference': {d: independent.generator(d) for d in (-1, 0, 1)}}
    tables = {'learned': {(x['drive'], x['dt']): np.array(x['matrix'], dtype=np.float64)
                          for x in model['core']['tables']},
              'reference': {(x['drive'], x['dt']): np.array(x['matrix'], dtype=np.float64)
                            for x in reference['tables']}}
    keys = sorted(tables['learned'], key=lambda k: (k[1], k[0]))
    check('same_12_table_coordinates', len(keys) == 12 and set(keys) == set(tables['reference']))
    reconstruction = {}
    for name in phys:
        pnew = physical(raws[name])
        pe = max(abs(pnew[k] - phys[name][k]) for k in pnew)
        ge = max(float(np.max(np.abs(generator(pnew, d) - q[name][d]))) for d in (-1, 0, 1))
        te = max(float(np.max(np.abs(expm(dt * q[name][d]) - tables[name][(d, dt)]))) for d, dt in keys)
        reconstruction[name] = dict(physical_max_abs=pe, generator_max_abs=ge, table_expm_max_abs=te)
        check(name + '_physical_reconstruction', pe <= 5e-14, pe)
        check(name + '_generator_reconstruction', ge <= 1e-10, ge)
        check(name + '_table_reconstruction', te <= 1e-11, te)
    inv = {name: invariant(p) for name, p in phys.items()}
    coordinates = []
    for k in inv['learned']:
        a, b = inv['learned'][k], inv['reference'][k]
        coordinates.append(dict(coordinate=k, learned=a, reference=b, difference=a-b,
                                relative_difference=(a-b)/abs(b) if b else None))
    gauge = []
    intervals = {}
    for name, p in phys.items():
        low = max(.8/p['boundary'], .35/p['diffusion'])
        high = min(1.2/p['boundary'], .8/p['diffusion'],
                   .9/abs(p['gain']) if p['gain'] else math.inf,
                   .2/abs(p['drift_bias']) if p['drift_bias'] else math.inf)
        intervals[name] = dict(open_lower=low, open_upper=high)
        for c in plan['scales']:
            check(name + '_gauge_scale_admissible_' + str(c), low < c < high)
            lifted = gauge_lift(raws[name], p, c); pc = physical(lifted)
            expected = {k: v if k == 'recovery_rate' else c*v for k,v in p.items()}
            pe = max(abs(pc[k] - expected[k]) for k in pc)
            ie = max(abs(invariant(pc)[k] - inv[name][k]) for k in inv[name])
            qc = {d: generator(pc, d) for d in (-1,0,1)}
            qb = {d: generator(p, d) for d in (-1,0,1)}
            ge = max(float(np.max(np.abs(qc[d]-qb[d]))) for d in (-1,0,1))
            te = max(float(np.max(np.abs(expm(dt*qc[d])-expm(dt*qb[d])))) for d,dt in keys)
            item = dict(law=name, scale=c, lifted_raw=lifted.tolist(), physical_max_abs=pe,
                        invariant_max_abs=ie, generator_max_abs=ge, transition_max_abs=te)
            gauge.append(item)
            check(name + '_gauge_' + str(c), pe<=5e-14 and ie<=5e-14 and ge<=1e-10 and te<=1e-11, item)
    u = np.r_[np.linspace(-1, 1, 33)[1:-1], -1., 1.]
    positive = (u > 0).astype(float)
    priors = {}
    for dist in plan['prior_distances']:
        m = np.zeros(33)
        m[int(np.argmin(np.abs(u[:31]-dist)))] += .5
        m[int(np.argmin(np.abs(u[:31]+dist)))] += .5
        priors[str(dist)] = m
    generator_blocks = []
    for d in (-1,0,1):
        diff = np.abs(q['learned'][d]-q['reference'][d])
        generator_blocks.append(dict(drive=d, active_max_entry=float(diff[:31].max()),
            active_max_row_l1=float(diff[:31].sum(1).max()),
            lower_reset_row_l1=float(diff[31].sum()), upper_reset_row_l1=float(diff[32].sum()),
            learned_literal_row_sum_max=float(np.max(np.abs(q['learned'][d].sum(1)))),
            reference_literal_row_sum_max=float(np.max(np.abs(q['reference'][d].sum(1))))))
    cases = []; first_hit_by_active = {}
    for active in ('learned','reference'):
        for reset in ('learned','reference'):
            for d,dt in keys:
                hybrid = np.vstack((q[active][d][:31], q[reset][d][31:]))
                trans = expm(dt*hybrid); norm = norm_rows(trans)
                target = tables['reference'][(d,dt)]; target_norm = norm_rows(target)
                killed = hybrid.copy(); killed[31:] = 0
                first = expm(dt*killed)[:,31:]
                key=(active,d,dt)
                if key in first_hit_by_active:
                    old_killed,old_first=first_hit_by_active[key]
                    check('reset_independent_first_hit_'+str(key), np.array_equal(killed,old_killed) and np.array_equal(first,old_first))
                else:
                    first_hit_by_active[key]=(killed,first)
                augmented=np.zeros((35,35));augmented[:33,:33]=hybrid
                augmented[:31,33:]=hybrid[:31,31:]
                counts=expm(dt*augmented)[:33,33:]
                minimum=float(np.min((counts-first)[:31]))
                check('count_ge_first_hit_'+str((active,reset,d,dt)), minimum>=-1e-11, minimum)
                check('finite_nonnegative_transitions_'+str((active,reset,d,dt)),
                      np.isfinite(trans).all() and trans.min()>=-1e-11 and np.max(np.abs(trans.sum(1)-1))<=1e-10)
                outputs=[]
                for dist,m in priors.items():
                    outputs.append(dict(prior_distance=float(dist), endpoint_positive=float(m@norm@positive),
                        reference_endpoint_positive=float(m@target_norm@positive),
                        endpoint_error=float(m@(norm-target_norm)@positive),
                        first_hit_lower=float(m@first[:,0]),first_hit_upper=float(m@first[:,1]),
                        expected_lower_events=float(m@counts[:,0]),expected_upper_events=float(m@counts[:,1])))
                cases.append(dict(active=active,reset=reset,drive=d,dt=dt,
                    matrix_error_vs_stored_reference=discrepancy(trans,target),
                    normalized_max_row_tv=float(np.max(np.abs(norm-target_norm).sum(1))/2),
                    max_endpoint_probability_error=float(np.max(np.abs((norm-target_norm)@positive))),
                    prior_outcomes=outputs))
    no_effects=dict(policy_forwards=0,optimizer_calls=0,gradient_steps=0,new_random_draws=0,
                   checkpoint_edits=0,production_eligible=False,fresh_model_pool_changed=False)
    result=dict(schema='hepta.fit53.physical-gauge-block-diagnosis.v1',
        status='PASS' if all(c['passed'] for c in checks) else 'DIAGNOSTIC_FAILURE',
        scope='finite benchmark generator diagnosis; no end-to-end improvement claim',
        plan_sha256=digest(plan_path), source_sha256=digest(__file__),
        python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
        reconstruction=reconstruction,invariant_coordinates=coordinates,
        admissible_gauge_intervals=intervals,gauge_samples=gauge,
        generator_block_differences=generator_blocks,interventions=cases,checks=checks,
        assertions=len(checks),passed=sum(c['passed'] for c in checks),effects=no_effects,
        wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu,
        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    output.mkdir(parents=True,exist_ok=False)
    path=output/'RESULT.json'
    path.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=result['status'],assertions=result['assertions'],passed=result['passed'],
        wall_seconds=result['wall_seconds'],cpu_seconds=result['cpu_seconds'],result_sha256=digest(path)),sort_keys=True))
    return 0 if result['status']=='PASS' else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--plan',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    raise SystemExit(run(Path(args.plan),Path(args.output)))
