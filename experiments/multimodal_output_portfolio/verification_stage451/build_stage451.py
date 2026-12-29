"""Exact hard-NDU source before first run and actual worker interface evidence."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize
B=Path(__file__).resolve().parent;S=B/'root_stage451';BASE='experiments/multimodal_output_portfolio/'
P={'worker':BASE+'runtime_hia_main_integration_20261226/bounded_numeric_worker_v4',
 'hard_ndu':BASE+'hard_output_recursive_ndu_20261227/executable_profile_v1',
 'criterion':BASE+'research_formulation_20261227/continuation_criterion_v1'}

def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists()
 h.S=S;h.F=S/'files';h.mapping={}
 prior=json.loads((B/'root_stage450/PUBLICATION_STATE.json').read_text());assert prior['verified']
 assert prior['commit']=='ce01db2075f7aa5df4fa46527cc11813518caf0c'
 for path in ['root_worker_source_review_v4/ROOT_SOURCE_AND_NORMAL_REVIEW.json','root_hard_ndu_executable_review_v1/ROOT_SOURCE_REVIEW.json']:
  assert json.loads((B/path).read_text())['passed']
 w=B/'runtime_hia_bounded_numeric_worker_v1'
 for row in json.loads((w/'SOURCE_MANIFEST.json').read_text())['members']:
  h.add(P['worker']+'/source/'+row['path'],w/row['path'])
 h.add(P['worker']+'/source/SOURCE_MANIFEST.json',w/'SOURCE_MANIFEST.json')
 for name in ['SOURCE_PACKET_v4.zip','SOURCE_FREEZE_v4.json','HANDOFF_SOURCE_V4.json','NORMAL_REQUEST_v4.json','COMPILE_START.original.json','COMPILE_STATUS.original.json','COMPILE_LOGS.original.json']:
  h.add(P['worker']+'/execution_originals/'+name,w/'artifacts'/name)
 h.directory(P['worker']+'/root_review',B/'root_worker_source_review_v4')
 n=B/'repo_audit_hard_ndu_executable_v1'
 for name in ['source','execution','metadata','original_proposal']:h.directory(P['hard_ndu']+'/'+name,n/name)
 for name in ['SOURCE_PACKET.json','SOURCE_READY.json','INHERITED_SOURCE_IDENTITIES.json','HARD_NDU_FORWARD_ONLY.patch','README_ZH.md']:
  h.add(P['hard_ndu']+'/'+name,n/name)
 h.directory(P['hard_ndu']+'/root_review',B/'root_hard_ndu_executable_review_v1')
 h.directory(P['criterion'],B/'root_control_advantage_v1')
 for name in ['build_stage451.py','publication_finalize.py']:h.add(BASE+'verification_stage451/'+name,B/name)
 now=json.loads((S/'TIME.json').read_text())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_text())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v33',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
 'ordinary_product_integration_and_ci':('real_bounded_worker_interface17_passed_numeric_scientific_dispatch_open',
  'WorkerV4 normal1a2b5a3cfe9-d253-39489 succeeded0,256/0; realtypes compile+17artifact/process tests passed including7logprobabilitydomain cases. Rootverified226source members,57mainoriginals,136unchangedscience sources andcompleteCargo/result. Firstscientificworkerdispatch andfullrunarchiveindependentreview remainopen.','worker'),
 'actual_hard_recursive_ndu_actor_and_uniform_bound':('fresh_native_actor_two_direction_FD_executor_source_reviewed_actual_pending',
  'Frozen88science+6executor files,72inheritedoriginals,70AST independentlyverified. Fixed5primal/1reverse,100LINEARIZE/20VJP,2FD h2^-12,atol2^-24,rtol2^-16,minsignal2^-24. Oldhardoutputs unchanged andGfailedpreserved;firstactual followspublication.','hard_ndu'),
 'true_four_modality_control_hamiltonian_and_allocation':('continuation_threshold_and_clock_scaling_derived_actual_four_modal_controls_open',
  'F(v)=(1+rho)v+kappa*v^3 implies Q=v-h>EmitE iff mean>F(E+h)+A*tanh²z. Fixed-Q CE routing has an extreme optimizer. Trueallocation changescontrolledlaw. ContinuousBSDE interpretation requiresconsistentDeltaTime inimplicitdriver andBrownianregression.','criterion')}
 for row in ledger['items']:
  if row['id'] in changes:
   status,observed,key=changes[row['id']];row['status']=status;row['observed']+='\nStage451: '+observed
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={'actual_G_status':'FAILED1 preserved',
  'actual_worker_interface_tests':17,'actual_worker_numeric_science':0,
  'new_hard_NDU_FD_actual_runs_at_freeze':0,'new_shared_text_head_training_actual_runs_at_freeze':0,
  'shared_text_design':'Realhardhead improvement; same-textallpathsuccess remainsstaticallydominated',
  'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_451_ZH.md',(B/'PROGRESS_451_ZH.md').read_bytes())
 known=[x['git_blob'] for x in json.loads((w/'PINNED_SOURCE_MANIFEST.json').read_text())['members']]
 finalize(451,prior,P,now,known)

if __name__=='__main__':main()
