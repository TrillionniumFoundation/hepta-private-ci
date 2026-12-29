"""Publish verified current-main merge and frozen actual numeric dispatch."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize

B=Path(__file__).resolve().parent;S=B/'root_stage454';BASE='experiments/multimodal_output_portfolio/'
P={'main':BASE+'repository_audit_20261227/main_731ae66_complete_delta_v1',
   'theory':BASE+'research_formulation_20261227/useful_four_modal_generation_v1',
   'budget_peer':BASE+'research_formulation_20261227/budgeted_control_independent_review_v1',
   'runtime':BASE+'runtime_worker_20261227/registered_numeric_dispatch_source_v1',
   'transport':BASE+'verification_stage454'}

def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists()
 h.S=S;h.F=S/'files';h.mapping={}
 prior=json.loads((B/'root_stage453/PUBLICATION_STATE.json').read_bytes())
 assert prior['verified'] and prior['commit']=='7b8025d046da637a8756090a8245608a82dea082'
 for name in ['root_latest_main_delta_454/ROOT_MERGE_OBJECT_REVIEW.json',
              'root_four_modal_design_review_v1/ROOT_REVIEW.json',
              'root_runtime_dispatch_source_review_v1/ROOT_SOURCE_AND_PREPARATION_REVIEW.json']:
  assert json.loads((B/name).read_bytes())['passed']
 d=B/'root_latest_main_delta_454'
 for name in ['ROOT_TREE.json','RESEARCH_TREE.json','COMMIT.json','SUBTREE.json','FULL_TREE_INVENTORY.json.gz',
              'INVENTORY_SUMMARY.json','DIRECTORY_IDENTITIES.json','ALL_PREFIX_BLOB_IDENTITIES.json',
              'CHANGED_BLOB_IDENTITIES.json','STATIC_SOURCE_COVERAGE.json','PUBLIC_BATCH_MANIFEST_REVIEW.json',
              'DELIVERY_IDENTITIES.json','CHANGED_BLOB_ORIGINALS.zip','CSV_ORIGINAL_RESTORATION.json',
              'THREE_WAY_MERGE_PLAN.json','EXPECTED_MERGE_TREES.json','GIT_MERGE_OBJECT_RECEIPTS.json',
              'ROOT_MERGE_OBJECT_REVIEW.json','prepare_merge_objects.py','verify_inventory.py']:
  h.add(P['main']+'/'+name,d/name)
 for name in ['RESOLUTION.json','MAIN_TO_MERGED.patch','MERGE_STDOUT.original','MERGE_STDERR.original']:
  h.add(P['main']+'/conflict/'+name,d/'conflict'/name)
 h.directory(P['main']+'/merge_metadata',d/'merge')
 h.directory(P['theory']+'/design',B/'ndu_four_modal_useful_generation_design_v1')
 h.directory(P['theory']+'/root_review',B/'root_four_modal_design_review_v1')
 h.directory(P['budget_peer'],B/'repo_audit_budgeted_bellman_review_v1')
 r=B/'runtime_hia_numeric_dispatch_profile_v1'
 for name in ['READY_HANDOFF.json','HANDOFF.json','DELIVERY_ZH.md','DELIVERY_COMPACT.zip','ORIGINAL_FILE_INDEX.json']:
  h.add(P['runtime']+'/'+name,r/name)
 h.directory(P['runtime']+'/source',r/'source/host_profile_v1')
 h.directory(P['runtime']+'/metadata',r/'metadata')
 h.directory(P['runtime']+'/root_review',B/'root_runtime_dispatch_source_review_v1')
 h.add(P['runtime']+'/HOST_SOURCE_PACKET_V1.json',r/'artifacts/HOST_SOURCE_PACKET_V1.json')
 h.add(P['transport']+'/publication_finalize.py',B/'publication_finalize.py')
 h.add(P['transport']+'/build_stage454.py',B/'build_stage454.py')
 h.add(P['transport']+'/PRIOR_CSV_TRANSPORT_CORRECTION.json',B/'root_stage453/CSV_TRANSPORT_CORRECTION.json')
 now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v36',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'repository_scope':('complete_main731_inventory_20773_blobs_2852_tree_objects_and_three_way_integration_verified',
   '120changedoriginals966449B/187currentprefixblobsverified,27AST81JSON;allother55topobjectsunchanged. Fullrootmerge2f261a42verified,oneconflictpreservesbothsides;CSVoriginal2032Bmatchesexistingmanifest. Fullper-line semantic auditnotclaimed.','main'),
  'ordinary_product_integration_and_ci':('real_runtime_numeric_dispatch_source_compiled_input_recovered_admitted_root396_checks_passed_actual_pending',
   'Build1a2b5c30a1d-d253-3980a598/0,recovery1a2b5cd329c-d253-39981507/0,admission1a2b5d992de-d253-39b92515/0success. 22originalblocks829263words,36CAS835449tensor84leafwords. Root162compactmembers156originals396checksandfreshnormalreadspass. Actualscience0atfreeze;productregistry/latestCIopen.','runtime'),
  'risk_advantage_critic':('finite_budget_control_independent_review_passed_general_visible_state_critic_open',
   'FinitebudgetproofreviewfindsnoblockerunderexplicitfeasibleinitialStop,measurablecorrespondence,commonmonotoneboxanduniformresidualconditions;noactualgeneralcriticclaim.','budget_peer'),
  'strong_static_training_comparison':('actual_perfect_text_rows_above_uniform_perfect_terminal_continuation_bound_stop_optimal_in_normalized_real_contract',
   'rho>=1/20,kappa>=1/50,Fmin15/16=8199/8192;nominalstaticgrossthreshold373/400. Exactactualg>.978bothrows;nominalandsavedF64feecomponentrealcheckspositive. Same-ownerstrongstaticstilldominatesdynamic;noactorsearchonunchangedrows.','theory'),
  'true_four_modality_control_hamiltonian_and_allocation':('normalized_real_invariant_box_and_strict_generation_gain_derived_new_paid_state_T_source_under_independent_review',
   '42strictterminalgains,20M2gates,40identicaldiagnostics,5samefees. Realnormalizedlawcommonbox[-7/20,1]inductionclosed;rawsavedlogwordexpmassrequiresseparateenclosure. TBlockOwner6392sourceexists,Directsameparameters,0science,newcohort/fullobjective/executorongoing.','theory')}
 for row in ledger['items']:
  if row['id'] in changes:
   status,observed,key=changes[row['id']];row['status']=status;row['observed']+='\nStage454: '+observed
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={
  'main_complete_inventory_commit':'731ae66ebe30e5b4591a149c1204d91d143eb571','main_blobs':20773,
  'main_directory_objects_verified':2852,'merged_main_parent':'731ae66ebe30e5b4591a149c1204d91d143eb571',
  'main_and_HIA_refs_changed':False,'runtime_source_manifest':'19988c237b6a345670fb42d4e74dbbe46e53c4cb8301d8214975c7e9bfb558ef',
  'runtime_actual_scientific_dispatches':0,'runtime_root_preparation_checks':396,'actual_head_full_payload_audit':'independent read-only V2 running',
  'actual_head_scope':'two previously exposed training rows; optimal stopping bound now derived',
  'T_BlockOwner_status':'source-only, independent review and complete experiment preparation ongoing',
  'original_G_status':'FAILED preserved','all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_454_ZH.md',(B/'PROGRESS_454_ZH.md').read_bytes())
 finalize(454,prior,P,now)
 state=json.loads((S/'PUBLICATION_STATE.json').read_bytes())
 merge=json.loads((d/'EXPECTED_MERGE_TREES.json').read_bytes())
 state.update(tree=merge['root_after_CSV'],artifact_base_tree=merge['root_after_CSV'],
  additional_parent_shas=[merge['additional_main_parent']],merged_research_tree=merge['research_after_CSV'],
  merge_before_artifacts_verified=True)
 (S/'PUBLICATION_STATE.json').write_bytes(h.enc(state))

if __name__=='__main__':main()
