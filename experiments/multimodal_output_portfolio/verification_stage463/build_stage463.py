"""Publish actual T recovery/equality, its independent reader, and theory."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize
B=Path(__file__).resolve().parent
S=B/'root_stage463'
BASE='experiments/multimodal_output_portfolio/'
P={'actual':BASE+'text_block_generation_20261227/actual_projected_memory_v3r2',
   'reader':BASE+'text_block_generation_20261227/independent_projected_reader_v1',
   'reader_root':BASE+'text_block_generation_20261227/independent_reader_root_admission_v1',
   'scaling':BASE+'proofs_20261227/C0_time_scaling_v1',
   'model_peer':BASE+'research_formulation_20261227/portfolio_generator_models_peer_v1',
   'cloud':BASE+'runtime_worker_20261227/current_cloud_readiness_v1',
   'main_delta':BASE+'repository_audit_20261227/main_dae7d4d_delta_v1',
   'main_scope':BASE+'repository_audit_20261227/main_dae7d4d_root_observation',
   'verification':BASE+'verification_stage463'}
def load(p): return json.loads(Path(p).read_bytes())
def indexed(name,key):
    root=B/name
    for row in load(root/'PUBLICATION_INDEX.json')['members']:
        raw=(root/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and h.pin(raw)['sha256']==row['sha256']
    h.directory(P[key],root)
def main():
    assert not (S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=load(B/'root_stage462/PUBLICATION_STATE.json')
    assert prior['verified'] and prior['commit']=='2896084b9a81c5549093a7fabc3e7ef2b407877f'
    r=B/'root_T_actual_v3r2'
    assert load(r/'RESULT_TRANSPORT_VERIFICATION.json')['passed']
    assert load(r/'RESULT_SAVED_WORDS_REVIEW.json')['passed']
    assert load(r/'TRANSPORT_ARCHIVE_VERIFICATION.json')['full_CRC_and_member_sha_verified']
    h.directory(P['actual'],r,exclude=('readback',))
    assert load(B/'root_T_reader_v3r2_admission_v1/RESULT.json')['passed']
    h.directory(P['reader'],B/'runtime_hia_t_v3r2_readonly_v1')
    h.directory(P['reader_root'],B/'root_T_reader_v3r2_admission_v1')
    assert load(B/'root_ndu_time_scaling_v1/RESULT.json')['passed']
    h.directory(P['scaling'],B/'root_ndu_time_scaling_v1')
    peer=B/'repo_audit_portfolio_generator_models_review_v1'
    for row in load(peer/'READY.json')['members']:
        raw=(peer/row['path']).read_bytes();assert len(raw)==row['bytes'] and h.pin(raw)['sha256']==row['sha256']
    for n in ('ALLOCATION_MODELS_ZH.md','exact_model_checks.py'):
        assert (peer/'reviewed_source'/n).read_bytes()==(B/'root_portfolio_generator_models_v1'/n).read_bytes()
    h.directory(P['model_peer'],peer)
    indexed('repo_audit_cloud_readiness_actual_v1','cloud')
    indexed('repo_audit_main_d48_to_dae_v1','main_delta')
    h.directory(P['main_scope'],B/'root_repository_scope_463')
    h.add(P['verification']+'/build_stage463.py',B/'build_stage463.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=load(S/'TIME.json')['recorded_at_utc']
    ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(schema='hepta.output-portfolio.research-blockers.v45',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],
        all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
        scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    changes={
      'repository_scope':('latest_main_dae7d4d_all74_delta_identities_and20_selected_source_reviews_complete',
        'Compared d48fa0c→dae7d4d:73added+1modified,75completeoriginals,24trees/21directories,all574763newbytes. All changed blobs identified;20selected members semantically reviewed. codex-rs/docs/experiments tree unchanged;not whole-repository semantic approval.','main_delta'),
      'strong_static_training_comparison':('actual_projected_Direct_ties_shared_static_on_two_development_inputs',
        'Actual successful same-budget T:shared andDirect static NDU0.9569392552150624,CE0.9569392552150623,identicalF64words andall4hardpayloads onboth roots. Bothstrictprojectedproposals supported/nozerofallback. Menu shared firstisfixedtieorder,notstrictadvantage. Independentcompleteconsumerpending.','actual'),
      'actual_hard_text_quality_bottleneck':('actual_memory_and_projection_success_full_independent_consumer_source_ready',
        'Confirmed normal1a2b66db5fe-d253-3b5a2 success0complete170/0,25.48swall,421204KiBRSSwithin original2GiB;1208calls3063captures3065frames96payloads;32/119memberarchivesclosed. Root completeRESULT41chunks and96payloadSHAs checked. OriginallaunchUNKNOWN→officialfuturefence remainsUNKNOWNhistory;one explicit same-output recovery successful. New26memberconsumer+root267sourcechecks awaitingactualreadonlyrun.','reader_root'),
      'continuous_time_ndu_profile':('sharp_fixed_law_monotonicity_and_explicit_h_scaled_classical_PDE_error_derived',
        'FixedtwoatomC0 globalrealmonotoniciff27pmin²dx²>=16A²;L<=1/(1+rho). Definedsqrt(h)innovationsandh-scaleddriver/runningfees;provedlocalconsistencyandconditionalO(h)vsboundedclassicalPDEsolution. BSDEverification,stoppingboundary,hardcodec,physicalgraphandIEEEremainseparate. Polynomialidentity+8savedlocations+9constantterminalmeshchecks actualpassed,0newmodelcalls.','scaling'),
      'true_four_modality_control_hamiltonian_and_allocation':('two_generator_models_peer_reviewed_real_four_actuator_core_under_review',
        'Independentstaticpeeracceptedtwoexplicitgenerators,HJBsigns,KKTandtwochannelidentity. Simplexfloorsrequire nonnegativeentriesandtotal<=1. New11coremodalmodulesunderpeer;actualtrainingandjointvalidationpending,notclaimedcontinuousMertonimplementation.','model_peer')}
    for row in ledger['items']:
        if row['id'] in changes:
            status,message,key=changes[row['id']];row['status']=status;row['observed']+='\nStage463: '+message
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
        'actual_T':'same original budget actual success;Direct/shared static exact saved-word/payload tie;dynamic lower',
        'independent_T_consumer':'26member frozen source;267root source checks;not yet executed',
        'four_modal_training':'11core source frozen for peer;bounded trainer/retention/outer admission still in progress',
        'prospective_evaluation':'P17_01/P37_101 reserved;not repurposed as training',
        'cloud_actual':'qiqian Colab ACCOUNT_OR_REQUEST_BUSY;Kaggle HTTP_ERROR;normal evaluate complete,0ready,0training/allocation',
        'latest_main_observed':'dae7d4d28e332fc0e6d1569a2b64e87ef4c3e958',
        'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_463_ZH.md',(B/'PROGRESS_463_ZH.md').read_bytes())
    finalize(463,prior,P,now)
if __name__=='__main__':main()
