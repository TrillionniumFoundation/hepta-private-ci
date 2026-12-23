"""New train-only schedule; no old pilot/training pass is reused or relabelled."""
import math

from audit_bundle import need
from audit_proposal_actual import actual_batch, select, verify_sites
from audit_proposal_numeric import finite_time, same
from audit_proposal_training import (BASE_SHA, INITIAL_SHA, head_trajectory, initial_checkpoint,
                                     joint_trajectory)


def initialization(bundle, report, config, initial):
    value = bundle.json('initialization.json', 65536)
    required = {'seed', 'parameters', 'initial_fusion', 'data_sampling', 'phase_body_seed',
        'fixed_trainable_initial_words_checked', 'initializer_draw_plan',
        'generator_before_hex', 'generator_after_hex'}
    need(type(value) is dict and set(value) == required, 'Complete original initializer metadata schema')
    expected = dict(seed=3126701, parameters=827123,
        initial_fusion='typed-text-image-audio-video-4x768-to-4x4-v2', data_sampling=False,
        phase_body_seed=2029249005, fixed_trainable_initial_words_checked=True,
        initializer_draw_plan='V1 shapes/order; adapter row blocks, omit mask columns')
    for name, wanted in expected.items():
        same(value[name], wanted, 'Original recorded initialization definition')
    for name in ('generator_before_hex', 'generator_after_hex'):
        word = value[name]
        need(type(word) is str and 0 < len(word) <= 32768 and len(word) % 2 == 0
             and all(c in '0123456789abcdef' for c in word), 'Canonical saved generator-state bytes')
    same(report['initial_checkpoint'], initial['descriptor'], 'Full initial checkpoint descriptor')
    need(report['initial_base_sha256'] == config['expected_base_sha256'] == BASE_SHA
         and config['expected_initial_sha256'] == INITIAL_SHA, 'External immutable initial seals')
    finite_time(report['initialization_seconds'])
    return dict(initial_checkpoint_sha256=INITIAL_SHA, initial_base_sha256=BASE_SHA,
        initializer_record_sha256=bundle.files['initialization.json']['sha256'],
        full_seed_draw_replay=False)


def fields(report, expected):
    for name, value in expected.items():
        need(name in report, 'Required new schedule report field: '+name)
        same(report[name], value, 'Exact new schedule report field: '+name)
    return set(expected)


def run_schedule(bundle, config, report, bank, qualification_reader):
    need(config['mode'] in ('qualify-only', 'capability-train')
         and config['arm'] == 'phase_trainable', 'Explicit new proposal mode and original architecture')
    initial = initial_checkpoint(bundle)
    initialized = initialization(bundle, report, config, initial)
    used = {'initial_checkpoint', 'initial_base_sha256', 'initialization_seconds'}
    used |= fields(report, dict(evaluation_payload_reads=0, encoder_forward_calls=0,
        frozen_encoder=True, original_actual_generator_unchanged=True,
        original_scientific_run_function_unchanged=False,
        general_recursive_NDU_completed=False, BP_free_claimed=False))
    packets = bank.load('train')
    need([p['index'] for p in packets] == list(range(8, 16)), 'Exactly the fixed train-only cohort')
    baseline = actual_batch(bundle, 'actual/initial', INITIAL_SHA, packets)
    used |= fields(report, dict(train_initial_metrics=bundle.json('actual/initial/summary.json', 16384)))
    site = verify_sites(bundle, baseline, initial, packets)
    batches, checkpoints = [baseline], [initial]
    result = dict(mode=config['mode'], arm='phase_trainable', initialization=initialized,
                  frozen_sites=site['audit'], evaluations_semantically_read=0,
                  original_initial_neural_head_replayed=False)
    if config['mode'] == 'qualify-only':
        checked = qualification_reader(bundle, site, initial, report['loss_qualification'])
        need(checked['passed'] is True, 'Every new stored numerical qualification check passes')
        used.add('loss_qualification')
        used |= fields(report, dict(parameter_updates=0, checkpoint_count=1, actual_tree_count=8,
            actual_batch_count=1, final_checkpoint=initial['descriptor'],
            actual_training_trajectory_executed=False, updates_committed=0))
        result.update(loss_qualification=checked, parameter_updates=0, actual_batches=1,
                      initial_parameter_update_replay_required=False)
    else:
        heads, head_checked = head_trajectory(bundle, initial)
        warm = {step:actual_batch(bundle, 'actual/supervised_%02d' % step,
                                 heads[step]['descriptor']['sha256'], packets) for step in (8, 32)}
        batches += [warm[8], warm[32]]
        checkpoints += [heads[8], heads[32]]
        selection = select(bundle, baseline, warm, 'supervised')
        used |= fields(report, dict(supervised_selection=selection, supervised_steps=32,
            supervised_site_rows=4864, supervised_full_gradient_milestones=[8, 32],
            supervised_moment_milestones=[8, 32],
            all_internal_full_gradient_reconstruction_claimed=False,
            all_fixed_head_candidates_retained_and_scored=True,
            nonhead_parameter_words_equal_at_both_supervised_endpoints=True,
            evaluation_used_for_selection=False, actual_training_trajectory_executed=True))
        final, final_value, updates = initial, baseline, 0
        result.update(supervised=head_checked, supervised_selection=selection)
        if selection['selected_step'] is None:
            used |= fields(report, dict(status='capability_not_restored', joint_stage_skipped=True,
                                        joint_steps=0, updates_committed=0))
        else:
            chosen = selection['selected_step']
            final, final_value, updates = heads[chosen], warm[chosen], 1
            joints, joint_checked = joint_trajectory(bundle, final)
            joint_values = {step:actual_batch(bundle, 'actual/joint_%02d' % step,
                              joints[step]['descriptor']['sha256'], packets) for step in (1, 2)}
            batches += [joint_values[1], joint_values[2]]
            checkpoints += [joints[1], joints[2]]
            joint_selection = select(bundle, final_value, joint_values, 'joint')
            if joint_selection['selected_step'] is not None:
                chosen = joint_selection['selected_step']
                final, final_value, updates = joints[chosen], joint_values[chosen], 2
            used |= fields(report, dict(joint_selection=joint_selection, joint_stage_skipped=False,
                joint_steps=2, all_fixed_joint_candidates_retained_and_scored=True,
                joint_second_step_uses_uncommitted_first_step=True,
                status='capability_restored_on_fixed_training_cohort', updates_committed=updates))
            result.update(joint=joint_checked, joint_selection=joint_selection)
        count = len(batches)
        need(count in (3, 5) and len(checkpoints) == count, 'Exact fixed finite proposal schedule')
        used |= fields(report, dict(final_checkpoint=final['descriptor'],
            final_actual_evaluation=final_value['value'], checkpoint_count=count,
            full_head_gradient_count=2, full_joint_gradient_count=2 if count == 5 else 0,
            full_head_moment_arrays=4, actual_tree_count=8*count,
            actual_head_emissions_and_decodes=608*count, actual_policy_calls=72*count,
            exact_leaf_scores=584*count, all_actual_payloads_saved=True,
            original_fee_excludes_additional_phase_compute=True,
            held_out_or_population_improvement_claimed=False,
            full_optimizer_numeric_replay_of_unsaved_internal_arrays_claimed=False))
        result.update(actual_batches=count, updates_committed=updates,
            final_checkpoint=final['descriptor'], final_evaluation=final_value['value'],
            full_joint_F32_update_replay=len(batches) == 5,
            complete_head_optimizer_numeric_replay=False)
    used |= fields(report, dict(actual_batches=len(batches), actual_trees=8*len(batches)))
    access = bank.verify_accesses(bundle.json('input_accesses.json', 65536), 'pilot')
    need(access['evaluation_accesses'] == 0 and access['training_accesses'] == 72,
         'Bank helper pilot restriction means train-only semantic access in both new modes')
    result.update(input_accesses=access, checkpoints=[c['checked'] for c in checkpoints],
        batches=[dict(actual=b['value'], independent=b['batch_audit']) for b in batches],
        original_payload_names=sorted({name for batch in batches
                                      for name in batch['batch_audit']['original_payload_names']}),
        report_fields_checked=sorted(used), fresh_new_complete_schedule=True,
        inherited_b86_complete_schedule_executed=False,
        stored_full_parameter_gradients_not_a_derivative_correctness_proof=True)
    return result
