"""Freeze integrated executable T source and complete independent runtime review."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize

B=Path(__file__).resolve().parent;S=B/'root_stage462';BASE='experiments/multimodal_output_portfolio/'
P={'t_source':BASE+'text_block_generation_20261227/producer_memory_projected_v3r2',
   't_pure':BASE+'text_block_generation_20261227/memory_pure5_actual_v1',
   't_root':BASE+'text_block_generation_20261227/memory_projected_root_admission_v1',
   'runtime_typed':BASE+'runtime_worker_20261227/typed_native_complete_review_v2',
   'runtime_root':BASE+'runtime_worker_20261227/typed_native_root_review_v1',
   'stopping_peer':BASE+'proofs_20261227/T_one_level_stopping_independent_v1',
   'portfolio_models':BASE+'research_formulation_20261227/portfolio_generator_models_v1',
   'compute':BASE+'runtime_worker_20261227/compute_capability_observation_v1',
   'cloud_bridge':BASE+'runtime_worker_20261227/cloud_bridge_discovery_v1',
   'verification':BASE+'verification_stage462'}

def load(p):return json.loads(Path(p).read_bytes())
def add_ref(path,origin):
    raw=Path(origin).read_bytes()
    if path in h.mapping:raise ValueError('Duplicate path '+path)
    binary=Path(origin).suffix in ('.zip','.gz','.bin','.zlib','.f64le','.f32','.raw','.npy')
    if not binary:raw.decode('utf-8')
    h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64'if binary else'utf-8'}

def main():
    S.mkdir(exist_ok=True);assert not(S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=load(B/'root_stage461/PUBLICATION_STATE.json')
    assert prior['verified'] and prior['commit']=='ebb97d930c005b252c7def2e144696c0b83870ec'
    for n in ('PURE_AND_PEER_RESULT.json','INTEGRATED_SOURCE_RESULT.json'):
        assert load(B/'root_T_v3r2_admission_v1'/n)['passed']
    assert load(B/'root_runtime_typed_v2_review_v1/RESULT.json')['passed']
    source=B/'runtime_hia_text_block_producer_v3r2'
    assert load(B/'root_T_v3r2_admission_v1/PREPARATION_RESULT.json')['passed']
    assert load(source/'STATIC_READY_HANDOFF.json')['static_preparation_passed']
    h.directory(P['t_source'],source)
    r=B/'runtime_hia_t_memory_pure5_v1'
    mf=load(r/'MANIFEST.json')['files']
    for n,pin in mf.items():
        assert h.pin((r/n).read_bytes())['sha256']==pin['sha256'];h.add(P['t_pure']+'/'+n,r/n)
    for n in ('MANIFEST.json','ACTUAL_HANDOFF.json','COMPLETE_PURE5_ACTUAL.zip'):h.add(P['t_pure']+'/'+n,r/n)
    h.directory(P['t_root'],B/'root_T_v3r2_admission_v1')
    r=B/'repo_audit_runtime_v3_typed_delivery_v2'
    assert load(r/'READY.json')['audit_passed']
    for row in load(r/'PUBLICATION_INDEX.json')['files']:
        assert h.pin(Path(row['path']).read_bytes())['sha256']==row['sha256'];h.add(P['runtime_typed']+'/'+row['name'],row['path'])
    for n in ('PUBLICATION_INDEX.json','READY.json'):h.add(P['runtime_typed']+'/'+n,r/n)
    h.directory(P['runtime_typed']+'/backup_controls',r/'backup_controls')
    h.directory(P['runtime_root'],B/'root_runtime_typed_v2_review_v1')
    h.directory(P['stopping_peer'],B/'ndu_T_stopping_independent_review_v1')
    assert load(B/'root_portfolio_generator_models_v1/RESULT.json')['passed']
    h.directory(P['portfolio_models'],B/'root_portfolio_generator_models_v1')
    h.directory(P['compute'],B/'root_compute_refresh_461')
    r=B/'repo_audit_cloud_bridge_discovery_v1'
    for row in load(r/'PUBLICATION_INDEX.json')['files']:
        assert h.pin(Path(row['path']).read_bytes())['sha256']==row['sha256'];h.add(P['cloud_bridge']+'/'+row['name'],row['path'])
    for n in ('PUBLICATION_INDEX.json','READY.json'):h.add(P['cloud_bridge']+'/'+n,r/n)
    h.add(P['verification']+'/build_stage462.py',B/'build_stage462.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=load(S/'TIME.json')['recorded_at_utc']
    ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(schema='hepta.output-portfolio.research-blockers.v44',recorded_at_utc=now,research_head=prior['commit'],
        source_observation_commit=prior['commit'],all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
        scheduled_continuation_tasks_created=0,previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    changes={
      'ordinary_product_integration_and_ci':('V3_actual_full_typed_native_review_closed_for_declared_workload',
        'ReadonlyV2 actual1a2b64c2132-d253-3b20e succeeded0 complete268/0;9167checks,1111graphs/1433frames/610calls/682arrays/22gradients/20L20V. Root2303checks verifies145files+25/30ZIP,1574exact localerrors andindependent420rawwire formulas. OriginalreadonlyV1failedABIbindingpreserved. No fullIEEE/codecgradient/performanceclaim.','runtime_typed'),
      'actual_hard_text_quality_bottleneck':('integrated_memory_and_strict_projection_source_qualified_complete_actual_T_pending',
        'Pure5 originalnormal1a2b64c1f21-d253-3b20b succeeded0 durable182/0,59observations29/12/17,independent367+root257checks. Integrated69members/157rootchecks,same4memorysources+2provedprojectionmodules,original2GiB/180sbudgets/counters/cohort unchanged. NewactualhardTquality pending.','t_root'),
      'risk_advantage_critic':('fixed_one_level_stopping_independently_reviewed_visible_critic_implementation_open',
        'Independent122exactwordchecks acceptfixeddepth1 normalized-realbound;oldactorfloor/rawlogmass distinct. ExplicitpreentryStopandvisiblecriticunderconstruction;oldtargetoracle notdeploymentpolicy.','stopping_peer'),
      'true_four_modality_control_hamiltonian_and_allocation':('relaxed_and_simultaneous_generation_models_distinguished_discrete_actuator_implementation_open',
        'Derived covariance mixing and HJB for two explicit models. Under stated quadratic risk/linear reward, relaxed Hamiltonian islinear withvertexoptimum;simultaneouscommonBrownianloadings yieldquadraticKKT conditionalonconcavity. Exactopposite-noise counterexample andtwochannel globalnegative-square identity checked. CurrentnativeC0 notsilentlyreplaced;noHeptacontinuousconvergenceorqualityclaim.','portfolio_models')}
    for row in ledger['items']:
        if row['id']in changes:
            status,msg,key=changes[row['id']];row['status']=status;row['observed']+='\nStage462: '+msg
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={'T_v3r2':'69-source complete rootreview;publish before one actualsamebudgetrun',
      'runtime_typed':'actualcompleteindependentreview+root localarithmeticpassed',
      'next_methodology':'actualselectivemodalityactuators/visiblecritic/preentryStop',
      'cloud_preference':'Colab/Kaggle first;fresh configuredcapability observation retained;bridge check separate',
      'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_462_ZH.md',(B/'PROGRESS_462_ZH.md').read_bytes())
    finalize(462,prior,P,now)

if __name__=='__main__':main()
