"""Publish actual finite experiments and the corrected four-modal source closure."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize

B=Path(__file__).resolve().parent
S=B/'root_stage467'
BASE='experiments/multimodal_output_portfolio/'
P={
 'pure':BASE+'four_modal_training_20261227/segmented_pure8_actual_v1',
 'numeric':BASE+'proofs_20261227/multinoise_numeric_actual_v2',
 'readback':BASE+'verification_stage467/independent_saved_artifact_readback',
 'old_wrapper':BASE+'four_modal_training_20261227/generation_training_held_v2',
 'old_peer':BASE+'four_modal_training_20261227/generation_training_held_peer_v1',
 'wrapper':BASE+'four_modal_training_20261227/generation_training_source_v2r1',
 'peer':BASE+'four_modal_training_20261227/generation_training_peer_v2r1',
 'admission':BASE+'four_modal_training_20261227/generation_training_root_admission_v2r1',
 'vjp':BASE+'proofs_20261227/multinoise_c0_vjp_v1',
 'vjp_root':BASE+'proofs_20261227/multinoise_c0_vjp_root_review_v1',
 'main_delta':BASE+'repository_audit_20261227/main_dae7_to_1dc6_v1',
 'verification':BASE+'verification_stage467/publication',
}
def load(p):return json.loads(Path(p).read_bytes())
def add(path,origin):
    if Path(origin).suffix=='.png':
        raw=Path(origin).read_bytes()
        assert path not in h.mapping
        h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64'}
    else:add_ref(path,origin)
def wrapper(key,dirname):
    root=B/dirname
    for sub in ('source','execution','templates'):h.directory(P[key]+'/'+sub,root/sub)
    names=['SOURCE_PACKET.json','SOURCE_HANDOFF.json','STATIC_REPORT.json','IMPLEMENTATION_CONTRACT_ZH.md',
           'RETENTION_SOURCE_INHERITANCE.json','INHERITED_SOURCE_COLLECTION.json']
    if key=='wrapper':names+=['REVISION_IDENTITY.json','MINIMAL_V2_TO_V2R1.patch']
    for n in names:h.add(P[key]+'/'+n,root/n)
    # Active source-only materialization receipts are published separately when complete.
def main():
    S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists(),'Resume immutable publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add
    prior=load(B/'root_stage466/PUBLICATION_STATE.json')
    assert prior['verified'] and prior['commit']=='912a26703d59c2d316139bd40463d6d915530591'
    for root,name in [('root_mm4_pure8_actual_v1','ROOT_ACTUAL_REVIEW.json'),
                      ('root_ndu_multinoise_numeric_actual_v2','ROOT_ACTUAL_REVIEW.json'),
                      ('root_actual_readback466_v1','ROOT_CLOSED_REVIEW.json'),
                      ('root_modal4_v2r1_admission_v1','ROOT_SOURCE_REVIEW.json'),
                      ('root_multinoise_vjp_review_v1','ROOT_REVIEW.json')]:assert load(B/root/name)['passed']
    assert load(B/'repo_audit_modal4_wrapper_peer_v2r1/REVIEW.json')['status']=='SOURCE_DELTA_PASS'
    roots={'pure':'root_mm4_pure8_actual_v1','numeric':'root_ndu_multinoise_numeric_actual_v2',
           'readback':'root_actual_readback466_v1','old_peer':'repo_audit_modal4_wrapper_peer_v1',
           'peer':'repo_audit_modal4_wrapper_peer_v2r1','admission':'root_modal4_v2r1_admission_v1',
           'vjp':'runtime_hia_multinoise_c0_vjp_v1','vjp_root':'root_multinoise_vjp_review_v1',
           'main_delta':'repo_audit_main_delta_dae7_1dc6_v1'}
    for key,root in roots.items():h.directory(P[key],B/root)
    wrapper('old_wrapper','ndu_four_modal_actuator_v2_runner')
    wrapper('wrapper','ndu_four_modal_actuator_v2r1_runner')
    for name in ('build_stage467.py','review_actual466.py','validate_actual_pure_numeric466.py','plot_actual_multinoise466.py','publication_finalize.py'):
        h.add(P['verification']+'/'+name,B/name)
    now=load(S/'TIME.json')['recorded_at_utc']
    ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(schema='hepta.output-portfolio.research-blockers.v49',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
        twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    changes={
      'continuous_time_ndu_profile':('first_fixed_multinoise_numeric_complete_and_independently_read_back',
        '首次固定m2制造解normal1a2b6c75b61-d253-3c517成功，8global/10local/2outside，6门通过，6.59745s。独立1a2b6ccbf7a-d253-3c5dd全读349120个F64并重算误差逐字相同。两风险各有forcing，联合空间/时间细化；普通F64诊断不当作实数界，非模型质量证明。完整固定h VJP已推导，native新实现未运行。','numeric'),
      'true_four_modality_control_hamiltonian_and_allocation':('pure8_actual_closed_corrected_A_R_B_source_ready_first_science_pending',
        'pure8 normal1a2b6c7483f-d253-3c515成功，8组40检查/27类/250003节点；独立回读外174内137成员+99原返回。原V2两个ABI错误HOLD保留；V2R1独立455检查PASS，84source/executor一致，75旧成员不变。3887/8353/512与费用资源不变，首次A/R/B科学尚未执行。','wrapper'),
      'repository_scope':('latest_main_1dc642a_all241_delta_identities_and20_selected_source_reviews_complete',
        'main dae7d4d→1dc642a共15线性提交、241变化(240加1改)，527tree身份核对；20head语义实读，剩余221仅身份，其全语义覆盖继续。54其他顶层身份不变，historical Colab记录与当前ready分开。','main_delta'),
      'hia_backend_scope':('integer_HIA_qualified_scalar_transport_and_multinoise_native_gap_explicit',
        '一般covariance库已有向量JVP/VJP，但当前可调用transport固定d1/twoatoms/h1且minus-plus；Python adapter仍做cubic/tanh。新2m direct-stencil VJP/ABI源提案明确plus-minus、fixedF64h、radial0、CFL及tie；完整native/HIA F64尚未闭合。保存catalog不一致不合成同版部署。','vjp')}
    for row in ledger['items']:
        if row['id'] in changes:
            status,msg,key=changes[row['id']];row['status']=status;row['observed']+='\nStage467: '+msg
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
      'actual_numeric':'One6.59745s fixedrun;8savedmatrices/349120F64words independentlyrecomputed, no rerun.',
      'actual_pure8':'8cases40checks;311archivemembers/99originalreturns fullyread;no model/target.',
      'four_modal':'V2HOLD preserved;V2R1 source/peerready,A/R/B not yet run;static materialization separate.',
      'theory':'Completefixedh implicitVJP/CFL/max tie reviewed;nativeimplementation next.',
      'main':'1dc642a observed;all241deltaidentities,20sourceheadreads;semanticremainderongoing.',
      'prior_T_quality':'sharedstatictiesDirect,dynamiclower onolddevelopmentrows.',
      'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_467_ZH.md',(B/'PROGRESS_467_ZH.md').read_bytes())
    finalize(467,prior,P,now)
if __name__=='__main__':main()
