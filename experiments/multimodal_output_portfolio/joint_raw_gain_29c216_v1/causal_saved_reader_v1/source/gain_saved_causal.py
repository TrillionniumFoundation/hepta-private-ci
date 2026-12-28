"""One-pass joins of already-decoded originals; no model or derivative calls.

This module compares the actual words produced by the frozen primitive.  It
does not evaluate the probe, recompute a pullback, add state cotangents, or
replay a finite difference.  Its inputs are the inert values obtained during
the inherited reader's one complete typed-graph traversal.
"""
from collections import Counter
from fractions import Fraction
import struct
import traceback
import numpy as np


SCHEMA = 'ndu.joint-raw-gain.saved-causal-joins.v1'
CENTER_PHASES = ('center_row0', 'center_row1')
CENTER_LABELS = frozenset((
    'gain.actual_forward_inputs',
    'gain.target_free_probe.request', 'gain.target_free_probe.return',
    'gain.reverse.request',
    'gain.once_readout_vjp.request', 'gain.once_readout_vjp.return',
    'gain.center_directional_vjp.request', 'gain.center_directional_vjp.return',
))
GLOBAL_LABELS = frozenset(('gain.fixed_directions.return',))
SHAPES = ((64, 257), (3072,), (16000,), (12288,))
STATE_SHAPES = {'boundary': (1, 8), 'active': (1, 8, 40),
                'age': (1, 8, 8), 'escape': (1, 8)}
HALF_WORD = bytes.fromhex('000000000000e03f')


def retain_for_join(label, phase):
    return label in GLOBAL_LABELS or phase in CENTER_PHASES and label in CENTER_LABELS


def exact_words(left, right, label):
    """Exact types, F64 bits, full array bytes, and local container aliases.

    GraphView already authenticated all graph nodes and immutable backing
    bytes.  The second check here compares the two materialized values, not
    only a semantic hash or NumPy's numerical equality.  Immutable bytes and
    scalar interning have no extra object-identity requirement.
    """
    work = [(left, right, '$', 0)]
    forward, backward = {}, {}
    stats = {'visited_pairs': 0, 'container_pairs': 0, 'alias_reuses': 0,
             'arrays': 0, 'array_word_bytes': 0, 'scalar_f64_words': 0,
             'numpy_scalar_bytes': 0, 'immutable_byte_bytes': 0}
    while work:
        a, b, path, depth = work.pop()
        stats['visited_pairs'] += 1
        if stats['visited_pairs'] > 16000000 or depth > 128:
            raise ValueError(label + ': bounded inert comparison')
        t = type(a)
        if t is not type(b):
            raise ValueError(label + ': type differs at ' + path)
        if a is None:
            continue
        if t is float:
            if struct.pack('<d', a) != struct.pack('<d', b):
                raise ValueError(label + ': F64 word differs at ' + path)
            stats['scalar_f64_words'] += 1
            continue
        if t in (bool, int, str, Fraction):
            if a != b:
                raise ValueError(label + ': scalar differs at ' + path)
            continue
        if t is bytes:
            if a != b:
                raise ValueError(label + ': immutable bytes differ at ' + path)
            stats['immutable_byte_bytes'] += len(a)
            continue
        if isinstance(a, np.generic):
            if a.dtype.str != b.dtype.str or a.tobytes() != b.tobytes():
                raise ValueError(label + ': NumPy scalar differs at ' + path)
            stats['numpy_scalar_bytes'] += a.dtype.itemsize
            continue
        if t not in (dict, tuple, list, np.ndarray):
            raise TypeError(label + ': unrecognized inert value at ' + path)
        ia, ib = id(a), id(b)
        if ia in forward or ib in backward:
            if forward.get(ia) != ib or backward.get(ib) != ia:
                raise ValueError(label + ': alias topology differs at ' + path)
            stats['alias_reuses'] += 1
            continue
        if len(forward) >= 32768:
            raise ValueError(label + ': unchanged small-projection node bound')
        forward[ia] = ib
        backward[ib] = ia
        stats['container_pairs'] += 1
        if t is np.ndarray:
            order_a = 'F' if a.flags.f_contiguous and not a.flags.c_contiguous else 'C'
            order_b = 'F' if b.flags.f_contiguous and not b.flags.c_contiguous else 'C'
            if (a.flags.writeable or b.flags.writeable or a.dtype.str != b.dtype.str
                    or a.shape != b.shape or order_a != order_b
                    or a.tobytes(order='C') != b.tobytes(order='C')):
                raise ValueError(label + ': complete array words/type/order differ at ' + path)
            stats['arrays'] += 1
            stats['array_word_bytes'] += a.nbytes
        elif t is dict:
            if len(a) != len(b):
                raise ValueError(label + ': dictionary length differs at ' + path)
            for i, ((ka, va), (kb, vb)) in reversed(list(enumerate(zip(a.items(), b.items())))):
                work.append((va, vb, path + '.value[%d]' % i, depth + 1))
                work.append((ka, kb, path + '.key[%d]' % i, depth + 1))
        else:
            if len(a) != len(b):
                raise ValueError(label + ': sequence length differs at ' + path)
            for i in range(len(a) - 1, -1, -1):
                work.append((a[i], b[i], path + '[%d]' % i, depth + 1))
    return stats


class CausalJoin:
    def __init__(self, index, entries, objects, result, writer):
        self.index, self.entries, self.objects = index, entries, objects
        self.result, self.writer = result, writer
        self.checks = 0
        self.equalities, self.rows = [], []
        self.current = None

    def require(self, condition, label):
        self.checks += 1
        self.current = label
        if not condition:
            raise ValueError(label)

    def one(self, label, phase=None):
        found = [i for i, e in self.entries.items()
                 if e['label'] == label and (phase is None or e['phase'] == phase)]
        self.require(len(found) == 1, 'Exactly one actual ' + label + ' in ' + str(phase))
        i = found[0]
        self.require(i in self.objects, 'Original projection retained in the same graph pass')
        return i, self.objects[i]

    def origin(self, sequence):
        e = self.index['entries'][sequence - 1]
        return {'sequence': sequence, 'phase': e['phase'], 'label': e['label'],
                'entry': {'name': 'evidence/entries/' + e['name'],
                          'bytes': e['bytes'], 'sha256': e['sha256']}}

    def receipt(self, ref, label, phase):
        self.require(type(ref) is dict and set(ref) == {
            'durable', 'sequence', 'sha256', 'run_identity', 'representation', 'phase_id'},
            'Exact original ACK fields for ' + label)
        i = ref['sequence']
        self.require(type(i) is int and 1 <= i <= len(self.index['entries']),
                     'Original ACK sequence is a bounded integer')
        e, record = self.index['entries'][i - 1], self.entries[i]
        self.require(ref['durable'] is True and ref['sha256'] == e['sha256']
                     and ref['run_identity'] == self.index['run_identity']
                     and ref['representation'] == record['schema']
                     and ref['phase_id'] == phase == e['phase'] == record['phase']
                     and label == e['label'] == record['label'],
                     'Full ACK joins its exact complete retained original')
        self.require(i in self.objects, 'Referenced complete original was decoded in the same pass')
        return i, self.objects[i]

    def same(self, a, b, label, source, target):
        self.current = label
        stats = exact_words(a, b, label)
        self.checks += 1
        self.equalities.append({'check': label, 'source': source, 'target': target,
                               'full_word_comparison': stats})

    def array(self, value, shape, label):
        self.require(type(value) is np.ndarray and value.dtype.str == '<f8'
                     and value.shape == shape and not value.flags.writeable,
                     'Original F64 array shape/type: ' + label)

    def bars(self, value):
        for role in ('output_bar', 'raw_bar'):
            xs = value[role]
            self.require(type(xs) is tuple and len(xs) == 4, 'Four complete ' + role + ' blocks')
            for m, shape in enumerate(SHAPES):
                self.array(xs[m], shape, role + str(m))
        self.require(type(value['state_bar']) is dict
                     and set(value['state_bar']) == set(STATE_SHAPES), 'Four complete state-bar fields')
        for name, shape in STATE_SHAPES.items():
            self.array(value['state_bar'][name], shape, 'state_bar.' + name)

    def run(self):
        labels = Counter(e['label'] for e in self.entries.values())
        for label in ('gain.once_readout_vjp.request', 'gain.once_readout_vjp.return',
                      'gain.reverse.request', 'gain.complete_reverse.return',
                      'gain.center_directional_vjp.request', 'gain.center_directional_vjp.return'):
            self.require(labels[label] == 2, 'Exactly two actual ' + label)
        for label in ('gain.target_free_probe.request', 'gain.target_free_probe.return'):
            self.require(labels[label] == 20, 'Exactly twenty actual ' + label)
        di, directions = self.one('gain.fixed_directions.return')
        self.require(directions['identity'] == self.result['direction_identity'],
                     'Complete fixed direction return belongs to this result')
        ci, case = self.one('gain.complete_case.return', 'center_row1')
        self.same(case, self.result['cases']['center'], 'Complete center case is the final result case',
                  self.origin(ci), 'GAIN.COMPLETE_RESULT.cases.center')
        center = self.result['cases']['center']
        self.require(type(center['rows']) is tuple and len(center['rows']) == 2,
                     'Both center rows, in original order')
        for row_index, row in enumerate(center['rows']):
            phase = CENTER_PHASES[row_index]
            self.require(type(row['row']) is int and row['row'] == row_index, 'Exact center row index')
            fi, forward = self.receipt(row['complete_forward_return'], 'gain.complete_forward.return', phase)
            vi, reverse = self.receipt(row['complete_reverse_return'], 'gain.complete_reverse.return', phase)
            ii, inputs = self.one('gain.actual_forward_inputs', phase)
            qi, probe_request = self.one('gain.target_free_probe.request', phase)
            pi, probe = self.one('gain.target_free_probe.return', phase)
            si, seed_request = self.one('gain.reverse.request', phase)
            ri, readout_request = self.one('gain.once_readout_vjp.request', phase)
            oi, readout_return = self.one('gain.once_readout_vjp.return', phase)
            xi, direction_request = self.one('gain.center_directional_vjp.request', phase)
            yi, direction_return = self.one('gain.center_directional_vjp.return', phase)
            self.require(ii < fi < qi < pi < si < ri < oi < vi < xi < yi < ci,
                         'Original center execution/retention order for ' + phase)
            self.require(inputs['case'] == 'center' and type(inputs['row']) is int
                         and inputs['row'] == row_index, 'Original center forward-input row')
            parent = inputs['parent']
            self.require(forward['identity'] == row['forward_identity'] == probe['forward_identity']
                         == seed_request['forward_identity'] == reverse['forward_identity'],
                         'Forward identity joins probe, seed request, reverse, and final case')
            self.require(forward['parent_identity'] == row['parent_identity'] == parent['identity']
                         and forward['owner_identity'] == row['owner_identity'] == inputs['owner']['identity']
                         and forward['cache_identity'] == parent['composed']['identity']
                         and forward['state_identity'] == parent['state']['identity'],
                         'Same actual parent, owner, physical state, and derived cache')
            for field in ('gains', 'duration'):
                self.same(inputs[field], forward[field], 'Original forward-input ' + field,
                          self.origin(ii), self.origin(fi))
            self.same(parent['state'], forward['output']['state'], 'Original physical carry into forward',
                      self.origin(ii), self.origin(fi))
            self.require(type(probe_request) is dict and set(probe_request) == {'args', 'kwargs'}
                         and type(probe_request['args']) is tuple and len(probe_request['args']) == 2
                         and type(probe_request['kwargs']) is dict
                         and set(probe_request['kwargs']) == {'seed'}, 'Complete original probe request')
            packet, probe_tape = probe_request['args']
            self.require(packet['identity'] == forward['packet_identity'] == parent['packet_identity'],
                         'Probe uses this forward observation')
            self.same(probe_tape, forward, 'Entire probe input tape equals actual complete forward',
                      self.origin(qi), self.origin(fi))
            self.require(type(probe_request['kwargs']['seed']) is float
                         and struct.pack('<d', probe_request['kwargs']['seed']) == HALF_WORD,
                         'Actual center scalar probe seed is the exact half word')
            self.same(probe['seed'], probe_request['kwargs']['seed'], 'Probe return preserves the actual scalar seed',
                      self.origin(pi), self.origin(qi))
            self.same(probe['value'], row['probe_value'], 'Final case uses the original probe value',
                      self.origin(pi), 'GAIN.COMPLETE_RESULT.cases.center.rows[%d]' % row_index)
            self.bars(probe)
            self.bars(seed_request)
            for role in ('output_bar', 'raw_bar', 'state_bar'):
                self.same(probe[role], seed_request[role], 'Complete probe -> reverse ' + role,
                          self.origin(pi), self.origin(si))
            self.require(type(readout_request) is dict and set(readout_request) == {'args', 'kwargs'}
                         and type(readout_request['args']) is tuple and len(readout_request['args']) == 2
                         and type(readout_request['kwargs']) is dict and not readout_request['kwargs'],
                         'Complete original readout PB request')
            self.same(readout_request['args'][0], parent['composed']['readout_tape'],
                      'Readout PB consumes the exact original derived readout tape', self.origin(ri), self.origin(ii))
            self.array(readout_request['args'][1], (1, 16), 'actual readout feature seed')
            self.same(readout_request['args'][1], reverse['feature_bar'],
                      'Actual readout PB seed equals returned feature cotangent', self.origin(ri), self.origin(vi))
            self.require(type(readout_return) is dict and set(readout_return) == {'state', 'weights'}
                         and type(readout_return['state']) is dict
                         and set(readout_return['state']) == set(STATE_SHAPES),
                         'Complete original readout PB state/weight return')
            for name, shape in STATE_SHAPES.items():
                self.array(readout_return['state'][name], shape, 'readout.state.' + name)
                self.array(reverse['parent_physical'][name], shape, 'reverse.parent_physical.' + name)
            self.same(readout_return['weights'], reverse['fixed_readout_parameter_diagnostic'],
                      'Readout PB complete parameter diagnostic is the retained original',
                      self.origin(oi), self.origin(vi))
            self.require(reverse['cache_pullback_applied_once'] is True
                         and reverse['already_raw_seed_not_reactivated'] is True,
                         'Frozen return scope flags; not an independent numerical proof')
            self.require(type(direction_request) is dict and set(direction_request) == {'args', 'kwargs'}
                         and type(direction_request['args']) is tuple and len(direction_request['args']) == 3
                         and type(direction_request['kwargs']) is dict and not direction_request['kwargs'],
                         'Complete original directional projection request')
            self.same(direction_request['args'][0], reverse, 'Directional projection consumes this complete reverse',
                      self.origin(xi), self.origin(vi))
            self.same(direction_request['args'][1], directions, 'Directional projection consumes the fixed original directions',
                      self.origin(xi), self.origin(di))
            self.require(type(direction_request['args'][2]) is int
                         and direction_request['args'][2] == row_index,
                         'Directional projection consumes the same center row')
            self.require(type(direction_return) is dict
                         and set(direction_return) == {'generator', 'gain', 'physical', 'raw'}
                         and all(type(v) is float for v in direction_return.values()),
                         'Original four-component directional return, no recalculation')
            for mode in range(4):
                req = [i for i, e in self.entries.items() if e['phase'] == phase
                       and e['label'] == 'gain.candidate_raw_vjp.%d.request' % mode]
                ret = [i for i, e in self.entries.items() if e['phase'] == phase
                       and e['label'] == 'gain.candidate_raw_vjp.%d.return' % mode]
                self.require(len(req) == len(ret) == 1 and si < req[0] < ret[0] < ri,
                             'All four actual candidate PB pairs precede the single readout PB')
            self.rows.append({'row': row_index, 'phase': phase,
                'forward': self.origin(fi), 'probe_request': self.origin(qi), 'probe_return': self.origin(pi),
                'reverse_seed_request': self.origin(si), 'readout_request': self.origin(ri),
                'readout_return': self.origin(oi), 'complete_reverse': self.origin(vi),
                'direction_request': self.origin(xi), 'direction_return': self.origin(yi),
                'probe_seed_f64le': HALF_WORD.hex(), 'all_joined_words_checked': True})
        for name, value in self.result['cases'].items():
            if name != 'center':
                self.require(all(row['complete_reverse_return'] is None for row in value['rows']),
                             'No noncenter reverse receipt in ' + name)
        report = {'schema': SCHEMA, 'passed': True, 'checks': self.checks,
            'actual_readout_pullback_requests': labels['gain.once_readout_vjp.request'],
            'actual_readout_pullback_returns': labels['gain.once_readout_vjp.return'],
            'actual_center_reverse_rows': len(self.rows), 'rows': self.rows,
            'exact_word_edges': self.equalities, 'full_typed_graph_traversals': 1,
            'new_candidate_imports': 0, 'new_model_probe_gradient_or_fd_calls': 0,
            'scope': 'Saved-word causal identity; no replay or new derivative accuracy claim',
            'not_recomputed': ['probe derivative', 'feature-bar sum', 'state carry addition',
                               'directional products', 'finite differences']}
        pin = self.writer.json('CAUSAL_JOIN_FULL_RETURN.json', report)
        return {'schema': SCHEMA, 'passed': True, 'checks': self.checks,
                'actual_readout_pullback_requests': 2, 'actual_readout_pullback_returns': 2,
                'actual_center_reverse_rows': 2, 'complete_report': pin}


def verify(index, entries, objects, result, writer):
    audit = CausalJoin(index, entries, objects, result, writer)
    try:
        return audit.run()
    except BaseException as primary:
        prefix = {'schema': SCHEMA, 'passed': False, 'completed_checks': audit.checks,
                  'current_check': audit.current, 'completed_rows': audit.rows,
                  'completed_word_edges': audit.equalities,
                  'error': {'type': type(primary).__name__, 'message': str(primary),
                            'traceback': traceback.format_exc()},
                  'new_model_probe_gradient_or_fd_calls': 0}
        try:
            writer.json('CAUSAL_JOIN_FAILURE.json', prefix)
        except BaseException as secondary:
            primary.add_note('Causal readback failure-prefix retention failed: ' + repr(secondary))
        raise
