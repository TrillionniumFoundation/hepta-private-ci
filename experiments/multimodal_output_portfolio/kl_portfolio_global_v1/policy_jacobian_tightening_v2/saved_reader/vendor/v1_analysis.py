#!/usr/bin/env python3
"""Enclose mathematical optimal-policy Jacobians from pinned saved KL intervals.

Standard library only; no candidate import, exp/log, optimizer, model or FD.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time
import traceback
import zipfile

ARCHIVE_PIN = {"bytes": 729670, "sha256": "679d1e9857781fb9ca80c630a24694fe2a07679cc1fb941434f2e35d497e0e8c"}
FULL_RETURN_PIN = {"bytes": 393907, "sha256": "ca027c242830f184c356efc280c3e90e7cfd242578675763a4f762f98859bd0c"}
READER_RESULT_PIN = {"bytes": 961, "sha256": "14717f9ecd32ce1a9e7c898015705e457a86f80fd6c946b3405fa4c897626cf6"}
READER_SOURCE_SHA = "97ceabb7889e941e95771d82ab41f1d9fed9495518dfce2d7518a63e4f47ead4"
RESIDUAL_RESULT_PIN = {"bytes": 511, "sha256": "15a49bf50dfb42c1083d2407e61e5a98afe7809c1b8d18d60792f4315a39f13f"}
RESIDUAL_BOUNDS_PIN = {"bytes": 33410, "sha256": "f33c947888f52865761c4920d2ef148e453cd89e88f33a5dff3bb5f65587a798"}
RESIDUAL_SOURCE_SHA = "ad4dfd372da901a1d26e6f7d44f8e9a35c7b6cb2a97a0d61343b753aa8c60ea8"
CASES = ('C01', 'C02', 'C03', 'C04', 'C05')
SCALE = 1 << 192
MAX_BITS = 16384
FILE_CAP, TOTAL_CAP = 1 << 20, 12 << 20


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pairs(items):
    answer = {}
    for key, value in items:
        if key in answer:
            raise ValueError('Duplicate JSON key')
        answer[key] = value
    return answer


def parse(raw):
    def nonfinite(value):
        raise ValueError('Nonfinite JSON ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def read_pin(path, expected):
    with Path(path).open('rb') as handle:
        raw = handle.read(expected['bytes'] + 1)
    if identity(raw) != expected:
        raise ValueError('Saved original identity mismatch: ' + str(path))
    return raw


def fraction(value):
    if type(value) is not dict or set(value) != {'$fraction'}:
        raise ValueError('Expected original exact fraction')
    parts = value['$fraction']
    if type(parts) is not list or len(parts) != 2 or any(type(x) is not str or not 1 <= len(x) <= 4096 for x in parts):
        raise ValueError('Fraction word shape/cap')
    n, d = map(int, parts)
    if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > MAX_BITS:
        raise ValueError('Fraction denominator/bit cap')
    value = F(n, d)
    if value.numerator != n or value.denominator != d:
        raise ValueError('Noncanonical saved fraction')
    return value


def tuple_values(value, decoder):
    if type(value) is not dict or set(value) != {'$tuple'} or type(value['$tuple']) is not list:
        raise ValueError('Expected original typed tuple')
    if not 1 <= len(value['$tuple']) <= 5:
        raise ValueError('Fixed finite support cap')
    return tuple(decoder(x) for x in value['$tuple'])


@dataclass(frozen=True)
class I:
    lo: F
    hi: F

    def __post_init__(self):
        if type(self.lo) is not F or type(self.hi) is not F or self.lo > self.hi:
            raise ValueError('Ordered rational interval required')


def interval(value):
    if type(value) is not dict or set(value) != {'$interval'}:
        raise ValueError('Expected saved interval')
    parts = value['$interval']
    if type(parts) is not list or len(parts) != 2:
        raise ValueError('Saved interval shape')
    return I(fraction(parts[0]), fraction(parts[1]))


def point(x):
    x = F(x)
    return I(x, x)


def outward(lo, hi):
    """Exact floor/ceil to 2^-192, no floating-point or transcendental call."""
    if lo > hi:
        raise ValueError('Reversed arithmetic interval')
    return I(F((lo.numerator * SCALE) // lo.denominator, SCALE),
             F(-((-hi.numerator * SCALE) // hi.denominator), SCALE))


def add(x, y):
    return outward(x.lo + y.lo, x.hi + y.hi)


def neg(x):
    return I(-x.hi, -x.lo)


def sub(x, y):
    return add(x, neg(y))


def mul(x, y):
    ends = (x.lo * y.lo, x.lo * y.hi, x.hi * y.lo, x.hi * y.hi)
    return outward(min(ends), max(ends))


def div(x, y):
    if y.lo <= 0 <= y.hi:
        raise ValueError('Interval division includes zero')
    return mul(x, I(min(1 / y.lo, 1 / y.hi), max(1 / y.lo, 1 / y.hi)))


def meet(x, y):
    return I(max(x.lo, y.lo), min(x.hi, y.hi))


def total(values):
    result = point(0)
    for value in values:
        result = add(result, value)
    return result


def dot(x, y):
    if len(x) != len(y):
        raise ValueError('Dot-product dimension')
    return total(mul(a, b) for a, b in zip(x, y))


def matrix_product(x, y):
    n = len(x)
    if any(len(row) != n for row in x + y) or len(y) != n:
        raise ValueError('Square finite-action matrix')
    return [[dot(x[i], [y[k][j] for k in range(n)]) for j in range(n)] for i in range(n)]


def decode_case(case):
    context, candidate = case['context'], case['candidate']
    problem = context['problem']
    q = tuple_values(problem['Q'], fraction)
    prior = tuple_values(problem['prior'], fraction)
    p = tuple_values(candidate['portfolio'], fraction)
    a = tuple_values(context['a'], interval)
    kl = tuple_values(candidate['kl_terms'], interval)
    eta, tau = fraction(problem['eta']), fraction(problem['tau'])
    n = len(p)
    if not (len(q) == len(prior) == len(a) == len(kl) == n and n in (3, 5)
            and all(x > 0 for x in p + prior) and sum(p, F()) == sum(prior, F()) == 1
            and eta > 0 and tau > 0 and all(0 < x.lo <= x.hi <= 1 for x in a)):
        raise ValueError('Fixed saved case prerequisites')
    m, maximum = min(x.lo for x in a), max(x.hi for x in a)
    gamma = tau - (maximum - m) ** 2 / (4 * eta * m * maximum)
    # The accepted reader bound each original term to p_i*log(p_i/prior_i).
    logs = tuple(div(term, point(pi)) for term, pi in zip(kl, p))
    return q, prior, p, a, logs, eta, tau, m, maximum, gamma


def enclosure(q, p, a, logs, eta, tau, m, maximum, gamma, distance, optimum):
    n = len(p)
    probabilities = [I(max(F(0), pi - distance / 2), min(F(1), pi + distance / 2)) for pi in p]
    s = meet(dot(probabilities, a), I(m, maximum))
    w = [div(ai, s) for ai in a]
    r = [meet(mul(pi, wi), I(F(0), F(1))) for pi, wi in zip(probabilities, w)]
    v = [sub(ri, pi) for ri, pi in zip(r, probabilities)]
    var_expression = sub(total(mul(pi, mul(wi, wi)) for pi, wi in zip(probabilities, w)), point(1))
    zeta = meet(sub(point(1), div(var_expression, point(eta * tau))), I(gamma / tau, F(1)))
    t, bq = [], []
    for i in range(n):
        trow, brow = [], []
        for j in range(n):
            covariance = sub(probabilities[i] if i == j else point(0), mul(probabilities[i], probabilities[j]))
            rank_one = div(mul(v[i], v[j]), mul(point(eta * tau * tau), zeta))
            trow.append(add(div(covariance, point(tau)), rank_one))
            brow.append(mul(w[i], sub(point(int(i == j)), r[j])))
        t.append(trow)
        bq.append(brow)
    mean_r_q = dot(r, [point(x) for x in q])
    b_eta = [mul(wi, add(point(1 / (eta * eta)), div(sub(point(qi), mean_r_q), point(eta))))
             for qi, wi in zip(q, w)]
    if optimum:
        limit = (maximum - m) / (eta * tau * m)
        tau_logs = []
        for pi, box, saved_log in zip(p, probabilities, logs):
            bound = I(-limit, limit)
            if box.lo > 0:
                displacement = max(pi - box.lo, box.hi - pi) / box.lo
                bound = meet(bound, add(saved_log, I(-displacement, displacement)))
            tau_logs.append(bound)
        log_method = 'optimal-stationarity global bound, intersect saved-log mean-value enclosure when lower probability is positive'
    else:
        tau_logs = list(logs)
        log_method = 'original hat-p log intervals only; no optimal-stationarity contraction'
    return {'probability_box': probabilities, 'S': s, 'W': w, 'R': r, 'V': v, 'zeta': zeta,
            'T': t, 'B_Q': bq, 'b_eta': b_eta, 'tau_log_intervals': tau_logs,
            'tau_log_method': log_method, 'Q': matrix_product(t, bq),
            'prior_logits': [[mul(point(tau), x) for x in row] for row in t],
            'eta': [dot(row, b_eta) for row in t],
            'tau': [neg(dot(row, tau_logs)) for row in t]}


def error_bound(real, estimate):
    return max(abs(real.lo - estimate.hi), abs(real.hi - estimate.lo))


def errors(real, estimate):
    report = {}
    for key in ('Q', 'prior_logits'):
        values = [[error_bound(a, b) for a, b in zip(x, y)] for x, y in zip(real[key], estimate[key])]
        norm = max(sum((row[j] for row in values), F()) for j in range(len(values)))
        report[key] = {'entrywise_absolute_upper': values, 'induced_one_norm_upper': norm,
                       'VJP_infinity_error_coefficient_for_output_adjoint_infinity_norm': norm}
    for key in ('eta', 'tau'):
        values = [error_bound(a, b) for a, b in zip(real[key], estimate[key])]
        report[key] = {'entrywise_absolute_upper': values, 'derivative_L1_upper': sum(values, F()),
                       'scalar_VJP_error_coefficient_for_output_adjoint_infinity_norm': sum(values, F())}
    return report


def containment_checks(result, q, prior, tau):
    checks = []
    for label in ('optimum', 'hat_formula'):
        values = result[label]
        n = len(q)
        for key in ('Q', 'prior_logits'):
            for i in range(n):
                for direction, terms in (('row', values[key][i]), ('column', [row[i] for row in values[key]])):
                    s = total(terms)
                    checks.append({'name': f'{label}.{key}.{direction}{i}.sum_contains_zero', 'passed': s.lo <= 0 <= s.hi})
        for key in ('eta', 'tau'):
            s = total(values[key])
            checks.append({'name': f'{label}.{key}.sum_contains_zero', 'passed': s.lo <= 0 <= s.hi})
    if len(set(q)) == 1:
        # Exact identity, independent of optimizer or transcendental recomputation.
        for i in range(len(q)):
            for j in range(len(q)):
                cp = (prior[i] if i == j else F()) - prior[i] * prior[j]
                for key, truth in (('Q', cp / tau), ('prior_logits', cp)):
                    value = result['optimum'][key][i][j]
                    checks.append({'name': f'constant_Q.{key}.{i}.{j}', 'passed': value.lo <= truth <= value.hi})
            for key in ('eta', 'tau'):
                value = result['optimum'][key][i]
                checks.append({'name': f'constant_Q.{key}.{i}', 'passed': value.lo <= 0 <= value.hi})
    return checks


def analyze_case(case, residual):
    q, prior, p, a, logs, eta, tau, m, maximum, gamma = decode_case(case)
    if fraction(residual['gamma_lower']) != gamma:
        raise ValueError('Residual/source gamma identity')
    prior_gap = fraction(case['objective_gap_upper'])
    if prior_gap != fraction(residual['previous_global_gap_upper']):
        raise ValueError('Saved global gap identity')
    result = {'actions': len(p), 'Q_original': q, 'prior_original': prior, 'hat_p_original': p,
              'a_original': a, 'hat_log_intervals': logs, 'eta_original': eta, 'tau_original': tau,
              'm_lower': m, 'M_upper': maximum, 'gamma_lower': gamma,
              'original_global_gap_upper': prior_gap, 'candidate_or_transcendental_calls': 0,
              'formula_at_hat_is_not_program_derivative': True}
    if gamma <= 0:
        if residual['unique_optimum_from_sufficient_condition'] is not False or residual['stationarity_distribution_l1_upper'] is not None:
            raise ValueError('Unsupported nonpositive-gamma inference')
        result.update({'status': 'NO_GUARANTEE_FROM_THIS_SUFFICIENT_CONDITION',
                       'distance_L1_upper': None, 'optimum': None, 'hat_formula': None, 'error_bounds': None})
        return result
    epsilon = fraction(residual['epsilon_upper'])
    distance = fraction(residual['stationarity_distribution_l1_upper'])
    if residual['unique_optimum_from_sufficient_condition'] is not True or epsilon < 0 or distance != min(F(2), epsilon / gamma):
        raise ValueError('Saved rigorous stationarity distance')
    if not 0 <= distance <= 2:
        raise ValueError('Probability L1 domain')
    actual = enclosure(q, p, a, logs, eta, tau, m, maximum, gamma, distance, True)
    approximate = enclosure(q, p, a, logs, eta, tau, m, maximum, gamma, F(0), False)
    result.update({'status': 'STRICT_OPTIMUM_JACOBIAN_ENCLOSURE', 'distance_L1_upper': distance,
                   'epsilon_upper': epsilon, 'optimum': actual, 'hat_formula': approximate,
                   'error_bounds': errors(actual, approximate)})
    return result


def exact(value):
    if type(value) is F:
        return {'$fraction': [str(value.numerator), str(value.denominator)]}
    if type(value) is I:
        return {'$interval': [exact(value.lo), exact(value.hi)]}
    if isinstance(value, (tuple, list)):
        return [exact(x) for x in value]
    if type(value) is dict:
        return {key: exact(item) for key, item in value.items()}
    if value is None or type(value) in (bool, int, str, float):
        return value
    raise TypeError(type(value).__name__)


class Store:
    def __init__(self, root):
        self.root = root
        self.bytes = 0
        self.members = []

    def write(self, name, value):
        if '/' in name or '\\' in name or name in ('', '.', '..'):
            raise ValueError('Flat owned filename')
        raw = (json.dumps(exact(value), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        if len(raw) > FILE_CAP or self.bytes + len(raw) > TOTAL_CAP or len(self.members) >= 48:
            raise ValueError('Bounded result storage')
        path = self.root / name
        with path.open('xb') as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        descriptor = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        if path.read_bytes() != raw:
            raise IOError('Complete output readback')
        record = {'path': name, **identity(raw)}
        self.bytes += len(raw)
        self.members.append(record)
        return record


def admit(args):
    paths = [(args.archive, ARCHIVE_PIN), (args.reader_result, READER_RESULT_PIN),
             (args.residual_result, RESIDUAL_RESULT_PIN), (args.residual_bounds, RESIDUAL_BOUNDS_PIN)]
    raw = [read_pin(path, expected) for path, expected in paths]
    reader, residual_result, residual_bounds = map(parse, raw[1:])
    if not (reader['passed'] is True and reader['error'] is None and reader['finalization_errors'] == []
            and reader['ordinary_audit_checks'] == 14768 and reader['source']['sha256'] == READER_SOURCE_SHA
            and reader['candidate_imports'] == reader['new_exp_log_calls'] == reader['optimizer_reruns'] == 0):
        raise ValueError('Prior actual reader admission')
    if not (residual_result['passed'] is True and residual_result['error'] is None
            and residual_result['source_before_after_equal'] is True
            and residual_result['source']['sha256'] == RESIDUAL_SOURCE_SHA
            and residual_result['candidate_imports'] == residual_result['new_exp_log_calls'] == residual_result['optimizer_calls'] == 0
            and {k: residual_result['report'][k] for k in ('bytes', 'sha256')} == RESIDUAL_BOUNDS_PIN
            and residual_bounds['archive'] == ARCHIVE_PIN and residual_bounds['full_return'] == FULL_RETURN_PIN
            and residual_bounds['independent_reader_result'] == READER_RESULT_PIN):
        raise ValueError('Prior stationarity actual admission')
    with zipfile.ZipFile(args.archive) as archive:
        members = archive.infolist()
        if len(members) != 21 or len({item.filename for item in members}) != 21:
            raise ValueError('Exact known original ZIP member count')
        member = archive.getinfo('child/FULL_RETURN.json')
        if member.file_size != FULL_RETURN_PIN['bytes']:
            raise ValueError('Full original return member size')
        full_raw = archive.read(member)
    if identity(full_raw) != FULL_RETURN_PIN:
        raise ValueError('Full original return identity')
    full = parse(full_raw)
    if full['passed'] is not True or set(full['case_results']) != set(CASES):
        raise ValueError('Fixed actual cases')
    rows = residual_bounds['cases']
    if [row['case'] for row in rows] != list(CASES):
        raise ValueError('Fixed residual case ordering')
    return full['case_results'], {row['case']: row for row in rows}, paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--reader-result', type=Path, required=True)
    parser.add_argument('--residual-result', type=Path, required=True)
    parser.add_argument('--residual-bounds', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    store = Store(args.output)
    source_path = Path(__file__)
    source_before = identity(source_path.read_bytes())
    store.write('REQUEST.json', {'schema': 'ndu.kl-jacobian.saved-readback.request.v1',
                'source': source_before, 'arguments': {k: str(v.resolve()) for k, v in vars(args).items()},
                'cases': CASES, 'arithmetic': 'Fraction, outward dyadic interval arithmetic at 192 bits',
                'CPU_soft_hard_seconds': [20, 25], 'wall_alarm_seconds': 30, 'AS_bytes': 268435456,
                'candidate_imports': 0, 'exp_log_calls': 0, 'optimizer_calls': 0})
    started = time.monotonic()
    error = None
    finalization_errors = []
    requested = returned = retained = 0
    case_returns, checks, paths = [], [], []
    try:
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
        def timeout(*_):
            raise TimeoutError('30 second saved-readback wall cap')
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(30)
        cases, residuals, paths = admit(args)
        store.write('INPUTS_BEFORE.json', [{'path': str(path.resolve()), **expected} for path, expected in paths])
        for name in CASES:
            store.write(name + '.REQUEST.json', {'case': name, 'original_case': cases[name],
                        'original_residual_case': residuals[name], 'full_return': FULL_RETURN_PIN,
                        'residual_bounds': RESIDUAL_BOUNDS_PIN})
            requested += 1
            try:
                value = analyze_case(cases[name], residuals[name])
            except BaseException as exc:
                store.write(name + '.EXCEPTION.json', {'type': type(exc).__name__, 'message': str(exc),
                                                     'traceback': traceback.format_exc()})
                raise
            returned += 1
            # Persist and fully reread the typed return BEFORE consistency assertions.
            return_pin = store.write(name + '.RETURN.json', value)
            retained += 1
            case_returns.append({'case': name, 'status': value['status'], 'return': return_pin})
            if value['optimum'] is not None:
                case_checks = containment_checks(value, value['Q_original'], value['prior_original'], value['tau_original'])
                checks.extend({'case': name, **check} for check in case_checks)
                store.write(name + '.CHECKS.json', case_checks)
                if not all(check['passed'] is True for check in case_checks):
                    raise AssertionError('Exact invariance/constant-Q containment')
        if requested != 5 or returned != 5 or retained != 5 or [x['case'] for x in case_returns if x['status'].startswith('NO_GUARANTEE')] != ['C02']:
            raise AssertionError('Fixed five cases and C02 sufficient-condition boundary')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        try:
            after = [{'path': str(path.resolve()), **identity(read_pin(path, expected))} for path, expected in paths]
            store.write('INPUTS_AFTER.json', after)
            source_after = identity(source_path.read_bytes())
            store.write('SOURCE_AFTER.json', {'before': source_before, 'after': source_after,
                        'equal': source_before == source_after})
            if source_before != source_after:
                raise ValueError('Analysis source changed')
        except BaseException as exc:
            finalization_errors.append({'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
    report = {'schema': 'ndu.kl-policy-jacobian.saved-enclosure.v1',
              'passed': error is None and not finalization_errors, 'error': error,
              'finalization_errors': finalization_errors, 'source': source_before,
              'case_analysis_requests': requested, 'case_analysis_returns': returned,
              'durably_retained_case_returns': retained,
              'case_returns': case_returns, 'ordinary_containment_checks': len(checks),
              'wall_seconds': time.monotonic() - started,
              'cpu_seconds': {'user': resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                              'system': resource.getrusage(resource.RUSAGE_SELF).ru_stime},
              'max_rss_KiB_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'candidate_imports': 0, 'new_exp_log_calls': 0, 'optimizer_calls': 0,
              'FD_model_native_calls': 0, 'new_scientific_cases': 0,
              'scope': 'Saved intervals and proved arithmetic consequences; hat formula is not a solver-program derivative',
              'archive_original_formal_normal_admitted_externally': True}
    store.write('CHECKS.json', checks)
    result_pin = store.write('RESULT.json', report)
    store.write('FILE_MANIFEST.json', {'members': list(store.members),
                                     'file_bytes_before_manifest': store.bytes, 'all_files_full_readback': True})
    print(json.dumps({'passed': report['passed'], 'result': result_pin, 'error': error,
                      'finalization_errors': finalization_errors}, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
