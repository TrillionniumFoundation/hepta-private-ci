"""Publish actual Runtime V3 and two independent finite scalar error analyses."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize

B=Path(__file__).resolve().parent
S=B/'root_stage459'
BASE='experiments/multimodal_output_portfolio/'
P={'runtime':BASE+'runtime_worker_20261227/actual_numeric_v3',
   'stability':BASE+'proofs_20261227/saved_scalar_stability_v1',
   'interval':BASE+'proofs_20261227/direct_finite_utility_interval_v1',
   'verification':BASE+'verification_stage459'}

def add_ref(path,origin):
    raw=Path(origin).read_bytes()
    if path in h.mapping:
        raise ValueError('Duplicate publication path '+path)
    binary=Path(origin).suffix in ('.zip','.gz','.bin','.zlib','.f64le','.f32','.raw','.npy')
    if not binary:
        raw.decode('utf-8')
    h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64' if binary else 'utf-8'}

def main():
    S.mkdir(exist_ok=True)
    assert not (S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
    h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
    prior=json.loads((B/'root_stage458/PUBLICATION_STATE.json').read_bytes())
    assert prior['verified'] and prior['commit']=='8268e0219bc6d11900a5fbf3bc64f2854856b20e'
    r=B/'root_runtime_numeric_actual_v3'
    audit=json.loads((r/'independent_archive_array_review/ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json').read_bytes())
    assert audit['passed'] and audit['gradient_words']==829263 and audit['outer_members']==154
    assert not audit['gradient_mathematical_correctness_claimed_by_this_readback']
    h.directory(P['runtime'],r,exclude=('readonly_compact_transfer',))
    h.own(P['runtime']+'/TRANSFER_CHUNK_IDENTITIES.json',h.enc([
        {k:v for k,v in json.loads(p.read_bytes()).items() if k!='data_base64'}
        for p in sorted((r/'readonly_compact_transfer').glob('*.tool.json'))]))
    h.directory(P['stability'],B/'runtime_hia_c0_stability_saved_v1')
    interval=json.loads((B/'root_finite_utility_interval_v1/first_analysis_v1/RESULT.json').read_bytes())
    peer=json.loads((B/'root_finite_utility_interval_v1/ROOT_STABILITY_PEER_REVIEW.json').read_bytes())
    assert interval['passed'] and peer['passed'] and interval['counts']['node_rows']==90
    h.directory(P['interval'],B/'root_finite_utility_interval_v1')
    h.add(P['verification']+'/build_stage459.py',B/'build_stage459.py')
    h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
    now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
    ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
    ledger.update(schema='hepta.output-portfolio.research-blockers.v41',recorded_at_utc=now,
        research_head=prior['commit'],source_observation_commit=prior['commit'],
        all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
        scheduled_continuation_tasks_created=0,
        previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
    updates={
      'ordinary_product_integration_and_ci':('V3_actual_normal_numeric_success_full_archive_and_array_readback_passed_typed_adjoint_audit_pending',
        'Actual normal1a2b626d667 succeeded0,505/0complete,25.90s,oneN2tree/VJP.610calls/1111captures/1433frames.Independent normal1a2b6314636 success,outer154+inner26SHA/CRC/EOF,682arrays55MB,22gradblocks829263words,64ACK.Original V1/V2 scientific failures preserved.Independent typed/native mathematical chain and product-wideCI stillopen.', 'runtime'),
      'strong_static_training_comparison':('same_owner_static_advantage_direct_exact_interval_and_machine_error_bridge_closed_fixed_old_graphs',
        'Direct exact rational exp/log/cubic interval evaluation of5fixedgraphs/90noderows proves shared_static minusshared_dynamic ~.13526545561916098267 withwidth112/2^200. Dynamic generator improvement~.18473650647547475731 remains distinct. No unseen oroptimalDirect claim.', 'interval'),
      'true_four_modality_control_hamiltonian_and_allocation':('fixed_scalar_utility_numerical_bridge_closed_dynamic_information_and_quality_gain_open',
        '40C0steps+84actionCE+2contextCE propagatederror <4.9e-16.Independent directintervals lieinsideboth propagatedenvelopes; full50memberzip+3sourcesreviewed.8/80normalizedworddifferences,34zeroresidualwordsnotrealzero retained.Only fixedscalarutilitygraph;fullencoder/state/headIEEE notclosed.', 'stability'),
      'actual_hard_text_quality_bottleneck':('T_saved_science_readonly_recovered_Direct_box_rounding_false_negative_and_memory_repairs_in_progress',
        'IndependentTreadonlyV2 terminalsuccess reported.Original6modeNDUsharedstatic .9569392552 vsbase .7061913628;shared dynamic .8772577979.OriginalDirect zero fallback fromtwo6392parameterwords 4+3135/2^50, beforemargincheck;not Direct incapacity.OriginalTnormalFAILED/2memoryerrors unchanged.Projectionproofandboundedproducerreader beingprepared.', 'runtime'),
      'unseen_quality_and_foundation_scale':('four_never_exposed_groups_not_available_in_bound_inventory_history_label_access_scope_under_review',
        'Metadata original180video18groupdomain leaves7videos2participants P17/P37 after32exposedgroups.Originalfour-allnewcontractnotfulfilled.WholeannotationCSVhistoricallyopened,soabsencefrommedia/encoder/scorelistdoesnotprove neverlabelread.Prospectivefit/evaluationpartitionunderexplicitnewcontractinprogress.', 'interval')}
    for row in ledger['items']:
        if row['id'] in updates:
            status,observed,key=updates[row['id']]
            row['status']=status;row['observed']+='\nStage459: '+observed
            row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[P[key]]))
    ledger['current_source_and_agent_observations']={
        'runtime_V3':'actual normal success; independent archive and F64 array readback pass; typed/native mathematical audit inprogress',
        'fixed_scalar_error':'twoindependent methodsagree on twoold dynamicgraphs; directfive-mode exactintervals passed',
        'T_original':'FAILED after complete science; independentread-onlyrecovered; Direct tinyboxviolation repair andmemoryreaderrepair inprogress',
        'new_cohort':'originalfour-allnewinventoryblocked; truthfullabelacquisitionhistoryandprospectiveevaluationcontract inprogress',
        'main_and_HIA_refs_changed':False,'all_original_blockers_closed':False}
    h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
    h.own(BASE+'PROGRESS_459_ZH.md',(B/'PROGRESS_459_ZH.md').read_bytes())
    finalize(459,prior,P,now)

if __name__=='__main__':
    main()
