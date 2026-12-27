"""Publish exact raw-mass proof, Runtime closure repair and complete T failure prefix."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize
B=Path(__file__).resolve().parent; S=B/'root_stage458'; BASE='experiments/multimodal_output_portfolio/'
P={'runtime':BASE+'runtime_worker_20261227/constructor_closure_v3',
   'proof':BASE+'proofs_20261227/raw_logmass_bridge_actual_v2',
   'projection':BASE+'hard_text_head_20261227/raw_logword_projection_v1',
   'text_failure':BASE+'text_block_20261227/actual_complete_return_v2_failed',
   'withheld':BASE+'text_block_20261227/withheld_design_v1',
   'verification':BASE+'verification_stage458'}
def add_ref(path,origin):
 raw=Path(origin).read_bytes()
 if path in h.mapping:raise ValueError('Duplicate publication path '+path)
 binary=Path(origin).suffix in ('.zip','.gz','.bin','.zlib','.f64le','.f32','.raw')
 if not binary:raw.decode('utf-8')
 h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64' if binary else 'utf-8'}
def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists(),'Resume frozen state'
 h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
 prior=json.loads((B/'root_stage457/PUBLICATION_STATE.json').read_bytes())
 assert prior['verified'] and prior['commit']=='442b33150fe1f0d24a305e9d4104c2e155b98241'
 for d,n in [('root_runtime_numeric_v3_review','ROOT_REVIEW.json'),('root_logmass_application_review_v1','ROOT_REVIEW.json'),('root_T_actual_v2','ROOT_FAILURE_REVIEW.json')]:
  assert json.loads((B/d/n).read_bytes())['passed']
 assert not json.loads((B/'ndu_logmass_actual_math_review_v1/REVIEW.json').read_bytes())['theoretical_blocker_found']
 d=B/'runtime_hia_numeric_dispatch_profile_v3';idx=json.loads((d/'PUBLICATION_INDEX.json').read_bytes())
 for r in idx['files']:h.add(P['runtime']+'/'+r['relative_path'],r['absolute_path'])
 for n in ['READY_HANDOFF.json','PUBLICATION_INDEX.json','FROZEN_SOURCE_PACKET.json','ROOT_REVIEW_PACKET.json','COMPACT_FILE_MANIFEST.json','SOURCE_AND_STATIC_COMPACT.zip']:
  if P['runtime']+'/'+n not in h.mapping:h.add(P['runtime']+'/'+n,d/n)
 h.directory(P['runtime']+'/root_review',B/'root_runtime_numeric_v3_review')
 for key,d in [('conditional_proof','root_logmass_gain_bridge_v1'),('conditional_peer','repo_audit_logmass_gain_bridge_review_v1'),('actual_application','repo_audit_logmass_actual_application_v1'),('independent_math','ndu_logmass_actual_math_review_v1'),('root_review','root_logmass_application_review_v1')]:
  h.directory(P['proof']+'/'+key,B/d)
 h.directory(P['projection'],B/'repo_audit_missing_text_raw_law_projection_v1')
 h.directory(P['text_failure'],B/'root_T_actual_v2')
 h.directory(P['withheld'],B/'ndu_text_block_withheld_design_v1')
 h.own(P['withheld']+'/ROOT_REVIEW_NOTES.json',h.enc({
  'schema':'ndu.root-withheld-design-review.v1','status':'source_and_algebra_reviewed_real_inventory_pending',
  'single_action_inverse_threshold':'mean-minus-risk > F(static_net+dynamic_root_fee+refine_fee)',
  'whole_policy_threshold':'sum exp(logpolicy-4Q+4(static_net+dynamic_root_fee)) < 1',
  'fixed_context_entropic_tilt_identity_valid':True,'external_risk_separate':True,
  'full_training_and_test_group_exposure_inventory_not_yet_bound':True,'metadata_selector_external_attestations_not_self_proving':True,
  'fresh_scientific_or_target_calls':0,'test_label_adaptive_mode_selection_forbidden':True,
  'actual_T_memory_failure_requires_bounded_shared_array_reader_before_new_execution':True,
  'existing_2GiB_budget_is_design_constraint_not_proven_new_runner_completion':True,
  'no_unseen_gain_or_population_claim':True}))
 h.add(P['verification']+'/build_stage458.py',B/'build_stage458.py');h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
 now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v40',recorded_at_utc=now,research_head=prior['commit'],
  source_observation_commit=prior['commit'],all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
  scheduled_continuation_tasks_created=0,previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 updates={
  'ordinary_product_integration_and_ci':('V3_full_owner_hook_closure_source_reviewed_actual_static_passed_scientific_execution_pending',
   'Only worker_ndu two edits;224/225worker words unchanged. All5inner+outer owner counted. Exact original8interior mix words qualify selected mode. Prior4+1 qualification inherited with originalmanifest. Actualstatic1a2b619df14 success556/0;root1159checks/241sources/304compactmembers. Corrected scientific execution notyetstarted.', 'runtime'),
  'strong_static_training_comparison':('raw_logmass_actual_real_law_static_advantage_closed_for_two_original_rows_general_case_open',
   'All44raw logpolicy masses bounded;sameowner static minusdynamic lower>.03051 globally for fixed2rows under saved-word exactraw-law interpretation. Actualcombined fee difference used;not native IEEE equivalence.', 'proof'),
  'actual_hard_text_quality_bottleneck':('new_T_actual1208_calls_complete_memory_failure_in_readback_independent_recovery_in_progress',
   'Actual1a2b61ca61a failed1 after all1208returned/durable calls,3063captures2events3065frames101ACK;complete_T_study return andownerssaved. MemoryError at repeated fulltyped array decode;original173003631B archive intact. No reexecution or success relabel;independent read-only recovery pending.', 'text_failure'),
  'true_four_modality_control_hamiltonian_and_allocation':('raw_mass_and_generation_gain_bridge_closed_fixed_real_scope_T_actual_recovery_and_new_cohort_in_progress',
   'Exactrational44mass/20C0/42terminal application1197checks,root1117whole164member+arithmetic,independentmath pass. Strict rootgenerationgain>256/2205;8/80native normalized words differ by≤2^-54. Commonbox M2 andStop proof closedinreal object;fullIEEE perturbationand generalization open.', 'proof'),
  'unseen_quality_and_foundation_scale':('withheld_train2_test2_contract_reviewed_real_exposure_inventory_pending_no_new_test_claim',
   'Fixed4participant groups,identity-only selection,train2/test2,owner+mode freeze beforetest,no testDP/LP/update. Realcandidateinventory/complete exposureledger notyetbound. Rootnotesactual2GiB readerfailuremustbeaddressedbeforefutureexecution.', 'withheld')}
 for r in ledger['items']:
  if r['id'] in updates:
   status,obs,key=updates[r['id']];r['status']=status;r['observed']+='\nStage458: '+obs;r['evidence']=list(dict.fromkeys(r.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={
  'main_complete_inventory_commit':'fa24ba17912cf340026b16662e2a3682af198858',
  'T_actual':'FAILED1 after complete science return;full readonly recovery inprogress',
  'runtime_V3':'minimalfullfactoryhookrepair sourceandactualstatic reviewed,sciencepending',
  'raw_mass_real_bridge':'actual complete,independent arithmetic/proof reviews passed;fullIEEE separate',
  'new_cohort':'fixedproposalreviewed,realmetadata/exposureinventory inprogress',
  'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger));h.own(BASE+'PROGRESS_458_ZH.md',(B/'PROGRESS_458_ZH.md').read_bytes())
 finalize(458,prior,P,now)
if __name__=='__main__':main()
