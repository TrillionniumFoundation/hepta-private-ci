"""Freeze actual public input transport and conditional control derivations."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize

B=Path(__file__).resolve().parent; S=B/'root_stage465'
BASE='experiments/multimodal_output_portfolio/'
P={
 'metadata':BASE+'four_modal_training_20261227/development_input_metadata_v1',
 'public_actual':BASE+'four_modal_training_20261227/public_inputs_actual_v1',
 'grid':BASE+'proofs_20261227/fixed_theta_control_grid_v1',
 'grid_second':BASE+'proofs_20261227/control_grid_second_check_v1',
 'grid_root':BASE+'proofs_20261227/control_grid_root_peer_v1',
 'multinoise':BASE+'proofs_20261227/multinoise_cubature_v1',
 'publication_recovery':BASE+'verification_stage465/preceding_publication_recovery',
 'verification':BASE+'verification_stage465/publication'}

def load(p):return json.loads(Path(p).read_bytes())
def verify(root,rows):
    for r in rows:
        p=Path(r['path']) if 'path' in r and Path(r['path']).is_absolute() else root/r.get('name',r.get('path',''))
        b=p.read_bytes(); assert len(b)==r['bytes'] and h.pin(b)['sha256']==r['sha256'],str(p)

def main():
    assert not(S/'PUBLICATION_STATE.json').exists(),'Resume immutable publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=load(B/'root_stage464/PUBLICATION_STATE.json')
    assert prior['verified'] and prior['commit']=='c65ca0b28afbef9f0705c974189646ca1421cc66'
    r=B/'repo_audit_modal4_development_inputs_v1';verify(r,load(r/'FILE_MANIFEST.json')['members']);h.directory(P['metadata'],r)
    r=B/'root_mm4_public_inputs_actual_v1';v=load(r/'ROOT_ACTUAL_REVIEW.json');assert v['passed'] and v['checks']==243 and v['private_descriptor_reads']==v['private_target_payload_reads']==0;h.directory(P['public_actual'],r)
    r=B/'repo_audit_global_control_grid_error_v1';verify(r,load(r/'FILE_MANIFEST.json')['members']);h.directory(P['grid'],r)
    h.directory(P['grid_second'],B/'repo_audit_control_grid_second_check_v1')
    h.directory(P['grid_root'],B/'root_ndu_control_grid_peer_v1')
    r=B/'root_ndu_multinoise_v1';verify(r,load(r/'HANDOFF.json')['files']);assert load(r/'EXACT_CHECKS_RESULT.json')['checks']==484;h.directory(P['multinoise'],r)
    h.add(P['publication_recovery']+'/STATE_RECOVERY_AFTER_ENOSPC.json',B/'root_stage464/STATE_RECOVERY_AFTER_ENOSPC.json')
    h.add(P['verification']+'/build_stage465.py',B/'build_stage465.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=load(S/'TIME.json')['recorded_at_utc']
    ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(schema='hepta.output-portfolio.research-blockers.v47',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
        twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    changes={
      'continuous_time_ndu_profile':('conditional_global_control_grid_error_proved_multinoise_scheme_derived',
        'Fixed-theta classical grid/control proofs give L_H*delta discounted gap and true admissible policy (L_H*delta+2eta+epsilon) gap under uniform estimates; two versions root reviewed. New2m-stencil fullinnovationcov hI, sharp globalnu2mh<=27/16, stability andconditionalO(h) with484Fractionchecks; independentmultinoisepeer pending. No generalclassicalexistence or IEEEclaim.','grid'),
      'true_four_modality_control_hamiltonian_and_allocation':('fixed_public_inputs_actually_restored_two_process_training_wrapper_in_progress',
        'Fixedordinal2/3 P18_08/P31_06 public16files144846B source/destinationequal,root243checks. Directorynormal1a2b6a03dc7-d253-3bf27success;7readonlySSHrefusalsretainedandboundedretry2passed. Private0/model0. Ainitial192sealedandtypedreadback beforeoperator2descriptor8targetrelease; Btrained192+Direct128post-targetdevelopment. Sourcewrapperandsegmentedretentionqualificationpending.','public_actual')}
    for row in ledger['items']:
        if row['id'] in changes:
            status,msg,key=changes[row['id']];row['status']=status;row['observed']+='\nStage465: '+msg
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
      'public_input_actual':'16files144846B/243rootchecks;0private/model/encoder;exactfixeddevelopmentrows',
      'four_modal_wrapper':'two independent normal phases A1102calls and B2785calls,3887total planned; noactualscience',
      'target_timing':'Ainitial192complete seal/readback before rootcontrolled2+8release; subsequent320developmentoutputs',
      'continuous_control':'conditionalLdelta+2eta+epsilon discounted policygap fullproof reviewed; globaltrainingoptimality notclaimed',
      'multinoise':'2mfullinnovationcov/sharpmonotonicCFL/conditionaltimeerror;newproof independentpeerpending',
      'T_prior_result':'independentreadbackclosed;sharedstaticDirecttie,dynamiclower retained',
      'cloud_actual':'lastcompletedColabbusy/KaggleHTTP_ERROR;0readyorallocations',
      'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_465_ZH.md',(B/'PROGRESS_465_ZH.md').read_bytes())
    finalize(465,prior,P,now)

if __name__=='__main__':main()
