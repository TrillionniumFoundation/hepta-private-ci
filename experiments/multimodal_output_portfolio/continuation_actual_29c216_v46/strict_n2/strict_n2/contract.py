"""Closed JSON input domain. Hash fields are references, not origin authority."""
import json
import re
from fractions import Fraction
from . import profile as P
from .words import Word

BINDING_FIELDS = (
    'producer_manifest_sha256', 'producer_archive_sha256', 'producer_normal_sha256',
    'saved_reader_result_sha256', 'root_origin_admission_sha256',
    'source_mapping_sha256', 'complete_endpoint_sha256', 'utility_definition_sha256',
    'data_definition_sha256', 'fee_definition_sha256', 'cohort_sha256',
    'target_release_sha256',
)


def fields(value, names, label):
    if type(value) is not dict or set(value) != set(names):
        raise ValueError(label + ': exact fields')
    return value


def sha(value):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError('Canonical SHA256 reference')
    return value


def vector(value, size, label):
    if type(value) is not list or len(value) != size:
        raise ValueError(label + ': exact ordered length')
    return value


def word(value):
    return Word(value)


def exact(value):
    return Fraction(*value.ratio()) if type(value) is Word else value


def bounded(value, lo, hi, label):
    if not lo <= exact(value) <= hi:
        raise ValueError(label + ': declared exact-real domain')
    return value


def scalar(value, lo=Fraction(0), hi=Fraction(1)):
    if type(value) is not dict:
        raise ValueError('Explicit scalar representation')
    if set(value) == {'f64_le'}:
        out = word(value['f64_le'])
    elif set(value) == {'fraction'}:
        n, d = vector(value['fraction'], 2, 'Fraction')
        if any(type(x) is not str or len(x) > 79 for x in (n, d)):
            raise ValueError('Bounded canonical decimal fraction strings')
        ni, di = int(n), int(d)
        if str(ni) != n or str(di) != d or di <= 0:
            raise ValueError('Canonical fraction spelling')
        out = Fraction(ni, di)
        if (out.numerator, out.denominator) != (ni, di) or max(abs(ni).bit_length(), di.bit_length()) > 256:
            raise ValueError('Reduced fraction with at most 256-bit parts')
    else:
        raise ValueError('No implicit float or representation conversion')
    return bounded(out, lo, hi, 'Scalar')


def logs(value, size, *, route=False, context=False):
    out = tuple(word(x) for x in vector(value, size, 'Log words'))
    lower = -2 if context else (-16 if route else -256)
    upper = 0 if route or context else 256
    for x in out:
        bounded(x, lower, upper, 'Saved log word')
    if (route or context) and max(map(exact, out)) < (-1 if context else -2):
        raise ValueError('Non-negligible fixed route/context support')
    return out


def fees(value):
    fields(value, ('source_sha256', 'stop', 'terminal', 'current', 'dynamic_root', 'critic'), 'Fees')
    sha(value['source_sha256'])
    out = {'source_sha256': value['source_sha256']}
    for name in ('stop', 'dynamic_root', 'critic'):
        out[name] = scalar(value[name], hi=Fraction(1, 4))
    for name in ('terminal', 'current'):
        out[name] = tuple(scalar(x, hi=Fraction(1, 4)) for x in vector(value[name], 4, name))
    return out


def event(value, mode):
    names = ('mode', 'source_sha256', 'raw_weight_f64_le', 'increment_f64_le',
             'quality_log_f64_le', 'rho_f64_le', 'kappa_f64_le', 'amplitude_f64_le')
    fields(value, names, 'Event')
    if type(value['mode']) is not int or value['mode'] != mode:
        raise ValueError('Fixed event order 0..3')
    out = {'mode': mode, 'source_sha256': sha(value['source_sha256'])}
    out['raw_weights'] = tuple(bounded(word(x), Fraction(1, 16), Fraction(15, 16), 'Raw event weight')
                               for x in vector(value['raw_weight_f64_le'], 2, 'Raw weights'))
    out['increments'] = tuple(bounded(word(x), -8, 8, 'Increment')
                              for x in vector(value['increment_f64_le'], 2, 'Increments'))
    xm, xp = map(exact, out['increments'])
    if not xm < 0 < xp or not 1 <= xp - xm <= 8:
        raise ValueError('Ordered nondegenerate retained increment span')
    out['quality_logs'] = logs(value['quality_log_f64_le'], 2, route=True)
    for name, upper in (('rho', 1), ('kappa', Fraction(1, 4)), ('amplitude', Fraction(1, 4))):
        w = bounded(word(value[name + '_f64_le']), 0, upper, name)
        if name in ('rho', 'kappa') and (1 << P.Q) % exact(w).denominator:
            raise ValueError('Cubic point coefficient must fit the declared dyadic grid exactly')
        out[name] = w
    return out


def terminal(value, key, mode, support, payoff_semantics):
    names = ('key', 'source_sha256', 'values') if mode == 'literal5' else (
        'key', 'source_sha256', 'support_sha256', 'support_ascii',
        'logit_f64_le', 'payoffs', 'outcome_source_sha256')
    fields(value, names, 'Terminal')
    if value['key'] != key:
        raise ValueError('Fixed Stop/paid terminal order')
    out = {'key': key, 'source_sha256': sha(value['source_sha256'])}
    if mode == 'literal5':
        out['values'] = tuple(scalar(x) for x in vector(value['values'], 5, 'Terminal values'))
    else:
        labels = tuple(vector(value['support_ascii'], support, 'Ordered ASCII support'))
        if (any(type(c) is not int or not 33 <= c <= 126 for c in labels)
                or len(set(labels)) != support
                or (support == 94 and labels != tuple(range(33, 127)))):
            raise ValueError('Complete original fixed ASCII support; no reranking here')
        out['support_ascii'] = labels
        out['support_sha256'] = sha(value['support_sha256'])
        out['logs'] = logs(value['logit_f64_le'], support)
        out['payoffs'] = tuple(tuple(scalar(x) for x in vector(row, 5, 'Five actual payoffs'))
                               for row in vector(value['payoffs'], support, 'Complete fixed support'))
        out['outcome_sources'] = tuple(sha(x) for x in vector(value['outcome_source_sha256'], support, 'Outcome sources'))
        if payoff_semantics == 'original_hard_fractions' and any(
                type(x) is not Fraction for row in out['payoffs'] for x in row):
            raise ValueError('Declared original exact hard fractions')
    return out


def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError('Duplicate JSON key')
        out[key] = value
    return out


def _no_float(_):
    raise ValueError('No JSON floating-point token')


def admit(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= P.INPUT_CAP:
        raise ValueError('Bounded original JSON bytes')
    data = json.loads(raw, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_no_float)
    names = ('schema', 'candidate_id', 'comparison_family_sha256', 'a_definition',
             'terminal_mode', 'support_size', 'payoff_semantics', 'binding', 'context_log_f64_le', 'rows')
    fields(data, names, 'Input')
    if data['schema'] != P.SCHEMA or data['a_definition'] not in ('exact_one_plus_rho', 'rn64_one_plus_rho'):
        raise ValueError('Explicit new problem/coefficient definition')
    mode, support = data['terminal_mode'], data['support_size']
    if type(support) is not int or (mode, support) not in (('literal5', 1), ('law5', 2), ('law5', 94)):
        raise ValueError('One predeclared complete terminal representation')
    if (data['payoff_semantics'] not in ('retained_numeric_atoms', 'original_hard_fractions')
            or (mode == 'literal5' and data['payoff_semantics'] != 'retained_numeric_atoms')):
        raise ValueError('Explicit terminal numeric-data definition')
    fields(data['binding'], BINDING_FIELDS, 'Caller source bindings')
    for x in data['binding'].values():
        sha(x)
    out = {name: data[name] for name in ('schema', 'a_definition', 'terminal_mode',
                                       'support_size', 'payoff_semantics', 'binding')}
    out.update(candidate_id=sha(data['candidate_id']), comparison_family_sha256=sha(data['comparison_family_sha256']))
    out['context_logs'] = logs(data['context_log_f64_le'], 2, context=True)
    rows = []
    for row in vector(data['rows'], 2, 'Fixed two contexts'):
        fields(row, ('row_id', 'packet_id', 'state_sha256', 'policy_log_f64_le', 'fees', 'events', 'terminals'), 'Row')
        rows.append({'row_id': sha(row['row_id']), 'packet_id': sha(row['packet_id']),
            'state_sha256': sha(row['state_sha256']), 'policy_logs': logs(row['policy_log_f64_le'], 5, route=True),
            'fees': fees(row['fees']),
            'events': tuple(event(x, j) for j, x in enumerate(vector(row['events'], 4, 'Events'))),
            'terminals': tuple(terminal(x, key, mode, support, data['payoff_semantics']) for x, key in zip(
                vector(row['terminals'], 9, 'Terminals'), P.NODE_KEYS))})
    if rows[0]['row_id'] == rows[1]['row_id'] or rows[0]['packet_id'] == rows[1]['packet_id']:
        raise ValueError('Two distinct original rows and packets')
    out['rows'] = tuple(rows)
    return out
