"""Replay sealed learned choices through actual native feedback; retain all calls."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from runtime import NativeMemory, REJECT
from reference import oracle


def pin(path):
    raw=Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path,value):
    Path(path).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')


def require(condition,message):
    if not condition:
        raise ValueError(message)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--native',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    source,out=args.source.resolve(),args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    clock=time.perf_counter();profiles=[];context={};native=None
    try:
        contract=read(HERE/'PLAN.json')
        frozen=read(source/'PREEXECUTION_FREEZE.json')
        freeze_sha=pin(source/'PREEXECUTION_FREEZE.json')['sha256']
        require(freeze_sha==contract['source_freeze_sha256'],'source freeze identity')
        repository=HERE.parents[3]
        for name,expected in frozen['source_sha256'].items():
            path=(repository/name).resolve()
            require(path.is_relative_to(repository),'source path escaped repository')
            require(pin(path)['sha256']==expected,'frozen source changed: '+name)
        model=read(source/'TRAINED_MODEL.json');seal=read(source/'TRAINING_SEAL.json')
        started=read(source/'EVALUATION_STARTED.json');complete=read(source/'EVALUATION_COMPLETE.json')
        model_sha=pin(source/'TRAINED_MODEL.json')['sha256']
        for item in (seal,started,complete):
            require(item['model_sha256']==model_sha and item['freeze_sha256']==freeze_sha,'model/seal identity')
        require(model['freeze_sha256']==freeze_sha and model['test_streams_generated']==0,'pre-evaluation model')
        require(seal['test_streams_generated']==0 and started['test_streams_previously_generated']==0,'evaluation generation boundary')
        require(datetime.fromisoformat(seal['sealed_utc'])<=datetime.fromisoformat(started['started_utc']),
                'training seal must precede test generation')
        plan=read(source/'PLAN.json')
        wanted=[x['name']+'.manifest.json' for x in plan['tests']]
        require(complete['replay_manifests']==wanted,'predeclared replay set')
        source_paths=['PREEXECUTION_FREEZE.json','TRAINED_MODEL.json','TRAINING_SEAL.json',
                      'EVALUATION_STARTED.json','EVALUATION_COMPLETE.json','PLAN.json']
        inputs={name:pin(source/name) for name in source_paths}
        own={str(p.relative_to(HERE.parent)):pin(p) for p in
             [HERE/'replay.py',HERE/'PLAN.json',HERE.parent/'runtime.py',HERE.parent/'reference.py']}
        save(out/'FREEZE.json',dict(source_files=inputs,program_files=own,native=pin(args.native)))
        for profile in plan['tests']:
            name=profile['name'];gap=max(profile['gaps'])
            manifest_path=source/'replay'/(name+'.manifest.json')
            manifest=read(manifest_path)
            report_path=source/(name+'.gap'+str(gap)+'.json')
            report=read(report_path)
            declared=next(x for x in complete['reports'] if x['path']==report_path.name)
            require(pin(report_path)=={k:declared[k] for k in ('bytes','sha256')},'evaluation report bytes')
            require(report['model_sha256']==model_sha and report['freeze_sha256']==freeze_sha,'evaluation report lineage')
            require(manifest['profile']==name and manifest['model_sha256']==model_sha,'replay lineage')
            require(manifest['input']==report['input'],'replay/input identity')
            require(manifest['selected_episode_indices']==[0,1,2,3] and manifest['episodes']==4,'episode selection')
            require(manifest['record_format']=='<QQQqQ' and manifest['initial_packed_state']==0,'record ABI')
            width=manifest['events_per_episode']+1
            require(manifest['records']==width*4 and manifest['reset_records']==4,'episode length')
            native=NativeMemory(args.native,out/name)
            state=0;index=0;counts={'hold':0,'write':0,'reset':0};chunks=[]
            for part in manifest['chunks']:
                path=(source/part['path']).resolve()
                require(path.is_relative_to(source),'chunk path escaped source')
                identity=pin(path)
                require(identity=={k:part[k] for k in ('bytes','sha256')},'chunk identity')
                require(part['bytes']==part['records']*40,'chunk record alignment')
                chunks.append(dict(path=part['path'],**identity))
                for prior,op,address,payload,expected_next in struct.iter_unpack('<QQQqQ',path.read_bytes()):
                    context=dict(profile=name,record=index,actual_prior=state,archived_prior=prior,
                                 op=op,address=address,payload_q12=payload,archived_next=expected_next)
                    require(prior==state,'archived prior differs from actual native feedback')
                    require((op==2) if index%width==0 else op in (0,1),'explicit episode/reset boundary')
                    independent=oracle(state,op,address,payload)
                    observed=native(state,op,address,payload)
                    context.update(actual_next=observed,independent_next=independent)
                    require(observed!=REJECT,'native rejected learned replay input')
                    require(observed==expected_next==independent,'native/reference/archived output mismatch')
                    counts[{0:'hold',1:'write',2:'reset'}[op]]+=1
                    state=observed;index+=1
            require(index==manifest['records'],'total replay records')
            calls=native.close();native=None
            item=dict(profile=name,gap=gap,episodes=4,events_per_episode=width-1,records=index,
                      counts=counts,native_calls=calls,final_packed_state=state,
                      manifest=pin(manifest_path),input=manifest['input'],chunks=chunks,
                      journals={p.name:pin(p) for p in (out/name).iterdir()},mismatch_count=0)
            profiles.append(item)
            save(out/(name+'.json'),item)
        require(all(pin(source/name)==identity for name,identity in inputs.items()),'source metadata changed')
        require(all(pin(HERE.parent/name)==identity for name,identity in own.items()),'replay program changed')
        result=dict(schema='hepta.native-memory-hold.learned-replay-result.v1',status='passed',
            model_sha256=model_sha,freeze_sha256=freeze_sha,native=pin(args.native),
            profiles=profiles,episodes=sum(x['episodes'] for x in profiles),
            total_native_calls=sum(x['records'] for x in profiles),mismatch_count=0,
            wall_seconds=time.perf_counter()-clock,actual_native_feedback=True,
            native_gate_prediction=False,native_training_steps=0,
            gate_origin_scope='Source and artifact lineage checked; this replay does not rerun gate inference.',
            input_authority_from_hashes=False,production_slot_changed=False)
        save(out/'RESULT.json',result);print(json.dumps(result))
    except BaseException:
        save(out/'FAILURE.json',dict(context=context,profiles=profiles,
            counts=None if native is None else native.close(),traceback=traceback.format_exc()))
        raise
    finally:
        if native is not None:
            native.close()


if __name__=='__main__':
    main()
