"""Bounded finite-N2 exact-digital value evaluation; never run on import."""
import hashlib
from . import profile as P
from .contract import admit
from .dyadic import Math
from .de_math import point
from .math_cells import c0, ce_pair
from .records import Recorder


def expected_counts(data):
    law = data['terminal_mode'] == 'law5'
    k = data['support_size']
    exponentials = 260 + (180 * k if law else 0)
    logarithms = 96 + (180 if law else 0)
    return {'exp_intervals': exponentials, 'exp_points': 2 * exponentials,
        'log_intervals': logarithms, 'log_points': 2 * logarithms, 'ln2_series': 1,
        'cubic_intervals': 8, 'cubic_endpoint_steps': 3104,
        'endpoint_rows': 2, 'endpoint_contexts': 6, 'endpoint_C0': 8,
        'ce_cells': 48 + (90 if law else 0), 'terminal_nodes': 18}


def _ce(math, recorder, label, log_words, values):
    logs = tuple(point(math, x) for x in log_words)
    return recorder.call(label, {'saved_logs': log_words, 'propagated_values': values,
        'eta': 4, 'raw_and_normalized_both_retained': True},
        lambda trace: ce_pair(math, logs, values, trace))


def _terminal(math, recorder, node, mode, row_index):
    label = 'row' + str(row_index) + '.terminal.' + node['key']
    if mode == 'literal5':
        result = tuple(point(math, x) for x in node['values'])
        recorder.emit(label + '.literal', {'source_sha256': node['source_sha256'],
            'literal_values': node['values'], 'returned': result,
            'inner_terminal_CE_not_recomputed': True})
    else:
        result = []
        for column in range(5):
            payoffs = tuple(point(math, row[column]) for row in node['payoffs'])
            cell = _ce(math, recorder, label + '.column' + str(column), node['logs'], payoffs)
            result.append(cell['normalized'])
        result = tuple(result)
    math.bump('terminal_nodes')
    return result


def _row(math, recorder, row, data, row_index):
    math.bump('endpoint_rows')
    terminals = tuple(_terminal(math, recorder, x, data['terminal_mode'], row_index)
                      for x in row['terminals'])
    fees = row['fees']
    j_values = [math.sub(terminals[0][0], point(math, fees['stop']))]
    for mode, event in enumerate(row['events']):
        fee = point(math, fees['terminal'][mode])
        children = tuple(math.sub(terminals[1 + 2 * mode + sign][0], fee) for sign in (0, 1))
        value = recorder.call('row' + str(row_index) + '.C0.' + str(mode),
            {'source_sha256': event['source_sha256'], 'state_sha256': row['state_sha256'],
             'event': event, 'gross_terminal_values': tuple(terminals[1 + 2 * mode + sign][0] for sign in (0, 1)),
             'common_terminal_fee': fees['terminal'][mode], 'children': children,
             'a_definition': data['a_definition']},
            lambda trace: c0(math, children, event, data['a_definition'], trace))
        value = math.sub(value, point(math, fees['current'][mode]))
        j_values.append(math.sub(value, point(math, fees['dynamic_root'])))
    jc = _ce(math, recorder, 'row' + str(row_index) + '.J.action', row['policy_logs'], tuple(j_values))
    critic = point(math, fees['critic'])
    result = [math.sub(jc['raw'], critic), math.sub(jc['normalized'], critic)]
    for column in range(1, 5):
        values = [terminals[0][column]]
        for mode, event in enumerate(row['events']):
            children = tuple(terminals[1 + 2 * mode + sign][column] for sign in (0, 1))
            ec = _ce(math, recorder, 'row' + str(row_index) + '.H' + str(column) + '.event' + str(mode),
                     event['quality_logs'], children)
            values.append(ec['normalized'])
        ac = _ce(math, recorder, 'row' + str(row_index) + '.H' + str(column) + '.action',
                 row['policy_logs'], tuple(values))
        result.append(ac['normalized'])
    recorder.emit('row' + str(row_index) + '.complete', {
        'row_id': row['row_id'], 'packet_id': row['packet_id'],
        'gross_terminals': terminals, 'J_action_values': tuple(j_values), 'fees': fees,
        'values': dict(zip(P.COLUMNS, result)),
        'H_contains_cash_or_C0': False,
        'event_quality_logs_not_replaced_by_raw_probability_words': True})
    return tuple(result)


def evaluate(original_input_bytes, *, retain, guard):
    """New mathematics; no model/native/target calls or existing gate changes.

    guard() is checked every 128 core operations and at coarse boundaries.
    It does not replace the caller's absolute hard deadline. retain() must
    stream originals durably and return the exact ACK specified in records.py.
    """
    if not callable(guard):
        raise TypeError('Caller deadline/resource guard is mandatory')
    recorder = Recorder(retain)
    recorder.raw('input.original.json', original_input_bytes, P.INPUT_CAP)
    math = None
    try:
        guard()
        data = admit(original_input_bytes)

        class GuardedMath(Math):
            def bump(self, name=None, n=1):
                if self.ops % 128 == 0:
                    guard()
                super().bump(name, n)

        math = GuardedMath()
        recorder.call('ln2', {'precision_bits': P.Q, 'terms': P.LOG_TERMS}, math.initialize_ln2)
        rows = []
        for index, row in enumerate(data['rows']):
            guard()
            rows.append(_row(math, recorder, row, data, index))
        columns = {}
        for column, name in enumerate(P.COLUMNS):
            guard()
            math.bump('endpoint_contexts')
            value = _ce(math, recorder, 'context.' + name, data['context_logs'],
                        tuple(row[column] for row in rows))
            columns[name] = value['raw' if name == 'J_raw' else 'normalized']
        if math.counts != expected_counts(data):
            raise ArithmeticError('Complete fixed topology/primitive count closure')
        result = {'schema': P.SCHEMA + '.result', 'evaluation_completed': True,
            'input_sha256': hashlib.sha256(original_input_bytes).hexdigest(),
            'candidate_id': data['candidate_id'],
            'comparison_family_sha256': data['comparison_family_sha256'],
            'a_definition': data['a_definition'], 'terminal_mode': data['terminal_mode'],
            'support_size': data['support_size'], 'payoff_semantics': data['payoff_semantics'],
            'binding': data['binding'],
            'ordered_packet_ids': tuple(x['packet_id'] for x in data['rows']),
            'terminal_supports': None if data['terminal_mode'] == 'literal5' else tuple(
                tuple((n['key'], n['support_sha256'], n['support_ascii']) for n in row['terminals'])
                for row in data['rows']),
            'context_log_f64_le': tuple(x.le for x in data['context_logs']),
            'values': columns, 'counts': dict(math.counts), 'arithmetic_operations': math.ops,
            'records_before_this_result': recorder.sequence, 'bytes_before_this_result': recorder.bytes,
            'origin_admission': 'separate caller responsibility; hashes are not independent proof',
            'neural_or_codec_IEEE_error_bound': False, 'real_generator_gradient_claimed': False,
            'historical_F64_acceptance_changed': False, 'actual_adoption_authorized': False}
        guard()
        recorder.emit('result', result)
        return result
    except BaseException as primary:
        try:
            recorder.emit('evaluation.failure', {'exception_type': type(primary).__name__,
                'exception': str(primary)[:2048], 'counts': None if math is None else math.counts,
                'arithmetic_operations': None if math is None else math.ops,
                'completed_prefix_records': recorder.sequence, 'no_result_or_adoption': True})
        except BaseException as preservation_error:
            primary.add_note('Final failure preservation failed: ' + repr(preservation_error))
        raise
