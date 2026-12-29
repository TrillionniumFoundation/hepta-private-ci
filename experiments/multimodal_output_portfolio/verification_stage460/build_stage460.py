"""Publish complete T recovery, exact stopping proof, and honest future cohort scope."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize

B=Path(__file__).resolve().parent
S=B/'root_stage460'
BASE='experiments/multimodal_output_portfolio/'
P={'T':BASE+'text_block_generation_20261227/complete_saved_T_v2',
   'T_root':BASE+'text_block_generation_20261227/complete_saved_T_v2_root_review',
   'stopping':BASE+'proofs_20261227/T_one_level_stopping_v1',
   'metadata':BASE+'prospective_evaluation_20261227/identity_inventory_v1',
   'prospective':BASE+'prospective_evaluation_20261227/two_participant_proposal_v2',
   'metadata_root':BASE+'prospective_evaluation_20261227/root_scope_v1',
   'mass_scope':BASE+'prospective_evaluation_20261227/probability_scope_v1',
   'verification':BASE+'verification_stage460'}

def add_ref(path,origin):
    raw=Path(origin).read_bytes()
    if path in h.mapping:raise ValueError('Duplicate publication path '+path)
    binary=Path(origin).suffix in ('.zip','.gz','.bin','.zlib','.f64le','.f32','.raw','.npy')
    if not binary:raw.decode('utf-8')
    h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64' if binary else 'utf-8'}

def main():
    S.mkdir(exist_ok=True)
    assert not (S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=json.loads((B/'root_stage459/PUBLICATION_STATE.json').read_bytes())
    assert prior['verified'] and prior['commit']=='ebdcdf2e13cf72f30a7a6a8f420e9b7b2a7ec65b'
    r=B/'repo_audit_text_block_actual_readonly_v2'
    assert json.loads((B/'root_T_readonly_review_v1/RESULT.json').read_bytes())['passed']
    index=json.loads((r/'PUBLICATION_INDEX.json').read_bytes())
    for row in index['files']:
        assert h.pin(Path(row['path']).read_bytes())['sha256']==row['sha256']
        h.add(P['T']+'/'+row['name'],row['path'])
    for name in ('PUBLICATION_INDEX.json','FINAL_HANDOFF.json','READY.json'):
        if P['T']+'/'+name not in h.mapping:h.add(P['T']+'/'+name,r/name)
    h.directory(P['T_root'],B/'root_T_readonly_review_v1')
    assert json.loads((B/'root_T_stopping_bound_v1/RESULT.json').read_bytes())['passed']
    h.directory(P['stopping'],B/'root_T_stopping_bound_v1')
    assert json.loads((B/'root_metadata_scope_review_v1/RESULT.json').read_bytes())['passed']
    h.directory(P['metadata'],B/'ndu_withheld_metadata_audit_v1')
    h.directory(P['prospective'],B/'ndu_text_block_prospective_evaluation_v2')
    h.directory(P['metadata_root'],B/'root_metadata_scope_review_v1')
    h.add(P['mass_scope']+'/PROBABILITY_NORMALIZATION_ADDENDUM_ZH.md',B/'ndu_text_block_withheld_design_v1/PROBABILITY_NORMALIZATION_ADDENDUM_ZH.md')
    h.add(P['verification']+'/build_stage460.py',B/'build_stage460.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
    ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
    ledger.update(schema='hepta.output-portfolio.research-blockers.v42',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],
        all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
        scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    updates={
      'actual_hard_text_quality_bottleneck':('T_v2_complete_saved_returns_recovered_strict_Direct_box_repair_and_producer_memory_fix_pending',
        'Independent readonly1a2b6285272 success0,10166 checks all3063 graphs/1208 calls/96 payloads/6modes. Root4396 checks all141local files/full69zip+durable logs andCE exact same floats. OriginalscienceFAILED/2MemoryErrors remain. Direct2out-of-boxwords only; notproofDirectinferior. New projection/in-memoryreader qualification pending.','T'),
      'strong_static_training_comparison':('T_static_improvement_observed_fair_Direct_not_yet_completed',
        'On developmentP25/P30 sharedTstaticNDU .9569392552 vsbase .7061913628 andsharedTdynamic .8772577979. OriginalDirectzero fallback is not optimizedcomparison. Full3720shared margins andactualpayloads recovered; no unseenclaim.','T'),
      'risk_advantage_critic':('exact_one_level_T_stopping_solution_closed_deployable_visible_critic_still_open',
        'Forzero/sharedT two roots two continuation actions, exactrational y<=max(0,mean/(1+rho)) proves8strictEmitmargins>=.064025627149. Normalizedsimplex+monotonecontext yields pureEmit finite optimum. This is developmentoracle fromsavedquality, not visible deployedcritic; staticavoids1/2000rootunit.','stopping'),
      'true_four_modality_control_hamiltonian_and_allocation':('T_continuation_is_dominated_on_fixed_development_tree_useful_action_learning_open',
        'All savedcontinuationgrossquality belowroot byatleast1.187833246e-5. Improvingrouteralone cannot createincrementalquality; generator/statelaw/controltraining needed. Exactstoppingproof freezes currentone-level actionset anddoesnotprove allhorizons orfoundationmodel.','stopping'),
      'unseen_quality_and_foundation_scale':('v1_four_group_inventory_unsatisfiable_v2_forward_evaluation_scope_independently_reviewed',
        'Independentthree-tablejoin700/700/3375,32exposedparticipants,7remainingvideos2groupsP17/P37. v1notfulfilled. V2trainP25/P30,wholeP17/P37testembargo,lexicaltwoIDs. HistoricannotationCSVopened/pretrainingunknown. Rootauthorizes truthfulprospectivepreparation, not impossibleglobalnever-label-readclaim. Checkpoints/newproducer/testrunnerpending.','metadata_root')}
    for row in ledger['items']:
        if row['id'] in updates:
            status,observed,key=updates[row['id']]
            row['status']=status;row['observed']+='\nStage460: '+observed
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
        'T_recovery':'complete originals preserved and root reviewed; original scientific failure remains',
        'exact_stopping':'8 fixed C0 positions strictly prefer Emit; fullvalue oracle not deployedcritic',
        'Direct':'two tiny strictbox failures; deterministic projection proof and samecapacityactualpending',
        'memory':'immutablecache/source-only revision prepared; pure qualification and actual success pending',
        'prospective':'old fourgroup contract impossible; honest V2 scope accepted for preparation',
        'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_460_ZH.md',(B/'PROGRESS_460_ZH.md').read_bytes())
    finalize(460,prior,P,now)

if __name__=='__main__':main()
