"""Publish real hard-NDU results and the exact next hard-head training source."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize
B=Path(__file__).resolve().parent;S=B/'root_stage452';BASE='experiments/multimodal_output_portfolio/'
P={'hard_ndu':BASE+'hard_output_recursive_ndu_20261227/first_actual_v1',
   'worker':BASE+'runtime_hia_main_integration_20261226/bounded_worker_interface_actual_v4',
   'head':BASE+'hard_text_head_training_20261227/profile_v2',
   'bellman':BASE+'research_formulation_20261227/recursive_bellman_v1',
   'utility':BASE+'research_formulation_20261227/utility_identification_v1'}

def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists()
 h.S=S;h.F=S/'files';h.mapping={}
 prior=json.loads((B/'root_stage451/PUBLICATION_STATE.json').read_text());assert prior['verified']
 assert prior['commit']=='44133e5c7e31363d328297cdafa218616e08c344'
 for name in ['root_hard_ndu_actual_v1/ROOT_ACTUAL_SMALL_REVIEW.json','root_worker_actual_review_v4/ROOT_COMPACT_ACTUAL_REVIEW.json','root_missing_text_source_review_v2/ROOT_SOURCE_AND_PREPARATION_REVIEW.json']:
  assert json.loads((B/name).read_text())['passed']
 h.directory(P['hard_ndu']+'/root_actual',B/'root_hard_ndu_actual_v1')
 for name in ['READY_HANDOFF.json','static_actual/PUBLICATION_INDEX.json','static_actual/STATIC_READBACK.json']:
  h.add(P['hard_ndu']+'/preparation/'+name,B/'repo_audit_hard_ndu_executable_v1'/name)
 a=B/'runtime_hia_bounded_numeric_worker_v1/artifacts'
 for name in ['ACTUAL_HANDOFF.json','ACTUAL_ANALYSIS_ZH.md','ACTUAL_COMPACT.zip','COMPACT_FILE_MANIFEST.json','COMPACT_ARCHIVE_VERIFICATION.json']:
  h.add(P['worker']+'/'+name,a/name)
 for name in ['RESULT.original.json','SAVED_EVIDENCE_REVIEW.json','SAVED_EVIDENCE_CHECKS.json','EVIDENCE_FILE_MANIFEST.original.json']:
  h.add(P['worker']+'/originals/'+name,a/'actual'/name)
 h.directory(P['worker']+'/root_review',B/'root_worker_actual_review_v4')
 n=B/'ndu_missing_text_hard_head_profile_v2'
 for name in ['source','execution']:h.directory(P['head']+'/'+name,n/name)
 for name in ['SOURCE_PACKET.json','SOURCE_PACKET.original.zip','SOURCE_HANDOFF.json','FINAL_HANDOFF.json','HOST_SOURCE_PATHS.json','V1_TO_V2_EXACT.patch','V1_TO_V2_REVIEW.json','CORE_REVIEW_TO_FINAL.patch','PREPARER_V1_TO_V2_EXACT.patch','PREPARE_SOURCE_ONLY_V2.py','LOCAL_STATIC_REPORT.json','STATIC_PREPARATION.original.zip','STATIC_HANDOFF.original.json','STATIC_REQUEST.original.json','STATIC_START.tool-result.json','STATIC_STATUS.tool-result.json','STATIC_LOGS.tool-result.json','PENDING_SCIENCE_REQUEST.json','ROOT_ACTUAL_PUBLICATION.template.json']:
  h.add(P['head']+'/'+name,n/name)
 for name in ['STATIC_REPORT.json','FILE_MANIFEST.json','PROCESS.json']:
  h.add(P['head']+'/static_originals/'+name,n/'static_originals'/name)
 h.directory(P['head']+'/root_review',B/'root_missing_text_source_review_v2')
 for version in [1,2]:h.directory(P['head']+'/peer_v'+str(version),B/('repo_audit_missing_text_limited_review_v'+str(version)))
 h.add(P['head']+'/held_v1/SOURCE_PACKET.original.zip',B/'ndu_missing_text_hard_head_profile_v1/SOURCE_PACKET.original.zip')
 h.directory(P['bellman'],B/'root_recursive_bellman_v1')
 h.directory(P['utility'],B/'root_utility_identification_v1')
 for name in ['build_stage452.py','review_stage452_actuals.py']:h.add(BASE+'verification_stage452/'+name,B/name)
 now=json.loads((S/'TIME.json').read_text())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_text())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v34',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'actual_hard_recursive_ndu_actor_and_uniform_bound':('actual_fresh_native_two_direction_FD_passed_full_independent_audit_in_progress',
   'Actual1a2b5b767aa-d253-3964f succeeded0,932/0;100LINEARIZE20VJP;2fixedFD errors4.22757e-10/1.60077e-10;72bars rootread/recomputed. NDU .650966232466312 vs saved static .7471945587557308;nohardoutputupdate.757captures759frames;fullindependentpayloadreviewinprogress.','hard_ndu'),
  'actual_hard_text_quality_bottleneck':('actual_hard_text_shared_head_v2_source_and_preparation_reviewed_first_science_pending_publication',
   'Fixed92science+5executor;70inherited;71AST;normal1a2b5bab503-d253-396c5 succeeded0,196/0. TwoLP46hardbundles184payload40nativeLINEARIZE,1063namedcalls. v1callback87 defect found before science;v2correct167,unchangedmath. Rootwholepacket/staticarchive/peerreviewaccepted;firstscienceafterthissourcepublication.','head'),
  'ordinary_product_integration_and_ci':('bounded_worker17_actual_tests_full_compact_review_passed_numeric_input_recovery_in_progress',
   'Rootall296compactmembers,226source,48directoriginals/1235fullindex,17realtypes tests,7domaincases verified. Original prior numeric frames/archive locations nowmissing;recover exactfixedinputfrompreviousverifiedcopy,notreplay. Firstactualnumericdispatchstillopen.','worker'),
  'risk_advantage_critic':('conditional_recursive_Bellman_contraction_and_uniform_residual_bounds_derived_scalable_actual_open',
   'Explicit twoatom childmonotonicity conditions and invariantinterval imply beta=1/(1+rho0) contraction;critic residual epsilon/(1-beta),policy loss(2epsilon+epsilon_a)/(1-beta). UniformconditionsnotinferredfromfiniteFD.','bellman'),
  'state_dependent_preference_semantics':('continuous_reference_results_preserved_utility_units_and_preference_identification_separated',
   'Generator,critic,preference identification separated. Positiveaffine utility transformation requires transformedBSDEdriver,costsandeta/c;cannotgainbychangingevaluationunits. Existingcontinuousreferenceproofsremainunchanged.','utility')}
 for row in ledger['items']:
  if row['id'] in changes:
   status,observed,key=changes[row['id']];row['status']=status;row['observed']+='\nStage452: '+observed
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={'hard_ndu_actual':'succeeded;2directions qualified;negative same-owner static gap',
  'worker_actual_interface_tests':17,'worker_actual_numeric_science':0,
  'new_hard_head_training_actual_runs_at_freeze':0,'new_hard_head_complete_source_revision':2,
  'original_G_status':'FAILED preserved','all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_452_ZH.md',(B/'PROGRESS_452_ZH.md').read_bytes())
 finalize(452,prior,P,now)

if __name__=='__main__':main()
