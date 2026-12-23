"""Complete new eval-only success schedule, exact namespace and honest cost scope."""
from eval_common import *

TRUE_FIELDS={
 'completed','original_actual_generator_source_unchanged',
 'fixed_checkpoint_reconstruction_before_ML_import_required','evaluation_cohort_previously_used',
 'initial_template_matches_original','phase_train_body','paired_head_only_controls_passed',
 'no_candidate_accepted_or_reselected','all_actual_outputs_retained',
 'original_fee_excludes_additional_phase_compute',
 'content_pairing_to_be_checked_by_separately_frozen_eval_reader',
 'no_population_or_IID_confidence_interval_claimed','private_scientific_outputs'}
FALSE_FIELDS={
 'foundation_encoder_loaded','population_improvement_claimed','deployment_accepted',
 'original_scientific_run_function_unchanged','original_training_or_proposal_worker_run_called',
 'checkpoint_selection_performed','pristine_unseen_test_claimed',
 'full_head_float_arrays_saved','head_arithmetic_independently_replayed'}
COUNTS=dict(encoder_forward_calls=0,optimizer_updates=0,gradient_calls=0,
 training_payload_semantic_reads=0,checkpoint_count=2,actual_tree_count=16,
 actual_head_emissions_and_decodes=1216,actual_policy_calls=144,exact_leaf_scores=1168,
 actual_batch_count=2,actual_trees=16,actual_batches=2,raw_cap_bytes=95944704,
 finalization_reserve_bytes=3145728,zip_header_reserve_bytes=2097152)
OTHER_FIELDS={'schema','scientific_worker','resources','complete_checkpoint_reconstruction',
 'mode','arm','core_manifest_sha256','qualification','source_manifest_sha256','protocol_sha256',
 'original_checkpoint_identities','independent_reader_manifest_sha256','initialization_seconds',
 'model_arm','context_indices','checkpoint_order','checkpoint_roundtrips','actual_batch_calls',
 'exact_pooled_comparison','last_stage','whole_source_before_packing_seconds','process_CPU_seconds',
 'process_CPU_measurement','RSS_high_water_bytes','completed_file_count','completed_file_bytes'}


def verify_report(report,config,checked):
    need(type(report) is dict and set(report)==TRUE_FIELDS|FALSE_FIELDS|set(COUNTS)|OTHER_FIELDS,
         'Exact new complete eval report, no unaccounted or failure fields')
    need(all(report[k] is True for k in TRUE_FIELDS)
         and all(report[k] is False for k in FALSE_FIELDS),'Every scientific scope/control flag')
    for k,v in COUNTS.items():exact_int(report[k],v,'Exact fixed schedule/cap: '+k)
    expected=dict(schema='fixed-pair-eval-private-worker-v1',scientific_worker='heldout_worker.run',
        mode=MODE,arm='phase_trainable',model_arm='phase_trainable',core_manifest_sha256=CORE_SHA,
        qualification=config['environment']['qualification'],source_manifest_sha256=SOURCE_SHA,
        protocol_sha256=PROTOCOL_SHA,original_checkpoint_identities=CHECKPOINTS,
        independent_reader_manifest_sha256=config['independent_reader_manifest_sha256'],
        context_indices=list(CONTEXTS),checkpoint_order=list(LABELS),
        actual_batch_calls=[CALLS,CALLS],last_stage='complete-fixed-pair-comparison',
        process_CPU_measurement='RUSAGE_SELF cumulative without subtraction of baseline')
    need(all(canonical(report[k])==canonical(v) for k,v in expected.items()),'Exact eval schedule identity')
    for key in ('initialization_seconds','whole_source_before_packing_seconds','process_CPU_seconds'):
        finite_nonnegative(report[key],'Finite nonnegative recorded clock: '+key)
    need(type(report['RSS_high_water_bytes']) is int and report['RSS_high_water_bytes']>0,
         'Recorded positive process RSS high-water')
    wall=[finite_nonnegative(checked[label]['batch']['recorded_wall_seconds'],'Original batch clock')
          for label in LABELS]
    # These nested clocks are observations. No throughput comparison or OS replay.
    need(report['whole_source_before_packing_seconds']>=max(wall),
         'Whole-source clock must contain each complete generation batch')
    return dict(passed=True,mode=MODE,checkpoint_order=list(LABELS),context_indices=list(CONTEXTS),
        actual_trees=16,payload_occurrences=1216,finite_leaf_atoms=1168,phase_rows=16,
        original_recorded_calls=[CALLS,CALLS],optimizer_updates=0,gradient_calls=0,
        no_candidate_selection=True,no_training_semantic_reads=True,
        timing_records=dict(initialization_seconds=report['initialization_seconds'],
            actual_batch_wall_seconds=wall,
            whole_source_before_packing_seconds=report['whole_source_before_packing_seconds'],
            process_CPU_seconds=report['process_CPU_seconds'],
            process_CPU_measurement=report['process_CPU_measurement'],
            RSS_high_water_bytes=report['RSS_high_water_bytes']),
        original_dense_fee_includes_phase_work=False,
        numerical_phase_or_neural_call_execution_independently_replayed=False,
        wall_CPU_RSS_are_original_observations_not_fair_benchmark=True,
        reused_eval_cohort_not_new_unseen_test=True)


def namespace(bundle,checked):
    sources=read_json(bundle,'evidence/source_identities.json',65536)
    names={'evidence/source/'+n for n in sources}|{'evidence/source/ENTRY.py',
        'evidence/execution_binding.json','evidence/source_identities.json',
        'evidence/full_bank_hash_admission.json','evidence/checkpoint-reconstruction.original.json',
        'evidence/head8-head0-span.original.f32le','checkpoint_reconstruction.json',
        'environment.json','initialization.json','identity_before.json','identity_checks.json',
        'input_accesses.json','verification.json','ARTIFACT_MANIFEST.json','evaluations/paired.json'}
    payloads=set()
    for label in LABELS:
        names|={'checkpoints/'+label+suffix for suffix in ('.f32le','.layout.json')}
        names|={'roundtrips/'+label+suffix for suffix in ('.before.json','.after.json')}
        prefix='actual/'+label
        names|={prefix+'/tree_%02d.json'%i for i in CONTEXTS}
        names|={prefix+'/'+n for n in ('interval_input.json','interval.json','summary.json')}
        names.add('evaluations/'+label+'.json')
        names|={'evaluations/'+label+'/context_%02d'%i+suffix for i in CONTEXTS
                for suffix in ('.interval_input.json','.interval.json','.metrics.json')}
        payloads.update(checked[label]['batch']['original_payload_names'])
    need(len(names)==130 and names.isdisjoint(payloads)
         and 1<=len(payloads)<=1216 and all(n.startswith('objects/') for n in payloads),
         'Exactly130 fixed files plus complete deduplicated serialized originals')
    expected=names|payloads
    need(set(bundle.files)==expected,'Every scientific original accounted for, no extra or omitted files')
    return dict(passed=True,fixed_files=130,serialized_object_files=len(payloads),
        original_file_count=len(expected),original_bytes=bundle.original_bytes,
        complete_namespace=sorted(expected),all_original_members_CRC_and_SHA_verified=True,
        all_output_occurrences_accounted_for=1216)
