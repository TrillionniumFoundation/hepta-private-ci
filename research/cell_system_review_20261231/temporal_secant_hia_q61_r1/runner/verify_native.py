"""Bounded native qualification for version-5 finite parameter responses."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import struct
import sys
import time
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_kernel import H, LIMIT, MAX_TAU, U64, NativeKernel, packet, require
import history_panel

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def grid(kernel,checks):
    for drive,prediction,tau,candidate in itertools.product([-H,-1,0,1,H],[-H,0,H],[1,MAX_TAU],[1,MAX_TAU]):
        kernel.call(packet(0,0,drive,prediction,tau,candidate,0,False))
        checks['seed']+=1
    states=[-LIMIT,-LIMIT+1,-1,0,1,LIMIT-1,LIMIT]
    for old,old_h,drive,tau,candidate,dt in itertools.product(states,states,[-H,0,H],[1,MAX_TAU],[1,MAX_TAU],[1,U64]):
        kernel.call(packet(old,old_h-old,drive,0,tau,candidate,dt,True))
        checks['two_tau_joint_boundary']+=1
    rng=random.Random(0xD053500)
    for _ in range(512):
        old,old_h=rng.randint(-LIMIT,LIMIT),rng.randint(-LIMIT,LIMIT)
        raw=packet(old,old_h-old,rng.randint(-H,H),rng.randint(-H,H),
                   rng.randint(1,MAX_TAU),rng.randint(1,MAX_TAU),rng.randint(1,U64),True)
        kernel.call(raw)
        checks['fixed_seed_full_abi']+=1

def refusals(kernel,checks):
    valid=packet(0,0,0,0,1,1,1,True)
    cases=[('empty',b''),('short',valid[:-1]),('long',valid+bytes(1)),('old_wire_80_bytes',valid[:80])]
    for name,index,value in [('wire2',0,2),('wire3',0,3),('wire4',0,4),('previous_two',1,2),
        ('base_zero',2,0),('base_above',2,MAX_TAU+1),('zero_dt',3,0),
        ('drive_high',6,H+1),('drive_low',6,(-H-1)&U64),
        ('prediction_high',7,H+1),('prediction_low',7,(-H-1)&U64),
        ('candidate_zero',10,0),('candidate_above',10,MAX_TAU+1)]:
        words=list(struct.unpack('<11Q',valid));words[index]=value
        cases.append((name,struct.pack('<11Q',*words)))
    for name,old,response,dt,previous in [
        ('state_above',LIMIT+1,0,1,True),('state_below',-LIMIT-1,0,1,True),
        ('response_above',0,2*LIMIT+1,1,True),('response_below',0,-2*LIMIT-1,1,True),
        ('joint_above',LIMIT,1,1,True),('joint_below',-LIMIT,-1,1,True),
        ('signed_min_response',0,-(1<<127),1,True),('first_state',1,0,0,False),
        ('first_response',0,1,0,False),('first_step',0,0,1,False)]:
        cases.append((name,packet(old,response,0,0,1,1,dt,previous)))
    require(len(cases)==27,'Frozen malformed panel changed')
    for name,raw in cases:
        kernel.call(raw,wanted=0xFFFFFFFF)
        checks['malformed_transactional_refusal']+=1
    for capacity in [0,191]:
        kernel.call(valid,capacity=capacity,wanted=0xFFFFFFFE)
        checks['short_output_transactional_refusal']+=1
    kernel.call(b'',capacity=0,wanted=0xFFFFFFFF)
    checks['invalid_before_capacity']+=1
    return [name for name,_ in cases]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--parent-native-ledger',type=Path,required=True)
    parser.add_argument('--execution-id',required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter_ns()
    result={'schema':'hepta.research.temporal-secant-q61.native.v1','status':'running',
            'execution_id':args.execution_id,'new_independent_task_samples':0,'model_calls':0,
            'owner_adoptions':0,'original_cell_cost_receipt':None,'original_owner_charged_ndu':None,
            'platform':{'system':platform.system(),'machine':platform.machine(),'python':platform.python_version()},
            'planned_physical_native_calls':5490,'frozen_synthetic_histories':7,'fresh_synthetic_histories':16}
    checks=Counter()
    kernel=None
    try:
        require(platform.system()=='Linux' and platform.machine().lower() in {'x86_64','amd64'},'Linux x86-64 required')
        raw=(args.build/'BUILD_RESULT.json').read_bytes();build=json.loads(raw)
        require(build['status']=='passed' and build['kernel_functions']==15,'Wrong compiled kernel')
        image=(args.build/build['image_file']).read_bytes()
        require(sha(image)==build['image_sha256'],'Native image changed')
        result.update(build_result_sha256=sha(raw),image_sha256=sha(image),kernel_source_sha256=build['kernel_source_sha256'])
        with (args.output/'NATIVE_CALLS.bin').open('xb') as ledger:
            kernel=NativeKernel(image,ledger,checks)
            grid(kernel,checks)
            result['finite_response_panel']=history_panel.run(kernel,checks,args.parent_native_ledger)
            result['refusal_cases']=refusals(kernel,checks)
            require(kernel.calls==5490,'Frozen physical call scope changed')
            require(checks['complete_native_reply_matches_integer_oracle']==5460,'Successful-call scope differs')
            require(checks['transactional_native_rejection']==30,'Refusal scope differs')
            require(kernel.division_rounds==5256*204,'Logical division count differs')
        result['status']='passed'
    except Exception as error:
        result.update(status='failed',exception=repr(error),traceback=traceback.format_exc())
    finally:
        if kernel is not None:
            result.update(physical_scalar_calls=kernel.calls,native_ffi_wall_ns=kernel.elapsed_ns,
                          native_ffi_process_cpu_ns=kernel.cpu_ns,division_rounds=kernel.division_rounds)
        ledger=args.output/'NATIVE_CALLS.bin'
        if ledger.exists():
            result.update(native_call_ledger_sha256=sha(ledger.read_bytes()),native_call_ledger_bytes=ledger.stat().st_size)
        result.update(checks=dict(sorted(checks.items())),elapsed_ns=time.perf_counter_ns()-started,
                      verification_driver_sha256=sha(Path(__file__).read_bytes()),
                      history_driver_sha256=sha(Path(history_panel.__file__).read_bytes()))
        (args.output/'RESULT_NATIVE.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:result.get(k) for k in ('status','physical_scalar_calls','elapsed_ns','exception')}))
    raise SystemExit(0 if result['status']=='passed' else 1)

if __name__=='__main__':
    main()
