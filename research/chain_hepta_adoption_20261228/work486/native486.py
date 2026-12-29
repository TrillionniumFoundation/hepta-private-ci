"""Exact additional business case selection over the pinned native480 projection."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

P=Path(__file__).resolve().parent
def check(ok,name):
    if not ok:raise ValueError(name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pinned(path,h):
    raw=path.read_bytes()
    check(sha(raw)==h,path.name)
    return raw

OLDER='e84c3295f7c8bdbf8ff2a726eb4abb87cceaacedbc73a8fc76fdca763d03bf1e'
PREVIOUS='d795731c93b526ef17a9ab945d02ff32302cae83dc4759789c87b7563ff757e8'
LABELS='154f58573e46103503573787ca6ee8499d8903f424bac1d8319e43931924683c'
PRIOR_FOLDER=next(folder for folder in (P,P.parent/'typed_trace',P.parent/'work480') if (folder/'native480.py').exists())
pinned(PRIOR_FOLDER/'native480.py',OLDER)
old=runpy.run_path(str(PRIOR_FOLDER/'native480.py'))
n,u,e,d,A,B,plan,T=(old[k] for k in ('n','u','e','d','A','B','plan','S'))
PRIOR=old['PRIOR']|old['NEW']
OTHER=old['OTHER']
# Selection is fixed in the launcher and cannot be supplied on the command line.
# BEGIN_FROZEN
CASES={
  "history": [
    "cell_journal::tests::export::historical_receipts_cannot_replace_current_state_before_or_after_a_frontier_reset",
    "cell_journal::tests::history::capacity::real_wide_history_exceeds_material_budget_without_poisoning_the_owner",
    "cell_journal::tests::history::invalid_history_queries_do_not_poison_or_replace_exact_commit_identity",
    "cell_journal::tests::mismatched_admission_cannot_write_unreplayable_history",
    "metrics::recovery_tests::unresolved_or_mismatched_terminal_stays_uncompleted_on_cold_replay",
    "runtime::tests::export_tests::legacy_recovery_cannot_publish_relabelled_canonical_state",
    "runtime::tests::witness_preflight_partial_cold_chain_never_reexecutes_an_acknowledged_tick"
  ],
  "journal": [
    "journal::tests::changed_retry_and_stale_compare_and_swap_do_not_mutate_file",
    "journal::tests::independent_writer_is_fenced_and_lock_releases_on_drop",
    "journal::tests::invalid_tick_and_record_cap_do_not_append",
    "journal::tests::owner_drop_releases_lock_with_a_transient_duplicate_alive",
    "journal::tests::wrong_generation_and_scope_do_not_reinitialize_journal",
    "sparse::body_scope_tests::reopened_checkpoint_retains_body_scope_and_rejects_before_write",
    "sparse::body_scope_tests::successor_rejects_body_scope_drift",
    "witness::tests::witness_capacity_and_independent_writer_are_bounded",
    "witness::tests::witness_history_survives_reopen_and_fences_stale_cas"
  ],
  "cohort": [
    "cell::tests::batch_dispatch_rechecks_queue_age_and_rejects_clock_rollback_after_admission",
    "cell_evidence::tests::evidence_fences_authority_calibration_and_receipt_integrity",
    "cell_evidence::tests::evidence_fences_cell_and_head_binding",
    "cell_journal::tests::roles::only_the_named_family_role_combinations_and_exact_input_contracts_join",
    "cell_journal::tests::roles::wrong_scope_objective_or_changed_definition_cannot_start_work",
    "cell_population::tests::duplicate_cells_or_cross_run_agent_principal_table_fail_before_journal_write",
    "cell_population::tests::staged::dropped_staged_token_keeps_missing_cost_pending_and_blocks_reset_or_new_work",
    "cell_population::tests::staged::staged_preparation_rejects_changed_cohort_or_frontier_and_expired_dispatch",
    "deletion::tests::deletion_rebuild_rejects_skipped_generation_and_missing_deletion"
  ],
  "timing": [
    "continuous_time::tests::exhausted_sequence_is_rejected_before_backend_execution",
    "continuous_time::tests::invalid_clock_intervals_never_advance_checkpoint",
    "plasticity::temporal_credit::tests::drift_in_model_owner_generation_source_or_checkpoint_fails_closed",
    "plasticity::temporal_credit::tests::frozen_native_prefix_preserves_owner_drift_and_eval_split_refusal",
    "qualification::tests::resource_summary_rejects_mixed_host_profiles",
    "runtime::tests::wrong_journal_context_or_body_never_reaches_model_port",
    "sparse::cell_preflight_tests::cell_preflight_rejects_stale_time_and_objective_before_encoding_or_dispatch"
  ],
  "profiles": [
    "plasticity::tests::implicit_broadcast_and_overweight_rows_are_rejected",
    "population_v2::tests::a_projection_cannot_be_reinterpreted_as_inhibition_on_resume",
    "population_v2::tests::every_activation_requires_a_registered_temporal_projection",
    "population_v2::tests::population_partition_must_be_complete_and_non_overlapping",
    "runtime::tests::binding_tests::binding_record_rejects_valid_changes_across_the_full_runtime_tuple",
    "shared_encoder::tests::first_repeated_input_and_request_error_precedence_are_preserved",
    "shared_encoder::tests::generation_and_digest_fences_fail_closed",
    "shared_encoder::tests::maximum_cell_batch_is_shared_once_and_overflow_precedes_duplicates"
  ],
  "numeric": [
    "sparse::tests::invalid_dimensions_and_extreme_top_k_fail_without_overflow",
    "sparse::tests::missing_digest_invalid_width_and_unbounded_input_are_rejected",
    "task_head_native::tests::bounded_metadata_rejects_oversized_dimensions_before_tensor_allocation",
    "task_head_native::tests::exact_identity_and_revocation_epoch_are_required_at_use",
    "task_head_native::tests::missing_required_modalities_return_no_prediction_before_arithmetic",
    "task_head_native::tests::nonfinite_parameters_inputs_and_finite_overflow_fail_closed",
    "weight_edit::tests::empty_evidence_nonfinite_values_and_excessive_edits_are_rejected"
  ]
}
FILES={
  "cell_journal_export_tests.rs": "f96727c63a60781ab37849f59a709dd56049df02",
  "cell_journal_history_capacity_tests.rs": "151c25e4c205afd1bfcf565723aa6d67ff68b542",
  "cell_journal_history_tests.rs": "0cfc547c32214f7e2c4194d8173e1c7c43104cfd",
  "cell_journal_tests.rs": "72073136fc9a09f633d055232f9607ddcdc91a36",
  "metrics_recovery_tests.rs": "7fc94260ea822ad2d46335da958f24552ccb069f",
  "runtime_export_tests.rs": "d90e5913acc19a87cef229a826ffbe1f7c349619",
  "runtime_tests.rs": "903c681bf5d7821bfbd8ad0c81e6324b6d32807c",
  "journal_tests.rs": "3cecd1ccfc52d7f498b3d84897678f0791b3b387",
  "sparse_body_scope_tests.rs": "3ca0f21747eb4bcea83cbc3d54f8d008b60a831d",
  "witness_tests.rs": "3929ffb851bae4aae25afd3d094aab642e911cbe",
  "cell_tests.rs": "d37d24f5ea99b60cf07cd32aca91870665fc26f1",
  "cell_evidence_tests.rs": "82b19b66d7e2fba63c99b25e6b65f060071a2d53",
  "cell_role_journal_tests.rs": "4d3017b17cf911f1a7f9893c9f7e1c2668969a7e",
  "cell_population_tests.rs": "3362baee5a0c4e9ac743993146cc38d229654c61",
  "cell_population_staged_tests.rs": "bfe0f0f8c5c8265c62e58f80213db97eaa32d00d",
  "deletion_tests.rs": "e2c5d133a305a6c29fa1aa3d020606600d1ede76",
  "continuous_time_tests.rs": "6b8ab65535810169df152de2aefefd3f4248702f",
  "plasticity/temporal_credit_tests.rs": "db3146900314f0ba5725b3f934c4d6c1a3c6672b",
  "qualification_tests.rs": "fbcdc46522e47b55476786ca09b88cc8c262c1ed",
  "cell_preflight_tests.rs": "03c1eec46846d7f78b1def642f2d5ef4b5544ce7",
  "plasticity_tests.rs": "5c9a3d33895e647b3666b12f27c0239ad150d6fe",
  "population_v2_tests.rs": "5960103375642bda383ab7ee2033a92722cc861d",
  "runtime_binding_tests.rs": "5afd4b1f33b843ee191a246a99fd0e2acb5ab6b7",
  "shared_encoder_tests.rs": "552ec9130c3202a8ad8b6d531449ddafbd9590f9",
  "sparse_tests.rs": "2724f18dcffc795cf234d272453cd960ae6ad12d",
  "task_head_native_tests.rs": "6d244ef0d48c2c3278aa93e6af63625fa8060346",
  "weight_edit_tests.rs": "fc013de6dff8a8e464867bf64ce8b0998ba770e4"
}
# END_FROZEN
NEW={k for group in CASES.values() for k in group}
check(len(NEW)==sum(map(len,CASES.values())) and len(PRIOR)==200 and len(OTHER)==6,'counts')
check(not (PRIOR|OTHER)&NEW and not OTHER&PRIOR,'disjoint')
DECISION=dict(cases=CASES,reviewed=FILES,roster=old['ROSTER'],source=plan['compiled_source'],commit=plan['commit'],
              prior_receipt=PREVIOUS,reference=LABELS,target_plan=n['PLAN'],previous_plan=old['IDENTITY'])
IDENTITY=sha(n['canonical'](DECISION))

def select(raw):
    count=old['select'](raw)
    all_keys=u['labels'](raw)
    check(len(all_keys-PRIOR)==147 and NEW<=all_keys-PRIOR,'additional registered cases')
    return count

def inner(state,params):
    ws,deps=n['setup'](state,params)
    root=ws/B
    observed={name:d['gitid']('blob',(root/'src'/name).read_bytes()) for name in FILES}
    check(observed==FILES,'reviewed files')
    state.update(selected_plan=IDENTITY,reviewed=observed)
    image=d['build'](state,ws,B,deps)
    check(state[A]['inputs']==plan['infer_inputs'] and state[B]['inputs']==plan['neuron_inputs']
          and state[B]['image']==old['EXPECTED_IMAGE'],'compiled inputs and test binary')
    count=select(d['run'](state,'listing',[str(image),'--list','--format','terse'],12,root))
    state['listing']['count']=count
    check(not d['run'](state,'ignored',[str(image),'--list','--ignored','--format','terse'],12,root),'no ignored')
    state['groups']={}
    for name,keys in CASES.items():u['single'](state,root,image,name,keys,count)
    state['final_source']=d['tree'](root/'src')
    check(state['final_source']==state['compiled_source'] and sha(image.read_bytes())==old['EXPECTED_IMAGE'][1],
          'unchanged inputs and binary')
    state['complete']=all(row['complete'] for row in state['groups'].values())

def previous():
    path=next(folder/'native480.json' for folder in (P,PRIOR_FOLDER,T,P.parent/'recap480')
              if (folder/'native480.json').exists())
    pinned(path,PREVIOUS)
    report=old['verify'](path)
    check(report['plan']==old['IDENTITY'] and set(report['passed'])==old['NEW'] and
          report['combined_unique']==206 and report['combined_unique_library']==200,'previous success')
    return json.loads(old['decode'](path))

def archived():
    path=T.parent/'work431/source431.json'
    raw=json.loads(pinned(path,LABELS))
    keys={(kind,h) for _,kind,h,_ in raw['passed']}
    lib=lambda names:{('library',sha(x.encode())) for x in names}
    external={(kind,sha(x.encode())) for kind,dsc in e['REG'].items() for x in dsc[3]}
    prior=lib(PRIOR)|external
    check(len(keys)==len(raw['passed'])==366 and len(prior)==206 and prior|lib(NEW)<=keys,'target-specific membership')
    check(raw['lib_listing']==dict(bytes=old['ROSTER']['listing_bytes'],sha256=old['ROSTER']['listing_sha']),'prior listing')
    remaining=keys-prior-lib(NEW)
    return {m:sum(t==m for t,h in remaining) for m in sorted({t for t,h in remaining})}

def schedule():
    previous()
    return dict(**DECISION,plan=IDENTITY,launcher=sha((P/'native486.py').read_bytes()),
                groups={name:len(items) for name,items in CASES.items()},selected=len(NEW),previous_library=len(PRIOR),
                previous_integrations=len(OTHER),previous_overall=206,registered_or_inherited=366,
                if_complete_library=len(PRIOR|NEW),if_complete_remaining=archived())

def verify(path):
    earlier=previous()
    raw=old['decode'](path)
    state=u['audit'](old['Raw'](raw),P/'native486.py')
    check(state['selected_plan']==IDENTITY and state['reviewed']==FILES and not state['extra'],'selection')
    for key in ('target_commit','target_plan','delta_files','compiled_source','lib_blob','final_source'):
        check(state[key]==earlier[key],'same source '+key)
    for pkg in (A,B):
        for key in ('inputs','inputs_sha','argv_sha','image'):
            check(state[pkg][key]==earlier[pkg][key],pkg+' '+key)
    row=state['listing']
    check((row['count'],row['stdout_sha'],row['stdout_bytes'])==(347,old['ROSTER']['listing_sha'],
          old['ROSTER']['listing_bytes']),'same roster')
    sizes=u['recount'](state,CASES,347)
    passed={k for rec in state['groups'].values() for k in rec['test']['passed']}
    check(passed==NEW and all(rec['test']['limit_s']==65 for rec in state['groups'].values()),'same selected set')
    left=archived()
    check(sum(left.values())==366-len(PRIOR|OTHER|passed),'remaining')
    return dict(commit=state['target_commit'],source=state['final_source'],image=state[B]['image'],
                plan=IDENTITY,prior_receipt=PREVIOUS,receipt_sha256=sha(path.read_bytes()),expanded_sha256=sha(raw),
                new_library=len(passed),new_integrations=0,reviewed_files=len(FILES),groups=sizes,passed=sorted(passed),
                combined_unique_library=len(PRIOR|passed),registered_library=347,remaining_library=347-len(PRIOR|passed),
                combined_unique_integrations=len(OTHER),registered_or_inherited=366,combined_unique=len(PRIOR|OTHER|passed),
                remaining_combined=sum(left.values()),remaining_by_target=left,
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
        check(T==P==PRIOR_FOLDER and len(args)==2,'flat P421 support')
        files=u['SUPPORT']+['native421.py','plan421.json','delta421.gz','native480.py','native486.py']
        result=e['outer'](Path(args[0]).resolve(strict=True),Path(args[1]).resolve(strict=True),'native486.py',files)
        print(old['encode'](result).decode('ascii'))
if __name__=='__main__':main(sys.argv[1:])
