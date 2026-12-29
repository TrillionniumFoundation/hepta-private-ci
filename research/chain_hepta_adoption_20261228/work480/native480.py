"""Additional existing libtest keys only. No Rust code or registry changes.
Execute in the existing flat P421 sandbox support directory with SRC and target321.
The standard output envelope is compact JSON containing zlib-compressed JSON.
"""
import base64
import hashlib
import json
from pathlib import Path
import runpy
import sys
import zlib

P=Path(__file__).resolve().parent
S=P if (P/'native421.py').exists() else P.parent/'bundle431/typed_trace'
OLD_PLAN='4426246252d04283947a9d2a3a592f7e811104d54bdeb960985cdd998a5ca552'
OLD_LAUNCHER='f807228383ff6bf68ae01b3880a6e72293710fbc6ef9b63bccadf69d5b8bb0e4'
OLD_RECEIPT='7ad5bac2a663c4bba89b4fbfcfb0e1b03a365ed0120458ca6969a8d90e526cf6'
REGISTRY_LOG='6072d99e773815b9d09794a496f5228e6fae0a0a0153ae3e324e4787468a85fd'
EXPECTED_IMAGE=[17559480,'5bdb16afe679cdb3a1e7fc6757a2373af363c159d1551bfd5d65f427b21366c3']
def check(v,reason):
    if not v:raise ValueError(reason)
def sha(data):return hashlib.sha256(data).hexdigest()
def pinned(name,pin):
    raw=(S/name).read_bytes()
    check(sha(raw)==pin,name)
    return raw
pinned('native421.py',OLD_PLAN)
n=runpy.run_path(str(S/'native421.py'))
u,d,e,A,B,plan=(n[k] for k in ('u','d','e','A','B','plan'))
canonical=n['canonical']
ROSTER=plan['roster']
ADDED448=[
  "runtime::tests::collapse_or_ood_forces_abstention_without_granting_authority",
  "sparse::tests::supplied_numeric_values_are_bound_not_just_caller_digest",
  "tests::step_is_deterministic_and_authority_free"
]
CASES={
  "decisions": [
    "cell::tests::actual_over_budget_inference_is_recorded_and_abstains",
    "cell_inference::tests::crossing_deadline_after_decision_also_forces_abstention_at_commit",
    "cell_inference::tests::late_recovery_preserves_usage_and_settles_pending_as_abstention",
    "plasticity::temporal_credit::tests::expired_but_available_feedback_counts_as_observed_without_training_credit",
    "plasticity::temporal_credit::tests::expired_lag_cannot_train",
    "plasticity::temporal_credit::tests::frozen_native_prefix_no_feedback_is_explicitly_unobserved_and_deny_all",
    "runtime::tests::expired_calibration_advances_state_but_forces_fail_closed_abstention"
  ],
  "reopen": [
    "cell_journal::tests::batch_admission_sync_crossing_deadline_never_dispatches_and_reopens_pending",
    "cell_journal::tests::pending_dispatch_survives_reopen_and_recovery_only_reads_original_model_result",
    "cell_journal::tests::persisted_frontier_fence_resets_state_and_rejects_prepared_writer",
    "cell_journal::tests::queue_cost::legacy_committed_history_replays_but_all_unmeasured_pending_history_holds",
    "cell_journal::tests::queue_cost::unmeasured_admission_reserves_measurement_and_commit_and_measurement_is_bound",
    "cell_journal::tests::roles::pending_recovery_cannot_change_the_communication_family_or_reissue",
    "cell_journal::tests::roles::population::deferred_role_dispatch_keeps_queue_cost_and_rejects_another_cohort",
    "cell_journal::tests::roles::population::seven_partitions_share_one_witness_without_sharing_eligibility_or_reissuing",
    "cell_journal::tests::temporal::mixed::mixed_rejects_wrong_checkpoint_kind_and_cannot_change_table_on_reopen",
    "cell_journal::tests::temporal::temporal_reopen_rejects_sparse_kernel_and_changed_time_width_or_head_without_writes",
    "cell_journal::tests::temporal::v2::v1_journal_cannot_reopen_as_v2_even_with_the_same_declared_schema_and_parameters",
    "cell_population::tests::reopen_rejects_mixed_or_latest_table_then_resumes_original_without_reexecution",
    "journal::segment_tests::successor_reopen_requires_exact_predecessor_seed_and_acknowledged_suffix",
    "journal::segment_tests::successor_segment_preserves_state_and_allows_exact_retry",
    "memory_model::tests::actual_memory_port_commits_and_recovers_with_durable_independent_witness",
    "metrics::tests::dispatch_intent_survives_reopen_and_accepts_one_matching_terminal_receipt",
    "runtime::tests::bound_tests::legacy_journal_cannot_be_upgraded_by_bootstrap_or_a_fresh_binding_sidecar"
  ],
  "dispatch": [
    "cell::tests::competing_prepared_writers_and_frontier_reset_are_fenced",
    "cell::tests::complete_mask_is_checked_and_masked_maximum_cannot_win",
    "cell::tests::deadlines_and_changed_bundle_reject_before_backend_dispatch",
    "cell::tests::entry_replays_before_encoding_and_new_snapshot_cannot_reidentify_an_operation",
    "cell_inference::tests::native_stage_clocks_cannot_move_before_admission_or_decision",
    "cell_inference::tests::output_lost_before_commit_is_recovered_by_reading_the_original_request_only",
    "cell_inference::tests::receipt_capacity_is_checked_before_spending_compute",
    "cell_inference::tests::timed_view_rejects_expired_queue_and_backward_clocks_before_contact",
    "cell_journal::tests::admission_reserves_room_for_its_eventual_atomic_state_commit",
    "cell_journal::tests::batch_dispatch_filters_expired_members_and_counts_durable_admission_queue_time",
    "cell_journal::tests::inference_clock::single_admission_sync_rechecks_deadline_clock_and_queue_before_contact",
    "cell_journal::tests::journal_lock_excludes_a_second_owner_before_it_reads_or_repairs",
    "cell_journal::tests::readback::readback_refuses_a_file_without_acknowledged_history",
    "cell_population::tests::expired_admission_cannot_dispatch_or_invent_missing_queue_measurement",
    "cell_population::tests::source_reset_preserves_versions_and_rejects_old_source_before_dispatch",
    "metrics::tests::scope_mismatch_and_competing_writer_fail_closed",
    "runtime::tests::bound_tests::bootstrap_holds_the_empty_journal_lock_before_binding_record_publication",
    "runtime::tests::export_tests::a_previous_valid_tick_cannot_publish_the_current_state",
    "runtime::tests::full_neuron_journal_never_invokes_model_again",
    "runtime::tests::invalid_successor_sequence_or_clock_never_reaches_model_port",
    "runtime::tests::prepared_tests::foreign_owner_and_competing_preparation_cannot_advance_state"
  ],
  "numeric": [
    "cell_head::tests::binding_generation_cell_and_width_fences_fail_closed",
    "cell_head::tests::head_definition_is_digest_and_shape_bound",
    "head_learning_contract::tests::bounded_rows_reject_duplicates_and_out_of_range_values",
    "head_learning_contract::tests::duplicate_unknown_partial_and_out_of_range_actions_are_rejected",
    "head_learning_contract::tests::legacy_head_digest_and_bytes_are_unchanged_and_binding_is_checked",
    "head_learning_contract::tests::semantic_pins_cannot_be_permuted_or_silently_changed",
    "head_learning_contract::tests::swapped_actions_fail_exact_merge_but_explicit_permutation_equals_centralized",
    "multimodal_stem::tests::duplicate_and_unknown_modalities_are_rejected",
    "multimodal_stem::tests::projector_digest_and_manifest_order_are_bound",
    "multimodal_stem::tests::provenance_and_shape_fences_fail_closed",
    "weight_edit::tests::a_tiny_nonzero_edit_cannot_pass_a_zero_radius",
    "weight_edit::tests::conflicting_identical_features_are_unreachable",
    "weight_edit::tests::first_hit_and_ever_hit_require_a_compatible_declared_decoder",
    "weight_edit::tests::near_rank_failure_is_not_reported_as_a_mathematical_impossibility",
    "weight_edit::tests::source_binding_includes_decoder_temperature_and_encoder_state"
  ],
  "time": [
    "cell_journal::tests::temporal::temporal_clock_rollback_or_mismatched_model_binding_rejects_before_encoding_and_dispatch",
    "cell_journal::tests::temporal::v2::mixed::every_mixed_checkpoint_kind_mismatch_is_rejected_without_conversion",
    "continuous_time::tests::identities_and_prediction_horizon_cannot_silently_reuse_old_state",
    "continuous_time::tests::invalid_profile_and_empty_backend_state_are_not_admitted",
    "plasticity::real_time_credit::tests::terminal_outcomes_and_full_integer_ranges_are_checked",
    "plasticity::temporal_credit::tests::duplicate_actions_targets_and_receipts_are_refused",
    "plasticity::temporal_credit::tests::feedback_preceding_action_is_always_rejected",
    "plasticity::temporal_credit::tests::frozen_evaluation_labels_are_never_eligible_for_training",
    "plasticity::temporal_credit::tests::frozen_native_prefix_rejects_post_cutoff_receipts_before_returning_candidate",
    "plasticity::temporal_credit::tests::invalid_group_projection_and_modulator_are_rejected",
    "plasticity::temporal_credit::tests::stale_action_and_unknown_feedback_are_rejected",
    "temporal_trace_v2::tests::config_lineage_sequence_and_clock_changes_are_rejected"
  ],
  "schema": [
    "protocol::tests::canonical_runtime_config_roundtrip_rejects_unknown_fields",
    "protocol::tests::canonical_signal_roundtrip_rejects_unknown_fields",
    "protocol::tests::canonical_tick_input_roundtrip_rejects_unknown_fields",
    "protocol::tests::canonical_tick_receipt_projects_only_registered_resource_fields",
    "protocol::tests::checkpoint_projection_rejects_another_valid_runtime_binding",
    "sparse::cell_split_tests::candidate_generation_must_be_the_exact_successor",
    "sparse::cell_split_tests::overlap_and_gap_are_rejected_before_projection",
    "sparse::tests::cell_split_rejects_overlapping_or_incomplete_state_partitions",
    "sparse::tests::changed_config_is_rejected",
    "sparse::tests::changed_scope_or_objective_is_rejected",
    "sparse::tests::clock_regression_is_rejected",
    "sparse::tests::duplicate_edges_and_row_norm_overflow_are_rejected",
    "sparse::tests::invalid_inhibition_is_rejected",
    "sparse::tests::replay_or_skipped_sequence_is_rejected",
    "tests::generation_must_advance",
    "tests::model_drift_is_rejected",
    "tests::width_drift_is_rejected"
  ]
}
FILES={
  "cell_tests.rs": "d37d24f5ea99b60cf07cd32aca91870665fc26f1",
  "cell_inference_tests.rs": "698d4db4bea6153ec5ccc768196693bebeea3d18",
  "plasticity/temporal_credit_tests.rs": "db3146900314f0ba5725b3f934c4d6c1a3c6672b",
  "runtime_tests.rs": "903c681bf5d7821bfbd8ad0c81e6324b6d32807c",
  "cell_journal_tests.rs": "72073136fc9a09f633d055232f9607ddcdc91a36",
  "cell_queue_cost_journal_tests.rs": "801d81a5a150ad6982da583b5529d2d7b8c9dc6f",
  "cell_role_journal_tests.rs": "4d3017b17cf911f1a7f9893c9f7e1c2668969a7e",
  "cell_role_population_tests.rs": "ffbd47e9515b7dc9886a91301f23c65eefbd01b9",
  "cell_mixed_journal_tests.rs": "1201594e664e2cada0a2cbaac84f9a0c692a94b4",
  "cell_temporal_journal_tests.rs": "f05a147e5218ec1b0c7661c3b748f914ef91eac0",
  "cell_temporal_v2_journal_tests.rs": "8f7c5bf7a1cf7d88f0ed94b9c18933891abca385",
  "cell_population_tests.rs": "3362baee5a0c4e9ac743993146cc38d229654c61",
  "journal_segment_tests.rs": "889bb72e88c90e4da0b00c8030f9ae980964f5f2",
  "memory_model_tests.rs": "ca3056722c8187c5bd785c713b6af4db364a66a0",
  "metrics_tests.rs": "27505d9fcde1b3ec444e15996c19bece6821fa3e",
  "runtime_bound_tests.rs": "53223ae4b44559dd5358367a8b22432e48d9d2dd",
  "cell_inference_clock_journal_tests.rs": "06574acb8f2b6a4bbfb410e669210f32e9ea93a4",
  "cell_journal_readback_tests.rs": "592d6c61e92e4dfa9b4a16e9b3a62cf6b86d22d7",
  "runtime_export_tests.rs": "d90e5913acc19a87cef229a826ffbe1f7c349619",
  "runtime_prepared_tests.rs": "55ff2baae3872e3413e06c17498fbe08a16962d0",
  "cell_head_tests.rs": "a2b43bd976247aed846924d00aab0d5090d033d1",
  "head_learning_contract_tests.rs": "0e0a7d44f9473f8b260e01bb3b6189de6043879d",
  "multimodal_stem_tests.rs": "9ec9351626d5ddb0714da3dffe469e16aa2c27a7",
  "weight_edit_tests.rs": "fc013de6dff8a8e464867bf64ce8b0998ba770e4",
  "cell_temporal_v2_mixed_tests.rs": "b921b0c26798a8be4ad959bf06159acc1eead910",
  "continuous_time_tests.rs": "6b8ab65535810169df152de2aefefd3f4248702f",
  "plasticity/real_time_credit_tests.rs": "72ab482f87fd8a4add8fc28c82fa5802be77b778",
  "temporal_trace_v2_tests.rs": "68e7397b26e6e17e0ddeeedeffef1d6bcc3ce009",
  "protocol_tests.rs": "d962e83b1ed3581145533cb0d03ce30c5bebcc31",
  "cell_split_tests.rs": "c01a9bb3b001f17d5d657004c5e3baf96da703d0",
  "sparse_tests.rs": "2724f18dcffc795cf234d272453cd960ae6ad12d",
  "lib_tests.rs": "4465317bc7d681527759d8f3af648ad9cd613e79"
}

PRIOR=set(ADDED448)|{t for keys in n['chosen'].values() for t in keys}
OTHER={k for spec in e['REG'].values() for k in spec[3]}
NEW={k for group in CASES.values() for k in group}
check(len(FILES)==32 and len(PRIOR)==111 and len(OTHER)==6 and len(NEW)==sum(map(len,CASES.values()))==89,'counts')
check(len(NEW|PRIOR|OTHER)==206 and ROSTER['count']==347,'disjoint')
check(plan['compiled_source']=='b4f371b24ff93f8bbd0d25852c62f5e3b48079d4','tree')
DECISION=dict(cases=CASES,reviewed=FILES,roster=ROSTER,source=plan['compiled_source'],commit=plan['commit'],
              library_image=EXPECTED_IMAGE,previous_receipt=OLD_RECEIPT,log=REGISTRY_LOG,target_plan=n['PLAN'])
IDENTITY=sha(canonical(DECISION))

def select(raw):
    count=n['listing_checks'](raw)
    full=u['labels'](raw)
    check(count==347 and PRIOR<=full and NEW<=full-PRIOR and len(full-PRIOR-NEW)==147,'registered keys')
    return count

def inner(state,params):
    ws,deps=n['setup'](state,params)
    root=ws/B
    observed={name:d['gitid']('blob',(root/'src'/name).read_bytes()) for name in FILES}
    check(observed==FILES,'reviewed objects')
    state.update(selected_plan=IDENTITY,reviewed=observed)
    image=d['build'](state,ws,B,deps)
    check(state[A]['inputs']==plan['infer_inputs'] and state[B]['inputs']==plan['neuron_inputs']
          and state[B]['image']==EXPECTED_IMAGE,'frozen binary and inputs')
    raw=d['run'](state,'listing',[str(image),'--list','--format','terse'],12,root)
    count=select(raw)
    state['listing']['count']=count
    ignored=d['run'](state,'ignored',[str(image),'--list','--ignored','--format','terse'],12,root)
    check(not ignored,'no ignored tests')
    state['groups']={}
    for name,keys in CASES.items():
        u['single'](state,root,image,name,keys,count)
    state['final_source']=d['tree'](root/'src')
    check(state['final_source']==state['compiled_source'],'unchanged source')
    check(sha(image.read_bytes())==EXPECTED_IMAGE[1],'unchanged executable')
    state['complete']=all(g['complete'] for g in state['groups'].values())

def previous():
    pinned('native448.py',OLD_LAUNCHER)
    state=json.loads(pinned('native448.json',OLD_RECEIPT))
    prior=runpy.run_path(str(S/'native448.py'))
    ref=prior['verify'](S/'native448.json')
    check(prior['NEW']==set(ADDED448) and prior['PRIOR']|prior['NEW']==PRIOR and prior['OTHER']==OTHER,'old keys')
    check(ref['source']==plan['compiled_source'] and ref['commit']==plan['commit'] and
          ref['image']==EXPECTED_IMAGE and ref['combined_unique_library']==111 and
          ref['combined_unique']==117 and ref['registered_or_inherited']==366,'old observations')
    return state

def schedule():
    previous()
    return dict(**DECISION,plan=IDENTITY,launcher=sha((P/'native480.py').read_bytes()),
        previous_library=len(PRIOR),previous_integrations=len(OTHER),selected=len(NEW),
        group_sizes={k:len(v) for k,v in CASES.items()},if_all_pass_library=len(PRIOR|NEW),
        if_all_pass_overall=len(PRIOR|NEW|OTHER),prior_registered_or_inherited=366)

class Raw:
    def __init__(self,data):self.data=data
    def read_bytes(self):return self.data

def encode(state):
    raw=canonical(state)
    out=canonical(dict(complete=state.get('complete',False),bytes=len(raw),sha256=sha(raw),
        zlib_b64=base64.b64encode(zlib.compress(raw,9)).decode('ascii')))
    check(len(out)+1<=16384,'output length')
    return out

def decode(path):
    encoded=path.read_bytes()
    check(len(encoded)<=16384,'envelope size')
    obj=json.loads(encoded)
    raw=zlib.decompress(base64.b64decode(obj['zlib_b64'],validate=True))
    check(sha(raw)==obj['sha256'] and len(raw)==obj['bytes'] and obj['complete']==json.loads(raw)['complete'],'receipt')
    return raw

def verify(path):
    old=previous()
    raw=decode(path)
    state=u['audit'](Raw(raw),P/'native480.py')
    check(state['selected_plan']==IDENTITY and state['reviewed']==FILES and not state['extra'],'selection')
    for k in ('target_commit','target_plan','delta_files','compiled_source','lib_blob','final_source'):
        check(old[k]==state[k],'current library '+k)
    for pkg in (A,B):
        for k in ('inputs','inputs_sha','argv_sha','image'):
            check(old[pkg][k]==state[pkg][k],'compiled '+pkg+' '+k)
    listing=state['listing']
    check((listing['count'],listing['stdout_sha'],listing['stdout_bytes'])==
          (347,ROSTER['listing_sha'],ROSTER['listing_bytes']),'identical listing')
    sizes=u['recount'](state,CASES,347)
    passed={k for group in state['groups'].values() for k in group['test']['passed']}
    check(passed==NEW and sizes=={k:len(v) for k,v in CASES.items()},'exact cases')
    check(all(g['test']['limit_s']==65 for g in state['groups'].values()),'same limits')
    return dict(commit=state['target_commit'],source=state['final_source'],image=state[B]['image'],
        plan=IDENTITY,receipt_sha256=sha(path.read_bytes()),expanded_sha256=sha(raw),
        new_library=len(passed),new_integrations=0,reviewed_files=len(FILES),groups=sizes,
        combined_unique_library=len(PRIOR|passed),registered_library=347,remaining_library=347-len(PRIOR|passed),
        combined_unique_integrations=len(OTHER),registered_or_inherited=366,combined_unique=len(PRIOR|OTHER|passed),
        remaining_combined=366-len(PRIOR|OTHER|passed),prior_receipt=OLD_RECEIPT,passed=sorted(passed),
        compile_ns={k:state[k]['elapsed_ns'] for k in (A,B)},
        test_ns={k:v['test']['elapsed_ns'] for k,v in state['groups'].items()})

def main(args):
    if args==['--plan']:
        print(json.dumps(schedule(),sort_keys=True,indent=2))
    elif args[:1]==['--verify'] and len(args)==2:
        print(json.dumps(verify(Path(args[1])),sort_keys=True,indent=2))
    elif args==['inner']:
        state={'complete':False}
        try:inner(state,json.load(sys.stdin))
        except Exception as error:e['failed'](state,error)
        print(json.dumps(state,sort_keys=True))
    else:
        check(S==P and len(args)==2,'flat P421 host only')
        files=u['SUPPORT']+['native421.py','plan421.json','delta421.gz','native480.py']
        result=e['outer'](Path(args[0]).resolve(strict=True),Path(args[1]).resolve(strict=True),'native480.py',files)
        print(encode(result).decode('ascii'))
if __name__=='__main__':main(sys.argv[1:])
