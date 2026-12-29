"""Independent fixed-law Brent and derivative checks for the frozen Rust probe."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import subprocess
import time

import numpy as np
import scipy
from scipy.optimize import brentq


PROFILES = [
    [.5, .4, .15, .3, 2., .1], [.25, .8, .1, .3, 2., .1],
    [1., .35, .1, .4, 2., .2], [2., .15, .05, .25, 2., .1],
    [.5, .5, 0., 0., 2., .2], [.1, .5, .2, 1000., 1e-4, 1e-6],
    [.5, .8, .1, .5, 2., .1], [1., .5, 0., .25, 2., .2],
]


def fixed_cases():
    rng = np.random.default_rng(2977)
    cases = []
    for profile_id, p in enumerate(PROFILES):
        m, r = p[4:]
        laws = [
            ([1], [0.], 0.), ([1], [-m], -r),
            ([1, 1], [-m, 0.], -.5 * r),
            ([0, 1, 3, 0], [-m, -.5*m, -.1*m, 0.], -r),
            ([1, 999999999], [-m, 0.], 0.),
            ([999999999, 1], [-m, 0.], -.1*r),
            ([3, 6, 9], [-m/3]*3, -.3*r),
            ([3, 7, 11], [-m*(.5+1e-7), -.5*m, -m*(.5-1e-7)], -.2*r),
        ]
        for i in range(24):
            n = [4, 8, 16][i % 3]
            counts = rng.integers(0, 10000, size=n).tolist()
            counts[0] = max(1, counts[0])
            laws.append((counts, (-m*(.05+.9*rng.random(n))).tolist(), -r*float(rng.random())))
        for law_id, (counts, values, reward) in enumerate(laws):
            cases.append(dict(profile_id=profile_id, law_id=law_id, parameters=p,
                              counts=counts, values=values, reward=reward))
    return cases


def reference(case):
    dt, rho, lam, beta, bound, _ = case['parameters']
    y = np.asarray(case['values'], dtype=np.float64)
    p = np.asarray(case['counts'], dtype=np.float64)
    p /= p.sum()
    mean = float(p @ y)
    variance = float(p @ (y-mean)**2)
    rhs = mean-beta*dt*(np.sqrt(1+variance/dt)-1)+dt*case['reward']
    def equation(value):
        return (1+dt*rho)*value+dt*lam*np.log(np.cosh(value))-rhs
    value, info = brentq(equation, -bound, 0., xtol=np.nextafter(0., 1.),
                         rtol=4*np.finfo(float).eps, full_output=True)
    derivative = p*(1-beta*(y-mean)/np.sqrt(1+variance/dt))/(1+dt*rho+dt*lam*np.tanh(value))
    return dict(value=float(value), mean=mean, variance=variance,
                converged=bool(info.converged), derivative=derivative.tolist())


def qualify(probe, output):
    start = time.perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    cases = fixed_cases()
    queries = list(cases)
    checks = []
    for base_id, case in enumerate(cases):
        if case['law_id'] < 8:
            continue
        bound = case['parameters'][4]
        uplift, epsilon = bound*.001, bound*1e-5
        atom = next(i for i, count in enumerate(case['counts']) if count > 0)
        shifted = {**case, 'values': [x+uplift for x in case['values']]}
        minus, plus = list(case['values']), list(case['values'])
        minus[atom] -= epsilon
        plus[atom] += epsilon
        ids = list(range(len(queries), len(queries)+3))
        queries.extend([shifted, {**case, 'values': minus}, {**case, 'values': plus}])
        checks.append(dict(base_id=base_id, query_ids=ids, atom=atom, uplift=uplift, epsilon=epsilon))
    assert len(cases) == 256 and len(queries) == 832 and len(checks) == 192
    (output/'INPUTS.json').write_text(json.dumps(dict(cases=cases, queries=queries, checks=checks), indent=2)+'\n')
    rows = []
    for i, case in enumerate(queries):
        fields = [str(i)] + [repr(x) for x in case['parameters']+[case['reward']]]
        fields += [f'{n}:{v!r}' for n, v in zip(case['counts'], case['values'])]
        rows.append(' '.join(fields))
    request = '\n'.join(rows)+'\n'
    result = subprocess.run([str(probe)], input=request, text=True, capture_output=True, timeout=20, check=False)
    (output/'RUST_OUTPUT.tsv').write_text(result.stdout)
    (output/'RUST_STDERR.txt').write_text(result.stderr)
    if result.returncode != 0:
        report = dict(passed=False, stage='probe_execution', exit_code=result.returncode)
        (output/'QUALIFICATION.json').write_text(json.dumps(report, indent=2)+'\n')
        return report
    parsed = [line.split('\t') for line in result.stdout.splitlines()]
    assert len(parsed) == len(queries) and all(int(row[0]) == i and len(row) == 8 for i, row in enumerate(parsed))
    raw = np.asarray([[float(x) for x in row[1:]] for row in parsed])
    assert np.isfinite(raw).all()
    refs = [reference(case) for case in cases]
    base_results = []
    for i, ref in enumerate(refs):
        base_results.append(dict(base_id=i, reference=ref, rust_value=float(raw[i, 0]),
                                 root_error=abs(float(raw[i, 0])-ref['value']),
                                 mean_error=abs(float(raw[i, 1])-ref['mean']),
                                 variance_error=abs(float(raw[i, 2])-ref['variance']),
                                 implicit_residual=float(raw[i, 3])))
    derivative_results = []
    for check in checks:
        base = check['base_id']
        uplift_id, minus_id, plus_id = check['query_ids']
        dt, rho, lam = cases[base]['parameters'][:3]
        contraction = 1/(1+dt*(rho-lam))
        difference = float(raw[uplift_id, 0]-raw[base, 0])
        slope = float((raw[plus_id, 0]-raw[minus_id, 0])/(2*check['epsilon']))
        expected = refs[base]['derivative'][check['atom']]
        derivative_results.append(dict(**check, monotonicity_margin=difference,
                                       contraction_slack=contraction*check['uplift']-difference,
                                       finite_difference=slope, analytic_derivative=expected,
                                       derivative_error=abs(slope-expected)))
    maxima = {field: max(row[field] for row in base_results)
              for field in ['root_error', 'mean_error', 'variance_error', 'implicit_residual']}
    maxima.update(derivative_error=max(row['derivative_error'] for row in derivative_results),
                  monotonicity_violation=max(0., -min(row['monotonicity_margin'] for row in derivative_results)),
                  contraction_violation=max(0., -min(row['contraction_slack'] for row in derivative_results)))
    passed = all(ref['converged'] for ref in refs) and all(
        value <= (2e-7 if key == 'derivative_error' else 2e-12) for key, value in maxima.items())
    digest = hashlib.sha256()
    with probe.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            digest.update(block)
    report = dict(passed=bool(passed), base_cases=len(cases), rust_rows=len(queries),
                  derivative_checks=len(checks), maxima=maxima, base_results=base_results,
                  derivative_results=derivative_results, executable_sha256=digest.hexdigest(),
                  python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                  elapsed_seconds=time.perf_counter()-start, training_steps=0,
                  all_roundoff_error_bound=None)
    (output/'QUALIFICATION.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.probe.resolve(), args.output)
    print(json.dumps({k: v for k, v in result.items() if k not in ('base_results', 'derivative_results')}))
    raise SystemExit(0 if result['passed'] else 1)
