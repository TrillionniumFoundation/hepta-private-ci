"""Authenticate saved endpoints without importing the solver or the encoder."""
import hashlib
import math
import struct

from endpoint_evidence import canonical, parse

ARMS = ('joint', 'z_path_only', 'alpha_path_only', 'omitted_denominator')
FIELDS = (
    'value', 'policy', 'gradient', 'initial_gradient', 'gamma_full',
    'first_state', 'last_state', 'deadline', 'late_rhs', 'late',
    'late_roots', 'outer_root', 'root_rhs', 'outer_slope', 'weights',
    'late_factors', 'mean', 'variance', 'atom_values', 'event_probabilities',
    'risk_scale', 'risk_partials', 'late_slopes', 'first_curve_values_slopes',
    'last_curve_values_slopes', 'initial_partial_scope',
)
PROFILE_FIELDS = ('length', 'price', 'event_weights', 'deadline_targets',
                  'late_targets', 'dt', 'discount', 'utility_curvature', 'risk_weight')
PARAMETERS = [('trunk.weight', [6, 3]), ('trunk.bias', [6]),
              ('z_head.weight', [4, 6]), ('z_head.bias', [4]),
              ('alpha_head.weight', [4, 6]), ('alpha_head.bias', [4])]
SCALE = 1 << 160


def need(condition, message):
    if not condition:
        raise ValueError(message)


def words(value):
    if isinstance(value, list):
        return [words(v) for v in value]
    need(type(value) in (int, float) and math.isfinite(value), 'finite scalar words')
    return struct.pack('>d', float(value)).hex()


def same(left, right, message):
    need(words(left) == words(right), message)


def exact_word(value):
    need(type(value) in (int, float) and math.isfinite(value), 'finite dyadic input')
    numerator, denominator = float(value).as_integer_ratio()
    need((numerator * SCALE) % denominator == 0, 'input below fixed P160 grid')
    return numerator * SCALE // denominator


def fixed_vector(values, size):
    need(type(values) is list and len(values) == size, 'fixed vector shape')
    return [exact_word(v) for v in values]


def input_map(menu):
    result = {r['relative']: r for r in menu['inputs']}
    need(len(result) == 101, 'all 101 original output files required')
    return result


def read_original(evidence, declared):
    raw, record = evidence.read(declared['path'], declared)
    return parse(raw), record


def base_bind(menu, result, public, index):
    need(result.get('schema') == 'ndu.shared-encoder.actual.v1', 'original RESULT schema')
    need(result.get('complete') is True and result.get('first_error') is None,
         'original complete experiment required')
    need(result.get('all_signed_gains_retained') is True, 'negative observations retained')
    need([e['seed'] for e in result['experiment']] == [34101, 34102], 'complete original seed menu')
    need(len(menu['cases']) == 40 and len(menu['snapshots']) == 10, 'complete endpoint menu')
    need(len({r['call_id'] for r in menu['cases']}) == 40, 'unique original call IDs')
    need(public['event_order'] == ['D0', 'D1', 'D2', 'D3', 'L0', 'L1', 'L2', 'L3'],
         'public event ordinal order')
    need([r['id'] for r in public['contexts']] == menu['context_order'], 'context order')
    need([r['split'] for r in public['contexts']] == ['train', 'train', 'eval', 'eval'],
         'original train/eval split')
    need(index['original_root'] == menu['original_root'] + '/output', 'index original root')
    indexed = {r['relative']: r for r in index['files']}
    need(len(indexed) == len(index['files']) == 334, 'complete original collection index')
    for row in menu['inputs']:
        need(row == indexed[row['relative']], 'menu original transport record mismatch')
    for experiment in result['experiment']:
        need([row['arm'] for row in experiment['arms']] == list(ARMS), 'all four original arms')
        need(all(len(arm['steps']) == 4 for arm in experiment['arms']), 'original four updates per arm')
    return {'complete': True, 'original_RESULT_complete': True,
            'endpoint_count': 40, 'new_model_calls': 0,
            'source_event_labels': public['event_order'],
            'profile_event_labels': menu['profile_event_labels'],
            'position_map': list(range(8)),
            'original_negative_rankings': [e['joint_minus_other_final'] for e in result['experiment']],
            'law_scope': 'exact integer weights divided by 20; original rounded probabilities retained separately',
            'network_scope': 'saved binary64 states; no exact-real network reevaluation or body error enclosure'}


def bind_snapshots(menu, result, evidence, originals):
    snapshots = {}
    records = []
    for item in menu['snapshots']:
        evidence.tick()
        experiment = result['experiment'][item['seed_index']]
        expected = (experiment['initial_checkpoint'] if item['phase'] == 'initial'
                    else experiment['arms'][item['arm_index']]['final_checkpoint'])
        need(item['manifest'] == expected['manifest'] and item['parameters'] == expected['parameters'],
             'snapshot references must be the original RESULT references')
        manifest, manifest_record = read_original(evidence, originals[item['manifest']['path']])
        raw, raw_record = evidence.read(originals[item['parameters']['path']]['path'],
                                        originals[item['parameters']['path']])
        need(manifest['schema'] == 'ndu.shared-encoder.parameters.v1', 'parameter schema')
        manifest_arm = item['arm'] if item['phase'] == 'initial' else item['arm']+'-final'
        need(manifest['seed'] == item['seed'] and manifest['arm'] == manifest_arm, 'parameter identity')
        need(manifest['dtype'] == 'float64' and manifest['endianness'] == 'little'
             and manifest['parameter_count'] == 80 and len(raw) == 640, 'all 80 actual words')
        need([(p['name'], p['shape']) for p in manifest['parameters']] == PARAMETERS, 'network parameter layout')
        need(manifest['parameter_file'] == item['parameters'], 'parameter file reference')
        need(manifest['public_input'] == menu['public_input'], 'parameter/public-input identity')
        need(manifest['completed_training_updates'] == (0 if item['phase'] == 'initial' else 4),
             'snapshot update count')
        values = list(struct.unpack('<80d', raw))
        need(all(math.isfinite(v) for v in values), 'finite saved parameter words')
        if item['phase'] == 'initial':
            for arm in experiment['arms']:
                need(struct.pack('<80d', *arm['steps'][0]['parameters_before']) == raw,
                     'four arms must share the exact initial 80-word state')
        else:
            arm = experiment['arms'][item['arm_index']]
            need(struct.pack('<80d', *arm['parameter_values_final']) == raw,
                 'actual final parameters must equal checkpoint bytes')
            need(struct.pack('<80d', *arm['steps'][-1]['parameters_after']) == raw,
                 'last actual update must reach the saved final checkpoint')
        snapshots[item['id']] = {'manifest': manifest_record, 'parameters': raw_record,
                                 'word_count': 80, 'step0_exact_same_theta': item['phase'] == 'initial',
                                 'later_cross_theta_not_a_direction_control': True}
        records.extend([manifest_record, raw_record])
    return snapshots, records


def result_row(case, result):
    experiment = result['experiment'][case['seed_index']]
    need(experiment['seed'] == case['seed'], 'case seed')
    if case['phase'] == 'initial':
        endpoint = experiment['initial']
        need(case['arm'] == 'shared-initial' and case['arm_index'] is None, 'shared initial shape')
    else:
        arm = experiment['arms'][case['arm_index']]
        need(arm['arm'] == case['arm'], 'case arm')
        endpoint = arm['final']
    row = endpoint[case['split']]['rows'][case['row_index']]
    need(row['context_id'] == case['context_id'] and row['call_id'] == case['call_id'], 'context/call binding')
    need(row['solve_artifact'] == case['solve'] and row['partial_artifact'] == case['partial'],
         'case artifacts must be original RESULT references')
    return row


def bind_case(case, row, solution, partial, public, snapshot):
    need(solution['schema'] == 'ndu.multi-target-initial-afw.v1', 'original solve schema')
    need(solution['complete'] is True and solution['status'] == 'ObservedGapAccepted'
         and solution['first_error'] is None and solution['final_gate']['accepted'] is True,
         'original accepted solve required, not a new solve')
    need(partial['call_id'] == case['call_id'] and partial['context_id'] == case['context_id'],
         'original partial call identity')
    need(partial['solve_artifact'] == case['solve'], 'partial points to this exact saved solve')
    profile, final = solution['profile'], solution['final']
    augment = partial['augmentation']
    binding = augment['binding']
    need(augment['complete'] is True, 'complete original saved-point augmentation')
    need(canonical(profile) == canonical(partial['profile']) == canonical(binding['profile']),
         'full profile is identical across original records')
    need(canonical({name: final[name] for name in FIELDS}) == canonical(binding['point']),
         'full same-forward point snapshot join')
    need(hashlib.sha256(canonical(binding)).hexdigest() == augment['binding_sha256'],
         'original canonical content hash')
    need(binding['forward_label'] == augment['forward_id'], 'forward label kept with real content identity')
    context = next(r for r in public['contexts'] if r['id'] == case['context_id'])
    need(context['split'] == case['split'], 'split cannot be selected or exchanged')
    for key in PROFILE_FIELDS:
        need(canonical(profile[key]) == canonical(context[key]), 'fixed public profile field: ' + key)
    need(profile['event_order'] == ['D1', 'D2', 'D3', 'D4', 'L1', 'L2', 'L3', 'L4'],
         'profile event ordinal map')
    need(profile['law_fee_clock_target_control_dependent'] is False, 'fixed-law profile')
    weights = profile['event_weights']
    need(type(weights) is list and len(weights) == 8 and sum(weights) == 20
         and all(type(w) is int and w > 0 for w in weights), 'complete w/20 law')
    same(profile['probability_f64'], [w / 20 for w in weights], 'original rounded law words')
    same(final['event_probabilities'], profile['probability_f64'], 'same-forward rounded law')
    same(row['z'], profile['initial'], 'saved actual z words')
    same(row['alpha'], profile['alpha'], 'saved actual alpha words')
    same(row['value'], final['value'], 'row value')
    same(partial['value'], final['value'], 'partial value')
    same(augment['value'], final['value'], 'augmentation value')
    same(augment['gradient'], final['gradient'], 'same-forward full q gradient observation')
    same(augment['initial_gradient'], final['initial_gradient'], 'same-forward z gradient observation')
    same(partial['correct_alpha_partial'], augment['alpha_gradient'], 'correct alpha observation')
    same(row['correct_alpha_partial'], augment['alpha_gradient'], 'row correct alpha observation')
    need(type(final['policy']) is list and len(final['policy']) == 5, 'full twenty-control layout')
    q = [fixed_vector(r, 4) for r in final['policy']]
    same(final['policy'][0], final['early'], 'early policy block')
    same(final['policy'][1:], final['late_amounts'], 'late policy blocks')
    need(all(v >= 0 for r in q for v in r), 'exact nonnegative control')
    early = sum(q[0])
    slacks = [SCALE-early-sum(r) for r in q[1:]]
    need(min(slacks) >= 0, 'exact four budget constraints, no repair')
    z = fixed_vector(profile['initial'], 4)
    alpha = fixed_vector(profile['alpha'], 4)
    length = fixed_vector(profile['length'], 4)
    need(all(v == 3*SCALE//2 for v in length), 'fixed L=3/2')
    need(all(0 <= v <= SCALE//2 for v in z), 'initial state global-concavity domain')
    need(all(a > 0 and 8*a*l <= 5*SCALE*SCALE for a, l in zip(alpha, length)), 'alpha L <= 5/8')
    need(all(v >= 0 for v in fixed_vector(profile['price'], 4)), 'nonnegative fixed costs')
    for group in ('deadline_targets', 'late_targets'):
        need(len(profile[group]) == 4, 'four target rows')
        need(all(0 <= v <= SCALE for r in profile[group] for v in fixed_vector(r, 4)), 'target domain')
    dt, rho, lam, beta = [exact_word(profile[k]) for k in
                          ('dt', 'discount', 'utility_curvature', 'risk_weight')]
    need(0 < dt <= SCALE//2 and 0 <= lam < rho and 0 <= beta <= SCALE//4, 'fixed global driver bounds')
    need(len(final['late_roots']) == 4, 'all four saved late roots')
    roots = final['late_roots'] + [final['outer_root']]
    checks = augment['accepted_saved_root_residuals']
    need(len(checks) == 5, 'all five original residual gates')
    for i, (triple, check) in enumerate(zip(roots, checks)):
        need(len(triple) == 3 and type(triple[2]) is int and 0 <= triple[2] <= 64, 'original root triple')
        need(check['name'] == ('late_' + str(i) if i < 4 else 'outer')
             and check['accepted'] is True, 'saved residual order')
        same(triple[0], final['late'][i] if i < 4 else final['value'], 'root center observation')
        same(triple[0], check['value'], 'residual gate center')
        same(triple[1], check['observed_residual'], 'residual gate raw observation')
        need(check['updates'] == triple[2], 'root update count observation')
        need(exact_word(triple[0]) <= 0, 'nonpositive saved root center required')
    return {'case': case['id'], 'source_solve': case['solve'], 'source_partial': case['partial'],
            'forward_label': binding['forward_label'], 'binding_sha256': augment['binding_sha256'],
            'snapshot': snapshot, 'q_words': words(final['policy']),
            'z_words': words(profile['initial']), 'alpha_words': words(profile['alpha']),
            'exact_budget_slack_integers': [str(v) for v in slacks],
            'slack_denominator_power_of_two': 160, 'exact_law': {'weights': weights, 'denominator': 20},
            'probability_f64_words': words(profile['probability_f64']),
            'same_forward_is_content_and_origin_bound': True,
            'real_network_output_enclosure': False, 'full_control_domain_concavity_gate': True}
