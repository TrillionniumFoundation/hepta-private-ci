"""Publish completed readbacks, the actual B failure and new native sources."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize

B=Path(__file__).resolve().parent;S=B/'root_stage468';BASE='experiments/multimodal_output_portfolio/'
ROOTS={
 'four_modal_training_20261227/generation_A_actual_v2r1':'root_modal4_A_actual_v2r1',
 'four_modal_training_20261227/generation_R_actual_v2r1':'root_modal4_R_actual_v2r1',
 'four_modal_training_20261227/target_transport_v2r1':'root_modal4_target_transport_v2r1',
 'four_modal_training_20261227/training_B_failed_v2r1':'root_modal4_B_actual_v2r1',
 'four_modal_training_20261227/actual_wiring_v1':'ndu_modal4_actual_wiring_v1',
 'proofs_20261227/radial_noise_basis_v1':'ndu_radial_noise_basis_v1',
 'repository_audit_20261227/main_dae7_to_1dc6_complete_v1':'repo_audit_main_complete_delta_v1',
 'repository_audit_20261227/main_hcsn_supplement_v1':'ndu_main_hcsn_supplement_review_v1',
 'runtime_worker_20261227/coherent_capability_refresh_v2':'repo_audit_runtime_capability_refresh_v2',
 'runtime_worker_20261227/colab_current_binding_observation_v1':'repo_audit_colab_current_binding_v1',
 'multinoise_native_20261227/reference_source_v1':'runtime_hia_multinoise_native_reference_v1',
 'multinoise_native_20261227/reference_peer_v1':'repo_audit_multinoise_native_reference_peer_v1',
 'multinoise_native_20261227/reference_install_actual_v1':'repo_audit_multinoise_native_source_preparation_v1',
 'multinoise_native_20261227/qualification_source_v1':'runtime_hia_multinoise_native_qualification_v1',
 'multinoise_native_20261227/qualification_peer_v1':'repo_audit_multinoise_native_qualification_peer_v1',
 'multinoise_native_20261227/qualification_install_actual_v1':'repo_audit_multinoise_native_qualification_preparation_v1',
 'four_modal_training_20261227/prospective_bridge_held_v1':'ndu_modal4_prospective_bridge_v1',
 'four_modal_training_20261227/prospective_bridge_peer_v1':'repo_audit_modal4_prospective_bridge_peer_v1',
 'verification_stage468/root_source_and_theory_review':'root_stage468_reviews'}
P={k:BASE+k for k in ROOTS}
P['static']=BASE+'four_modal_training_20261227/source_install_actual_v2r1'
P['verification']=BASE+'verification_stage468/publication'

def load(p):return json.loads(Path(p).read_bytes())
def add(path,origin):
 if Path(origin).suffix in ('.png','.pdf','.npz','.jpg','.jpeg','.webp'):
  raw=Path(origin).read_bytes();assert path not in h.mapping
  h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64'}
 else:add_ref(path,origin)

def main():
 S.mkdir(exist_ok=True);assert not(S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
 h.S=S;h.F=S/'files';h.mapping={};h.add=add
 prior=load(B/'root_stage467/PUBLICATION_STATE.json')
 assert prior['verified'] and prior['commit']=='50ec1553d53cd2250db6d2b6e07a259aa9dcd371'
 for n in ('root_modal4_R_actual_v2r1/ROOT_A_R_CLOSED_REVIEW.json','root_stage468_reviews/ROOT_REVIEW.json','root_stage468_reviews/QUALIFICATION_PREPARATION_REVIEW.json'):assert load(B/n)['passed']
 failure=load(B/'root_modal4_B_actual_v2r1/ROOT_B_FAILURE_REVIEW.json')
 assert failure['failure_evidence_verified'] and not failure['scientific_success']
 for prefix,root in ROOTS.items():h.directory(BASE+prefix,B/root)
 static=B/'ndu_four_modal_actuator_v2r1_runner'
 for n in ('preparation','normal_static'):h.directory(P['static']+'/'+n,static/n)
 for n in ('READY_HANDOFF.json','PREPARATION_REQUEST_HANDOFF.json'):h.add(P['static']+'/'+n,static/n)
 for n in ('build_stage468.py','review_stage468_sources.py','prepare_modal4_stage_a.py','prepare_modal4_stage_r.py','prepare_modal4_stage_b.py','review_modal4_a_r_actual.py','root_completed_group_cleanup_468.json','root_redundant_archive_cache_cleanup_468.json','root_verified_immutable_cache_relocation_468.json','publication_finalize.py'):h.add(P['verification']+'/'+n,B/n)
 for x in h.mapping.values():
  assert 'root_modal4_target_transport_private_v2r1' not in x['local']
  assert not x['local'].endswith('PRIMARY_SOURCE_READBACK.tool.json')
 now=load(S/'TIME.json')['recorded_at_utc']
 ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
 ledger.update(schema='hepta.output-portfolio.research-blockers.v50',recorded_at_utc=now,research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'repository_scope':('fixed_main_1dc6_all241_scope_review_complete_15_binary_identity_only','54Python/42实质MD全文，127JSON、1032元数据检查；15图形/二进制仅身份来源。19独立HCSN收据、8旧依赖补读，负例与病态条件保留。','repository_audit_20261227/main_dae7_to_1dc6_complete_v1'),
  'true_four_modality_control_hamiltonian_and_allocation':('actual_A_R_closed_B_failed_on_target_path_contract_repair_in_progress','A成功1102named/2368logical/192硬输出；R完整34+99及自身27成员通过。10目标155221B逐字相同，实际IO11/11/11及丢失第一write回执保留。B实际1a2b70297f3-d253-3ccb1 failed complete174/311；descriptor2/完整payload0/decode0、targets7+baseline1attempt，全记录work0，未训练。根因targets与private/targets拼接矛盾；保留失败并显式新来源恢复。','four_modal_training_20261227/training_B_failed_v2r1'),
  'continuous_time_ndu_profile':('radial_continuous_invariance_and_finite_axis_defect_proved','连续radial正交换基不变；有限2m轴stencil一般不变性为假。两反例、C4一步O(h²)、条件全局O(h)、18精确有理检查；componentwise不同连续偏好，费用/IEEE/边界条件保留。','proofs_20261227/radial_noise_basis_v1'),
  'hia_backend_scope':('coherent_integer_HIA_discovery_multinoise_native_sources_installed_compile_pending','同版完整HIA发现，无F64/tensor/tanh primitive；指令catalog与manifest catalog不同身份域。native15源peer+实际安装1a2b6f2dead-d253-3ca6a/28成员；资格13文件peer+实际安装1a2b6ffd4cf-d253-3cc2f/22成员/156检查。compile与数值资格未执行。','multinoise_native_20261227/qualification_install_actual_v1')}
 for row in ledger['items']:
  if row['id'] in changes:
   status,msg,path=changes[row['id']];row['status']=status;row['observed']+='\nStage468: '+msg
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[BASE+path]))
 ledger['current_source_and_agent_observations']={'four_modal':'A/R closed; initial B actual path-contract failure preserved; explicit source lineage repair in progress','native':'both source trees/peers/actual source installation complete; compile and numeric qualification pending','main':'241 fixed changes covered;15 binary/figures identity only','HIA':'coherent integer ABI; full floating graph open','cloud':'saved discovery and new formal dedicated FREE T4 allocation investigation tracked separately; readiness is not encoder qualification','private_target_bodies_published':False,'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger));h.own(BASE+'PROGRESS_468_ZH.md',(B/'PROGRESS_468_ZH.md').read_bytes())
 finalize(468,prior,P,now)
if __name__=='__main__':main()
