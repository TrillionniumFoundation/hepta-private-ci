"""Actual full94 before/after invariance; payload pins refer to complete original lanes."""
from fractions import Fraction
import numpy as np
import gc_contract as C
import gc_forward
import modal_proposals as proposals
from natural400_common import owned


def original_parameters(owner, control, *, retain):
    value = {name: owned(array) for name, array in proposals.arrays(owner, control).items()}
    receipt = C.keep(retain, 'ascii94.original_all_11_parameter_words', value)
    return value, receipt


def parameters_unchanged_except_slot0(before, owner, control, *, retain):
    after = proposals.arrays(owner, control)
    for name in proposals.NAMES:
        if name != 'T_bias': C.same(before[name], after[name], 'Frozen parameter ' + name)
    C.same(owned(before['T_bias'][1:]), owned(after['T_bias'][1:]), 'Frozen bias slots1..3')
    result = {'passed': True, 'frozen_blocks': tuple(n for n in proposals.NAMES if n != 'T_bias'),
        'only_allowed_family': 'T_bias[0,0:94]', 'unchanged_bias_slots': (1, 2, 3),
        'before_T_bias': before['T_bias'], 'actual_T_bias': after['T_bias'],
        'old23_kernel_and_encoder_separate_checks': True}
    return C.keep(retain, 'ascii94.actual_parameter_family_check', result)


def row_snapshot(row, supports, emitted, scores, *, endpoint, row_index, retain):
    """Explicit comparison projection. Original returns/aliases are retained separately."""
    gc_forward.validate_row(row)
    nodes = []; node_receipts = []
    for key in C.KEYS:
        node = row['nodes'][key]; support = supports[key]
        text_raw = np.array(node['raws'][0], copy=True)
        text_output = np.array(node['outputs'][0], copy=True)
        # Only these actual 94 law logits may differ. This is a diagnostic
        # projection, never a replacement for an original retained output.
        text_raw[support['position'], 33:127] = 0.0
        text_output[support['position'], 33:127] = 0.0
        nodes.append({'key': key, 'state': tuple(owned(getattr(node['state'], k)) for k in C.STATE_NAMES),
            'raw_numeric': tuple(owned(x) for x in node['raws'][1:]),
            'output_numeric': tuple(owned(x) for x in node['outputs'][1:]),
            'text_raw_outside_declared_window': owned(text_raw),
            'text_output_outside_declared_window': owned(text_output),
            'path_budget': node['path_budget'], 'time': node['time'], 'support': support,
            'forced_payloads': tuple(x['value']['payload_pins']
                                     for x in emitted[key]['value']['outcomes']),
            'hard_outcomes': tuple((joint, *quality) for joint, quality in zip(
                scores[key]['value']['joint_table']['joint'],
                scores[key]['value']['joint_table']['per_modality']))})
        node_receipts.append(C.keep(retain, 'ascii94.invariant_node.return', nodes[-1]))
    result = {'endpoint': endpoint, 'row': row_index, 'packet_identity': row['packet'].identity,
        'row_identity': row['identity'], 'owner_identity': row['owner'].identity,
        'input_embedding': owned(row['root'].input_tape.embedding),
        'initial_embedding': owned(row['root'].initial_tape.embedding),
        'encoded': owned(row['root'].encoded),
        'critic_words': tuple(owned(row['critic'][k]) for k in ('features', 'raw', 'sigmoid', 'values')),
        'routing_policy': owned(row['policy']['policy']), 'routing_log_policy': owned(row['policy']['log_policy']),
        'routing_inverse_temperature': row['policy']['inverse_temperature'],
        'event_probabilities': tuple(owned(row['branches'][('paid', m, s)]['physics']['signal'].probability_plus)
                                    for m in range(4) for s in (-1, 1)),
        'fees': row['fees'], 'node_receipts': tuple(node_receipts),
        'comparison_projection_only_original_returns_retained': True}
    receipt = C.keep(retain, 'ascii94.invariant_row.return', result)
    return {'value': result, 'nodes': tuple(nodes), 'receipt': receipt}


def compare_rows(old, new, *, retain):
    a, b = old['value'], new['value']
    if (a['endpoint'] != 'before' or b['endpoint'] != 'after' or a['row'] != b['row']
            or a['packet_identity'] != b['packet_identity']):
        raise ValueError('Matched original development row and two newly generated endpoints')
    for name in ('input_embedding', 'initial_embedding', 'encoded', 'routing_policy', 'routing_log_policy'):
        C.same(a[name], b[name], 'Untrained actual ' + name)
    for name in ('critic_words', 'event_probabilities'):
        if len(a[name]) != len(b[name]): raise ValueError('Complete invariant field count')
        for x, y in zip(a[name], b[name]): C.same(x, y, 'Untrained actual ' + name)
    if a['routing_inverse_temperature'] != b['routing_inverse_temperature'] or a['fees'] != b['fees']:
        raise ValueError('Unchanged external preferences, law temperature and exact path fees')
    if len(old['nodes']) != 9 or len(new['nodes']) != 9: raise ValueError('All nine actual nodes')
    for x, y in zip(old['nodes'], new['nodes']):
        if x['key'] != y['key']: raise ValueError('Ordered actual nodes')
        for name in ('state', 'raw_numeric', 'output_numeric'):
            for left, right in zip(x[name], y[name]): C.same(left, right, 'Frozen actual ' + name)
        for name in ('text_raw_outside_declared_window', 'text_output_outside_declared_window'):
            C.same(x[name], y[name], 'Frozen actual ' + name)
        for name in ('path_budget', 'time', 'support', 'forced_payloads', 'hard_outcomes'):
            if x[name] != y[name]: raise ValueError('Actual fixed-law family changed: ' + name)
    value = {'passed': True, 'row': a['row'], 'packet_identity': a['packet_identity'],
        'before_original': old['receipt'], 'after_original': new['receipt'],
        'same_physical_state_raw_numeric_output_and_nonlaw_text_words': True,
        'same_actual_94_codec_outputs_and_exact_hard_returns': True,
        'same_policy_event_law_fees_budget_clocks_and_frozen_embeddings': True,
        'owner_identity_may_change_because_94_bias_words_changed': True,
        'mathematical_scope': 'fixed restricted family; not a general hard-codec Jacobian proof'}
    return C.keep(retain, 'ascii94.matched_family_check', value)


def acceptance(before, after, proposal, *, retain):
    a, b = before['values'], after['values']
    if len(a) != 5 or len(b) != 5: raise ValueError('Actual global J and four H values')
    delta = tuple(Fraction.from_float(y) - Fraction.from_float(x) for x, y in zip(a, b))
    if delta[2:] != (Fraction(0),) * 3:
        raise ValueError('Identical numeric outputs/laws must have identical I/A/V objective words')
    accepted = proposal['positive_proxy_filter'] and delta[0] > 0
    result = {'scope': 'same disclosed two-development-row new output-law objective',
        'before': a, 'after': b, 'exact_F64_word_differences': delta,
        'proxy_dot': proposal['exact_word_proxy_dot'], 'positive_proxy': proposal['positive_proxy_filter'],
        'actual_J_strictly_increased': delta[0] > 0, 'accepted_local': bool(accepted),
        'decision': 'ACCEPT_LOCAL' if accepted else 'HOLD',
        'all_four_H_nondecrease_observed': all(x >= 0 for x in delta[1:]),
        'four_H_floor_is_not_an_acceptance_requirement_in_this_profile': True,
        'actual_new_graphs_and_hard_returns_required': True,
        'strict_real_interval_or_full_IEEE_derivative_claim': False,
        'automatic_external_owner_adoption': False, 'negative_result_preserved': True}
    receipt = C.keep(retain, 'ascii94.complete_endpoint_comparison', result)
    return result, receipt
