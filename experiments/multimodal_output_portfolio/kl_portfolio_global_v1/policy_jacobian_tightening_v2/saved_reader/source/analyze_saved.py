#!/usr/bin/env python3
"""Bounded saved-interval Jacobian tightening; root alone executes this entry.

One byte-pinned pure analysis helper import. No candidate, exp/log, optimizer,
finite difference, native, model, target, cloud or Git call.
"""
from __future__ import annotations
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
from types import SimpleNamespace
import zipfile

PACKAGE = Path(__file__).resolve().parents[1]
HELPER_PIN = {'bytes': 22680, 'sha256': '268aa8ed0f986c72f5444dfec3e3a25606eb7f21946885c8ccb925e71d8e9749'}
CASES = ('C01', 'C02', 'C03', 'C04', 'C05')
TIGHTENED = ('C01', 'C03', 'C04', 'C05')
FILE_CAP, TOTAL_CAP, FILE_COUNT_CAP = 2 << 20, 16 << 20, 112
MAX_FILLS, MAX_MEETS_PER_CASE = 32, 2048
CPU, WALL, AS = (20, 25), 30, 256 << 20
ZERO_SCOPE = {'candidate_imports': 0, 'new_exp_log_calls': 0,
              'optimizer_calls': 0, 'FD_model_native_calls': 0,
              'new_scientific_cases': 0, 'remote_or_Git_calls': 0}


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def parse(raw):
    def nonfinite(value):
        raise ValueError('Nonfinite JSON: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def pin_only(value):
    return {key: value[key] for key in ('bytes', 'sha256')}


def read_pin(path, expected):
    expected = pin_only(expected)
    if type(expected['bytes']) is not int or not 0 <= expected['bytes'] <= 8 << 20:
        raise ValueError('Bounded original input length')
    with Path(path).open('rb') as handle:
        raw = handle.read(expected['bytes'] + 1)
    if identity(raw) != expected:
        raise ValueError('Pinned original changed: ' + str(path))
    return raw


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


class Store:
    """Create-only full payloads; returned is different from durable/ACK."""
    def __init__(self, root):
        self.root, self.bytes, self.members = root, 0, []
        self.encode = lambda value: value

    def write(self, name, value):
        if '/' in name or '\\' in name or name in ('', '.', '..'):
            raise ValueError('Flat owned output name')
        raw = canonical(self.encode(value)) + b'\n'
        if len(raw) > FILE_CAP or self.bytes + len(raw) > TOTAL_CAP or len(self.members) >= FILE_COUNT_CAP:
            raise ValueError('Bounded output storage exhausted')
        with (self.root / name).open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        descriptor = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        if (self.root / name).read_bytes() != raw:
            raise IOError('Full output readback mismatch')
        record = {'path': name, **identity(raw)}
        self.bytes += len(raw)
        self.members.append(record)
        return record


def source_snapshot():
    raw = (PACKAGE / 'SOURCE_MANIFEST.json').read_bytes()
    manifest = parse(raw)
    if manifest['schema'] != 'ndu.kl-jacobian.tightening.source-manifest.v2':
        raise ValueError('Source manifest schema')
    seen, records = set(), []
    for record in manifest['files']:
        name = record['path']
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or name in seen:
            raise ValueError('Source manifest namespace')
        seen.add(name)
        if (PACKAGE / relative).is_symlink():
            raise ValueError('Symlinked frozen source rejected')
        records.append({'path': name, **identity(read_pin(PACKAGE / relative, record))})
    if not {'source/analyze_saved.py', 'vendor/v1_analysis.py', 'INPUT_BINDINGS.json'} <= seen:
        raise ValueError('Incomplete analysis source closure')
    return {'manifest': identity(raw), 'files': records}


def load_analysis_helper(store, counts):
    path = PACKAGE / 'vendor/v1_analysis.py'
    raw = read_pin(path, HELPER_PIN)
    counts['analysis_import_requests'] += 1
    store.write('ANALYSIS_IMPORT.REQUEST.json', {'path': str(path), **identity(raw),
                'kind': 'byte-identical v1 pure analysis helper; __main__ is not entered'})
    counts['analysis_import_attempts'] += 1
    name = '_fixed_kl_jacobian_v1_analysis'
    if name in sys.modules:
        raise ValueError('Unexpected preexisting helper module')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    counts['analysis_import_returns'] += 1
    store.encode = module.exact
    store.write('ANALYSIS_IMPORT.RETURN.json', {'module': name, 'source': identity(raw),
                'analysis_imports': 1, 'candidate_imports': 0, 'v1_main_entered': False})
    counts['analysis_import_durable_returns'] += 1
    return module


def decode_saved(value, h, depth=0, visits=None):
    if visits is None:
        visits = [0]
    visits[0] += 1
    if depth > 40 or visits[0] > 60000:
        raise ValueError('Saved typed return graph bound')
    if type(value) is dict:
        if set(value) == {'$fraction'}:
            return h.fraction(value)
        if set(value) == {'$interval'}:
            return h.interval(value)
        return {key: decode_saved(item, h, depth + 1, visits) for key, item in value.items()}
    if type(value) is list:
        return [decode_saved(item, h, depth + 1, visits) for item in value]
    if value is None or type(value) in (str, bool, int):
        return value
    raise ValueError('Unrecognized saved math return type')


def archive_readback(path):
    records, raw_total = [], 0
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) != 21 or len({item.filename for item in infos}) != 21:
            raise ValueError('Fixed original archive member count')
        for item in infos:
            if item.is_dir() or item.flag_bits & 1 or Path(item.filename).is_absolute() or '..' in Path(item.filename).parts:
                raise ValueError('Original archive namespace')
            if item.file_size > 4 << 20 or raw_total + item.file_size > 8 << 20:
                raise ValueError('Original archive raw bound')
            digest, count = hashlib.sha256(), 0
            with archive.open(item) as stream:
                while True:
                    part = stream.read(65536)
                    if not part:
                        break
                    count += len(part)
                    if count > item.file_size:
                        raise ValueError('ZIP member length')
                    digest.update(part)
            if count != item.file_size:
                raise ValueError('ZIP member EOF length')
            raw_total += count
            records.append({'path': item.filename, 'bytes': count, 'sha256': digest.hexdigest(),
                            'CRC32': item.CRC, 'complete_EOF_and_CRC': True})
    return {'members': records, 'member_count': len(records), 'raw_bytes': raw_total,
            'all_member_SHA_CRC_EOF_verified': True}


def admit(h, store, bindings):
    entries = bindings['entries']
    if bindings['schema'] != 'ndu.kl-jacobian.tightening.input-bindings.v2' or len(entries) != 29:
        raise ValueError('Fixed 29 original input bindings')
    raw = {name: read_pin(item['path'], item) for name, item in entries.items()}
    before = [{'name': name, 'path': item['path'], **identity(raw[name])} for name, item in entries.items()]
    store.write('INPUTS_BEFORE.json', before)
    args = SimpleNamespace(**{key: Path(entries[key]['path']) for key in
                            ('archive', 'reader_result', 'residual_result', 'residual_bounds')})
    cases, residuals, _ = h.admit(args)
    archive = archive_readback(args.archive)
    mf, root = parse(raw['v1_manifest']), parse(raw['v1_root_admission'])
    result, process = parse(raw['v1_RESULT.json']), parse(raw['v1_process'])
    source_after = parse(raw['v1_SOURCE_AFTER.json'])
    stdout = parse(raw['v1_stdout'])
    checks = parse(raw['v1_CHECKS.json'])
    if not (mf['all_files_full_readback'] is True and len(mf['members']) == 20
            and len({x['path'] for x in mf['members']}) == 20):
        raise ValueError('V1 complete actual manifest')
    for member in mf['members']:
        if identity(raw['v1_' + member['path']]) != pin_only(member):
            raise ValueError('V1 actual member identity')
    if not (root['passed'] is True and root['manifest'] == identity(raw['v1_manifest'])
            and root['result'] == identity(raw['v1_RESULT.json'])
            and canonical(root['fully_read_members']) == canonical(mf['members'])
            and canonical(root['process']) == canonical(process)):
        raise ValueError('V1 root independent actual admission')
    if not (type(process['exit_code']) is int and process['exit_code'] == 0
            and process['timed_out'] is False and process['source'] == HELPER_PIN
            and process['source_before_after_equal'] is True
            and process['stdout'] == identity(raw['v1_stdout'])
            and process['stderr'] == identity(raw['v1_stderr']) and raw['v1_stderr'] == b''
            and stdout['passed'] is True and stdout['error'] is None and stdout['finalization_errors'] == []
            and pin_only(stdout['result']) == identity(raw['v1_RESULT.json'])):
        raise ValueError('V1 actual process and complete streams')
    if not (result['passed'] is True and result['error'] is None and result['finalization_errors'] == []
            and result['source'] == HELPER_PIN and source_after['before'] == source_after['after'] == HELPER_PIN
            and source_after['equal'] is True
            and result['case_analysis_requests'] == result['case_analysis_returns'] == result['durably_retained_case_returns'] == 5
            and result['ordinary_containment_checks'] == len(checks) == 152
            and all(x['passed'] is True for x in checks)
            and all(result[key] == 0 for key in ('candidate_imports', 'new_exp_log_calls', 'optimizer_calls',
                                                'FD_model_native_calls', 'new_scientific_cases'))):
        raise ValueError('V1 successful full saved-result boundary')
    old, old_raw = {}, {}
    for name, record in zip(CASES, result['case_returns']):
        if record['case'] != name or pin_only(record['return']) != identity(raw['v1_' + name + '.RETURN.json']):
            raise ValueError('V1 case-return order and identity')
        request = parse(raw['v1_' + name + '.REQUEST.json'])
        if canonical(request['original_case']) != canonical(cases[name]) or canonical(request['original_residual_case']) != canonical(residuals[name]):
            raise ValueError('V1 request uses a different original problem/residual')
        old_raw[name] = parse(raw['v1_' + name + '.RETURN.json'])
        old[name] = decode_saved(old_raw[name], h)
        if record['status'] != old[name]['status']:
            raise ValueError('V1 recorded status')
    store.write('INPUT_ADMISSION.RETURN.json', {'passed': True, 'original_archive': archive,
                'original_input_files': before, 'v1_process': process,
                'v1_all_152_checks_read': True, 'same_exp_log_problem_origin': True,
                'no_claim_of_candidate_reexecution': True})
    return cases, residuals, old, old_raw


class Trace:
    def __init__(self, h, counts):
        self.h, self.entries, self.counts = h, [], counts

    def meet(self, name, left, right):
        if len(self.entries) >= MAX_MEETS_PER_CASE:
            raise ValueError('Bounded intersection trace exhausted')
        entry = {'name': name, 'left': left, 'right': right}
        self.entries.append(entry)
        self.counts['interval_intersection_attempts'] += 1
        try:
            value = self.h.meet(left, right)
        except BaseException as exc:
            entry['exception'] = {'type': type(exc).__name__, 'message': str(exc)}
            raise
        entry['return'] = value
        self.counts['interval_intersection_returns'] += 1
        return value


def greedy_fill(coefficients, boxes, maximum):
    """Exact finite linear range over a box intersected with sum(p)=1."""
    n = len(coefficients)
    if not 1 <= n <= 5 or len(boxes) != n or type(maximum) is not bool:
        raise ValueError('Linear range shape/domain')
    if not all(type(x) is F for x in coefficients) or not all(F(0) <= b.lo <= b.hi <= 1 for b in boxes):
        raise ValueError('Linear range exact coefficients/probability box')
    if not sum((b.lo for b in boxes), F()) <= 1 <= sum((b.hi for b in boxes), F()):
        raise ValueError('Empty simplex intersection')
    order = sorted(range(n), key=lambda i: (-coefficients[i] if maximum else coefficients[i], i))
    vertex = [box.lo for box in boxes]
    remaining = F(1) - sum(vertex, F())
    allocations = []
    for index in order:
        capacity = boxes[index].hi - boxes[index].lo
        taken = min(remaining, capacity)
        vertex[index] += taken
        remaining -= taken
        allocations.append({'index': index, 'capacity': capacity, 'taken': taken,
                            'remaining': remaining, 'coordinate_after': vertex[index]})
    return {'value': sum((x * y for x, y in zip(coefficients, vertex)), F()),
            'vertex': vertex, 'order': order, 'allocations': allocations,
            'remaining': remaining, 'maximum': maximum, 'dimension': n}


class Fills:
    def __init__(self, store, counts, checks):
        self.store, self.counts, self.checks = store, counts, checks

    def call(self, label, coefficients, boxes, maximum):
        if self.counts['linear_range_requests'] >= MAX_FILLS:
            raise ValueError('Fixed 32 linear-range invocation cap')
        self.counts['linear_range_requests'] += 1
        number = self.counts['linear_range_requests']
        prefix = 'FILL_%02d' % number
        request = {'id': number, 'label': label, 'coefficients': coefficients,
                   'probability_box': boxes, 'maximum': maximum}
        self.store.write(prefix + '.REQUEST.json', request)
        self.counts['linear_range_durable_requests'] += 1
        self.counts['linear_range_attempts'] += 1
        try:
            value = greedy_fill(coefficients, boxes, maximum)
        except BaseException as exc:
            self.counts['linear_range_exceptions'] += 1
            self.store.write(prefix + '.EXCEPTION.json', {'request': request, 'type': type(exc).__name__,
                             'message': str(exc), 'traceback': traceback.format_exc()})
            raise
        self.counts['linear_range_returns'] += 1
        self.store.write(prefix + '.RETURN.json', value)
        self.counts['linear_range_durable_returns'] += 1
        # Independent structural equalities run only after the complete return ACK.
        vertex, order = value['vertex'], value['order']
        tests = {'normalized': sum(vertex, F()) == 1 and value['remaining'] == 0,
                 'within_box': all(box.lo <= x <= box.hi for x, box in zip(vertex, boxes)),
                 'full_order': sorted(order) == list(range(len(boxes))),
                 'objective_identity': value['value'] == sum((c * p for c, p in zip(coefficients, vertex)), F()),
                 'no_improving_mass_exchange': all(
                     (coefficients[i] <= coefficients[j] if maximum else coefficients[i] >= coefficients[j])
                     for i in range(len(boxes)) for j in range(len(boxes))
                     if vertex[i] < boxes[i].hi and vertex[j] > boxes[j].lo)}
        self.checks.extend({'name': label + '.' + key, 'passed': item} for key, item in tests.items())
        if not all(tests.values()):
            raise AssertionError('Retained greedy range violates exact structural identity')
        return value['value']


def square(x, h):
    lo = F(0) if x.lo <= 0 <= x.hi else min(x.lo * x.lo, x.hi * x.hi)
    return h.outward(lo, max(x.lo * x.lo, x.hi * x.hi))


def enclose(name, old, q, p, a, logs, eta, tau, m, upper, gamma, distance, optimum, h, fills, trace):
    n = len(p)
    tag = name + ('.optimum' if optimum else '.hat_formula')
    meet, P, add, sub, mul, div = trace.meet, h.point, h.add, h.sub, h.mul, h.div
    boxes = [h.I(max(F(0), pi - distance / 2), min(F(1), pi + distance / 2)) for pi in p]
    if boxes != old['probability_box']:
        raise ValueError('Original probability/distance box identity')
    s_min = fills.call(tag + '.S.minimum', [x.lo for x in a], boxes, False)
    s_max = fills.call(tag + '.S.maximum', [x.hi for x in a], boxes, True)
    s = meet(tag + '.S.v1', old['S'], h.outward(s_min, s_max))
    s = meet(tag + '.S.global', s, h.I(m, upper))
    if s.lo <= 0:
        raise ValueError('Strictly positive S required')
    w = [meet(tag + '.W.%d' % i, div(x, s), old['W'][i]) for i, x in enumerate(a)]
    r = [meet(tag + '.R.%d.v1' % i,
              meet(tag + '.R.%d.probability' % i, mul(box, wi), h.I(F(0), F(1))), old['R'][i])
         for i, (box, wi) in enumerate(zip(boxes, w))]
    pair_kappa = h.total(div(mul(mul(boxes[i], boxes[j]), square(sub(a[i], a[j]), h)), square(s, h))
                         for i in range(n) for j in range(i + 1, n))
    old_kappa = sub(h.total(mul(pi, mul(wi, wi)) for pi, wi in zip(old['probability_box'], old['W'])), P(1))
    fresh_kappa = sub(h.total(mul(pi, square(wi, h)) for pi, wi in zip(boxes, w)), P(1))
    kappa = meet(tag + '.kappa.v1_expression', pair_kappa, old_kappa)
    kappa = meet(tag + '.kappa.fresh_expression', kappa, fresh_kappa)
    kappa = meet(tag + '.kappa.global', kappa, h.I(F(0), eta * (tau - gamma)))
    v = []
    for i in range(n):
        paired = mul(div(boxes[i], s), h.total(mul(boxes[j], sub(a[i], a[j])) for j in range(n) if j != i))
        item = meet(tag + '.V.%d.difference' % i, paired, sub(r[i], boxes[i]))
        v.append(meet(tag + '.V.%d.v1' % i, item, old['V'][i]))
    zeta = meet(tag + '.zeta.v1', sub(P(1), div(kappa, P(eta * tau))), old['zeta'])
    zeta = meet(tag + '.zeta.global', zeta, h.I(gamma / tau, F(1)))
    if zeta.lo <= 0:
        raise ValueError('Strict positive zeta required')
    t, bq = [], []
    for i in range(n):
        tr, br = [], []
        for j in range(n):
            cov = sub(boxes[i] if i == j else P(0), mul(boxes[i], boxes[j]))
            value = add(div(cov, P(tau)), div(mul(v[i], v[j]), mul(P(eta * tau * tau), zeta)))
            tr.append(meet(tag + '.T.%d.%d' % (i, j), value, old['T'][i][j]))
            br.append(meet(tag + '.B_Q.%d.%d' % (i, j), mul(w[i], sub(P(int(i == j)), r[j])), old['B_Q'][i][j]))
        t.append(tr)
        bq.append(br)
    mu_min = fills.call(tag + '.mu.minimum', list(q), r, False)
    mu_max = fills.call(tag + '.mu.maximum', list(q), r, True)
    mu = meet(tag + '.mu.simplex', h.dot(r, [P(qi) for qi in q]), h.outward(mu_min, mu_max))
    mu = meet(tag + '.mu.v1_expression', mu, h.dot(old['R'], [P(qi) for qi in q]))
    paired_c = h.total(mul(mul(r[i], r[j]), mul(div(sub(a[i], a[j]), s), P(q[i] - q[j])))
                       for i in range(n) for j in range(i + 1, n))
    regular_c = sub(h.total(mul(mul(ri, wi), P(qi)) for ri, wi, qi in zip(r, w, q)), mul(h.dot(r, w), mu))
    old_c = sub(h.total(mul(mul(ri, wi), P(qi)) for ri, wi, qi in zip(old['R'], old['W'], q)),
                mul(h.dot(old['R'], old['W']), h.dot(old['R'], [P(qi) for qi in q])))
    cov_c = meet(tag + '.Cov.pair_regular', paired_c, regular_c)
    cov_c = meet(tag + '.Cov.v1_expression', cov_c, old_c)
    cov_c = meet(tag + '.Cov.nonpositive_same_exponential_law', cov_c, h.I(min(cov_c.lo, F(0)), F(0)))
    b_eta = [meet(tag + '.b_eta.%d' % i,
                  mul(wi, add(P(1 / (eta * eta)), div(sub(P(qi), mu), P(eta)))), old['b_eta'][i])
             for i, (qi, wi) in enumerate(zip(q, w))]
    product_q = h.matrix_product(t, bq)
    jq, jl = [], []
    for i in range(n):
        qr, lr = [], []
        for j in range(n):
            first = div(sub(r[i] if i == j else P(0), mul(r[i], r[j])), P(tau))
            second = div(mul(v[i], mul(r[j], sub(sub(w[j], P(1)), kappa))), mul(P(eta * tau * tau), zeta))
            value = meet(tag + '.Q.%d.%d.product' % (i, j), add(first, second), product_q[i][j])
            # This is the final meet; no outward operation follows it.
            qr.append(meet(tag + '.Q.%d.%d.final_v1' % (i, j), value, old['Q'][i][j]))
            lr.append(meet(tag + '.prior_logits.%d.%d.final_v1' % (i, j), mul(P(tau), t[i][j]), old['prior_logits'][i][j]))
        jq.append(qr)
        jl.append(lr)
    je, jt = [], []
    for i in range(n):
        first = div(mul(r[i], sub(P(q[i]), mu)), P(eta * tau))
        second = div(v[i], mul(P(eta * eta * tau), zeta))
        third = div(mul(v[i], cov_c), mul(P(eta * eta * tau * tau), zeta))
        value = meet(tag + '.eta.%d.product' % i, add(add(first, second), third), h.dot(t[i], b_eta))
        je.append(meet(tag + '.eta.%d.final_v1' % i, value, old['eta'][i]))
        if optimum:
            value = div(v[i], mul(P(eta * tau * tau), zeta))
            value = meet(tag + '.tau.%d.old_log_formula' % i, value, h.neg(h.dot(t[i], old['tau_log_intervals'])))
        else:
            if list(logs) != old['tau_log_intervals']:
                raise ValueError('Hat log intervals changed')
            value = h.neg(h.dot(t[i], logs))
        jt.append(meet(tag + '.tau.%d.final_v1' % i, value, old['tau'][i]))
    return {'probability_box': boxes, 'S': s, 'W': w, 'R': r, 'V': v, 'kappa': kappa,
            'kappa_v1_expression': old_kappa, 'zeta': zeta, 'T': t, 'B_Q': bq, 'b_eta': b_eta,
            'mu': mu, 'mu_v1_expression': h.dot(old['R'], [P(qi) for qi in q]),
            'Cov_r_w_Q': cov_c, 'Cov_v1_expression': old_c,
            'Q': jq, 'prior_logits': jl, 'eta': je, 'tau': jt,
            'tau_log_intervals': old['tau_log_intervals'],
            'tau_log_method': ('optimal stationary identity intersect original v1 log formula' if optimum else
                               'original saved hat log only; no optimal-stationarity substitution'),
            'linear_range_calls': 4}


def flatten(value, prefix=''):
    if type(value) is list:
        for index, item in enumerate(value):
            yield from flatten(item, prefix + '/' + str(index))
    elif type(value) is dict:
        for key, item in value.items():
            yield from flatten(item, prefix + '/' + key)
    else:
        yield prefix, value


def case_value(name, case, residual, old, h, fills, trace):
    q, prior, p, a, logs, eta, tau, m, upper, gamma = h.decode_case(case)
    fields = {'actions': len(p), 'Q_original': list(q), 'prior_original': list(prior), 'hat_p_original': list(p),
              'a_original': list(a), 'hat_log_intervals': list(logs), 'eta_original': eta, 'tau_original': tau,
              'm_lower': m, 'M_upper': upper, 'gamma_lower': gamma,
              'original_global_gap_upper': h.fraction(case['objective_gap_upper'])}
    if any(fields[key] != old[key] for key in fields):
        raise ValueError('Exact original case/common-word identity')
    if h.fraction(residual['gamma_lower']) != gamma or h.fraction(residual['previous_global_gap_upper']) != fields['original_global_gap_upper']:
        raise ValueError('Residual gamma/global-gap binding')
    value = {**fields, 'case': name, 'formula_at_hat_is_not_program_derivative': True, **ZERO_SCOPE,
             'same_problem_exp_log_origin_admitted': True, 'interval_bits': 192}
    if gamma <= 0:
        if not (name == 'C02' and old['status'] == 'NO_GUARANTEE_FROM_THIS_SUFFICIENT_CONDITION'
                and residual['unique_optimum_from_sufficient_condition'] is False
                and residual['stationarity_distribution_l1_upper'] is None
                and all(old[key] is None for key in ('distance_L1_upper', 'optimum', 'hat_formula', 'error_bounds'))):
            raise ValueError('Nonpositive-gamma boundary must remain unguaranteed')
        value.update({'status': old['status'], 'distance_L1_upper': None, 'optimum': None,
                      'hat_formula': None, 'error_bounds': None, 'v1_error_bounds': None,
                      'linear_range_calls': 0, 'intersection_trace': []})
        return value
    if name not in TIGHTENED or old['status'] != 'STRICT_OPTIMUM_JACOBIAN_ENCLOSURE':
        raise ValueError('Fixed four positive-gamma cases')
    epsilon = h.fraction(residual['epsilon_upper'])
    distance = h.fraction(residual['stationarity_distribution_l1_upper'])
    if not (residual['unique_optimum_from_sufficient_condition'] is True and epsilon >= 0
            and distance == min(F(2), epsilon / gamma) == old['distance_L1_upper']
            and epsilon == old['epsilon_upper'] and 0 <= distance <= 2):
        raise ValueError('Original strict distance certificate')
    old_errors = h.errors(old['optimum'], old['hat_formula'])
    if old_errors != old['error_bounds']:
        raise ValueError('Original error bounds inconsistent with saved endpoints')
    actual = enclose(name, old['optimum'], q, p, a, logs, eta, tau, m, upper, gamma, distance, True, h, fills, trace)
    estimate = enclose(name, old['hat_formula'], q, p, a, logs, eta, tau, m, upper, gamma, F(0), False, h, fills, trace)
    new_errors = h.errors(actual, estimate)
    old_flat, new_flat = dict(flatten(old_errors)), dict(flatten(new_errors))
    comparisons = [{'path': path, 'old_upper': old_flat[path], 'new_upper': item,
                    'ratio_new_over_old': item / old_flat[path] if old_flat[path] > 0 else None,
                    'zero_old_upper': old_flat[path] == 0}
                   for path, item in new_flat.items()]
    value.update({'status': 'STRICT_OPTIMUM_JACOBIAN_ENCLOSURE_TIGHTENED',
                  'epsilon_upper': epsilon, 'distance_L1_upper': distance,
                  'optimum': actual, 'hat_formula': estimate, 'error_bounds': new_errors,
                  'v1_error_bounds': old_errors, 'error_comparisons': comparisons,
                  'linear_range_calls': 8, 'intersection_trace': trace.entries})
    return value


def after_return_checks(name, value, old, h):
    if value['optimum'] is None:
        return [{'name': name + '.C02_no_new_guarantee', 'passed': name == 'C02' and value['linear_range_calls'] == 0}]
    checks = h.containment_checks(value, value['Q_original'], value['prior_original'], value['tau_original'])
    for group in ('optimum', 'hat_formula'):
        for key in ('probability_box', 'S', 'W', 'R', 'V', 'zeta', 'T', 'B_Q', 'b_eta',
                    'tau_log_intervals', 'Q', 'prior_logits', 'eta', 'tau'):
            old_values, new_values = dict(flatten(old[group][key])), dict(flatten(value[group][key]))
            if set(old_values) != set(new_values):
                raise ValueError('Corresponding saved interval shape changed')
            for path, item in new_values.items():
                previous = old_values[path]
                checks.append({'name': group + '.' + key + path + '.subset_v1',
                               'passed': previous.lo <= item.lo <= item.hi <= previous.hi})
        for key, truth in (('probability_box', F(1)), ('R', F(1)), ('V', F(0))):
            interval = h.total(value[group][key])
            checks.append({'name': group + '.' + key + '.sum_contains_truth',
                           'passed': interval.lo <= truth <= interval.hi})
        checks.append({'name': group + '.kappa_nonnegative', 'passed': value[group]['kappa'].lo >= 0})
        checks.append({'name': group + '.Cov_nonpositive', 'passed': value[group]['Cov_r_w_Q'].hi <= 0})
    for record in value['error_comparisons']:
        checks.append({'name': 'error' + record['path'] + '.nonincrease',
                       'passed': 0 <= record['new_upper'] <= record['old_upper']})
    return [{'case': name, **check} for check in checks]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() != PACKAGE / 'first_readback_v2':
        raise ValueError('Fixed unique owned output; no implicit retry/version switch')
    args.output.mkdir(exist_ok=False)
    store = Store(args.output)
    started = time.monotonic()
    counts = {key: 0 for key in (
        'analysis_import_requests', 'analysis_import_attempts', 'analysis_import_returns', 'analysis_import_durable_returns',
        'case_requests', 'case_durable_requests', 'case_attempts', 'case_returns', 'case_durable_returns', 'case_exceptions',
        'linear_range_requests', 'linear_range_durable_requests', 'linear_range_attempts', 'linear_range_returns',
        'linear_range_durable_returns', 'linear_range_exceptions',
        'interval_intersection_attempts', 'interval_intersection_returns')}
    checks, returned, finalization_errors = [], [], []
    error, source_before, bindings = None, None, None
    try:
        resource.setrlimit(resource.RLIMIT_AS, (AS, AS))
        resource.setrlimit(resource.RLIMIT_CPU, CPU)
        def timeout(*_):
            raise TimeoutError('Saved tightening 30 second work limit')
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(WALL)
        store.write('REQUEST.json', {'schema': 'ndu.kl-jacobian.tightening.request.v2',
                    'cases': list(CASES), 'positive_gamma_cases': list(TIGHTENED),
                    'linear_range_maximum': MAX_FILLS, 'analysis_import_limit': 1,
                    'CPU_soft_hard_seconds': list(CPU), 'wall_alarm_seconds': WALL, 'AS_bytes': AS,
                    'file_cap_bytes': FILE_CAP, 'total_output_cap_bytes': TOTAL_CAP,
                    'file_count_cap': FILE_COUNT_CAP, 'arithmetic': 'Fraction with outward 192-bit dyadic operations',
                    'originals_unchanged': True, **ZERO_SCOPE})
        source_before = source_snapshot()
        store.write('SOURCE_BEFORE.json', source_before)
        bindings = parse((PACKAGE / 'INPUT_BINDINGS.json').read_bytes())
        h = load_analysis_helper(store, counts)
        cases, residuals, old, old_raw = admit(h, store, bindings)
        fills = Fills(store, counts, checks)
        for name in CASES:
            counts['case_requests'] += 1
            store.write(name + '.REQUEST.json', {'case': name, 'original_case': cases[name],
                        'original_residual': residuals[name], 'v1_return': old_raw[name],
                        'v1_return_identity': pin_only(bindings['entries']['v1_' + name + '.RETURN.json'])})
            counts['case_durable_requests'] += 1
            counts['case_attempts'] += 1
            trace = Trace(h, counts)
            try:
                value = case_value(name, cases[name], residuals[name], old[name], h, fills, trace)
            except BaseException as exc:
                counts['case_exceptions'] += 1
                store.write(name + '.EXCEPTION.json', {'type': type(exc).__name__, 'message': str(exc),
                            'traceback': traceback.format_exc(), 'intersection_prefix': trace.entries,
                            'counts_at_exception': dict(counts)})
                raise
            counts['case_returns'] += 1
            record = store.write(name + '.RETURN.json', value)
            counts['case_durable_returns'] += 1
            returned.append({'case': name, 'return': record, 'status': value['status']})
            # Every full case result is durable before downstream assertions.
            case_checks = after_return_checks(name, value, old[name], h)
            store.write(name + '.CHECKS.json', case_checks)
            checks.extend(case_checks)
            if not all(check['passed'] is True for check in case_checks):
                raise AssertionError('Saved interval containment/error nonincrease check failed')
        expected = {'analysis_import_requests': 1, 'analysis_import_attempts': 1, 'analysis_import_returns': 1,
                    'analysis_import_durable_returns': 1, 'case_requests': 5, 'case_durable_requests': 5,
                    'case_attempts': 5, 'case_returns': 5, 'case_durable_returns': 5, 'case_exceptions': 0,
                    'linear_range_requests': 32, 'linear_range_durable_requests': 32, 'linear_range_attempts': 32,
                    'linear_range_returns': 32, 'linear_range_durable_returns': 32, 'linear_range_exceptions': 0,
                    'interval_intersection_attempts': 882, 'interval_intersection_returns': 882}
        if (counts != expected or len(checks) != 1173
                or [row['case'] for row in returned if row['status'].startswith('NO_GUARANTEE')] != ['C02']):
            raise AssertionError('Exact fixed analysis call/retention matrix')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        if bindings is not None:
            try:
                after = [{'name': name, 'path': record['path'], **identity(read_pin(record['path'], record))}
                         for name, record in bindings['entries'].items()]
                store.write('INPUTS_AFTER.json', after)
            except BaseException as exc:
                finalization_errors.append({'stage': 'input_after', 'type': type(exc).__name__, 'message': str(exc)})
        if source_before is not None:
            try:
                source_after = source_snapshot()
                store.write('SOURCE_AFTER.json', {'before': source_before, 'after': source_after,
                            'equal': source_before == source_after})
                if source_before != source_after:
                    raise ValueError('Source closure changed')
            except BaseException as exc:
                finalization_errors.append({'stage': 'source_after', 'type': type(exc).__name__, 'message': str(exc)})
    report = {'schema': 'ndu.kl-policy-jacobian.tightened-saved-enclosure.v2',
              'passed': error is None and not finalization_errors, 'error': error,
              'finalization_errors': finalization_errors, 'counts': counts, 'case_returns': returned,
              'ordinary_saved_arithmetic_checks': len(checks),
              'wall_seconds': time.monotonic() - started,
              'cpu_seconds': {'user': resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                              'system': resource.getrusage(resource.RUSAGE_SELF).ru_stime},
              'max_rss_KiB_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'source': source_before, 'new_error_nonincrease_required': True,
              'strict_improvement_not_promised': True,
              'scope': 'Saved mathematical optimum and hat-formula intervals, not an IEEE solver-program derivative',
              'success_requires_original_process_exit_and_full_output_manifest': True, **ZERO_SCOPE}
    store.write('CHECKS.json', checks)
    result_pin = store.write('RESULT.json', report)
    for item in list(store.members):
        read_pin(args.output / item['path'], item)
    store.write('FILE_MANIFEST.json', {'members': list(store.members), 'bytes_before_manifest': store.bytes,
                'all_files_full_readback': True, 'result': result_pin})
    print(json.dumps({'passed': report['passed'], 'result': result_pin, 'error': error,
                      'finalization_errors': finalization_errors}, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
