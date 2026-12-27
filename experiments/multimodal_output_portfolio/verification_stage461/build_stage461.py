"""Publish strict Direct projection proof and the complete latest-main delta."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize

B=Path(__file__).resolve().parent;S=B/'root_stage461';BASE='experiments/multimodal_output_portfolio/'
P={'projection':BASE+'text_block_generation_20261227/direct_box_projection_v1',
   'root_projection':BASE+'text_block_generation_20261227/direct_box_projection_root_review_v1',
   'main_delta':BASE+'repository_audit_20261227/main_d48fa0c_delta_v1',
   'verification':BASE+'verification_stage461'}

def add_ref(path,origin):
    raw=Path(origin).read_bytes()
    if path in h.mapping:raise ValueError('Duplicate path '+path)
    binary=Path(origin).suffix in ('.zip','.gz','.bin','.zlib','.f64le','.f32','.raw','.npy')
    if not binary:raw.decode('utf-8')
    h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64' if binary else 'utf-8'}

def main():
    S.mkdir(exist_ok=True);assert not(S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=json.loads((B/'root_stage460/PUBLICATION_STATE.json').read_bytes())
    assert prior['verified'] and prior['commit']=='7fc1a955b6db0bcaa61d4c690c3c1303df98d7d3'
    r=B/'ndu_text_block_box_projection_v1'
    hand=json.loads((r/'HANDOFF.json').read_bytes())
    assert hand['all744_positive'] and hand['changed_words']==2
    assert json.loads((B/'root_T_projection_review_v1/RESULT.json').read_bytes())['passed']
    assert json.loads((B/'root_T_projection_review_v1/COMPLETE_PACKAGE_REVIEW.json').read_bytes())['passed']
    mf=json.loads((r/'PACKAGE_MANIFEST.json').read_bytes())['files']
    for name,pin in mf.items():
        assert h.pin((r/name).read_bytes())['sha256']==pin['sha256'];h.add(P['projection']+'/'+name,r/name)
    for name in ('PACKAGE_MANIFEST.json','HANDOFF.json','BOX_PROJECTION_PACKAGE_V1.zip'):
        h.add(P['projection']+'/'+name,r/name)
    h.directory(P['root_projection'],B/'root_T_projection_review_v1')
    r=B/'root_latest_main_delta_460'
    inventory=json.loads((r/'INVENTORY_SUMMARY.json').read_bytes())
    assert inventory['commit']=='d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa'and inventory['all_added_or_modified_blobs_read_and_verified']==92
    assert json.loads((r/'PUBLIC_ARITHMETIC_REVIEW.json').read_bytes())['passed']
    h.directory(P['main_delta'],r)
    h.add(P['verification']+'/build_stage461.py',B/'build_stage461.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
    ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
    ledger.update(schema='hepta.output-portfolio.research-blockers.v43',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
        twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    changes={
        'repository_scope':('latest_main_d48fa0c_complete_inventory_and_all_92_delta_blobs_verified',
            'Main+1commit89added3modified0deleted;all92new/changedblobs and352prefixblobschecked;all2886Gitdirectoryidentitiesrecomputed,20938blobs/2885subtrees. Public216groups864bounds0strictpass;softDirectglobalgap<5.52e-16despite17reportedprotectedactionschange. Notfullsemanticreading20kfiles.','main_delta'),
        'actual_hard_text_quality_bottleneck':('strict_Direct_projection_744_exact_margins_closed_integrated_actual_generation_pending',
            'Readonlynormal1a2b644e5d9 success548/0;2parameterwords clip4,sharedunchanged. All744exactpositive,min876962392142609/2^53;556unchanged,maxchange~5.41238e-13. Rootindependent1527checks+full54zip. Proposedownerusesprojected_x,rawgamma/return preserved. Newhardpayload/NDUstillpending.','projection'),
        'strong_static_training_comparison':('fair_Direct_saved_word_feasibility_repaired_actual_comparison_pending',
            'OriginalDirectzero isnot baselinecapability. Newstrictboxcandidate provablyhaspositiveall744marginswithoutlooseningconstraint;must completeactualsameinputs/encoder/T/codec/netcostcomparisonbeforepositivequalityclaim.','root_projection')}
    for row in ledger['items']:
        if row['id']in changes:
            status,msg,key=changes[row['id']];row['status']=status;row['observed']+='\nStage461: '+msg
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
        'Direct_projection':'fullsavedwordmath+rootreviewclosed;integratedactualpending',
        'main':'d48fa0c全量对象和92deltaupdated;0/216publicconditions',
        'memory_pure_and_runtime_typed':'OriginalsinglejobsrecoveredfromownedpathswithoutSTARTretry: pure5=1a2b64c1f21-d253-3b20b succeeded0 durable182/0;typedV2=1a2b64c2132-d253-3b20e succeeded0 durable268/0 checks9167. Agentfullhandoffsandrootreviewpending;newscience notstarted',
        'next_methodology':'genuinefourmodalactions andvisiblecritic/generatorjointNDU',
        'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_461_ZH.md',(B/'PROGRESS_461_ZH.md').read_bytes())
    finalize(461,prior,P,now)

if __name__=='__main__':main()
