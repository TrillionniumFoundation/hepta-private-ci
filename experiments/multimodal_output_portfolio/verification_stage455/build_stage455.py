"""Publish the audited main delta, finite gain proof and genuine failed dispatch."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize
B=Path(__file__).resolve().parent;S=B/'root_stage455';BASE='experiments/multimodal_output_portfolio/'
P={'main':BASE+'repository_audit_20261227/main_fa24ba1_complete_delta_v1',
 'gain':BASE+'research_formulation_20261227/quantitative_generation_gain_v1',
 'runtime_failed':BASE+'runtime_worker_20261227/registered_numeric_actual_failed_v1',
 'verification':BASE+'verification_stage455'}
def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists()
 h.S=S;h.F=S/'files';h.mapping={}
 prior=json.loads((B/'root_stage454/PUBLICATION_STATE.json').read_bytes())
 assert prior['verified'] and prior['commit']=='99d375bc909b2f416d0463ec96a757052e8dcf0a'
 d=B/'root_latest_main_delta_455'
 for p in [d/'ROOT_MERGE_OBJECT_REVIEW.json',d/'PUBLIC_ARITHMETIC_REVIEW.json',B/'root_quantitative_generation_gain_v1/ACTUAL_PREMISES.json',B/'root_runtime_numeric_actual_v1/ROOT_FAILURE_REVIEW.json']:
  assert json.loads(p.read_bytes())['passed']
 peer=json.loads((B/'repo_audit_quantitative_generation_gain_review_v1/REVIEW.json').read_bytes())
 assert peer['result']=='NO_BLOCKER_IN_STATED_CONDITIONAL_REAL_MODEL'
 for n in ['ROOT_TREE.json','RESEARCH_TREE.json','COMMIT.json','COMPARE.json','SUBTREE.json',
  'FULL_TREE_INVENTORY.json.gz','INVENTORY_SUMMARY.json','DIRECTORY_IDENTITIES.json',
  'ALL_PREFIX_BLOB_IDENTITIES.json','CHANGED_BLOB_IDENTITIES.json','SOURCE_ORIGINS.json',
  'STATIC_SOURCE_COVERAGE.json','PUBLIC_BATCH_MANIFEST_REVIEW.json','DELIVERY_IDENTITIES.json',
  'CHANGED_BLOB_ORIGINALS.zip','REVIEWER_COUNT_CORRECTION.json','EXPECTED_MERGE.json',
  'ROOT_MERGE_OBJECT_REVIEW.json','PUBLIC_ARITHMETIC_REVIEW.json','MAIN_RESEARCH_FINDINGS_ZH.md',
  'prepare_merge.py','verify_inventory.py','verify_merge_objects.py','verify_public_arithmetic.py']:
  h.add(P['main']+'/'+n,d/n)
 h.directory(P['main']+'/merge',d/'merge')
 h.directory(P['main']+'/historical_fifth',d/'historical_fifth')
 h.directory(P['gain']+'/derivation',B/'root_quantitative_generation_gain_v1')
 h.directory(P['gain']+'/independent_review',B/'repo_audit_quantitative_generation_gain_review_v1')
 h.directory(P['runtime_failed'],B/'root_runtime_numeric_actual_v1')
 h.add(P['verification']+'/build_stage455.py',B/'build_stage455.py')
 h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
 now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v37',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'repository_scope':('complete_mainfa24_inventory_20849_blobs_2871_tree_objects_and_conflict_free_incremental_merge_verified',
   '79 original delta blobs564586B,263currentprefixblobs and all2871 directoryobjects verified;76added3modified0deleted;110savedpublicarithmeticchecks. RestoredCSVpreserved;whole-per-line semantic auditnotclaimed.','main'),
  'ordinary_product_integration_and_ci':('actual_registered_dispatch_failed_before_model_due_missing_parent_job_identity_revision_in_progress',
   'Actual1a2b5e7d892-d253-39ed2 FAILED1,complete1059/0;36CAS6780109Baccepted,real329BRuntimeReceiptFailed/DENY_ALL. Host omittedHEPTA_RUNTIME_JOB_ID;unchangedbind_jobrefusedbeforemodel. Full125memberarchive15521165Bremoteproducerverified. Newsourcefixpendingseparatepublication/execution.','runtime_failed'),
  'actual_hard_text_quality_bottleneck':('actual_head_two_development_rows_independent11211_checks_passed_full_root_archive_readback_pending',
   'Independent1a2b5ea8c4c-d253-39f7csucceeded0 complete990/0;2353graphs,184payloads,twoowners9714changedwordseach. Rootnormalverified;completecompactarchiveisnotyetrootverifiedatfreeze. Quantitativefiniteconditionalrootgainindependentlyreviewed.','gain'),
  'true_four_modality_control_hamiltonian_and_allocation':('finite_generation_gain_lower_bound_peer_reviewed_raw_logmass_bridge_and_paid_T_experiment_in_progress',
   'Commonnormalizedrealmonotonebox,42terminalgains,H2 implyexact96509239/802928700 rootgain;roundedinputconservative>256/2205. No fullIEEEbound,no dynamic-over-staticclaim. NewTfullrunnerinprogresswithsamecapacityDirectandjointreachableoutputchecks.','gain')}
 for r in ledger['items']:
  if r['id'] in changes:
   status,obs,key=changes[r['id']];r['status']=status;r['observed']+='\nStage455: '+obs
   r['evidence']=list(dict.fromkeys(r.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={
  'main_complete_inventory_commit':'fa24ba17912cf340026b16662e2a3682af198858','main_blobs':20849,
  'main_directory_objects_verified':2871,'main_and_HIA_refs_changed':False,
  'runtime_actual_normal':'1a2b5e7d892-d253-39ed2','runtime_actual_status':'FAILED before scientific model work',
  'head_independent_audit':'PASSED11211;rootcompactarchiveverificationpending',
  'conditional_real_generation_gain_independently_reviewed':True,
  'T_experiment':'source preparation;no new model/LP/target run at freeze',
  'raw_log_mass_and_full_IEEE_error_bound':'distinct open work','all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_455_ZH.md',(B/'PROGRESS_455_ZH.md').read_bytes())
 finalize(455,prior,P,now)
 state=json.loads((S/'PUBLICATION_STATE.json').read_bytes());merge=json.loads((d/'EXPECTED_MERGE.json').read_bytes())
 state.update(tree=merge['expected_tree'],artifact_base_tree=merge['expected_tree'],
  additional_parent_shas=[merge['main_parent']],merged_research_tree=merge['expected_research'],merge_before_artifacts_verified=True)
 (S/'PUBLICATION_STATE.json').write_bytes(h.enc(state))
if __name__=='__main__':main()
