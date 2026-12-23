"""Finite train-only capability proposals using the unchanged actual generator."""
import json
from pathlib import Path
import time

import proposal_constraints as constraints
import proposal_sites as sites_api
from proposal_types import CONTEXTS, canonical, digest, relative_name, require
from run_worker import restored, save_checkpoint

INITIAL_SHA = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'
BASE_SHA = 'd82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348'
MODES = ('qualify-only', 'capability-train')


def retained_bytes(store, name):
    relative_name(name)
    require(name in store.files, 'Only a completely retained original may be read')
    item = store.files[name]
    path = store.root/name
    require(not path.is_symlink() and path.is_file(), 'Retained regular original required')
    raw = path.read_bytes()
    require(len(raw) == item['bytes'] and digest(raw) == item['sha256'], 'Retained original changed')
    return raw


def actual(model, packets, checkpoint, store, prefix, modules, progress):
    """Score a complete original law once, then derive capability summaries."""
    progress['stage'] = prefix
    before = model.checkpoint()[0]
    require(digest(before) == checkpoint['sha256'], 'Actual law must use its retained full checkpoint')
    memory_trees, interval, metrics = modules['tree_records'].batch(
        model, packets, store, prefix, modules['empirical_entropic_interval'], progress)
    del memory_trees
    raw_trees = tuple(retained_bytes(store, prefix+'/tree_%02d.json' % index) for index in range(8))
    value = constraints.evaluate_batch(raw_trees, interval,
        lambda name: retained_bytes(store, name), checkpoint['sha256'], prefix=prefix)
    require(model.checkpoint()[0] == before, 'Actual scoring changed parameter words')
    store.json('evaluations/'+prefix.rsplit('/', 1)[-1]+'.json', value.as_dict(), 65536)
    return value, raw_trees, metrics


def nonhead_words(raw, layout):
    return tuple((row['name'], raw[row['offset']:row['offset']+row['bytes']])
                 for row in layout['layout'] if row['name'] not in ('base.head0_w', 'base.head0_b'))


def fixed_site_admission(model, raw, layout, evaluation):
    require(model.arm == 'phase_trainable' and len(raw) == 4*827147,
            'Exactly the original trainable-phase architecture required')
    require(evaluation.all_text_empty and evaluation.all_text_quality_zero,
            'Fixed-site design requires the sealed empty-text initial generator')
    block = next(row for row in layout['layout'] if row['name'] == 'base.flow1_w')
    require(block['shape'] == [32, 44], 'Original feedback matrix layout differs')
    for row in range(32):
        start = block['offset']+4*(44*row+21)
        require(raw[start:start+4*16] == bytes(4*16), 'Every original feedback coefficient must be exact +0 F32')
    return dict(initial_text_all_empty=True, initial_text_all_zero_quality=True,
        feedback_matrix_shape=[32, 44], feedback_columns=[21, 37], exact_zero_feedback_words=512,
        target_free_site_collection_precedes_training_label_construction=True,
        actual_endpoint_state_policy_counts_and_nontext_bytes_equality_still_required=True)


def run(binding, modules, engine, store, report, progress):
    require(binding['mode'] in MODES and binding['arm'] == 'phase_trainable',
            'Explicit new proposal mode and original trainable-phase arm required')
    require(binding['expected_initial_sha256'] == INITIAL_SHA
            and binding['expected_base_sha256'] == BASE_SHA, 'Original initial seals required')
    api = modules['model_bridge']
    bank = modules['bank_input'].Bank(Path(binding['bank_root']))
    progress['bank'] = bank
    started = time.monotonic()
    model, initialization = api.initialized('phase_trainable', engine)
    initial, initial_layout = save_checkpoint(model, store, 'checkpoints/initial')
    raw = retained_bytes(store, initial['name'])
    require(initial['sha256'] == INITIAL_SHA and digest(raw[:4*827123]) == BASE_SHA,
            'The independent pilot-sealed initial parameter words changed')
    store.json('initialization.json', initialization, 65536)
    report.update(initial_checkpoint=initial, initial_base_sha256=BASE_SHA,
        initialization_seconds=time.monotonic()-started, updates_committed=0,
        evaluation_payload_reads=0, encoder_forward_calls=0,
        frozen_encoder=True, original_actual_generator_unchanged=True,
        original_scientific_run_function_unchanged=False,
        general_recursive_NDU_completed=False, BP_free_claimed=False)
    training = bank.load('train')
    require(tuple(packet['index'] for packet in training) == CONTEXTS, 'Exact ordered training cohort required')
    baseline, original_trees, metrics = actual(model, training, initial, store,
        'actual/initial', modules, progress)
    admission = fixed_site_admission(model, raw, initial_layout, baseline)
    frozen_sites = sites_api.collect_text_sites(original_trees, INITIAL_SHA)
    labels = sites_api.make_training_labels(tuple(bytes(packet['targets'][0][1]) for packet in training))
    store.write('sites/frozen_sites.json', canonical(frozen_sites.as_dict()), 60000)
    store.write('sites/labels.json', canonical(labels.as_dict()), 5536)
    store.json('fixed_site_admission.json', admission, 16384)
    del raw, original_trees
    report['train_initial_metrics'] = metrics
    if binding['mode'] == 'qualify-only':
        from proposal_qualify_loss import qualify_loss
        progress['stage'] = 'new-loss-gradient-qualification'
        result = qualify_loss(model, frozen_sites, labels, store, prefix='qualification')
        require(result['passed'] is True and model.checkpoint()[0] == retained_bytes(store, initial['name']),
                'Loss qualification must pass and leave every original parameter unchanged')
        report.update(loss_qualification=result, parameter_updates=0,
            checkpoint_count=1, actual_tree_count=8, actual_batch_count=1,
            final_checkpoint=initial, actual_training_trajectory_executed=False)
    else:
        train_candidates(model, training, initial, initial_layout, baseline,
                         frozen_sites, labels, api, store, modules, report, progress)
    require(all(row['split'] == 'train' for row in bank.access_log), 'Proposal worker read evaluation payload')
    bank.postcheck()


def train_candidates(model, packets, initial, initial_layout, baseline,
                     frozen_sites, labels, api, store, modules, report, progress):
    """Finish each fixed shadow trajectory and all endpoint scores before selection."""
    from proposal_training import joint_trajectory, supervised_trajectory
    progress['stage'] = 'head-only-shadow-32'
    shadow = restored(model, store, initial, initial_layout, api)
    milestones = supervised_trajectory(shadow, frozen_sites, labels, store,
                                      save_checkpoint, prefix='supervised')
    require(type(milestones) is tuple and tuple((m.stage, m.step) for m in milestones)
            == (('supervised', 8), ('supervised', 32)), 'Both complete fixed head milestones required')
    initial_nonhead = nonhead_words(retained_bytes(store, initial['name']), initial_layout)
    warm_values = []
    for milestone in milestones:
        item, layout = milestone.checkpoint.as_dict(), json.loads(milestone.layout_json)
        candidate_raw = retained_bytes(store, item['name'])
        if nonhead_words(candidate_raw, layout) != initial_nonhead:
            raise constraints.FixedSiteInvariantError('Head-only trajectory changed nonhead parameter words')
        candidate = restored(model, store, item, layout, api)
        value, raw_trees, _metrics = actual(candidate, packets, item, store,
            'actual/supervised_%02d' % milestone.step, modules, progress)
        del candidate, candidate_raw, raw_trees
        warm_values.append((milestone.step, value))
    warm_selection = constraints.select_first(baseline, tuple(warm_values), 'supervised')
    store.json('selection/supervised.json', warm_selection.as_dict(), 32768)
    report.update(supervised_selection=warm_selection.as_dict(),
        supervised_steps=32, supervised_site_rows=4864,
        supervised_full_gradient_milestones=[8, 32], supervised_moment_milestones=[8, 32],
        all_internal_full_gradient_reconstruction_claimed=False,
        all_fixed_head_candidates_retained_and_scored=True,
        nonhead_parameter_words_equal_at_both_supervised_endpoints=True,
        evaluation_used_for_selection=False, joint_steps=0,
        actual_training_trajectory_executed=True)
    final, final_layout, final_value = initial, initial_layout, baseline
    if warm_selection.selected_step is None:
        report.update(status='capability_not_restored', joint_stage_skipped=True,
                      updates_committed=0)
    else:
        chosen = next(m for m in milestones if m.step == warm_selection.selected_step)
        final, final_layout = chosen.checkpoint.as_dict(), json.loads(chosen.layout_json)
        final_value = dict(warm_values)[chosen.step]
        require(final['sha256'] == warm_selection.selected_checkpoint_sha256,
                'Selected head checkpoint and original evaluation disagree')
        warm_model = restored(model, store, final, final_layout, api)
        progress['stage'] = 'joint-shadow-two-consecutive-steps'
        joint = joint_trajectory(warm_model, packets, api, store, save_checkpoint, prefix='joint')
        require(type(joint) is tuple and tuple((m.stage, m.step) for m in joint)
                == (('joint', 1), ('joint', 2)), 'Both complete accumulated joint milestones required')
        joint_values = []
        for milestone in joint:
            item, layout = milestone.checkpoint.as_dict(), json.loads(milestone.layout_json)
            candidate = restored(model, store, item, layout, api)
            value, raw_trees, _metrics = actual(candidate, packets, item, store,
                'actual/joint_%02d' % milestone.step, modules, progress)
            del candidate, raw_trees
            joint_values.append((milestone.step, value))
        selection = constraints.select_first(final_value, tuple(joint_values), 'joint')
        store.json('selection/joint.json', selection.as_dict(), 32768)
        report.update(joint_selection=selection.as_dict(), joint_stage_skipped=False,
            joint_steps=2, all_fixed_joint_candidates_retained_and_scored=True,
            joint_second_step_uses_uncommitted_first_step=True, updates_committed=1)
        if selection.selected_step is not None:
            chosen = next(m for m in joint if m.step == selection.selected_step)
            final, final_layout = chosen.checkpoint.as_dict(), json.loads(chosen.layout_json)
            final_value = dict(joint_values)[chosen.step]
            require(final['sha256'] == selection.selected_checkpoint_sha256,
                    'Selected joint checkpoint and original evaluation disagree')
            report['updates_committed'] = 2
        report['status'] = 'capability_restored_on_fixed_training_cohort'
    retained_model = restored(model, store, final, final_layout, api)
    require(digest(retained_model.checkpoint()[0]) == final['sha256'], 'Final retained full checkpoint roundtrip')
    expected_batches = 3 if warm_selection.selected_step is None else 5
    require(progress['actual_batches'] == expected_batches
            and progress['actual_trees'] == 8*expected_batches, 'Exact finite train-only actual schedule differs')
    report.update(final_checkpoint=final, final_actual_evaluation=final_value.as_dict(),
        checkpoint_count=expected_batches, full_head_gradient_count=2,
        full_joint_gradient_count=0 if expected_batches == 3 else 2,
        full_head_moment_arrays=4, actual_tree_count=8*expected_batches,
        actual_head_emissions_and_decodes=608*expected_batches,
        actual_policy_calls=72*expected_batches, exact_leaf_scores=584*expected_batches,
        all_actual_payloads_saved=True, original_fee_excludes_additional_phase_compute=True,
        held_out_or_population_improvement_claimed=False,
        full_optimizer_numeric_replay_of_unsaved_internal_arrays_claimed=False)
