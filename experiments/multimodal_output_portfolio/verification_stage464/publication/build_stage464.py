"""Publish actual independent T verification, continuous proof and four-modal core."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize

B=Path(__file__).resolve().parent;S=B/'root_stage464'
BASE='experiments/multimodal_output_portfolio/'
P={
 'reader_actual':BASE+'text_block_generation_20261227/independent_projected_actual_v1',
 'reader_preparation':BASE+'text_block_generation_20261227/independent_reader_materializer_v1',
 'reader_preparation_actual':BASE+'text_block_generation_20261227/independent_reader_materialization_actual_v1',
 'reader_peer':BASE+'text_block_generation_20261227/independent_reader_summary_peer_v1',
 'scaling_peer':BASE+'proofs_20261227/C0_time_scaling_peer_v1',
 'bsde':BASE+'proofs_20261227/continuous_bsde_verification_v1',
 'bsde_peer':BASE+'proofs_20261227/continuous_bsde_root_peer_v1',
 'information':BASE+'proofs_20261227/encoder_information_and_adaptive_value_v1',
 'information_peer':BASE+'proofs_20261227/encoder_information_peer_v1',
 'modal_core':BASE+'four_modal_training_20261227/actuator_core_v1',
 'modal_peer':BASE+'four_modal_training_20261227/actuator_core_peer_v1',
 'launch':BASE+'runtime_worker_20261227/saved_launch_channel_review_v1',
 'disk':BASE+'verification_stage464/local_staging_cleanup',
 'verification':BASE+'verification_stage464/publication'}

def load(path):return json.loads(Path(path).read_bytes())
def pinrow(row):
    raw=Path(row['path']).read_bytes()
    assert len(raw)==row['bytes'] and h.pin(raw)['sha256']==row['sha256']
def ready(name):
    root=B/name
    for row in load(root/'READY.json').values():
        if isinstance(row,dict) and {'path','bytes','sha256'}<=set(row):pinrow(row)
def main():
    assert not(S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=load(B/'root_stage463/PUBLICATION_STATE.json')
    assert prior['verified'] and prior['commit']=='957f82270a8b3f36075aad48a03cf6c797266ee8'
    r=B/'root_T_reader_actual_v1'
    assert load(r/'ROOT_ACTUAL_REVIEW.json')['passed']
    assert load(r/'TRANSPORT_ARCHIVE_VERIFICATION.json')['full_CRC_and_member_sha_verified']
    h.directory(P['reader_actual'],r,exclude=('readback',))
    r=B/'runtime_hia_t_v3r2_reader_preparation_v1'
    for row in load(r/'READY_HANDOFF.json').values():
        if isinstance(row,dict) and {'path','bytes','sha256'}<=set(row):pinrow(row)
    h.directory(P['reader_preparation'],r)
    r=B/'root_T_reader_preparation_actual_v1'
    assert load(r/'ACTUAL_MATERIALIZATION_REVIEW.json')['passed']
    h.directory(P['reader_preparation_actual'],r)
    for name,key in (
        ('repo_audit_T_v3r2_summary_abi_review_v1','reader_peer'),
        ('repo_audit_time_scaling_review_v1','scaling_peer'),
        ('repo_audit_state_information_review_v1','information_peer'),
        ('repo_audit_four_modal_actuator_review_v1','modal_peer')):
        ready(name);h.directory(P[key],B/name)
    r=B/'repo_audit_continuous_ndu_bsde_verification_v1'
    for row in load(r/'FILE_MANIFEST.json')['members']:pinrow(row)
    h.directory(P['bsde'],r)
    # Publish original review conclusions, not third-party long extracts or scan pages.
    h.add(P['bsde_peer']+'/ROOT_REVIEW_ZH.md',B/'root_ndu_bsde_peer_v1/ROOT_REVIEW_ZH.md')
    r=B/'root_ndu_state_information_v1'
    assert load(r/'RESULT.json')['passed'] and load(r/'COST_TIMING_RESULT.json')['passed']
    h.directory(P['information'],r)
    r=B/'ndu_four_modal_actuator_v1'
    for row in load(r/'MANIFEST.json')['members']:pinrow(row)
    assert load(r/'HANDOFF.json')['science']==0
    h.directory(P['modal_core'],r)
    r=B/'runtime_hia_launch_channel_review_v1';handoff=load(r/'HANDOFF.v2.json')
    for key in ('archive','readme','report'):pinrow(handoff[key])
    h.directory(P['launch'],r)
    h.directory(P['disk'],B/'root_disk_recovery_464')
    h.add(P['verification']+'/build_stage464.py',B/'build_stage464.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=load(S/'TIME.json')['recorded_at_utc']
    ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(schema='hepta.output-portfolio.research-blockers.v46',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],
        all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
        scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    changes={
      'strong_static_training_comparison':('independent_actual_consumer_confirms_projected_Direct_shared_static_tie',
        'Independent normal1a2b6868e2a-d253-3ba06 passed10128checks;root10185checks. AllsixF64objectives andcompleteJSON matchtypedgraphs;Direct/static samewords, dynamiclower. Limitedto2exposeddevelopmentinputs.','reader_actual'),
      'actual_hard_text_quality_bottleneck':('projected_memory_T_actual_and_complete_independent_reader_closed_for_declared_N2',
        'Actualindependentconsumer81.106s/RSS428896KiB,complete262/0streams,119/32originalarchivemembersrechecked,3063captures/3065frames/96payloads/fullprojectedwordsandmargins. Audit90members20175127BpreservedandcurrentSHAverified;rootfullCHECKS973747Btransportchecked. No new science/target reads;priorfailure/unknownhistorypreserved.','reader_actual'),
      'continuous_time_ndu_profile':('conditional_continuous_BSDE_wellposedness_and_classical_HJB_verification_proved_and_peer_reviewed',
        'BoundedcubicdissipativeBSDE:explicittruncatedcontraction,comparison,|Y|<=M+L(T-s),untruncateduniqueSinf/H2andBMO. ClassicalHJBupperboundandadmissibleargmaxequalityproved;measurableselectoraloneinsufficient. Rootfullpeerandprimarytheoremcheckscomplete. Continuousoptimalityremainsconditionalonclassicalsolution/feedback;nohardcodec/viscosity/stopping/fullF64claim.','bsde'),
      'ndu_control_sufficient_quotient':('finite_encoder_sufficiency_information_value_and_policy_pasting_conditions_derived',
        'Finiteencoderconditional-lawcriterionandbinarycounterexample;monotonefiniteDPunderfullstate-admissiblepasting. Continuousstaticallocationversuspaidobservationexactwitness. PeerrequiredcostplacementandrestrictedNNpolicyclassclarifications;bothadded. Naturalrepresentationsufficiencyremainsopen.','information'),
      'true_four_modality_control_hamiltonian_and_allocation':('frozen_eleven_core_modules_independently_reviewed_actual_three_phase_wrapper_in_progress',
        '11new+20inheritedsourceASTonly;16255newwords845542total. OneN2endpoint1491calls48bundles192payloads8LINEARIZE256ticksderivedandpeerchecked. Threephasefixedtraining/Direct/typedretentionandord2/3metadatawrapperinprogress;noactualnewmodalrunorfullVJPclaim.','modal_core')}
    for row in ledger['items']:
        if row['id'] in changes:
            status,message,key=changes[row['id']];row['status']=status;row['observed']+='\nStage464: '+message
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
      'T_independent_actual':'10128consumerchecks/10185rootchecks passed;staticDirecttie anddynamicnegative retained',
      'continuous_theory':'boundedBSDEandclassicalverification conditionalproofcomplete;rootpeer accepted declared scope',
      'four_modal_source':'11core frozen andpeerreviewed;training/Direct/typedwrapper implementing,not scientific execution',
      'target_timing':'initial192pre-first-release;trainedshared192+Direct128post-target development;notall512blind',
      'new_development':'fixedmetadataordinal2/3;P17/P37 remain reserved',
      'local_disk':'544verifiedidenticalpublishedstagingcopies removed44903420B;canonicalsourceandevidenceretained',
      'cloud_actual':'last completed Colab ACCOUNT_OR_REQUEST_BUSY andKaggle HTTP_ERROR,0ready/allocations',
      'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_464_ZH.md',(B/'PROGRESS_464_ZH.md').read_bytes())
    finalize(464,prior,P,now)

if __name__=='__main__':main()
