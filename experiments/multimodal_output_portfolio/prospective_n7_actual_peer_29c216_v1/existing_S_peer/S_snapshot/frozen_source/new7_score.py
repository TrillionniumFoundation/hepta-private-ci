"""Fixed new seven-row hard scoring; no target reads, generation or training.

The runner owns G/R/T admission and target release. These pure consumer
functions only score its fully retained actual rows and already released
targets. Raw source/array/codec returns remain in the caller's typed store.
"""
from fractions import Fraction as F
import hashlib
import math
import numpy as np
import modal_finite_table as table
import modal_finite_objective as objective
import visible_modal_critic as critic
import natural400_media as media
import natural400_objective_adaptive_actor_native as original
import mm4_fees
from natural400_common import owned
from modal_recording import cost, codec_hooks
from mm4_public import project

PROFILE = 'ndu.modal4.n7.fixed-joint-Direct-hard-score.v1'
N7_SOURCE = 'd9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c'
B2_SOURCE = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
FORMULA_SOURCE = '9ecfa5b5ba22e10ef2dd94f1c4b42f81d0b184220f2ee5bf9c11832ada94c8ae'
OLD_FEE_SOURCE = '97874c58a535bdd13387c059d999890aa46bd91b86d94f5bd779d422084d3be4'
BASE = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
KERNEL = '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'
OWNER_SOURCE = 'd0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
CANDIDATES = ('joint', 'direct')
ACTUATORS = {
    'joint': '8b284794c1c8dfa695d65aabf4cf837ec9cb4c802b93410217d0f7a723f394dd',
    'direct': 'ee6bd49d86a8bdc4afcd0d2b44678d0820d1cda443d661fdd7eef1ea6a9c1db8'}
JOINT_CRITIC = '53b43b65a01931e13f49d71fd6340a02ba17ea0e8d7144300b69360112a548e1'
EPISODES = ('P17_01', 'P17_02', 'P17_03', 'P17_04', 'P37_101', 'P37_102', 'P37_103')
PARTICIPANTS = ('P17',) * 4 + ('P37',) * 3
WEIGHTS = (F(1, 8),) * 4 + (F(1, 6),) * 3
ROW_CALLS = {'joint': 222, 'direct': 144}
AGGREGATE_CALLS = 34


def declaration():
    return {'profile': PROFILE, 'candidates': CANDIDATES,
        'episodes': EPISODES, 'context_weights': tuple(str(w) for w in WEIGHTS),
        'row_named_calls': dict(ROW_CALLS), 'aggregate_named_calls': AGGREGATE_CALLS,
        'total_scoring_named_calls_excluding_target_release': 2596,
        'row_bundles': {'joint': 24, 'direct': 16},
        'row_work': {'joint': cost(decode=96, visible_check=96),
                     'direct': cost(decode=64, visible_check=64)},
        'total_work': cost(decode=1120, visible_check=1120),
        'native_LINEARIZE': 28, 'native_VJP': 0,
        'native_worker_protocol_callbacks_excluded_from_named_calls': True,
        'main_cross_candidate_metric': 'machine_raw_log_external_CE',
        'direct_main_mask': 15, 'static_masks_are_diagnostics_only': tuple(range(16)),
        'new_generator_encoder_optimizer_FD_DP_calls': 0,
        'runner_must_bind_source_and_G_R_T_admission': True}


def _sha(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in '0123456789abcdef' for c in value)):
        raise ValueError('Exact SHA256 identity required')
    return value


def _receipt(value):
    if (type(value) is not dict or value.get('durable') is not True
            or type(value.get('sequence')) is not int or value['sequence'] < 1):
        raise ValueError('Exact durable return receipt required')
    _sha(value.get('sha256'))


def _begin(recorder, label, named, work):
    if recorder.failed or len(recorder.rows) + named > recorder.max_calls:
        raise ValueError('Complete named matrix must fit before any scoring entry')
    if (any(recorder.reserved[k] + work[k] > recorder.limits[k] for k in work)
            or recorder.reserved != recorder.returned_work):
        raise ValueError('Complete exact scoring resource reservation')
    before = {'named': len(recorder.rows), 'reserved': dict(recorder.reserved),
              'returned': dict(recorder.returned_work)}
    recorder.snapshot(label + '.predeclared', {'named_calls': named, 'work': work,
        'before': before, 'source': N7_SOURCE, 'profile': PROFILE})
    return before


def _finish(recorder, before, named, work):
    delta = {k: recorder.reserved[k] - before['reserved'][k] for k in work}
    returned = {k: recorder.returned_work[k] - before['returned'][k] for k in work}
    rows = recorder.rows[before['named']:]
    flags = ('reservation_accepted', 'request_retained', 'operator_entered',
             'returned', 'return_retained')
    if (recorder.failed or len(rows) != named or delta != work or returned != work
            or not all(all(r.get(k) is True for k in flags) for r in rows)):
        raise ValueError('Complete actual named and primitive return matrix differs')
    return {'named_calls': len(rows), 'resource_delta': delta, 'returned_work': returned}


def _admit_row(name, row):
    if name not in CANDIDATES or type(row) is not dict:
        raise ValueError('Exactly the two frozen candidates')
    keys = table.KEYS if name == 'joint' else table.STATIC_KEYS
    expected_profile = table.PROFILE if name == 'joint' else 'ndu.modal4.direct.hard-generation.v1'
    m = row['metadata']
    media.validate_packet(row['packet'])
    if (table._digest(m) != row['identity'] or m['profile'] != expected_profile
            or m['bundles'] != len(keys) or m['payload_count'] != 4 * len(keys)
            or m['target_reads'] != 0 or set(row['frames']) != set(keys)
            or set(row['emitted']) != set(keys)
            or m['packet_identity'] != row['packet'].identity
            or m['base_identity'] != BASE or row['root'].base_identity != BASE
            or m['actuator_identity'] != ACTUATORS[name]
            or row['root'].actuator_identity != ACTUATORS[name]
            or m['source_manifest_sha256'] != OWNER_SOURCE):
        raise ValueError('Actual frozen checkpoint and complete retained row binding')
    _receipt(row['seal_receipt'])
    if name == 'joint':
        c, p = row['critic_return'], row['policy_return']
        critic.validate_return(c)
        critic.validate_policy(p, c['identity'])
        if (m['kernel_identity'] != KERNEL or m['critic_owner_identity'] != JOINT_CRITIC
                or c['owner'].identity != JOINT_CRITIC
                or c['identity'] != m['critic_return_identity']
                or p['identity'] != m['policy_identity'] or p['inverse_temperature'] != 4.0
                or table._digest(c['budget_before_critic']) != m['budget_prefix_identity']
                or c['frame_identity'] != row['common_static']['frame'].identity):
            raise ValueError('Same complete target-free visible policy and physical owner')
    payloads = []
    for key in keys:
        item, frame = row['emitted'][key], row['frames'][key]
        emitted = item['emitted']
        _receipt(item['complete_return_receipt'])
        if (item['frame_identity'] != frame.identity
                or item['output_identity'] != frame.output.identity
                or emitted['observation_identity'] != row['packet'].identity
                or type(emitted['payloads']) is not tuple or len(emitted['payloads']) != 4):
            raise ValueError('Actual output/frame/observation/return identity')
        for mode, raw in enumerate(emitted['payloads']):
            if type(raw) is not bytes:
                raise TypeError('Original emitted codec bytes')
            payloads.append({'key': key, 'mode': mode, 'bytes': len(raw),
                             'sha256': hashlib.sha256(raw).hexdigest()})
    if (tuple(payloads) != m['payloads']
            or tuple((k, row['frames'][k].identity) for k in keys) != m['frame_identities']
            or tuple(row['emitted'][k]['complete_return_receipt'] for k in keys)
               != m['complete_return_receipts']):
        raise ValueError('Retained generation bytes or identities changed')
    return keys


def score_row(name, row, targets, fees, adapter, recorder):
    """Consume one admitted actual G/R row and its already released target."""
    keys = _admit_row(name, row)
    if original.ETA != 4.0:
        raise ValueError('The fixed inverse risk temperature is four')
    if name == 'direct' and adapter is not None:
        raise ValueError('Direct static15 evaluation has no native adapter')
    if type(targets) is not tuple or len(targets) != 4:
        raise ValueError('Four already decoded released targets')
    target_id = table._digest(targets)
    price = mm4_fees.policy(OLD_FEE_SOURCE)
    if fees != mm4_fees.per_row(row['packet'], price):
        raise ValueError('Original fixed same-row fee contract before any numerical call')
    fid = objective.fee_identity(fees)
    work = cost(decode=4 * len(keys), visible_check=4 * len(keys))
    label = 'new7.' + name + '.score'
    before = _begin(recorder, label, ROW_CALLS[name], work)
    try:
        scores = {}
        with codec_hooks(recorder):
            for key in keys:
                scores[key] = recorder.call(label + '.actual_hard_reward', cost(),
                    media.exact_reward, row['packet'], row['emitted'][key]['emitted'], targets)
        recorder.snapshot(label + '.complete_typed_hard_scores', {
            'row_identity': row['identity'], 'target_values_identity': target_id, 'scores': scores})
        records = []
        for key in keys:
            value = scores[key]
            qs = value['per_modality']
            if (type(qs) is not tuple or len(qs) != 4
                    or any(type(q) is not F or not 0 <= q <= 1 for q in qs)
                    or type(value['joint']) is not F
                    or value['joint'] != sum(qs, F()) / 8 + min(qs) / 2
                    or value['quality_is_exact_rational'] is not True
                    or value['soft_gradient_claimed'] is not False):
                raise ValueError('Original complete exact hard quality return')
            records.append({'branch': key, 'per_modality': tuple(str(q) for q in qs),
                'joint': str(value['joint']), 'frame_identity': row['frames'][key].identity,
                'output_identity': row['frames'][key].output.identity,
                'payloads': tuple(p for p in row['metadata']['payloads'] if p['key'] == key)})
        if name == 'joint':
            evaluated = objective.evaluate_row(row, {'row_identity': row['identity'],
                'scores': scores}, adapter, fees=fees, recorder=recorder)
        else:
            exact = tuple(scores['static', m]['joint'] - fees['static_total'][m] for m in range(16))
            values = tuple(float(x) for x in exact)
            evaluated = {'row_identity': row['identity'], 'fee_identity': fid,
                'fees': fees, 'stop_mask': 15, 'static_values': values,
                'actual_static_net_fractions': exact,
                'recursive_ndu': values[15], 'machine_raw_log_external_ce': values[15],
                'new_native_linearisations': 0, 'native_VJPs': 0,
                'all_hard_payloads_freshly_scored': True,
                'static15_was_fixed_before_target_release': True,
                'hard_generator_gradient_claimed': False, 'automatic_adoption': False}
        returned = {'candidate': name, 'profile': PROFILE, 'row_identity': row['identity'],
            'observation_identity': row['packet'].identity, 'base_identity': BASE,
            'actuator_identity': ACTUATORS[name], 'target_values_identity': target_id,
            'fee_identity': fid, 'fees': fees, 'objective': evaluated,
            'hard_score_records': tuple(records), 'fixed_inference_mode':
                'visible_five_action_policy' if name == 'joint' else 'constant_static15',
            'target_or_input_file_reads': 0, 'new_generation_encoder_optimizer_DP_FD_calls': 0,
            'risk_posteriors_are_diagnostic_not_the_sampling_policy': True,
            'ordinary_F64_not_IEEE_interval_validation': True, 'automatic_adoption': False}
        recorder.snapshot(label + '.complete_return_before_checks', returned)
        ledger = _finish(recorder, before, ROW_CALLS[name], work)
        if (evaluated['row_identity'] != row['identity'] or evaluated['fee_identity'] != fid
                or table._digest(targets) != target_id
                or any(not math.isfinite(float(evaluated[k])) for k in
                       ('recursive_ndu', 'machine_raw_log_external_ce'))):
            raise ValueError('Complete finite score, fee and immutable target binding')
        if name == 'joint' and (len(evaluated['whole_box_checks']) != 4
                or not all(g['passed'] is True for g in evaluated['whole_box_checks'])):
            raise ValueError('Retained native whole-box check failed; do not change its profile')
        returned.update(ledger)
        returned['qualified'] = True
        returned['score_identity'] = table._digest(project(returned))
        returned['score_receipt'] = recorder.snapshot(label + '.qualified_complete_return', returned)
        return returned
    except BaseException as exc:
        recorder.snapshot(label + '.failed_prefix', {'candidate': name,
            'row_identity': row['identity'], 'error': (type(exc).__name__, str(exc)),
            'ledger': recorder.record(), 'automatic_retry_or_profile_change': False})
        raise


def _validate_score(value, name, observation):
    if (type(value) is not dict or value.get('profile') != PROFILE
            or value.get('candidate') != name or value.get('qualified') is not True
            or value.get('observation_identity') != observation
            or value.get('base_identity') != BASE
            or value.get('actuator_identity') != ACTUATORS[name]
            or value.get('named_calls') != ROW_CALLS[name]
            or value.get('automatic_adoption') is not False):
        raise ValueError('Complete exact candidate and observation score binding')
    _receipt(value['score_receipt'])
    content = {k: v for k, v in value.items() if k not in ('score_identity', 'score_receipt')}
    if table._digest(project(content)) != value['score_identity']:
        raise ValueError('A previously retained qualified score changed')
    obj = value['objective']
    if (obj['row_identity'] != value['row_identity']
            or obj['fee_identity'] != value['fee_identity']
            or objective.fee_identity(value['fees']) != value['fee_identity']
            or obj['fees'] != value['fees'] or len(obj['static_values']) != 16):
        raise ValueError('Same immutable score, objective and actual fees')
    expected = table.KEYS if name == 'joint' else table.STATIC_KEYS
    records = value['hard_score_records']
    if tuple(x['branch'] for x in records) != expected:
        raise ValueError('All actual hard branches must remain present in fixed order')
    for m in range(16):
        exact = F(records[m]['joint']) - value['fees']['static_total'][m]
        if float(exact) != obj['static_values'][m]:
            raise ValueError('Actual exact quality minus same-row static fee')
    if name == 'direct' and (obj['recursive_ndu'] != obj['static_values'][15]
            or obj['machine_raw_log_external_ce'] != obj['static_values'][15]
            or obj['new_native_linearisations'] != 0):
        raise ValueError('Direct main evaluation is its precommitted static15')


def aggregate(completed_by_episode, *, cohort_binding, recorder):
    """Seven explicitly bound observations; two participant masses of one half."""
    fields = {'episode_id', 'participant_id', 'observation_identity', 'numerator', 'denominator'}
    if (type(cohort_binding) not in (tuple, list) or len(cohort_binding) != 7
            or type(completed_by_episode) is not dict or set(completed_by_episode) != set(EPISODES)
            or original.ETA != 4.0):
        raise ValueError('Complete fixed seven-row cohort and the unchanged CE risk map')
    identities = []
    for i, binding in enumerate(cohort_binding):
        if (type(binding) is not dict or set(binding) != fields
                or binding['episode_id'] != EPISODES[i]
                or binding['participant_id'] != PARTICIPANTS[i]
                or type(binding['numerator']) is not int or binding['numerator'] != 1
                or type(binding['denominator']) is not int
                or F(binding['numerator'], binding['denominator']) != WEIGHTS[i]):
            raise ValueError('Explicit episode/participant/exact-mass mapping, not insertion order')
        identities.append(_sha(binding['observation_identity']))
    if len(set(identities)) != 7 or sum(WEIGHTS, F()) != 1:
        raise ValueError('Seven distinct observations under one exact unit-mass context law')
    for episode, observation in zip(EPISODES, identities):
        pair = completed_by_episode[episode]
        if type(pair) is not dict or set(pair) != set(CANDIDATES):
            raise ValueError('Both frozen candidates must be present for every observation')
        for name in CANDIDATES:
            _validate_score(pair[name], name, observation)
        if (pair['joint']['target_values_identity'] != pair['direct']['target_values_identity']
                or pair['joint']['fee_identity'] != pair['direct']['fee_identity']
                or pair['joint']['fees'] != pair['direct']['fees']):
            raise ValueError('Exactly the same released target and actual row tariff across candidates')
        zero = tuple(pair[n]['hard_score_records'][0] for n in CANDIDATES)
        if any(zero[0][k] != zero[1][k] for k in ('per_modality', 'joint', 'payloads')):
            raise ValueError('The unchanged original static0 base must produce identical hard payloads')
    reference = completed_by_episode[EPISODES[0]]['joint']['fees']
    if any(completed_by_episode[e][n]['fees'][k] != reference[k]
           for e in EPISODES for n in CANDIDATES
           for k in ('resource_policy_sha256', 'old_fee_record_sha256')):
        raise ValueError('One frozen price policy across all seven observations')
    for name in CANDIDATES:
        if len({completed_by_episode[e][name]['row_identity'] for e in EPISODES}) != 7:
            raise ValueError('Seven distinct actual generation row identities per candidate')
    label = 'new7.fixed_aggregate'
    before = _begin(recorder, label, AGGREGATE_CALLS, cost())
    try:
        recorder.snapshot(label + '.bound_inputs', {
            'cohort_binding': tuple(dict(b) for b in cohort_binding),
            'context_weights_exact': tuple(str(w) for w in WEIGHTS),
            'score_identities': tuple((e, tuple(completed_by_episode[e][n]['score_identity']
                for n in CANDIDATES)) for e in EPISODES)})
        masses = owned(np.asarray([float(w) for w in WEIGHTS], dtype='<f8'))
        logs = owned(np.log(masses)[None, :])
        def ce(name, values):
            vector = owned(np.asarray(tuple(values), dtype='<f8')[None, :])
            if vector.shape != (1, 7):
                raise ValueError('One explicit weighted seven-row CE')
            result, posterior = recorder.call(label + '.' + name, cost(), original._ce, logs, vector)
            return {'value': float(result[0]), 'context_posterior': owned(posterior[0]),
                    'actual_row_values': tuple(float(x) for x in vector[0])}
        reports = {}
        for name in CANDIDATES:
            rows = tuple(completed_by_episode[e][name] for e in EPISODES)
            statics = []
            if name == 'joint':
                ndu = ce('joint_recursive_NDU', (x['objective']['recursive_ndu'] for x in rows))
                external = ce('joint_external_CE', (x['objective']['machine_raw_log_external_ce'] for x in rows))
            for m in range(16):
                item = ce(name + '_diagnostic_static_' + str(m),
                          (x['objective']['static_values'][m] for x in rows))
                statics.append(dict(item, mask=m,
                    actual_net_fractions=tuple(str(F(x['hard_score_records'][m]['joint'])
                        - x['fees']['static_total'][m]) for x in rows)))
            if name == 'direct':
                external = statics[15]
                ndu = external
            reports[name] = {'recursive_NDU': ndu['value'], 'external_CE': external['value'],
                'context_NDU_posterior': ndu['context_posterior'],
                'context_external_posterior': external['context_posterior'],
                'recursive_NDU_row_values': ndu['actual_row_values'],
                'external_CE_row_values': external['actual_row_values'],
                'static_comparators': tuple(statics), 'static_selection_performed': False,
                'main_static_mask': 15 if name == 'direct' else None,
                'row_score_identities': tuple(x['score_identity'] for x in rows)}

        result = {'profile': PROFILE, 'cohort_binding': tuple(dict(b) for b in cohort_binding),
            'cohort_binding_identity': table._digest(cohort_binding),
            'context_weights_exact': tuple(str(w) for w in WEIGHTS),
            'context_weight_F64_words': masses, 'context_log_mass_F64_words': logs,
            'inverse_risk_temperature': 4.0, 'candidates': reports,
            'primary_metric': 'machine_raw_log_external_CE',
            'joint_external_CE_minus_direct_static15':
                reports['joint']['external_CE'] - reports['direct']['external_CE'],
            'NDU_is_reported_separately_not_used_as_a_cross_objective_advantage': True,
            'no_context_uniformization_or_N2_aggregate': True,
            'risk_posteriors_are_diagnostic_not_the_sampling_policy': True,
            'static_masks_are_diagnostics_only': True, 'target_based_mask_selection': False,
            'new_native_generator_codec_target_optimizer_DP_FD_VJP_calls': 0,
            'new_scalar_CE_calls': AGGREGATE_CALLS, 'automatic_adoption': False,
            'two_participants_descriptive_scope_not_IID_or_population_generalization': True,
            'ordinary_raw_F64_log_CE_not_exact_normalized_real_or_IEEE_interval_validation': True}
        recorder.snapshot(label + '.complete_return_before_checks', result)
        result.update(_finish(recorder, before, AGGREGATE_CALLS, cost()))
        result['qualified'] = True
        recorder.snapshot(label + '.qualified_complete_return', result)
        return result
    except BaseException as exc:
        recorder.snapshot(label + '.failed_prefix', {
            'error': (type(exc).__name__, str(exc)), 'ledger': recorder.record(),
            'automatic_retry_or_profile_change': False})
        raise
