"""Independent eight-context mixture and strict-acceptance record checks."""
from fractions import Fraction as F
import hashlib
import json
import math

import audit_interval as interval
from audit_codec import need, pair, rational
from audit_tree import verify_tree

INTERVAL_SCHEMA = 'empirical-count-entropic-exact-input-interval-v1'
INTERVAL_FIELDS = {'schema','input_sha256','atom_count','total_count','eta_exact','grid_bits',
    'work','center','maximum','partition_interval','ce_interval','ce_width','f64_point',
    'interval_for_declared_exact_inputs','input_provenance_verified','population_error_bound',
    'production_adopted','candidate_accepted'}
METRICS = {'G','fee','reward','depth','text_invalid','text_empty','text_bytes'}
MARGIN = F(1, 1 << 32)


def parse(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    def real(token):
        value = float(token)
        need(math.isfinite(value), 'Finite JSON numerical value')
        return value
    def integer(token):
        need(len(token) <= 20, 'Bounded non-rational integer token')
        return int(token)
    def constant(_token):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw, object_pairs_hook=unique, parse_float=real,
                      parse_int=integer, parse_constant=constant)


def _read(read_file, name, cap):
    raw = read_file(name)
    need(type(raw) is bytes and 0 < len(raw) <= cap, 'Bounded original JSON bytes: '+name)
    return raw, parse(raw)


def endpoint(record):
    need(type(record) is dict and set(record) == {'numerator','denominator'}
         and all(type(v) is str and 0 < len(v) <= 1235 for v in record.values()),
         'Bounded original rational endpoint fields')
    value = interval.recorded_endpoint(record)
    need(record == dict(numerator=str(value.numerator),denominator=str(value.denominator))
         and max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 4096,
         'Reduced original rational endpoint and frozen bit bound')
    return value


def interval_binding(atoms, original_input, record):
    need(type(record) is dict and set(record) == INTERVAL_FIELDS
         and record['schema'] == INTERVAL_SCHEMA, 'Exact original interval report schema')
    need(record['input_sha256'] == hashlib.sha256(original_input).hexdigest()
         and type(record['atom_count']) is int and record['atom_count'] == 584
         and type(record['total_count']) is int and record['total_count'] == 8192,
         'Original exact interval input identity and law size')
    need(endpoint(record['eta_exact']) == 1 and type(record['grid_bits']) is int
         and record['grid_bits'] == 192 and record['f64_point'] is None, 'Frozen eta1/grid/no-point profile')
    rewards = [F(a['reward_q32_raw'], 1 << 32) for a in atoms]
    lower_support, upper_support = min(rewards), max(rewards)
    need(endpoint(record['center']) == lower_support and endpoint(record['maximum']) == upper_support,
         'Exact empirical support extrema')
    need(type(record['ce_interval']) is dict and set(record['ce_interval']) == {'lower','upper'},
         'Original CE endpoint shape')
    lower, upper = (endpoint(record['ce_interval'][key]) for key in ('lower','upper'))
    need(lower_support <= lower <= upper <= upper_support
         and endpoint(record['ce_width']) == upper-lower <= F(1, 1 << 100),
         'Exact original CE width and support intersection')
    need(type(record['partition_interval']) is dict
         and set(record['partition_interval']) == {'lower','upper'}, 'Original partition endpoint shape')
    pl, pu = (endpoint(record['partition_interval'][key]) for key in ('lower','upper'))
    need(F(1,8192) <= pl <= pu <= 1, 'Original centered partition admissible range')
    need(record['interval_for_declared_exact_inputs'] is True
         and record['input_provenance_verified'] is False
         and record['population_error_bound'] is None and record['production_adopted'] is False
         and record['candidate_accepted'] is False, 'Original interval provenance/authority scope')
    need(type(record['work']) is dict and set(record['work']) == {'exp_terms','exp_squares','log_terms'}
         and all(type(v) is int and v >= 0 for v in record['work'].values()), 'Recorded nonnegative work counters')
    checked = interval.verify_record(atoms, record)
    return dict(lower=lower, upper=upper), checked


def verify_batch(read_file, prefix, packets):
    """Validate eight trees and return original_endpoints for verify_improvement.

    packets are bank-bound records with index, mask_f32, targets (whole decoded
    triples), and target_sha256. No bank files are inferred from tree outputs.
    """
    need(type(prefix) is str and prefix.isascii() and 0 < len(prefix) <= 80
         and all(p not in ('','.','..') for p in prefix.split('/')), 'Canonical relative batch prefix')
    need(type(packets) in (list,tuple) and len(packets) == 8, 'Exactly eight bank-bound contexts')
    indices = [p['index'] for p in packets]
    need(all(type(v) is int and 0 <= v < 16 for v in indices)
         and indices == sorted(set(indices)), 'Distinct original manifest context order')
    shared, trees, tree_identities = {}, [], []
    for position, packet in enumerate(packets):
        raw, record = _read(read_file, prefix+'/tree_%02d.json' % position, 131072)
        trees.append(verify_tree(read_file, record, packet['targets'],mask_f32=packet['mask_f32'],
            context_index=packet['index'],target_sha256=packet['target_sha256'],shared_public=shared))
        tree_identities.append(dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    atoms = [atom for tree in trees for atom in tree['atoms']]
    need(len(atoms) == 584 and sum(a['count'] for a in atoms) == 8192, 'Complete eight-context joint law')
    wanted_input = json.dumps(dict(eta_f64_bits='3ff0000000000000',atoms=atoms),
                             sort_keys=True,separators=(',',':')).encode('ascii')
    input_raw, input_record = _read(read_file, prefix+'/interval_input.json', 192*1024)
    need(input_raw == wanted_input, 'Exact original interval JSON bytes/order with no added newline')
    need(input_record == dict(eta_f64_bits='3ff0000000000000',atoms=atoms), 'Parsed exact interval input')
    interval_raw, enclosed = _read(read_file, prefix+'/interval.json', 65536)
    endpoints, interval_audit = interval_binding(atoms,input_raw,enclosed)
    summary_raw, summary = _read(read_file,prefix+'/summary.json',16384)
    need(type(summary) is dict and set(summary) == {'exact_expectations','exact_modal_quality','wall_seconds','calls'},
         'Original batch summary fields')
    means = {key:sum((tree['rational_metrics'][key] for tree in trees),F(0))/8 for key in METRICS}
    modal = [sum((tree['exact_modal_quality'][mode] for tree in trees),F(0))/8 for mode in range(4)]
    need(type(summary['exact_expectations']) is dict and set(summary['exact_expectations']) == METRICS
         and {k:rational(v) for k,v in summary['exact_expectations'].items()} == means,
         'Exact summary expectations from all eight complete laws')
    need(type(summary['exact_modal_quality']) is list and len(summary['exact_modal_quality']) == 4
         and [rational(v) for v in summary['exact_modal_quality']] == modal, 'Exact four modality means')
    need(type(summary['wall_seconds']) is float and math.isfinite(summary['wall_seconds'])
         and summary['wall_seconds'] >= 0, 'Finite recorded batch wall time')
    calls = summary['calls']
    need(type(calls) is dict and set(calls) == {'initial','head','policy','advance','phase_rows'}
         and all(type(v) is int and v >= 0 for v in calls.values())
         and {k:calls[k] for k in ('initial','head','policy','advance')}
             == dict(initial=8,head=608,policy=72,advance=64)
         and calls['phase_rows'] in (0,8), 'Recorded calls agree with the fixed tree structure')
    return dict(passed=True,prefix=prefix,context_indices=indices,trees=8,atom_count=584,total_count=8192,
        payload_occurrences=608,policy_records=72,public_history_groups=len(shared),
        original_endpoints=endpoints,interval_audit=interval_audit,
        exact_expectations={k:pair(v) for k,v in sorted(means.items())},
        exact_modal_quality=[pair(v) for v in modal],recorded_wall_seconds=summary['wall_seconds'],
        recorded_calls=dict(calls),recorded_interval_work=dict(enclosed['work']),
        tree_json_identities=tree_identities,
        interval_input_sha256=hashlib.sha256(input_raw).hexdigest(),
        interval_record_sha256=hashlib.sha256(interval_raw).hexdigest(),
        summary_sha256=hashlib.sha256(summary_raw).hexdigest(),
        original_payload_names=sorted({name for tree in trees for name in tree['original_payload_names']}),
        recorded_only=['Actual call counts, phase arm binding, wall time and interval work execution',
            'Original centered-partition endpoint computation (admissible range checked; CE independently enclosed)',
            'Head provenance, neural trajectories and actual target-free execution'])


def verify_improvement(old, new, saved_gate):
    """old/new are returned original_endpoints dictionaries, never averaged CEs."""
    for endpoints in (old,new):
        need(type(endpoints) is dict and set(endpoints) == {'lower','upper'}
             and all(isinstance(v,F) for v in endpoints.values())
             and endpoints['lower'] <= endpoints['upper'], 'Ordered original audited endpoints')
    difference = new['lower']-old['upper']
    accepted = difference > MARGIN
    expected = dict(new_minus_old_quantized_ce_lower=pair(difference),
        required_unquantized_margin=pair(MARGIN),strictly_accepted=accepted,
        unquantized_ce_gain_lower=pair(difference-MARGIN))
    need(type(saved_gate) is dict and set(saved_gate) == set(expected)
         and type(saved_gate['strictly_accepted']) is bool, 'Exact original strict gate fields')
    for key in expected:
        if key != 'strictly_accepted':
            need(rational(saved_gate[key]) == rational(expected[key]), 'Exact strict gate rational: '+key)
    need(saved_gate == expected, 'Original acceptance iff lower difference strictly exceeds 2^-32')
    return dict(passed=True,**expected)
