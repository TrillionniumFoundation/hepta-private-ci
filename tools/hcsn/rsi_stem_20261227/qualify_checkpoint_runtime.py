"""Measure actual trained-checkpoint streaming and alternate numerical profiles."""
from __future__ import annotations
import argparse,json,math,time
from pathlib import Path
import numpy as np
import torch
from checkpoint_runtime import CheckpointRuntime,digest_json,hash_file
from runtime_contract import EventScope,ContractError,Q24

def compare(reference,candidate,value_std):
    result={}
    for name,left in reference['heads'].items():
        right=candidate['heads'][name];delta=np.abs(left-right)
        valid=(np.abs(left)<=8)&(np.abs(right)<=8)
        lq=np.rint(left[valid]*Q24).astype(np.int64);rq=np.rint(right[valid]*Q24).astype(np.int64)
        result[name]=dict(max_abs=float(delta.max()),mean_abs=float(delta.mean()),
            numeric_bitwise_equal=bool(np.array_equal(left,right)),
            q24_equal_on_in_range_components=bool(np.array_equal(lq,rq)),
            q24_compared_components=int(valid.sum()),out_of_range_components=int((~valid).sum()),
            q24_max_integer_difference=int(np.max(np.abs(lq-rq))) if valid.any() else None)
        if name=='value':result[name]['max_inverse_usd_difference']=float(delta.max()*value_std)
    state_error=max(float(np.max(np.abs(a-b))) for la,lb in zip(reference['final_state'],candidate['final_state']) for a,b in zip(la,lb))
    return dict(heads=result,final_state_max_abs=state_error,reference_profile_digest=reference['profile_digest'],
                candidate_profile_digest=candidate['profile_digest'])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint',required=True);parser.add_argument('--expected-sha256')
    parser.add_argument('--dataset',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--device',default='cpu');parser.add_argument('--generation',type=int,default=1)
    parser.add_argument('--max-episodes',type=int,default=2);parser.add_argument('--cpu-threads',type=int,default=1)
    parser.add_argument('--allow-qualification-checkpoint',action='store_true')
    args=parser.parse_args()
    if args.max_episodes<1 or args.cpu_threads<1:parser.error('positive episodes/threads required')
    torch.set_num_threads(args.cpu_threads);started=time.perf_counter()
    runtime=CheckpointRuntime(args.checkpoint,device=args.device,generation=args.generation,
        expected_sha256=args.expected_sha256,allow_qualification_checkpoint=args.allow_qualification_checkpoint)
    dataset_hash=hash_file(args.dataset)
    if dataset_hash!=runtime.training_dataset_sha256:raise ValueError('qualification dataset differs from checkpoint source')
    with np.load(args.dataset,allow_pickle=False) as data:
        raw=np.asarray(data['events_raw'],dtype=np.float32);times=np.asarray(data['observed_at_ms'],dtype=np.int64)
        train=np.asarray(data['train_indices'],dtype=np.int64);value_mask=np.asarray(data['value_mask'],dtype=bool)
    terminals=[int(i) for i in train if value_mask[i].any()]
    selected=(terminals[:1]+[int(i) for i in train if not terminals or int(i)!=terminals[0]])[:args.max_episodes]
    results=[];stream_failures=[];inverse_checks=0
    for episode in selected:
        events=raw[episode];length=len(events)
        reference=runtime.diagnostic_sequence(events,chunk_size=length,scan_mode='parallel')
        repeat=runtime.diagnostic_sequence(events,chunk_size=length,scan_mode='parallel')
        variants={}
        for chunk,scan,q24 in ((1,'parallel',True),(min(4,length),'parallel',True),(length,'sequential',True),(length,'parallel',False)):
            label=f'chunk{chunk}_{scan}_'+('q24' if q24 else 'training_float_input')
            output=runtime.diagnostic_sequence(events,chunk_size=chunk,scan_mode=scan,q24_inputs=q24)
            variants[label]=dict(profile=output['profile'],comparison=compare(reference,output,runtime.value_std))
            if chunk==1 and q24:stream_reference=output
        session=runtime.new_session();readouts=[]
        scope=EventScope('qualification-agent','qualification-run',digest_json('qualification-only-principal'),f'episode-{episode}')
        for t,row in enumerate(events):
            # Host monotonic dispatch clock intentionally differs from historical source time.
            dispatch=t*1000
            try:
                result=session.step(row,scope=scope,logical_sequence=t+1,monotonic_micros=dispatch,
                    deadline_micros=dispatch+1_000_000,source_frontier=dataset_hash,
                    ndu_snapshot_digest=digest_json('qualification-only-ndu'),
                    observed_at_micros=int(times[episode,t])*1000,cell_ids=('domain-cell-a','domain-cell-b'))
            except ContractError as exc:
                stream_failures.append(dict(episode=episode,event=t,error=str(exc)));break
            assert result['decision']['status']=='abstain'
            assert result['decision']['action_proposal'] is None and result['decision']['confidence_ppm'] is None
            assert result['decision']['uncertainty'] is None and result['decision']['calibration_status']=='unavailable'
            assert len(result['representation']['drive_q24'])==len(result['representation']['prediction_q24'])==4
            if result['value']['supported']:
                expected=float(stream_reference['heads']['value'][t,0])*runtime.value_std+runtime.value_mean
                assert math.isclose(result['value']['usd'],expected,rel_tol=1e-6,abs_tol=1e-5)
                inverse_checks+=1
            else:assert result['value']['usd'] is None
            readouts.append(result)
        if readouts:
            stream_error={name:float(np.max(np.abs(np.asarray([r['raw_'+name] for r in readouts])-stream_reference['heads'][name][:len(readouts)]))) for name in ('drive','prediction')}
        else:stream_error=None
        results.append(dict(episode_index=episode,event_count=length,reference_profile=reference['profile'],
            repeated_same_profile=compare(reference,repeat,runtime.value_std),alternate_profiles=variants,
            accepted_runtime_events=len(readouts),runtime_vs_same_stream_profile_max_abs=stream_error,
            last_runtime_output=readouts[-1] if readouts else None))
    # Malformed encoding cannot commit or create an action/confidence result.
    rejected=0
    for bad in ((float('nan'),)*8,(0.,)*7,(0.,0.,0.,0.,0.,0.,1.,0.)):
        try:runtime.encode(bad)
        except ContractError:rejected+=1
    assert rejected==3
    result=dict(schema='hepta.hcsn.checkpoint-runtime-qualification.v1',
        status='passed_numeric_and_binding_qualification' if not stream_failures else 'numerical_execution_complete_with_runtime_range_or_binding_blocker',
        runtime_manifest=runtime.manifest,dataset_sha256=dataset_hash,episodes=results,
        selected_behavior_usd_inverse_checks=inverse_checks,invalid_input_rejections=rejected,
        stream_failures=stream_failures,seconds=time.perf_counter()-started,
        source_files={name:hash_file(Path(__file__).with_name(name)) for name in ('checkpoint_runtime.py','qualify_checkpoint_runtime.py','runtime_contract.py')},
        semantics=dict(no_action_or_confidence_fabricated=True,
            fixed_runtime_chunk_size=1,alternatives_measurement_only=True,bitwise_across_profiles_claim=False,
            source_timestamp_distinct_from_dispatch_monotonic=True,domain_representations_only=True,
            value_quality_or_calibration_proven=False,native_owner_admission=False,
            qualification_scope_ids='explicit test-only identities, not owner authentication'))
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=result['status'],output=str(output),parameters=runtime.manifest['parameters'],
        target_scale=runtime.manifest['target_scale'],inverse_checks=inverse_checks,stream_failures=stream_failures)))

if __name__=='__main__':main()
