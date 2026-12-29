"""Recover the same archived observations and seal inputs before native execution."""
import argparse
import datetime
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import struct
import sys
import time
import numpy as np
from codec import HERE, ROOT, P, S, D, W, B, INPUT, from_bits, quantize, oracle, pin
from prove import prove, ratio

OLD=ROOT/'research/cell_rsi_audit_20261228/memory_hold'
EVIDENCE=ROOT/'research/cell_rsi_audit_20261228/native_memory_gate'
ORIGINAL=struct.Struct('<QQQqQ')


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2)
        stream.write('\n')


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    loaded=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',required=True)
    args=ap.parse_args()
    out=Path(args.out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    original_freeze=json.loads((OLD/'PREEXECUTION_FREEZE.json').read_text())
    assert pin(OLD/'PREEXECUTION_FREEZE.json')['sha256']==P['original_freeze_sha256']
    for path,sha in original_freeze['source_sha256'].items():
        assert pin(ROOT/path)['sha256']==sha,path
    assert pin(OLD/'TRAINED_MODEL.json')['sha256']==P['model_sha256']
    model=json.loads((OLD/'TRAINED_MODEL.json').read_text())
    plan=json.loads((OLD/'PLAN.json').read_text())
    streams=module('frozen_memory_streams',OLD/'streams.py')
    models=module('frozen_memory_models',OLD/'models.py')
    proof=prove()
    write(out/'PROOF.json',proof)
    boxdefs={name:([F(c) for c in row['center']],F(row['radius'])) for name,row in proof['boxes'].items()}
    profiles=[]
    for profile in plan['tests']:
        name=profile['name']
        archived=json.loads((OLD/'replay'/(name+'.manifest.json')).read_text())
        gap=max(profile['gaps'])
        report=json.loads((OLD/(name+'.gap'+str(gap)+'.json')).read_text())
        assert archived['model_sha256']==P['model_sha256']
        assert model['freeze_sha256']==P['original_freeze_sha256']
        assert archived['selected_episode_indices']==[0,1,2,3]
        assert archived['episodes']==4 and archived['initial_packed_state']==0
        source,targets,hidden,corrupted=streams.fresh_stream(plan,profile)
        x,lengths,unused_kind,unused_corruption=streams.horizon_view(source,hidden,corrupted,profile['prefix_length'],gap)
        identity=streams.data_identity(x,lengths,targets)
        assert identity==archived['input']==report['input'],name
        probabilities,logits=models.gate_probabilities(x[:4],model['gate'])
        old_parts=[]
        for chunk in archived['chunks']:
            path=OLD/chunk['path']
            assert pin(path)==dict(bytes=chunk['bytes'],sha256=chunk['sha256'])
            old_parts.append(path.read_bytes())
        old_bytes=b''.join(old_parts)
        old_rows=list(ORIGINAL.iter_unpack(old_bytes))
        assert len(old_rows)==archived['records']==4*(x.shape[1]+1)
        folder=out/'inputs'/name
        folder.mkdir(parents=True)
        chunks=[];buffer=bytearray();counts=dict(hold=0,write=0,reset=0)
        box_counts={key:0 for key in boxdefs}
        max_quantization_error=F(0);max_logit_quantization_error=F(0)
        min_native_margin=None
        def flush():
            if not buffer:return
            path=folder/(str(len(chunks)).zfill(3)+'.bin')
            path.write_bytes(buffer)
            chunks.append(dict(path=str(path.relative_to(ROOT)),records=len(buffer)//INPUT.size,**pin(path)))
            buffer.clear()
        def append(row):
            buffer.extend(INPUT.pack(*row))
            if len(buffer)>=384000:flush()
        index=0
        for episode in range(4):
            prior,op,address,payload,after=old_rows[index]
            assert (op,address,payload,after)==(2,0,0,0)
            append((prior,0,0,0,2,0,0,after));index+=1;counts['reset']+=1
            for t in range(x.shape[1]):
                prior,old_op,old_address,old_payload,after=old_rows[index]
                raw=x[episode,t]
                bits=tuple(int(z) for z in raw[3:6].astype('<f4').view('<u4'))
                exact=tuple(from_bits(z) for z in bits)
                words=tuple(quantize(z) for z in bits)
                assert all(-S<=q<=S for q in words)
                fits=[key for key,(center,radius) in boxdefs.items()
                      if all(abs(a-b)<=radius for a,b in zip(exact,center))]
                assert len(fits)==1
                box_counts[fits[0]]+=1
                expected=int(probabilities[episode,t]>=np.float32(.5))
                assert expected==old_op==oracle(words)
                address=int(np.argmax(raw[1:3]))
                assert list(map(float,raw[1:3]))==([1.,0.] if address==0 else [0.,1.])
                payload_float=float(raw[0])*4096
                payload=int(payload_float)
                assert payload_float==payload and -4096<=payload<=4096
                assert (old_address,old_payload)==((address,payload) if expected else (0,0))
                errors=[F(q,S)-a for q,a in zip(words,exact)]
                max_quantization_error=max(max_quantization_error,*map(abs,errors))
                max_logit_quantization_error=max(max_logit_quantization_error,
                    abs(sum(F(w,D)*e for w,e in zip(W,errors))))
                exact_native=F(sum(w*q for w,q in zip(W,words))+B*S,D*S)
                margin=abs(exact_native)
                min_native_margin=margin if min_native_margin is None else min(min_native_margin,margin)
                counts['write' if expected else 'hold']+=1
                append((prior,*bits,old_op,address,payload,after));index+=1
        flush()
        assert index==len(old_rows)
        assert max_quantization_error<=F(1,2*S)
        assert max_logit_quantization_error<=F(P['quantization_logit_error'])
        profiles.append(dict(profile=name,gap=gap,episodes=4,events_per_episode=x.shape[1],
            records=index,initial_packed_state=0,source_manifest=pin(OLD/'replay'/(name+'.manifest.json')),
            original_chunks=archived['chunks'],input=identity,chunks=chunks,counts=counts,
            box_counts=box_counts,original_f32_min_abs_logit=float(np.min(np.abs(logits))),
            original_f32_gate_decisions_all_equal_archived=True,
            maximum_input_quantization_error=ratio(max_quantization_error),
            maximum_logit_quantization_error=ratio(max_logit_quantization_error),
            minimum_native_affine_margin=ratio(min_native_margin)))
        del source,targets,hidden,corrupted,x,lengths,unused_kind,unused_corruption,probabilities,logits
    manifest=dict(schema='hepta.native-memory-gate.input-snapshot.v1',
        model_sha256=P['model_sha256'],original_freeze_sha256=P['original_freeze_sha256'],
        original_commit='a575de73aea72663c56aee2ec75fd9a4c5b22c27',
        record_format=INPUT.format,record_bytes=INPUT.size,total_records=sum(p['records'] for p in profiles),
        total_episodes=sum(p['episodes'] for p in profiles),profiles=profiles,
        original_episode_layout=pin(OLD/'replay/EPISODE_LAYOUT.json'),
        original_native_result=pin(ROOT/'research/cell_rsi_audit_20261228/native_memory_hold/learned_replay_1/public/qualification_1/replay/RESULT.json'),
        new_training_steps=0,new_scientific_observations=False)
    assert manifest['total_records']==50084 and manifest['total_episodes']==12
    write(out/'INPUT_MANIFEST.json',manifest)
    preparation=dict(schema='hepta.native-memory-gate.input-preparation.v1',status='passed',
        wall_seconds=time.perf_counter()-started,python=platform.python_version(),numpy=np.__version__,
        byteorder=sys.byteorder,source_hashes_verified=len(original_freeze['source_sha256']),
        reconstruction_only=True,new_model_fits=0,new_test_population=False,
        native_gate_calls=0,native_memory_calls=0,original_model=pin(OLD/'TRAINED_MODEL.json'),
        inputs=pin(out/'INPUT_MANIFEST.json'),proof=pin(out/'PROOF.json'))
    write(out/'PREPARATION.json',preparation)
    source_paths=sorted(p for p in HERE.iterdir() if p.is_file())
    source_paths.append(EVIDENCE/'THEORY.md')
    source_pins={str(p.relative_to(ROOT)):pin(p) for p in source_paths}
    input_pins={str(p.relative_to(ROOT)):pin(p) for p in sorted(out.rglob('*')) if p.is_file()}
    dependencies={}
    for path in list(original_freeze['source_sha256'])+[
        str((OLD/'PREEXECUTION_FREEZE.json').relative_to(ROOT)),
        str((OLD/'TRAINED_MODEL.json').relative_to(ROOT)),
        'tools/cells/native_memory_hold_20261228/runtime.py',
        'research/cell_rsi_audit_20261228/native_memory_hold/learned_replay_1/public/qualification_1/replay/RESULT.json']:
        dependencies[path]=pin(ROOT/path)
    freeze=dict(schema='hepta.native-memory-gate.preexecution-freeze.v1',
        created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        source_pins=source_pins,input_pins=input_pins,dependency_pins=dependencies,
        native_gate_compiled=False,native_gate_executed=False,
        original_model_sha256=P['model_sha256'],protocol=pin(HERE/'PROTOCOL.json'))
    write(out/'PREEXECUTION_FREEZE.json',freeze)
    print(json.dumps(dict(status='passed',records=manifest['total_records'],profiles=len(profiles),
        preparation_wall_seconds=preparation['wall_seconds'],freeze=pin(out/'PREEXECUTION_FREEZE.json'))))


if __name__=='__main__':
    main()
