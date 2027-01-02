"""Independent, finite, exact-matrix qualification. Run once in a fresh output."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'attempt_r0'
START_MONO = time.monotonic()
START_CPU = time.process_time()
OUT.mkdir(exist_ok=False)
resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
signal.signal(signal.SIGXCPU, signal.SIG_DFL)
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.alarm(40)


def encode(x):
    if isinstance(x, F):
        return {'numerator': x.numerator, 'denominator': x.denominator}
    if isinstance(x, dict):
        return {str(k): encode(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encode(v) for v in x]
    return x


def save(name, obj):
    data = (json.dumps(encode(obj), ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if len(data) > 32 << 20:
        raise RuntimeError('output exceeds frozen per-file cap')
    fd = os.open(OUT / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb') as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def file_pin(path):
    b = path.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()}


def matmul(a, b):
    rows, inner, cols = len(a), len(b), len(b[0]) if b else 0
    assert all(len(row) == inner for row in a)
    assert all(len(row) == cols for row in b)
    return tuple(tuple(sum((a[i][k] * b[k][j] for k in range(inner)), F())
                       for j in range(cols)) for i in range(rows))


def rank(rows):
    a = [list(row) for row in rows]
    if not a:
        return 0
    r = 0
    for c in range(len(a[0])):
        p = next((j for j in range(r, len(a)) if a[j][c] != 0), None)
        if p is None:
            continue
        a[r], a[p] = a[p], a[r]
        scale = a[r][c]
        a[r] = [x / scale for x in a[r]]
        for j in range(len(a)):
            if j != r:
                s = a[j][c]
                a[j] = [x - s * y for x, y in zip(a[j], a[r])]
        r += 1
        if r == len(a):
            break
    return r


def hessians(n):
    size = n + 1
    v = tuple(F((-1) ** i * (i + 1), i + 2) for i in range(size))
    return (
        ('zero', tuple(tuple(F() for j in range(size)) for i in range(size))),
        ('identity', tuple(tuple(F(i == j) for j in range(size)) for i in range(size))),
        ('signed_diagonal', tuple(tuple(F((-1) ** i * (i + 1), 3) if i == j else F()
                                        for j in range(size)) for i in range(size))),
        ('rank_one', tuple(tuple(v[i] * v[j] for j in range(size)) for i in range(size))),
        ('dense_indefinite', tuple(tuple(F(((i + 1) * (j + 1) * (i + j + 2)) % 17 - 8,
                                              1 + (i + j) % 5)
                                            for j in range(size)) for i in range(size))),
        ('posterior_mixed', tuple(tuple(F(2) if {i, j} == {0, n} else
                                           F(-3) if i == j == n else F()
                                           for j in range(size)) for i in range(size))),
    )


def physical_noise(n, active, p, sigma, delta):
    # Generic physical matrix, independent of the candidate's reconstruction.
    return tuple(tuple(sigma[i] if k == i else
                       -p * (1 - p) * delta[i] / sigma[i] if k == n else F()
                       for i in active) for k in range(n + 1))


def input_from_hessian(n, active, p, sigma, delta, h):
    noise = physical_noise(n, active, p, sigma, delta)
    q = matmul(h, noise)
    scaled = tuple(tuple(row[j] / sigma[i] for j, i in enumerate(active)) for row in q)
    informative = p not in (0, 1) and any(delta[i] for i in active)
    request = {'n': n, 'active': active, 'posterior': p, 'sigma': sigma,
               'delta': delta, 'scaled_q': scaled,
               'posterior_second': h[n][n] if informative else None,
               'inactive_cross': tuple(h[i][n] for i in range(n) if i not in active)
                                   if informative else None}
    return request, noise, q, informative


def minimality_witnesses(n, active, p, sigma, delta, noise):
    inactive = tuple(i for i in range(n) if i not in active)
    k = tuple(p * (1 - p) * delta[i] / sigma[i] ** 2 if i in active else F()
              for i in range(n)) + (F(1),)
    basis = [('posterior_second', tuple(tuple(x * y for y in k) for x in k))]
    for j in inactive:
        basis.append(('inactive_cross_' + str(j),
                      tuple(tuple((k[s] if r == j else F()) + (k[r] if s == j else F())
                                  for s in range(n + 1)) for r in range(n + 1))))
    records, flattened = [], []
    for label, h in basis:
        invisible = matmul(h, noise)
        assert all(v == 0 for row in invisible for v in row)
        selected = tuple(tuple(row[i] for i in active) for row in h)
        assert any(v != 0 for row in selected for v in row)
        flat = tuple(v for row in selected for v in row)
        flattened.append(flat)
        records.append({'label': label, 'hessian_perturbation': h,
                        'noise_projection': invisible, 'action_projection': selected,
                        'extra_measurements': (h[n][n],) + tuple(h[j][n] for j in inactive)})
    actual_rank = rank(flattened)
    assert actual_rank == n + 1 - len(active)
    assert rank([row['extra_measurements'] for row in records]) == actual_rank
    return {'n': n, 'active': active, 'posterior': p, 'sigma': sigma, 'delta': delta,
            'independent_action_projection_rank': actual_rank, 'witnesses': records}


protocol = json.loads((ROOT / 'POSTERIOR_CURVATURE_PROTOCOL_R0.json').read_text())
freeze = json.loads((ROOT / 'SOURCE_FREEZE_R0.json').read_text())
before = {row['path']: file_pin(ROOT / row['path']) for row in freeze['files']}
assert before == {row['path']: {k: row[k] for k in ('bytes', 'sha256', 'git_blob')}
                  for row in freeze['files']}
save('START.json', {'schema': 'hepta.posterior-curvature.original-start.r0',
                    'sources': before, 'protocol': protocol, 'python': sys.version,
                    'executable': sys.executable, 'wall_start_monotonic': START_MONO,
                    'limits': {str(k): resource.getrlimit(k) for k in
                               (resource.RLIMIT_CPU, resource.RLIMIT_AS, resource.RLIMIT_FSIZE)},
                    'automatic_retries': 0})
records, witnesses, rejections = [], [], []
try:
    spec = importlib.util.spec_from_file_location('frozen_posterior_curvature_candidate',
                                                 ROOT / 'posterior_curvature_contract_r0.py')
    candidate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    correction_count = 0
    informative_count = 0
    for n in (1, 2, 4):
        sigma = tuple(F(i + 2, i + 1) for i in range(n))
        drifts = (
            ('zero', tuple(F() for i in range(n))),
            ('positive', tuple(F(i + 1, 3) for i in range(n))),
            ('signed', tuple(F((-1) ** i * (i + 2), 5) for i in range(n))),
            ('last_only', tuple(F(3, 2) if i == n - 1 else F() for i in range(n))),
        )
        for mode in range(1 << n):
            active = tuple(i for i in range(n) if mode & (1 << i))
            for p in (F(), F(1), F(1, 3), F(1, 2), F(3, 4)):
                for drift_name, delta in drifts:
                    for h_name, h in hessians(n):
                        request, noise, q, informative = input_from_hessian(n, active, p, sigma, delta, h)
                        actual = candidate.recover_action_curvature(**request)
                        expected = tuple(tuple(h[k][i] for i in active) for k in range(n + 1))
                        assert actual == expected
                        directions = (tuple(F() for i in active), tuple(F(1) for i in active),
                                      tuple(F((-1) ** j * (j + 1), 7) for j, i in enumerate(active)))
                        corrections = []
                        for direction in directions:
                            full_direction = tuple((direction[active.index(i)] if i in active else F(),)
                                                   for i in range(n)) + ((F(),),)
                            direct = tuple(row[0] for row in matmul(h, full_direction))
                            observed = candidate.action_drift_correction(actual, direction)
                            assert observed == direct
                            correction_count += 1
                            corrections.append({'actual_minus_nominal': direction,
                                                'actual': observed, 'direct_full_hessian': direct})
                        informative_count += informative
                        records.append({'index': len(records), 'n': n, 'mode': mode,
                                        'drift': drift_name, 'hessian_kind': h_name,
                                        'hessian': h, 'physical_sigma': noise, 'q': q,
                                        'request': request, 'recovered_action_curvature': actual,
                                        'direct_action_curvature': expected, 'corrections': corrections})
                        if h_name == 'zero' and informative:
                            witnesses.append(minimality_witnesses(n, active, p, sigma, delta, noise))

    base_h = hessians(2)[0][1]
    base, _, _, _ = input_from_hessian(2, (0,), F(1, 3), (F(2), F(3)), (F(1), F(1)), base_h)
    bad = [
        ('zero_dimension', {'n': 0}), ('outside_dimension', {'n': 5}),
        ('boolean_dimension', {'n': True}), ('duplicate_active', {'active': (0, 0)}),
        ('unsorted_active', {'active': (1, 0)}), ('outside_active', {'active': (2,)}),
        ('posterior_negative', {'posterior': F(-1, 3)}),
        ('posterior_over_one', {'posterior': F(4, 3)}),
        ('posterior_float', {'posterior': 0.5}),
        ('zero_sigma', {'sigma': (F(), F(3))}), ('negative_sigma', {'sigma': (F(-2), F(3))}),
        ('sigma_float', {'sigma': (2.0, F(3))}), ('delta_float', {'delta': (1.0, F(1))}),
        ('q_rows', {'scaled_q': ((F(),),)}), ('q_columns', {'scaled_q': ((F(), F()),) * 3}),
        ('q_float', {'scaled_q': ((0.0,), (F(),), (F(),))}),
        ('missing_posterior_second', {'posterior_second': None}),
        ('missing_inactive_cross', {'inactive_cross': None}),
        ('wrong_inactive_count', {'inactive_cross': ()}),
        ('inactive_cross_float', {'inactive_cross': (0.0,)}),
    ]
    for label, change in bad:
        request = dict(base)
        request.update(change)
        try:
            candidate.recover_action_curvature(**request)
        except candidate.CurvatureContractError as error:
            rejections.append({'case': label, 'request': request, 'error': str(error)})
        else:
            raise AssertionError('invalid input accepted: ' + label)
    extra, _, _, _ = input_from_hessian(2, (0,), F(), (F(2), F(3)), (F(1), F(1)), base_h)
    extra['posterior_second'] = F()
    nonsymmetric, _, _, _ = input_from_hessian(2, (0, 1), F(1, 3),
                                               (F(2), F(3)), (F(1), F(1)), base_h)
    nonsymmetric['scaled_q'] = ((F(), F(1)), (F(), F()), (F(), F()))
    for label, request in [('unneeded_channel', extra), ('nonsymmetric_hessian_projection', nonsymmetric)]:
        try:
            candidate.recover_action_curvature(**request)
        except candidate.CurvatureContractError as error:
            rejections.append({'case': label, 'request': request, 'error': str(error)})
        else:
            raise AssertionError('invalid input accepted: ' + label)
    assert len(records) == protocol['expected_matrix_cases'] == 2640
    assert correction_count == protocol['expected_drift_corrections'] == 7920
    assert len(witnesses) == protocol['expected_informative_physical_states'] == 147
    assert sum(len(row['witnesses']) for row in witnesses) == protocol['expected_kernel_perturbations'] == 366
    assert informative_count == protocol['expected_cases_with_extra_channels'] == 882
    assert len(rejections) == protocol['expected_rejections'] == 22
    after = {row['path']: file_pin(ROOT / row['path']) for row in freeze['files']}
    assert after == before
    result = {'schema': 'hepta.posterior-curvature.exact-qualification.r0', 'status': 'passed',
              'matrix_cases': len(records), 'drift_corrections': correction_count,
              'cases_with_extra_channels': informative_count, 'informative_physical_states': len(witnesses),
              'kernel_perturbations': sum(len(row['witnesses']) for row in witnesses),
              'rejections': len(rejections), 'sources_before': before, 'sources_after': after,
              'wall_seconds_before_result_serialization': time.monotonic() - START_MONO,
              'cpu_seconds_before_result_serialization': time.process_time() - START_CPU,
              'maxrss_kib_before_result_serialization': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'records': records, 'minimality_witnesses': witnesses, 'rejection_records': rejections,
              'new_trajectories': 0, 'value_field_solves': 0, 'native_calls': 0,
              'owner_operations': 0, 'automatic_retries': 0}
    result_pin = save('RESULT.json', result)
    terminal = {'status': 'passed', 'result': result_pin,
                'matrix_cases': len(records), 'drift_corrections': correction_count,
                'kernel_perturbations': 366, 'rejections': 22,
                'wall_seconds_including_result_write': time.monotonic() - START_MONO,
                'cpu_seconds_including_result_write': time.process_time() - START_CPU,
                'maxrss_kib_after_result_write': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    save('CLOSED.json', terminal)
    print(json.dumps(terminal, sort_keys=True), flush=True)
except BaseException as error:
    save('FAILURE.json', {'status': 'failed', 'error_type': type(error).__name__, 'error': str(error),
                          'completed_matrix_cases': len(records), 'records': records,
                          'minimality_witnesses': witnesses, 'rejection_records': rejections,
                          'wall_seconds': time.monotonic() - START_MONO,
                          'automatic_retries': 0})
    raise
finally:
    signal.alarm(0)
