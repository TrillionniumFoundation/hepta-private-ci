"""One fixed initial/head8 eval pair, using the unchanged complete generator."""
from pathlib import Path
import time

import heldout_checkpoints as cp
import heldout_summary as summary

EXPECTED_CALLS = dict(initial=8,head=608,policy=72,advance=64,phase_rows=8)


def run(binding, modules, engine, store, report, progress, prepared):
    cp.need(set(binding) == {'schema','mode','arm','bank_root'}
        and binding['schema'] == 'fixed-pair-eval-run-call-v1'
        and binding['mode'] == 'fixed-checkpoint-eval'
        and binding['arm'] == 'phase_trainable', 'Explicit evaluation-only call contract')
    cp.need(set(prepared['items']) == set(prepared['layouts']) == {'initial','head8'}
        and prepared['proof']['full_initial_identity'] == cp.INITIAL
        and prepared['proof']['full_head8_identity'] == cp.HEAD8,
        'Pre-import complete checkpoint admission')
    api = modules['model_bridge']
    bank = modules['bank_input'].Bank(Path(binding['bank_root']))
    progress['bank'] = bank
    progress['stage'] = 'template-initialization-with-original-flags'
    started = time.monotonic()
    template, initialization = api.initialized('phase_trainable',engine)
    template_raw, template_layout = template.checkpoint()
    cp.need(cp.identity(template_raw) == cp.INITIAL
        and template_layout == prepared['layouts']['initial'],
        'Template must match complete original initial bytes and layout')
    store.json('initialization.json',initialization,65536)
    report.update(initialization_seconds=time.monotonic()-started,
        initial_template_matches_original=True,model_arm='phase_trainable',
        phase_train_body=True,optimizer_updates=0,gradient_calls=0,
        checkpoint_selection_performed=False,training_payload_semantic_reads=0,
        encoder_forward_calls=0,original_actual_generator_source_unchanged=True,
        original_training_or_proposal_worker_run_called=False,
        evaluation_cohort_previously_used=True,pristine_unseen_test_claimed=False)
    progress['stage'] = 'fixed-eval-split-load'
    evaluation = bank.load('eval')
    cp.need(tuple(p['index'] for p in evaluation) == summary.CONTEXTS
        and all(p['split'] == 'eval' for p in evaluation), 'Fixed eight eval contexts')
    summaries, roundtrips, batch_calls = {},[],[]
    for label, expected in (('initial',cp.INITIAL),('head8',cp.HEAD8)):
        store.check()
        progress['stage'] = label+'-full-checkpoint-restore'
        item, layout = prepared['items'][label],prepared['layouts'][label]
        raw = summary.retained(store,item)
        layout_item = store.files['checkpoints/'+label+'.layout.json']
        layout_raw = summary.retained(store,layout_item)
        cp.need(cp.identity(raw) == expected and cp.strict_json(layout_raw) == layout,
                'Retained original checkpoint/layout still bound')
        model = api.restore(template,raw,layout)
        before, restored_layout = model.checkpoint()
        cp.need(before == raw and restored_layout == layout
                and model.arm == 'phase_trainable'
                and model.phase.steps == 4
                and all(p.requires_grad for _,p in model.blocks()),
                'Exact phase/parameter flags and full roundtrip')
        roundtrip = dict(label=label,checkpoint=item,layout=layout_item,
            full_before_identity=cp.identity(before),full_roundtrip_before=True,
            phase_train_body_preserved=True,original_parameter_requires_grad_preserved=True)
        store.json('roundtrips/'+label+'.before.json',roundtrip,16384)
        progress['stage'] = 'actual-'+label+'-eval'
        trees, interval, metrics = modules['tree_records'].batch(
            model,evaluation,store,'actual/'+label,modules['empirical_entropic_interval'],progress)
        after, after_layout = model.checkpoint()
        roundtrip.update(full_after_identity=cp.identity(after),
            full_parameter_bytes_unchanged=before == after,
            full_layout_unchanged=layout == after_layout,actual_calls=dict(metrics['calls']))
        store.json('roundtrips/'+label+'.after.json',roundtrip,16384)
        roundtrips.append(roundtrip)
        cp.need(before == after and layout == after_layout
                and metrics['calls'] == EXPECTED_CALLS,
                'Original checkpoint changed or actual call schedule differs')
        progress['stage'] = label+'-complete-saved-law-summary'
        summaries[label] = summary.capture_batch(label,trees,evaluation,metrics,interval,
                                                modules['empirical_entropic_interval'],store)
        batch_calls.append(metrics['calls'])
        del trees,model,before,after,raw
    progress['stage'] = 'complete-fixed-pair-comparison'
    comparison = summary.compare(summaries,store)
    report.update(checkpoint_count=2,actual_tree_count=16,actual_head_emissions_and_decodes=1216,
        actual_policy_calls=144,exact_leaf_scores=1168,actual_batch_count=2,
        context_indices=list(summary.CONTEXTS),checkpoint_order=['initial','head8'],
        checkpoint_roundtrips=roundtrips,actual_batch_calls=batch_calls,
        exact_pooled_comparison=comparison['pooled'],
        paired_head_only_controls_passed=comparison['controls']['passed'],
        no_candidate_accepted_or_reselected=True,all_actual_outputs_retained=True,
        original_fee_excludes_additional_phase_compute=True,
        full_head_float_arrays_saved=False,head_arithmetic_independently_replayed=False,
        content_pairing_to_be_checked_by_separately_frozen_eval_reader=True,
        no_population_or_IID_confidence_interval_claimed=True)
    cp.need(progress['actual_batches'] == 2 and progress['actual_trees'] == 16,
            'Complete fixed pair schedule')
    cp.need(all(row['split'] == 'eval' for row in bank.access_log),
            'Fixed eval worker semantically opened a training payload')
    bank.postcheck()
    cp.need(comparison['controls']['passed'],
            'All results retained, but expected same-state/policy/nontext control failed')
