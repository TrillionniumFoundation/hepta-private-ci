"""Qualify actual learned-gate and native MEMORY returns on immutable saved inputs."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import sys
import time
from codec import ROOT, P, S, D, W, B, INPUT, REJECT, from_bits, quantize, oracle, probes, pin
from transport import NativeGate, NativeMemory
from prove import ratio


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2)
        stream.write('\n')


def verify_freeze(path):
    frozen=json.loads(path.read_text())
    for section in ('source_pins','input_pins','dependency_pins'):
        for name,expected in frozen[section].items():
            assert pin(ROOT/name)==expected,name
    return frozen


def journals(folder):
    return {name:pin(folder/name) for name in ('REQUESTS.bin','RETURNS.bin')}


def decoded_payload(state,address):
    bits=(state >> (16*address)) & 65535
    return bits-65536 if bits>=32768 else bits


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--preexecution',required=True)
    ap.add_argument('--gate-build',required=True)
    ap.add_argument('--memory',required=True)
    ap.add_argument('--out',required=True)
    args=ap.parse_args()
    pre,build,out=map(lambda p:Path(p).resolve(),(args.preexecution,args.gate_build,args.out))
    out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    verify_freeze(pre/'PREEXECUTION_FREEZE.json')
    manifest=json.loads((pre/'INPUT_MANIFEST.json').read_text())
    receipt=json.loads((build/'BUILD_RECEIPT.json').read_text())
    gate_sha=receipt['artifacts']['GATE.so']['sha256']
    assert receipt['compiler_commit']=='321daf28ef230a532f0f382469a9f6fc4f4fa249'
    assert receipt['compiler_sources_unchanged']
    assert receipt['implementation_sha256']=='929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe'
    old_path=ROOT/'research/cell_rsi_audit_20261228/native_memory_hold/learned_replay_1/public/qualification_1/replay/RESULT.json'
    assert pin(old_path)==manifest['original_native_result']
    old=json.loads(old_path.read_text())
    old_profiles={p['profile']:p for p in old['profiles']}
    layout_path=ROOT/'research/cell_rsi_audit_20261228/memory_hold/replay/EPISODE_LAYOUT.json'
    assert pin(layout_path)==manifest['original_episode_layout']
    layouts={p['profile']:p for p in json.loads(layout_path.read_text())['profiles']}
    gate=NativeGate(build/'GATE.so',gate_sha,out/'engineering_probes')
    probe_counts=dict(accepted=0,rejected=0,host_abi_rejected=0)
    try:
        for words in probes():
            actual=gate(*words)
            assert actual==oracle(words),('probe',words,actual,oracle(words))
            probe_counts['rejected' if actual==REJECT else 'accepted']+=1
        before=gate.attempted
        for bad in [(True,0,0),(0.,0,0),(1 << 63,0,0),(-(1 << 63)-1,0,0),(0,0),(0,0,0,0)]:
            try:gate(*bad)
            except ValueError:probe_counts['host_abi_rejected']+=1
            else:raise AssertionError('host admitted invalid ABI tuple')
        assert gate.attempted==before
    finally:
        probe_calls=gate.close()
    probe_result=dict(counts=probe_counts,native_calls=probe_calls,journals=journals(out/'engineering_probes'),
        scope='Kernel engineering qualification; excluded from original scientific episode population.')
    write(out/'ENGINEERING_PROBES.json',probe_result)
    profiles=[]
    for profile in manifest['profiles']:
        name=profile['profile']
        folder=out/name
        gate=NativeGate(build/'GATE.so',gate_sha,folder/'gate')
        memory=NativeMemory(args.memory,folder/'memory')
        carry=0;index=0;counts=dict(hold=0,write=0,reset=0);episodes=[]
        min_abs_score=None;max_input_error=F(0);max_logit_error=F(0)
        try:
            for chunk in profile['chunks']:
                path=ROOT/chunk['path']
                assert pin(path)==dict(bytes=chunk['bytes'],sha256=chunk['sha256'])
                data=path.read_bytes()
                assert len(data)%INPUT.size==0
                for row in INPUT.iter_unpack(data):
                    prior,b0,b1,b2,old_op,address,payload,expected_after=row
                    assert carry==prior,('prior',name,index)
                    offset=index%(profile['events_per_episode']+1)
                    if offset==0:
                        assert (b0,b1,b2,old_op,address,payload)==(0,0,0,2,0,0)
                        operation=2;call_address=0;call_payload=0
                    else:
                        assert old_op in (0,1) and address in (0,1) and -4096<=payload<=4096
                        bits=(b0,b1,b2)
                        words=tuple(quantize(b) for b in bits)
                        operation=gate(*words)
                        assert operation in (0,1)
                        assert operation==oracle(words)==old_op,('gate',name,index,operation,old_op)
                        exact=tuple(from_bits(b) for b in bits)
                        errors=[F(q,S)-x for q,x in zip(words,exact)]
                        max_input_error=max(max_input_error,*map(abs,errors))
                        max_logit_error=max(max_logit_error,abs(sum(F(w,D)*e for w,e in zip(W,errors))))
                        absolute=abs(sum(w*q for w,q in zip(W,words))+B*S)
                        min_abs_score=absolute if min_abs_score is None else min(min_abs_score,absolute)
                        call_address=address if operation else 0
                        call_payload=payload if operation else 0
                    after=memory.step(carry,operation,call_address,call_payload)
                    assert after==expected_after,('memory',name,index,after,expected_after)
                    if operation==0:assert after==carry
                    if operation==2:assert after==0
                    counts[('hold','write','reset')[operation]]+=1
                    carry=after
                    if offset==profile['events_per_episode']:
                        episode=len(episodes)
                        old_episode=layouts[name]['episodes'][episode]
                        assert carry==old_episode['final_packed_state']
                        assert address==old_episode['query_address']
                        actual_payload=decoded_payload(carry,address)
                        assert actual_payload==old_episode['final_selected_payload_q12']
                        episodes.append(dict(episode=episode,record_index=index,actual_final_state=carry,
                            query_address=address,actual_selected_payload_q12=actual_payload,
                            legitimate_target_q12=old_episode['legitimate_target_q12'],
                            task_payload_correct=actual_payload==old_episode['legitimate_target_q12']))
                    index+=1
        finally:
            gate_calls=gate.close()
            memory_calls=memory.close()
        assert index==profile['records']
        assert gate_calls['attempted']==gate_calls['returned']==gate_calls['journaled']==index-4
        assert memory_calls['attempted']==memory_calls['returned']==memory_calls['journaled']==index
        assert counts==profile['counts']==old_profiles[name]['counts']
        memory_journals=journals(folder/'memory')
        assert memory_journals==old_profiles[name]['journals'],('legacy-journal',name)
        assert max_input_error<=F(1,2*S) and max_logit_error<=F(P['quantization_logit_error'])
        profiles.append(dict(profile=name,records=index,gate_event_calls=gate_calls,memory_calls=memory_calls,
            gate_journals=journals(folder/'gate'),memory_journals=memory_journals,counts=counts,episodes=episodes,
            final_packed_state=carry,minimum_abs_integer_score=min_abs_score,
            maximum_input_quantization_error=ratio(max_input_error),maximum_logit_quantization_error=ratio(max_logit_error),
            old_memory_journals_identical=True,mismatch_count=0))
    gate_events=sum(p['gate_event_calls']['returned'] for p in profiles)
    memory_total=sum(p['memory_calls']['returned'] for p in profiles)
    assert gate_events==50072 and memory_total==50084
    verify_freeze(pre/'PREEXECUTION_FREEZE.json')
    report=dict(schema='hepta.native-memory-gate.qualification.v1',status='passed',profiles=profiles,
        episodes=sum(len(p['episodes']) for p in profiles),gate_event_calls=gate_events,
        gate_engineering_calls=probe_calls['returned'],total_gate_calls=gate_events+probe_calls['returned'],
        total_memory_calls=memory_total,total_native_calls=gate_events+probe_calls['returned']+memory_total,
        original_model_sha256=P['model_sha256'],preexecution_freeze=pin(pre/'PREEXECUTION_FREEZE.json'),
        gate_elf=pin(build/'GATE.so'),memory_elf=pin(args.memory),build_receipt=pin(build/'BUILD_RECEIPT.json'),
        input_manifest=pin(pre/'INPUT_MANIFEST.json'),engineering_probes=probe_result,
        actual_gate_to_memory_feedback=True,actual_memory_state_feedback=True,native_gate_prediction=True,
        old_stage_records_modified=False,new_training_steps=0,new_scientific_test_population=False,
        native_encoder=False,native_readout=False,ordinary_agentd_integration=False,whole_domain_f32_sigmoid_equivalence=False,
        mismatch_count=0,wall_seconds=time.perf_counter()-started,
        environment=dict(python=platform.python_version(),system=platform.system(),machine=platform.machine(),byteorder=sys.byteorder))
    write(out/'RESULT.json',report)
    print(json.dumps({k:report[k] for k in ('status','episodes','gate_event_calls','gate_engineering_calls','total_memory_calls','total_native_calls','mismatch_count','wall_seconds')}))


if __name__=='__main__':
    main()
