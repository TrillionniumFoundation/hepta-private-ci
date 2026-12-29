"""Frozen-grid independent F64/Frechet and 80-digit count-risk qualification."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time
import traceback

import mpmath as mp
import numpy as np
import scipy
from scipy.linalg import expm, expm_frechet
import model

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL_SHA = '44dd4cc248f3076e97e0064f208de78cb67ccfe92d5f3d86f7b8bf1ef8f68184'
ORACLE_REVISION_SHA = '2069eb6e84768738b44e51b0fe1d2b397aaddadbace8ea7147047323364f491e'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scaled(actual, reference):
    return float(np.max(np.abs(np.asarray(actual)-reference)/(1+np.abs(reference))))


def transition(h, duration, eta):
    z = math.exp(eta)
    a = np.array([[-h, .5], [z*h, -.5]])
    shift = float(np.max(np.linalg.eigvals(a).real))
    b = (a-shift*np.eye(2))*duration
    norm = float(np.linalg.norm(b, 1))
    power = max(0, math.ceil(math.log2(norm))) if norm else 0
    divisor = 2.**power
    matrix = expm(b/divisor)
    dh = expm_frechet(b/divisor, np.array([[-1., 0.], [z, 0.]])*duration/divisor,
                     compute_expm=False)
    de = expm_frechet(b/divisor, np.array([[0., 0.], [z*h, 0.]])*duration/divisor,
                     compute_expm=False)
    for _ in range(power):
        dh, de = dh@matrix+matrix@dh, de@matrix+matrix@de
        matrix = matrix@matrix
    return matrix, dh, a@matrix, de, shift*duration


def matrix_sequence(hazards, durations, a0, eta):
    width = 2+2*len(hazards)
    product, derivatives, log_scale = np.eye(2), np.zeros((width, 2, 2)), 0.
    for i, (h, t) in enumerate(zip(hazards, durations)):
        matrix, dh, dt, de, shift = transition(h, t, eta)
        propagated = np.einsum('ab,kbc->kac', matrix, derivatives)
        propagated[1] += de@product
        propagated[2+2*i] += dh@product
        propagated[3+2*i] += dt@product
        product, derivatives = matrix@product, propagated
        log_scale += shift
    initial = np.array([a0, 1-a0])
    value = product@initial
    tangent = derivatives@initial
    tangent[0] += product@np.array([1., -1.])
    mass, dmass = float(value.sum()), tangent.sum(axis=1)
    tilted = value[0]/mass
    return np.array([log_scale+math.log(mass), tilted]), np.stack(
        [dmass/mass, (tangent[:, 0]-tilted*dmass)/mass])


def oracle(h, a0, duration, eta):
    value, jacobian = matrix_sequence([h], [duration], a0, eta)
    return value, jacobian[:, [2, 0, 3, 1]]


def mp_values(args):
    h, a0, duration, eta = args
    a = mp.matrix([[-h, mp.mpf('.5')], [h*mp.exp(eta), mp.mpf('-.5')]])
    v = mp.expm(a*duration)*mp.matrix([a0, 1-a0])
    mass = v[0]+v[1]
    log_mgf = mp.mpf(0) if h == 0 or duration == 0 or eta == 0 else mp.log(mass)
    return log_mgf, v[0]/mass


def mp_reference(parameters):
    args = list(map(mp.mpf, parameters))
    values = mp_values(args)
    jacobian = [[mp.diff(lambda x, row=row, column=column:
                 mp_values(args[:column]+[x]+args[column+1:])[row], args[column])
                 for column in range(4)] for row in range(2)]
    if args[2] == 0:
        h, a0, _, eta = args
        ready_slope = -h*a0+mp.mpf('.5')*(1-a0)
        inactive_slope = h*mp.exp(eta)*a0-mp.mpf('.5')*(1-a0)
        mass_slope = ready_slope+inactive_slope
        jacobian = [[mp.mpf(0), mp.mpf(0), mass_slope, mp.mpf(0)],
                    [mp.mpf(0), mp.mpf(1), ready_slope-a0*mass_slope, mp.mpf(0)]]
    risk = jacobian[0][3] if args[3] == 0 else values[0]/args[3]
    return values, jacobian, risk


def relative_mp(actual, reference):
    if reference == 0:
        return 0. if actual == 0 else math.inf
    return float(abs(mp.mpf(float(actual))-reference)/abs(reference))


def qualify():
    started = time.perf_counter()
    if sha(HERE/'PROTOCOL.json') != PROTOCOL_SHA:
        raise ValueError('frozen protocol SHA mismatch')
    if sha(HERE/'ORACLE_REVISION_V2.json') != ORACLE_REVISION_SHA:
        raise ValueError('frozen oracle revision SHA mismatch')
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    frozen_dirs = [ROOT/'tools/hcsn/stochastic_renewal_20261229'] + [
        ROOT/'research/hcsn_rollover_theta_20261229'/name for name in
        ['torch_qualification', 'cloud_three_qualification', 'cloud_analytic_portable']]
    frozen_paths = sorted(p for d in frozen_dirs for p in d.rglob('*')
                          if p.is_file() and '__pycache__' not in p.parts)
    frozen_paths += [ROOT/'research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md']
    frozen_before = {str(p.relative_to(ROOT)): sha(p) for p in frozen_paths}
    sources = {p.name: sha(p) for p in [HERE/'model.py', Path(__file__), HERE/'PROTOCOL.json',
                                      HERE/'ORACLE_REVISION_V2.json']}
    checks, rows, mp_rows, seq_rows = [], [], [], []

    def check(name, error, tolerance, **detail):
        finite = math.isfinite(float(error))
        checks.append(dict(name=name, passed=bool(finite and error <= tolerance),
                           error=float(error) if finite else None,
                           nonfinite_error=not finite, tolerance=tolerance, **detail))

    means = {}
    grid = protocol['grid']
    for h, a0, t, eta in itertools.product(*(grid[k] for k in ['h', 'a0', 'T', 'eta'])):
        actual = model.step(h, a0, t, eta)
        value, jacobian = oracle(h, a0, t, eta)
        ev, ej = scaled(actual['value'], value), scaled(actual['jacobian'], jacobian)
        check('grid_value', ev, 5e-10, parameters=[h, a0, t, eta])
        check('grid_jacobian', ej, 1e-8, parameters=[h, a0, t, eta])
        if (h, a0, t) not in means:
            means[h, a0, t] = oracle(h, a0, t, 0.)[1][0, 3]
        mean = means[h, a0, t]
        upper = h*t*(math.expm1(eta)/eta if eta else 1.)
        log_value, tilted = actual['value']
        violation = max(0., (mean-actual['risk'])/(1+abs(mean)),
                        (actual['risk']-upper)/(1+abs(upper)),
                        (eta*mean-log_value)/(1+abs(eta*mean)),
                        (log_value-h*t*math.expm1(eta))/(1+abs(h*t*math.expm1(eta))),
                        -tilted, tilted-1)
        check('Jensen_Poisson_and_probability_bounds', violation, 2e-10)
        if eta == 0:
            check('eta_zero_mean_limit', max(abs(log_value), scaled(
                [actual['jacobian'][0, 3], actual['risk'], actual['mean_count'], tilted],
                np.array([mean, mean, mean, value[1]]))), 2e-10)
        rows.append(dict(parameters=[h, a0, t, eta], value=actual['value'].tolist(),
                         jacobian=actual['jacobian'].tolist(), oracle_value=value.tolist(),
                         oracle_jacobian=jacobian.tolist(), risk=actual['risk'],
                         mean_count=actual['mean_count'], method=actual['method'],
                         value_error=ev, jacobian_error=ej, bound_violation=violation))

    settings = protocol['oracles']['mpmath']
    with mp.workdps(settings['digits']):
        for params in itertools.product(*(settings[k] for k in ['h', 'a0', 'T', 'eta'])):
            actual = model.step(*params)
            value, jacobian, risk = mp_reference(params)
            rels = [relative_mp(actual['value'][0], value[0]), relative_mp(actual['risk'], risk)]
            rels += [relative_mp(actual['jacobian'][0, j], jacobian[0][j]) for j in range(4)]
            absolute = max(float(abs(mp.mpf(actual['value'][1])-value[1])/(1+abs(value[1]))),
                           max(float(abs(mp.mpf(actual['jacobian'][i, j])-jacobian[i][j])
                                     /(1+abs(jacobian[i][j]))) for i in range(2) for j in range(4)))
            check('mp_positive_log_risk_and_log_gradient_relative', max(rels), 5e-12,
                  parameters=list(params))
            check('mp_tilt_and_jacobian_scaled', absolute, 5e-12, parameters=list(params))
            mp_rows.append(dict(parameters=list(params), log_mgf=actual['value'][0],
                                reference_log_mgf=mp.nstr(value[0], 85), risk=actual['risk'],
                                reference_risk=mp.nstr(risk, 85),
                                relative_errors=[x if math.isfinite(x) else None for x in rels],
                                scaled_error=absolute))

    for fixture in protocol['sequences']:
        hs, ts, a0, eta = [fixture[k] for k in ['h', 'T', 'a0', 'eta']]
        actual = model.sequence(hs, ts, a0, eta)
        value, jacobian = matrix_sequence(hs, ts, a0, eta)
        mean = matrix_sequence(hs, ts, a0, 0.)[1][0, 1]
        upper = float(np.dot(hs, ts))*(math.expm1(eta)/eta if eta else 1.)
        check('sequence_matrix_product_value', scaled(actual['value'], value), 2e-9)
        check('sequence_total_jacobian', scaled(actual['jacobian'], jacobian), 2e-9)
        check('sequence_Jensen_Poisson', max(0., (mean-actual['risk'])/(1+abs(mean)),
              (actual['risk']-upper)/(1+abs(upper))), 2e-10)
        seq_rows.append(dict(fixture=fixture, columns=actual['columns'], value=actual['value'].tolist(),
                             jacobian=actual['jacobian'].tolist(), reference_value=value.tolist(),
                             reference_jacobian=jacobian.tolist(), risk=actual['risk'],
                             physical_mean=mean))

    control = protocol['negative_control']
    hs, ts, a0, eta = [control[k] for k in ['h', 'T', 'a0', 'eta']]
    correct = model.sequence(hs, ts, a0, eta)['value'][0]
    physical, wrong = a0, 0.
    for h, t in zip(hs, ts):
        local = model.step(h, physical, t, eta)
        wrong += local['value'][0]
        physical = local['physical_ready']
    excess = wrong-correct
    check('physical_ready_wrong_composition_detected', 0. if excess > .001 else 1., 0.)
    invalid = []
    for column, high in enumerate([1., 1., 1000., 8.]):
        for bad in [-1e-10, high+1e-10, float('nan'), float('inf')]:
            values = [.5, .4, .2, .2]; values[column] = bad
            invalid.append(lambda values=values: model.step(*values))
    invalid += [lambda: model.sequence([], [], .4, .2),
                lambda: model.sequence([.5], [1., 2.], .4, .2),
                lambda: model.sequence([[.5]], [[1.]], .4, .2),
                lambda: model.sequence([.5], [1.], .4, 9.)]
    for index, operation in enumerate(invalid):
        rejected = False
        try:
            operation()
        except ValueError:
            rejected = True
        check('invalid_input_'+str(index), 0. if rejected else 1., 0.)
    frozen_after = {str(p.relative_to(ROOT)): sha(p) for p in frozen_paths}
    check('old_lift_and_cloud_material_unchanged', 0. if frozen_before == frozen_after else 1., 0.)
    check('source_unchanged', 0. if all(sha(HERE/name) == digest for name, digest in sources.items()) else 1., 0.)
    return dict(schema='hepta.renewal-risk.qualification.v1', oracle_revision=2, checked=len(checks),
                passed=sum(c['passed'] for c in checks), all_checks_passed=all(c['passed'] for c in checks),
                failures=[c for c in checks if not c['passed']], checks=checks,
                grid_cases=len(rows), grid=rows, mp_cases=len(mp_rows), mpmath=mp_rows,
                sequences=seq_rows, negative_control=dict(correct_log_mgf=correct,
                wrong_log_mgf=wrong, excess=excess, required_excess=.001),
                environment=dict(python=platform.python_version(), numpy=np.__version__,
                                 scipy=scipy.__version__, mpmath=mp.__version__),
                source_sha256=sources, frozen_before_sha256=frozen_before,
                frozen_after_sha256=frozen_after, elapsed_seconds=time.perf_counter()-started,
                scope=protocol['scope'], risk_derivative_scope=protocol['risk'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=HERE/'RESULTS.local.v1.json')
    output = parser.parse_args().output
    if output.exists():
        raise FileExistsError('fresh output path required')
    try:
        report = qualify()
    except Exception:
        report = dict(schema='hepta.renewal-risk.qualification.v1', all_checks_passed=False,
                      fatal_error=traceback.format_exc(), protocol_sha256=sha(HERE/'PROTOCOL.json'))
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ['checked','passed','grid_cases','mp_cases',
                                         'all_checks_passed','elapsed_seconds','fatal_error'] if k in report}, indent=2))
    raise SystemExit(0 if report['all_checks_passed'] else 1)
