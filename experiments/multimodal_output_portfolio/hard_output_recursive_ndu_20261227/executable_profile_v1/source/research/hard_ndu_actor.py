"""Source proposal: actual hard boundaries, fresh native recursive backups.

This module requires an externally admitted HardCache.  It neither performs
admission nor changes the failed producer's status.  The execution profile,
complete dependency pins and native-session request are separate work.
"""
from fractions import Fraction
import numpy as np

import natural400_adaptive_actor_core as core
import natural400_objective_adaptive_actor_native as objective
import natural400_terminal as terminal
from natural400_common import owned
from native_c0_client import fword
from native_weighted_adapter import admit as admit_native
from actor72_hard_cache import HardCache, PATHS, ACTIVE, bind_actor_owner
from actor72_external_ce import _raw_bar, _merge_bars
from actor72_support import Trace, array, digest, same_words

PROFILE = 'ndu.actor72.actual-hard-native-recursion.fixed-fd.v1'


def evaluate_hard_ndu(cache, owner, adapter, *, retain, backward=True):
    """One fresh recursive primal and its 72-word actor derivative.

    Physics, input, state, hard outputs, target law, preference map and all
    twenty nonactor parameter blocks remain fixed.  Only routing logits vary.
    All native linearizations and pullbacks are fresh; no saved C0 handle is
    consumed.  F64 arithmetic is not presented as an outward real enclosure.
    """
    if type(backward) is not bool:
        raise TypeError('Explicit primal-only or full-adjoint mode')
    if type(cache) is not HardCache:
        raise TypeError('Externally admitted exact HardCache is required')
    bind_actor_owner(cache, owner)
    admit_native(adapter, core.q, live=True)
    if not callable(retain):
        raise TypeError('Complete operation return retention is required')
    tree, words, trace = cache.tree, cache.records, Trace(retain)
    if tree.static or tuple(words['paths']) != PATHS or len(tree.packets) != 2:
        raise ValueError('One admitted dynamic N2 tree')
    if (core.CAP, core.ETA, core.EMIT_UNITS, core.REFINE_UNITS) != (52, 4.0, 9, 18):
        raise ValueError('Original reference clock and tariff contract')
    binding = {'profile': PROFILE, 'backward_requested': backward, 'source_cache_identity': cache.identity,
               'source_tree_identity': tree.identity,
               'source_physical_owner_identity': tree.owner.identity,
               'routing_owner_identity': owner.identity,
               'nonactor_identity': words['nonactor_identity'],
               'original_admission_sha256': words['admission_sha256']}
    binding_id = digest(binding)
    retain({'operation': 'hard_ndu_evaluation_binding', 'phase': 'returned',
            'binding': binding, 'identity': binding_id})

    actors = {}
    for path in ACTIVE:
        node = words['nodes'][path]
        f, logits, soft, policy, logs = trace.call(
            'hard_ndu_actor', core.actor, owner, node['boundary'], node['mass'],
            words['encoded'], len(path), False)
        same_words(f, node['actor_features'], 'Frozen actor features')
        for label, value in [('logits', logits), ('soft', soft), ('policy', policy), ('logs', logs)]:
            array(value, (2, 3), label)
        if np.any(policy < core.FLOOR) or np.any(policy > core.FLOOR + core.INTERIOR):
            raise ValueError('Original positive policy floor')
        actors[path] = {'features': f, 'logits': logits, 'soft': soft,
                        'policy': policy, 'logs': logs}

    values, actions, posteriors, steps = {}, {}, {}, {}
    bounds = adapter.driver.ContinuationBox(-.35, 1.0)
    for path in reversed(PATHS):
        gross = words['gross_exact'][path]
        if (type(gross) is not tuple or len(gross) != 2 or
                any(type(x) is not Fraction or not 0 <= x <= 1 for x in gross)):
            raise ValueError('Exactly retained rational hard quality')
        q = np.zeros((2, 3), dtype='<f8')
        q[:, 0] = np.array(tuple(map(float, gross)), dtype='<f8') - 9 * core.PRICE
        if path in ACTIVE:
            node = tree.nodes[path]
            for action in (1, 2):
                minus, plus = path + ((action, -1),), path + ((action, 1),)
                children = owned(np.stack((values[minus], values[plus]), axis=1))
                same = objective._same_state_rows(tree.nodes[minus].state, tree.nodes[plus].state)
                if np.any(same & (children[:, 0] != children[:, 1])):
                    raise ValueError('Identical visible physical states have different values')
                probability = node.signals[action].probability_plus
                conditioning = {
                    # These identify the ORIGINAL physical generator.  The
                    # separately retained binding identifies current routing.
                    'tree_identity': tree.identity,
                    'owner_identity': tree.owner.identity,
                    'input_identity': tree.input_tape.identity,
                    'node_identity': node.identity,
                    'kernel_source_id': tree.kernel.source_id,
                    'path': path, 'action': action,
                    'probability_words': tuple(fword(float(p)) for p in probability),
                }
                request = {'operation': 'hard_ndu_c0', 'phase': 'request',
                           'evaluation_binding': binding_id, 'path': path,
                           'action': action, 'children': children,
                           'current_fee': 18 * core.PRICE, 'conditioning': conditioning}
                retain(request)
                step = adapter.forward(node.state, children.tolist(), probability.tolist(),
                    bounds=bounds, current_fees=[18 * core.PRICE] * 2,
                    conditioning=conditioning)
                retain({'operation': 'hard_ndu_c0', 'phase': 'returned',
                        'evaluation_binding': binding_id, 'path': path,
                        'action': action, 'step': objective._step_record(step)})
                steps[path, action] = step
                q[:, action] = array(np.asarray(step.values, dtype='<f8'), (2,), 'fresh C0 values')
            value, tilted = trace.call('hard_ndu_action_ce', objective._ce, actors[path]['logs'], q)
        else:
            # The forced Emit expression is exactly the scalar action value;
            # no artificial logit, actor call, zero-probability quotient, or
            # three-way CE is needed in this new profile.
            value = owned(q[:, 0])
            tilted = owned(np.broadcast_to([1.0, 0.0, 0.0], (2, 3)))
        values[path], actions[path], posteriors[path] = owned(value), owned(q), owned(tilted)

    base_fees = tuple(terminal.fees(packet, mode='dynamic') for packet in tree.packets)
    fixed = np.array([float(7 * terminal.UNIT_PRICE + f['setup_fee'] + f['copy_fee'])
                      for f in base_fees], dtype='<f8')
    fixed = owned(fixed + words['extra_fee'])
    context_values = owned(values[()] - fixed)
    root, context_tilt = trace.call('hard_ndu_context_ce', objective._context, context_values)
    if type(root) is not float or not np.isfinite(root):
        raise FloatingPointError('Finite recursive global utility')
    if not backward:
        # Each fixed finite-difference endpoint gets all fresh actor values,
        # native linearizations and cubic solves. No old handle or baseline
        # recursive primal is reused. An absent reverse is not a zero gradient.
        bind_actor_owner(cache, owner)
        result = {'schema': PROFILE + ':primal-return', 'binding': binding,
                  'evaluation_identity': binding_id, 'recursive_ndu': root,
                  'context_values': context_values, 'context_posterior': context_tilt,
                  'row_fixed_fees': fixed, 'values': values, 'action_values': actions,
                  'action_posteriors': posteriors, 'actors': actors,
                  'backward_performed': False, 'parameter_bars': None,
                  'trace_counts': trace.counts, 'expected_native_forward_batches': 10,
                  'expected_native_reverse_batches': 0,
                  'expected_native_linearize_scalars': 20, 'expected_native_VJP_scalars': 0,
                  'expected_actor_batches': 5, 'actor_parameter_words': 72,
                  'new_generation_scoring_target_or_codec_calls': 0,
                  'parameter_updates': 0, 'real_outward_error_bound_claimed': False}
        result['identity'] = digest(result)
        retain({'operation': 'evaluate_hard_ndu', 'phase': 'returned', 'value': result})
        return result
    credit = {p: np.zeros(2, dtype='<f8') for p in PATHS}
    credit[()] = context_tilt.copy()
    raw_bars, action_credit, pulled_rows = {}, {}, {}
    for path in PATHS:
        local = owned(credit[path][:, None] * posteriors[path])
        action_credit[path] = local
        if path not in ACTIVE:
            continue
        raw_bars[path] = trace.call('hard_ndu_floor_pullback', _raw_bar,
                                   actors[path]['soft'], actors[path]['policy'], -local / 4.0)
        for action in (1, 2):
            retain({'operation': 'hard_ndu_c0_reverse', 'phase': 'request',
                    'evaluation_binding': binding_id, 'path': path,
                    'action': action, 'value_bars': owned(local[:, action])})
            pulled = adapter.pullback(steps[path, action], local[:, action].tolist())
            row = {'children': pulled.children, 'probability_plus': pulled.probability_plus,
                   'full_state': pulled.full_state, 'current_fee': pulled.current_fee,
                   'features': pulled.features, 'profile': pulled.profile, 'layout': pulled.layout}
            retain({'operation': 'hard_ndu_c0_reverse', 'phase': 'returned',
                    'evaluation_binding': binding_id, 'path': path, 'action': action, 'value': row})
            child = array(np.asarray(pulled.children, dtype='<f8'), (2, 2), 'fresh native child credit')
            if np.any(child <= 0):
                raise FloatingPointError('Positive supported recursive utility credit')
            for column, sign in enumerate((-1, 1)):
                credit[path + ((action, sign),)] += child[:, column]
            pulled_rows[path, action] = row
    bars = trace.call('hard_ndu_merge_parameter_bars', _merge_bars, words['nodes'], raw_bars)
    bind_actor_owner(cache, owner)
    result = {'schema': PROFILE + ':return', 'binding': binding,
              'evaluation_identity': binding_id, 'recursive_ndu': root,
              'context_values': context_values, 'context_posterior': context_tilt,
              'row_fixed_fees': fixed, 'values': values, 'action_values': actions,
              'action_posteriors': posteriors, 'actors': actors, 'value_credit': credit,
              'action_credit': action_credit, 'raw_logit_bars': raw_bars,
              'backward_performed': True, 'parameter_bars': bars['blocks'], 'per_node_parameter_bars': bars['per_active_node'],
              'native_reverse_rows': pulled_rows, 'trace_counts': trace.counts,
              'expected_native_forward_batches': 10, 'expected_native_reverse_batches': 10,
              'expected_native_linearize_scalars': 20, 'expected_native_VJP_scalars': 20,
              'expected_actor_batches': 5, 'actor_parameter_words': 72,
              'hard_boundary_law': 'same two original singleton target quartets',
              'head_or_physics_parameter_derivative_claimed': False,
              'new_generation_scoring_target_or_codec_calls': 0,
              'new_actual_hard_payoff_values': 0, 'parameter_updates': 0,
              'hard_codec_derivative_claimed': False, 'hardware_tariff_calibrated': False,
              'native_clock_scope': 'unit model reference, not QVI physical time or wall time',
              'real_outward_error_bound_claimed': False}
    result['identity'] = digest(result)
    retain({'operation': 'evaluate_hard_ndu', 'phase': 'returned', 'value': result})
    return result
