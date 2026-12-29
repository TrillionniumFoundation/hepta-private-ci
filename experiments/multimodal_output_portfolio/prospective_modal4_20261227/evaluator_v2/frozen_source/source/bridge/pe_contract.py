"""A new seven-video prospective protocol; no experiment runs on import.

The original P25/P30 design remains immutable. This protocol consumes the
later P18/P31 development selection. It does not assert globally unseen data.
"""
import hashlib
import json
from fractions import Fraction

PROFILE = 'ndu.modal4.prospective-seven-fixed-forward.v2'
DEVELOPMENT = ('P18_08', 'P31_06')
ORDINALS = (2, 3)
EPISODES = ('P17_01', 'P17_02', 'P17_03', 'P17_04', 'P37_101', 'P37_102', 'P37_103')
PARTICIPANTS = ('P17',) * 4 + ('P37',) * 3
CONTEXT_WEIGHTS = (Fraction(1, 8),) * 4 + (Fraction(1, 6),) * 3
ARM_NAMES = ('original_static', 'shared_static', 'independent_direct', 'development_selected')
SOURCE_SHA = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
ORIGINAL_A_SOURCE_SHA = 'd0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
EXECUTOR_SHA = 'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
ORIGINAL_A_EXECUTOR_SHA = 'a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd'
ORIGINAL_A_SOURCE_COMMIT = '50ec1553d53cd2250db6d2b6e07a259aa9dcd371'
BASE_OWNER = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
KERNEL_ID = '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'
TRAINING_LABEL = 'mm4.training.complete_fixed_two_candidates'
EXPOSURE = {
    'whole_annotation_CSV_historically_read': True,
    'absent_from_two_bound_historical_cohorts': True,
    'all_project_or_owner_history_complete': False,
    'particular_future_target_prior_use': 'UNKNOWN',
    'foundation_pretraining_overlap': 'UNKNOWN',
    'never_label_read_claim': False,
    'population_or_IID_generalization_claim': False,
    'independent_sampling_units': 2,
}


def sha(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in '0123456789abcdef' for c in value)):
        raise ValueError('A complete actual SHA256 is required')
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=True, allow_nan=False).encode('ascii')).hexdigest()


def menu_descriptor(index):
    """Index semantics from the frozen development menu, not a new selection."""
    if type(index) is not int or not 0 <= index < 50:
        raise ValueError('The actual development index is in the fixed50 menu')
    if index <= 16:
        phase, offset = 'baseline', index
    elif index <= 33:
        phase, offset = 'shared', index - 17
    else:
        phase, offset = 'direct', index - 34
    return {'phase': phase,
        'mode': 'visible_five_action_policy' if offset == 16 else 'constant_static_subset',
        'mask': None if offset == 16 else offset}


def frozen_arms(selection):
    """Read three already-chosen indices. Never maximize any test output."""
    if (tuple(selection['ordinals']) != ORDINALS or tuple(selection['episodes']) != DEVELOPMENT
            or len(selection['menu']) != 50 or selection['baseline_index'] != 0
            or selection['automatic_adoption'] is not False):
        raise ValueError('The actual later P18/P31 development selection is required')
    selected = selection['selected_index']
    direct = selection['independently_trained_Direct_best_constant_subset_index']
    shared = selection['same_shared_owner_best_constant_subset_index']
    if type(direct) is not int or direct not in range(34, 50) or type(shared) is not int or shared not in range(17, 33):
        raise ValueError('Independently trained Direct and same-owner static selected only on development')
    if selection['selected'] != selection['menu'][selected]:
        raise ValueError('Saved selected row and index disagree')
    arms = []
    for name, index in zip(ARM_NAMES, (0, shared, direct, selected)):
        expected = menu_descriptor(index)
        item = selection['menu'][index]
        if any(item[k] != v for k, v in expected.items()):
            raise ValueError('Original fixed50 ordering differs')
        if (item['same_mode_for_both_contexts'] is not True
                or item['target_reading_inference_router'] is not False):
            raise ValueError('An offline global mode, not a per-test oracle')
        arms.append({'name': name, 'development_menu_index': index, **expected,
                     'inverse_temperature': 4.0 if expected['mask'] is None else None})
    return tuple(arms)


def validate_arms(arms):
    if type(arms) is not tuple or tuple(a['name'] for a in arms) != ARM_NAMES:
        raise ValueError('Four fixed arms; no omission or test-time reselection')
    for a in arms:
        if set(a) != {'name', 'development_menu_index', 'phase', 'mode', 'mask', 'inverse_temperature'}:
            raise ValueError('Complete frozen arm descriptor')
        if any(a[k] != v for k, v in menu_descriptor(a['development_menu_index']).items()):
            raise ValueError('Frozen arm/index mismatch')
        if a['inverse_temperature'] != (4.0 if a['mask'] is None else None):
            raise ValueError('Original visible policy temperature remains fixed')
    if (arms[0]['development_menu_index'] != 0 or arms[1]['development_menu_index'] not in range(17, 33)
            or arms[2]['development_menu_index'] not in range(34, 50)):
        raise ValueError('Original/shared/Direct baseline identities')
    return arms


def keys(arm):
    return ((('static', 15),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))
            if arm['mask'] is None else (('static', arm['mask']),))


def declared_matrix(arms):
    validate_arms(arms)
    dynamic = int(arms[3]['mask'] is None)
    bundles = 7 * (4 + 8 * dynamic)
    static_named = sum(19 + 2 * a['mask'].bit_count() + int(a['mask'] == 1)
                       for a in arms if a['mask'] is not None)
    return {'schema': 'ndu.modal4.prospective-call-matrix.v1',
        'videos': 7, 'participants': 2, 'fixed_arms': 4, 'generation_row_arm_phases': 28,
        'public_read_and_promotion_named': 7 * 17,
        'generation_named': 7 * (static_named + 319 * dynamic),
        'hard_bundles': bundles, 'hard_payloads': 4 * bundles,
        'q_steps': 7 * 128 * dynamic, 'actor_calls': 7 * 8 * dynamic,
        'kernel_calls': 7 * 8 * dynamic, 'native_LINEARIZE': 7 * 4 * dynamic,
        'hard_reward_calls': bundles, 'target_decode_calls': 28,
        'score_named_excluding_release': 9 * bundles + 7 * 6 * dynamic + 24,
        'aggregate_CE_calls': 24, 'native_worker_sessions': 7 * dynamic,
        'native_original_callbacks_if_one_fresh4L_session_per_dynamic_row': 7 * 23 * dynamic,
        'target_descriptor_reads': 7, 'target_payload_reads': 28,
        'new_encoder_calls_by_this_consumer': 0,
        'required_new_upstream_modality_vectors_if_no_actual_producer_exists': 28,
        'training_DP_LP_optimizer_updates_FD_VJP': 0,
        'test_menu_maximization': 0, 'deployment_sampler': 0,
        'participant_context_weights': tuple(str(x) for x in CONTEXT_WEIGHTS),
        'same_arm_duplicates_intentionally_not_deduplicated_after_test_access': True,
        'work_and_duration_are_limits_not_measured_runtime': True}


def freeze_metadata(selection, *, checkpoint, actual_B, actual_A, fee_policy, source_closure):
    """Must be written/published before any newly prepared test inputs are consumed."""
    arms = frozen_arms(selection)
    for pin in (checkpoint, actual_B['result'], actual_A['result']):
        sha(pin['sha256'])
        if type(pin['bytes']) is not int or pin['bytes'] <= 0:
            raise ValueError('Actual immutable checkpoint/results, no placeholder success')
    value = {'schema': 'ndu.modal4.prospective-freeze.v2', 'profile': PROFILE,
        'development_episodes': DEVELOPMENT, 'development_ordinals': ORDINALS,
        'prior_P25_P30_design_and_negative_results_preserved': True,
        'reserved_episodes': EPISODES, 'reserved_participants': PARTICIPANTS,
        'exposure_scope': EXPOSURE, 'checkpoint': checkpoint,
        'actual_stage_B': actual_B, 'actual_stage_A': actual_A,
        'base_identity': BASE_OWNER, 'kernel_identity': KERNEL_ID,
        'source_closure': source_closure, 'fee_policy': fee_policy,
        'arms': arms, 'matrix': declared_matrix(arms),
        'test_data_available_or_admitted': False,
        'test_outputs_must_be_fresh': True,
        'new_target_release_requires_all7_all4arm_payload_readback': True,
        'same_mask_rule_and_same_original_price_map': True,
        'new_normal_execution_authority': False}
    return {'value': value, 'identity': digest(value)}
