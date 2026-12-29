"""Publish actual native qualification, failed-B audit and B recovery source."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize
B=Path(__file__).resolve().parent;S=B/'root_stage469';BASE='experiments/multimodal_output_portfolio/'
ROOTS={
 'four_modal_training_20261227/recovery_source_v2r2':'ndu_four_modal_actuator_v2r2_recovery',
 'four_modal_training_20261227/recovery_peer_v2r2':'repo_audit_modal4_B_recovery_peer_v2r2',
 'four_modal_training_20261227/recovery_source_install_v2r2':'repo_audit_modal4_B_recovery_sourceprep_v2r2',
 'multinoise_native_20261227/compile_actual_v1':'root_multinoise_native_compile_actual_v1',
 'multinoise_native_20261227/qualification_actual_v1':'root_multinoise_native_qualification_actual_v1',
 'multinoise_native_20261227/independent_readback_actual_v1':'root_multinoise_native_independent_readback_v1',
 'runtime_worker_20261227/colab_owned_T4_actual_v1':'runtime_hia_colab_prospective_allocation_v1',
 'verification_stage469/root_review':'root_stage469_reviews'}
P={k:BASE+k for k in ROOTS}
P['failed_B_readonly']=BASE+'four_modal_training_20261227/failed_B_independent_readback_v1'
P['verification']=BASE+'verification_stage469/publication'
def load(p):return json.loads(Path(p).read_bytes())
def add(path,origin):
 if Path(origin).suffix in ('.png','.pdf','.npz','.jpg','.jpeg','.webp'):
  raw=Path(origin).read_bytes();assert path not in h.mapping
  h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64'}
 else:add_ref(path,origin)
def main():
 S.mkdir(exist_ok=True);assert not(S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
 h.S=S;h.F=S/'files';h.mapping={};h.add=add
 prior=load(B/'root_stage468/PUBLICATION_STATE.json')
 assert prior['verified'] and prior['commit']=='94501111074fa5753e4351a943c519966a528870'
 assert load(B/'root_stage469_reviews/ROOT_REVIEW.json')['passed']
 assert load(B/'root_multinoise_native_independent_readback_v1/ROOT_COMPLETE_REVIEW.json')['passed']
 prep=B/'repo_audit_modal4_B_recovery_sourceprep_v2r2'
 assert (prep/'HANDOFF.json').is_file(),'Actual complete source preparation handoff required'
 assert load(B/'root_stage469_reviews/SOURCE_PREPARATION_REVIEW.json')['passed']
 for prefix,root in ROOTS.items():h.directory(BASE+prefix,B/root,exclude=('UPLOADS.private.json',))
 fail=B/'repo_audit_modal4_B_failure_readonly_v1';index=load(fail/'PUBLICATION_INDEX.json')
 assert index['excluded_private_raw_science_archives_and_descriptor_bodies'] is True
 for name,entry in index['files'].items():
  assert h.pin(Path(entry['path']).read_bytes())['sha256']==entry['sha256']
  h.add(P['failed_B_readonly']+'/'+name,entry['path'])
 h.add(P['failed_B_readonly']+'/PUBLICATION_INDEX.json',fail/'PUBLICATION_INDEX.json')
 for n in ('build_stage469.py','review_stage469.py','prepare_native_compile468.py','prepare_native_qualification469.py','readback_native_actual469.py','publication_finalize.py'):
  h.add(P['verification']+'/'+n,B/n)
 for v in h.mapping.values():assert 'root_modal4_target_transport_private_v2r1' not in v['local']
 now=load(S/'TIME.json')['recorded_at_utc']
 ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
 ledger.update(schema='hepta.output-portfolio.research-blockers.v51',recorded_at_utc=now,research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'true_four_modality_control_hamiltonian_and_allocation':('A_R_closed_initial_B_failure_fully_audited_recovery_v2r2_reviewed_installed','原 B 独审604检查、46+101原档/56typed帧、真实HELLO+abort闭合；原失败保留。恢复80+6 source/executor、77旧成员原字、11 core不变，目的pin与旧A到新B来源桥审阅通过。原A与失败B耗时扣原1200秒。B2实际训练待根发布后START。','four_modal_training_20261227/recovery_source_install_v2r2'),
  'hia_backend_scope':('actual_native_multinoise_compile_16_tests_two_OS_pipe_sessions_and_independent_readback_passed','编译1a2b716945e-d253-3cf23、资格1a2b71ad3a3-d253-3cf85、独读1a2b71cec85-d253-3cfca均成功完整。92forward/21VJP/32FD、真实14协议请求，144原成员独读、143成员紧凑包本地核验。Rust合成核；HIA浮点与Runtime产品派发继续实现。','multinoise_native_20261227/independent_readback_actual_v1')}
 for row in ledger['items']:
  if row['id'] in changes:
   status,msg,path=changes[row['id']];row['status']=status;row['observed']+='\nStage469: '+msg
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[BASE+path]))
 ledger['current_source_and_agent_observations']={'four_modal':'A/R closed; initial B remains FAILED and independently audited; B recovery source/peer/installation closed, actual run follows publication',
  'native':'Actual compile and frozen numeric/OS-pipe qualification complete, originals independently read back; synthetic scope only',
  'cloud':'Owned FREE T4 allocated/bound/probed; encoder/model still unqualified; new explicit GPU asset and runtime routing source in development; later metadata job terminal unknown and recovery uses same job',
  'prospective':'Seven-window producer and bridge preserve-return fix in progress; no prospective scientific run claimed',
  'main_and_HIA_refs_changed':False,'private_target_bodies_published':False,'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger));h.own(BASE+'PROGRESS_469_ZH.md',(B/'PROGRESS_469_ZH.md').read_bytes())
 finalize(469,prior,P,now)
if __name__=='__main__':main()
