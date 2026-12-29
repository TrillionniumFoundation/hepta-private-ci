"""Publish actual hard text gains, complete read-only NDU review and control proofs."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize
B=Path(__file__).resolve().parent;S=B/'root_stage453';BASE='experiments/multimodal_output_portfolio/'
P={'head':BASE+'hard_text_head_training_20261227/first_actual_v2',
   'hard_ndu':BASE+'hard_output_recursive_ndu_20261227/independent_complete_v1',
   'bellman_review':BASE+'research_formulation_20261227/recursive_bellman_independent_review_v1',
   'budget':BASE+'research_formulation_20261227/budgeted_control_v1',
   'main':BASE+'repository_audit_20261227/main_731ae66_selected_observation_v1'}

def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists()
 h.S=S;h.F=S/'files';h.mapping={}
 prior=json.loads((B/'root_stage452/PUBLICATION_STATE.json').read_text())
 assert prior['verified'] and prior['commit']=='cac0feac43b44a59ddf8816d1a58485305353564'
 for name in ['root_missing_text_actual_v2/ROOT_ACTUAL_SMALL_REVIEW.json','root_hard_ndu_full_review_v1/ROOT_FULL_DELIVERY_REVIEW.json']:
  assert json.loads((B/name).read_text())['passed']
 d=B/'root_missing_text_actual_v2'
 for name in ['ROOT_ACTUAL_SMALL_REVIEW.json','OBJECTIVE_COMPARISON.csv','review_actual.py','NORMAL_REQUEST.original.json','ROOT_ACTUAL_PUBLICATION.json','START_TOOL.original.json','STATUS_TOOL.original.json','LOGS_TOOL.original.json','RESULT_INFO_TOOL.original.json','SMALL_READ_TOOL.original.json','CONTROL_UPLOAD_PLAN.json','CONTROL_READ_TOOL.original.json']:
  h.add(P['head']+'/'+name,d/name)
 h.directory(P['head']+'/originals',d/'originals')
 a=B/'repo_audit_hard_ndu_readonly_v1'
 for name in ['FINAL_HANDOFF.json','PUBLICATION_INDEX.json','READOUT_ZH.md','SOURCE_AND_INPUT_PACKET.json','SOURCE_REVIEW.json','INPUT_BINDING.json','OPERATOR_REQUEST.original.json','BOOTSTRAP_READONLY.py','ACTUAL_START.tool.json','ACTUAL_STATUS.tool.json','ACTUAL_LOGS.tool.json','ACTUAL_NORMAL_STDOUT.original','ACTUAL_NORMAL_STDERR.original','NORMAL_COMPLETE_REVIEW.json','ARCHIVE_LOCAL_MEMBER_REVIEW.json','TRANSPORT.py','TRANSPORT_REQUEST.original.json','TRANSPORT_START.tool.json','TRANSPORT_STATUS.tool.json','TRANSPORT_LOGS.tool.json','TRANSPORT_NORMAL_STDOUT.original','TRANSPORT_NORMAL_STDERR.original','TRANSPORT_RETURN.original.json','TRANSPORT_LOCAL_VERIFICATION.json','first_readback_v1.original.zip.transport.gz']:
  h.add(P['hard_ndu']+'/'+name,a/name)
 for name in ['READBACK_RESULT.json','FD_SAVED_WORD_ARITHMETIC.json','GRADIENT_WORDS.json','FILE_MANIFEST.json','PROCESS.json','RECEIPT.original.json']:
  h.add(P['hard_ndu']+'/small_originals/'+name,a/'actual_originals'/name)
 h.directory(P['hard_ndu']+'/root_review',B/'root_hard_ndu_full_review_v1')
 h.directory(P['bellman_review'],B/'repo_audit_recursive_bellman_review_v1')
 h.directory(P['budget'],B/'root_budgeted_bellman_v1')
 h.directory(P['main'],B/'root_main_wsp_observation_v1')
 h.add(BASE+'verification_stage453/build_stage453.py',B/'build_stage453.py')
 now=json.loads((S/'TIME.json').read_text())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_text())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v35',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'repository_scope':('complete_inventory0767cb0_preserved_selected_main731ae66_WSP_sources_read',
   'Read4immutable WSP primary files at731ae66;latestselectedobservation not currentwholetreeaudit. Distinguish finiteCVaRoccupancyLP from recursiveNDU.','main'),
  'actual_hard_recursive_ndu_actor_and_uniform_bound':('actual_two_direction_native_FD_full_independent4475_checks_and_root59member_review_passed',
   'Readonly1a2b5c20917-d253-397e3 success990/0;4475checks,all2originalarchives,757captures759frames25ACK,122nativepairs100L20V72gradientwords. Root59memberZIPand72NPYwords/2FractionFD/normal/sourceverified;no newscience or wholeIEEEbound.','hard_ndu'),
  'actual_hard_text_quality_bottleneck':('actual_shared_hard_head_training_two_exposed_rows_gain_passed_complete_owner_payload_audit_in_progress',
   'Actual1a2b5c3c86d-d253-39824 success168/0;1063calls40L46bundles184payloads368decodes;2LP9714changedwordsperowner. Text3/5,9/14->1,1;staticNDU.7471945587557308->.970968194560948;dynamic.650966232466312->.8357027389417868. Rootall46rationalrowssmallcompleteRESULTreviewed;fullNPZ/payloadindependentreviewinprogress.Noheldoutclaim.','head'),
  'strong_static_training_comparison':('new_actual_shared_static_and_strong_static_tie_above_same_owner_dynamic_on_two_training_rows',
   'Fiveactualobjectivesretained;shared_static=strong_static.970968194560948;shared_dynamic.8357027389417868;dynamicminusnewstatic-.13526545561916115. Optimalimmediateoutputlegitimate;noautomaticadoption.','head'),
  'risk_advantage_critic':('conditional_contraction_independent_review_and_finite_budget_residual_recursion_derived_actual_scalable_open',
   'IndependentM1/M2/invariant/CE/criticreviewacceptedunderexplicitnormalizedlaw. Finitebudgetstrictlydescendingrankgivesoptimalbackwardrecursionwithmonotoneaggregator;finitehorizonuniformresidualssum. Actualgeneralcriticandstateconditionsremainopen.','budget'),
  'true_four_modality_control_hamiltonian_and_allocation':('finite_budget_state_stop_and_monotone_control_interface_derived_actual_four_modal_blocks_in_progress',
   'Explicitresourcevector,pathwisereservation,emitbudget,finiteblockrank and nonmonotonecounterexample. Routingmixture versus actualallocation and trainingoracle versus deployablebelief separated;newTstateconsumingmoduleinprogress.','budget')}
 for row in ledger['items']:
  if row['id'] in changes:
   status,observed,key=changes[row['id']];row['status']=status;row['observed']+='\nStage453: '+observed
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={'hard_ndu_complete_independent_checks':4475,
  'hard_ndu_root_complete_audit_members':59,'actual_head_source_commit':prior['commit'],
  'actual_head_job':'1a2b5c3c86d-d253-39824','actual_head_quality':[1,1],
  'actual_head_scope':'two previously exposed training rows','actual_head_full_payload_audit':'in progress',
  'worker_actual_interface_tests':17,'worker_actual_numeric_science':0,'original_G_status':'FAILED preserved',
  'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_453_ZH.md',(B/'PROGRESS_453_ZH.md').read_bytes())
 finalize(453,prior,P,now)

if __name__=='__main__':main()
