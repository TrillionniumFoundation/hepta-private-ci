"""Freeze T candidate source, complete operator binding and actual Runtime V2 failure."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage456 import add_reference
from publication_finalize import finalize
B=Path(__file__).resolve().parent; S=B/'root_stage457'; BASE='experiments/multimodal_output_portfolio/'
P={'text':BASE+'text_block_20261227/frozen_source_v2',
   'runtime_failure':BASE+'runtime_worker_20261227/actual_numeric_v2_failed',
   'verification':BASE+'verification_stage457'}
def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists(),'Resume existing frozen state'
 h.S=S;h.F=S/'files';h.mapping={};h.add=add_reference
 prior=json.loads((B/'root_stage456/PUBLICATION_STATE.json').read_bytes())
 assert prior['verified'] and prior['commit']=='399de25d32f0a66d6cfc26c571f4feb060150fdc'
 for name in ['ROOT_REVIEW.json','ROOT_FINAL_BINDING_REVIEW.json']:
  assert json.loads((B/'root_T_source_review_v2'/name).read_bytes())['passed']
 assert json.loads((B/'root_runtime_numeric_actual_v2/ROOT_FAILURE_REVIEW.json').read_bytes())['science_status']=='FAILED'
 h.directory(P['text']+'/prepared',B/'ndu_text_block_owner_v2_runner')
 h.directory(P['text']+'/independent_review',B/'runtime_hia_text_block_review_v2')
 h.directory(P['text']+'/root_review',B/'root_T_source_review_v2')
 h.directory(P['text']+'/operator_inputs',B/'root_T_input_preparation_v1',exclude=('originals',))
 h.own(P['text']+'/operator_inputs/PUBLICATION_LAYOUT.json',h.enc({
  'complete_original_public_file_bytes':'PUBLIC_INPUT_PACKET.json base64 entries',
  'complete_original_target_file_bytes':'TARGET_INPUT_PACKET.json base64 entries',
  'individual_binary_copies_not_repeated':True,'complete_original_transfer_tool_returns':True,
  'installed_files_on_rog_verified_from_actual_receipts':True}))
 h.directory(P['runtime_failure'],B/'root_runtime_numeric_actual_v2')
 h.add(P['verification']+'/build_stage457.py',B/'build_stage457.py')
 h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
 now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v39',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 for r in ledger['items']:
  if r['id']=='ordinary_product_integration_and_ci':
   r['status']='actual_V2_identity_fixed_but_nested_owner_hook_failed_complete_failure_archived_V3_repair_active'
   r['observed']+='\nStage457: Actual1a2b60c35d3 failed1 at undeclared nested inp.weights hook. Original parent job correctly passed.42captures/4events/46frames/3ACK complete. Full141member29,041,236B archive independently readback; no native child, scientific body did not return. No false success or zero-prefix-operation claim.'
   r['evidence']=list(dict.fromkeys(r.get('evidence',[])+[P['runtime_failure']]))
  if r['id'] in ('actual_hard_text_quality_bottleneck','true_four_modality_control_hamiltonian_and_allocation'):
   r['observed']+='\nStage457: New6392-word T module frozen for original exposed ordinals0,1. Old829287words fixed;shared10-state vs independent same-capacity Direct2-state LP; six actual hard-output modes,full fees/CE/NDU gate.68sourcefiles independently reviewed,source-only normal passed;16public+10target originals installed andfinal binding readback. Scientific execution not yet started at freeze.'
   r['evidence']=list(dict.fromkeys(r.get('evidence',[])+[P['text']]))
 ledger['current_source_and_agent_observations']={
  'main_complete_inventory_commit':'fa24ba17912cf340026b16662e2a3682af198858',
  'T_source_and_input_binding':'complete frozen source/actual preparation reviewed; actual science pending publication',
  'T_scope':'two previously exposed development inputs; finite LP proposal plus actual hard-output selection',
  'runtime_actual_V2':'failed nested operation registration, identity repair verified, full original archive reviewed',
  'runtime_V3':'complete hook closure repair in progress, no scientific execution',
  'raw_logmass':'exact rational application in progress; not yet asserted closed',
  'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_457_ZH.md',(B/'PROGRESS_457_ZH.md').read_bytes())
 finalize(457,prior,P,now)
if __name__=='__main__':main()
