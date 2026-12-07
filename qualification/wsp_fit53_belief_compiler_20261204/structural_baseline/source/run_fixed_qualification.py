"""Run only the prospectively fixed, previously compiled terminal program.

Private fit53 inputs remain local. No producer, training, random world,
incumbent pointer, online Runtime or network service is used.
"""

import argparse
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import struct
import subprocess
import time

from normalized_readback import add, div, encode_band, point, sub, verify_world


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read_private(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid()
        assert before.st_size <= limit
        data = b""
        while len(data) < before.st_size:
            block = os.read(fd, min(65536, before.st_size-len(data)))
            assert block
            data += block
        after = os.fstat(fd)
        stamp = lambda value: (value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_ctime_ns,value.st_nlink,value.st_mode)
        assert stamp(before) == stamp(after)
        return data
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    started, cpu_started = time.monotonic(), time.process_time()
    plan_bytes = read_private(root/'PLAN.json',65536)
    assert sha(plan_bytes) == args.plan_sha256
    plan = json.loads(plan_bytes)
    binary = Path(plan['binary']['path'])
    assert sha(read_private(binary,4000000)) == plan['binary']['sha256']
    frozen = {}
    for name, expected in plan['files'].items():
        data = read_private(root/name,1048576)
        assert len(data) == expected['bytes'] and sha(data) == expected['sha256'],name
        frozen[name] = data
    assert ctypes.CDLL(None).fegetround() == 0
    affinity = min(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity})
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024*1024,16*1024*1024))
    output = root/'output';output.mkdir(mode=0o700,exist_ok=False)
    state = output/'private-state';state.mkdir(mode=0o700)
    policy_value = {'state_dir':str(state),'controller_workspace_roots':[str(root/'inputs')],
                    'hosts':{'disabled_fixture':{'ssh_target':'never-connect.invalid','platform':'linux',
                      'remote_state_dir':str(output/'never-launch'),'allow_execute':False,'allow_pty':False,
                      'allow_write':False,'allow_job_network':False,'allow_detached_fallback':False}},
                    'weight_workers':{}}
    policy = output/'runtime.json';policy.write_bytes(encode(policy_value));policy.chmod(0o600)
    checkpoint = frozen['inputs/BASELINE_MODEL.json']
    base = frozen['inputs/base.safetensors']
    header_length = struct.unpack('<Q',base[:8])[0]
    header = json.loads(base[8:8+header_length])
    assert header['__metadata__']['original_checkpoint_json'].encode() == checkpoint
    model = json.loads(checkpoint)
    flat = [x for row in model['network']['w1'] for x in row]+model['network']['b1']
    flat += [x for row in model['network']['w2'] for x in row]+model['network']['b2']
    assert len(flat) == 4324
    assert header['network.f64'] == {'dtype':'F64','shape':[4324],'data_offsets':[0,34592]}
    assert base[8+header_length:] == struct.pack('<4324d',*flat)
    calls, result = [], {'schema':'hepta.normalized-terminal-fixed-fit53-qualification.v1','status':'RUNNING'}

    def call(label, kind, params):
        request = output/(label+'.request.json')
        request.write_bytes(encode({'kind':kind,'params':params}));request.chmod(0o600)
        out_path, err_path = output/(label+'.json'), output/(label+'.stderr')
        tick = time.monotonic()
        with out_path.open('xb') as stream, err_path.open('xb') as errors:
            child = subprocess.run([str(binary),str(policy),str(request)],stdout=stream,stderr=errors,
                                   timeout=40,check=False,env={**os.environ,'TOKIO_WORKER_THREADS':'2'})
        record = {'label':label,'kind':kind,'exit_code':child.returncode,'elapsed_seconds':time.monotonic()-tick,
                  'request_sha256':sha(request.read_bytes()),'output_bytes':out_path.stat().st_size,
                  'output_sha256':sha(out_path.read_bytes()),'stderr_sha256':sha(err_path.read_bytes())}
        calls.append(record)
        assert child.returncode == 0 and record['output_bytes'] <= 8*1024*1024,record
        return json.loads(out_path.read_bytes())

    def verify_pair(receipt):
        identities=[]
        for key in ('candidate','restoration'):
            item=receipt[key]
            path=Path(item['artifact_path']);path.relative_to(state)
            raw=read_private(path,1048576)
            assert raw==base and item['model_sha256']==sha(base)
            identities.append(item['artifact_id'])
        assert identities[0]!=identities[1]
        assert receipt['original_model_bytes_preserved'] and receipt['program_restoration_artifact_verified']
        assert receipt['changed_network_words']==0 and receipt['active_model_pointer_changed'] is False
        return identities

    try:
        source={'profile':'hepta.terminal-permutation.program-owner.v1',
                'expected_implementation_sha256':plan['creator_implementation_sha256'],
                'base_path':str(root/'inputs/base.safetensors'),'expected_base_sha256':sha(base),
                'checkpoint_json':checkpoint.decode(),'expected_checkpoint_sha256':sha(checkpoint)}
        created=call('00-create','program_create',source)
        pair=verify_pair(created)
        assert created['model_forward_calls']==0 and not created['candidate_reused'] and not created['baseline_reused']
        worlds=[]
        for world in plan['world_order']:
            raw=frozen[f'inputs/world_{world:04d}_PUBLIC.json']
            worlds.append({'public_json':raw.decode(),'expected_public_sha256':sha(raw)})
        params={**source,'profile':plan['profile'],'expected_implementation_sha256':plan['implementation_sha256'],
                'candidate_program_artifact_id':created['candidate_program_artifact_id'],
                'operation':'plan','worlds':worlds,'declared_edit_cost':0.0,'minimum_net_gain':0.0}
        audits=[]
        for index,world in enumerate(plan['world_order']):
            audit=call(f'0{index+1}-audit-{world:04d}','audit',{**params,'worlds':[worlds[index]]})
            assert audit['base_sha256']==sha(base) and audit['public_sha256']==[worlds[index]['expected_public_sha256']]
            assert audit['program_restoration_artifact_verified'] and audit['original_model_bytes_preserved']
            audits.append(audit)
        zero=call('03-guard-zero-declared-cost','guard',{**params,'operation':'roundtrip'})
        assert verify_pair(zero)==pair
        costly=call('04-guard-four-declared-cost','guard',{**params,'operation':'roundtrip','declared_edit_cost':4.0})
        assert verify_pair(costly)==pair
        assert costly['accepted'] is False and costly['quality']['verdict']=='NO_STRICT_VALUE_GAIN'
        assert zero['quality']['complete_requested_cohort_evaluated'] and costly['quality']['complete_requested_cohort_evaluated']
        assert zero['quality']['worlds']==costly['quality']['worlds']
        independent=[];mean_numerator=point(0)
        for index,world in enumerate(plan['world_order']):
            public=json.loads(worlds[index]['public_json'])
            graph=json.loads(gzip.decompress(frozen[f'inputs/world_{world:04d}_GRAPH.json.gz']))
            row,delta=verify_world(model,public,graph,audits[index],zero['quality']['worlds'][index],started+180)
            row['world']=world;independent.append(row);mean_numerator=add(mean_numerator,delta)
        mean=div(mean_numerator,point(2))
        for guard,cost in ((zero,0),(costly,4)):
            net=sub(mean,point(cost))
            reported=guard['quality']['uniform_cohort_mean_net_gain']
            assert point(reported['lo'])[0] <= net[0] <= net[1] <= point(reported['hi'])[0]
            assert guard['accepted']==(guard['quality']['uniform_cohort_mean_net_gain']['lo']>0.0)
            assert guard['quality']['all_state_gross_noninferiority']
            assert guard['quality']['cost_independently_calibrated'] is False
            assert guard['all_state_net_noninferiority_claimed'] is False
        for name,raw in frozen.items():assert read_private(root/name,1048576)==raw,name
        assert read_private(root/'PLAN.json',65536)==plan_bytes
        assert sha(read_private(binary,4000000))==plan['binary']['sha256']
        result.update(status='COMPLETE',source_commit=plan['source_commit'],binary=plan['binary'],
                      plan_sha256=sha(plan_bytes),implementation_sha256=plan['implementation_sha256'],
                      independent_world_readback=independent,mean_gross_gain=encode_band(mean),
                      zero_declared_cost_accepted=zero['accepted'],four_declared_cost_accepted=costly['accepted'],
                      all_state_gross_noninferiority=True,actual_priced_net_gain_qualified=False,
                      exact_stored_row_normalized_law=True,actual_market_law_authenticated=False,
                      normalization_changed_from_historical_raw_law=True,historical_raw_values_used_as_oracle=False,
                      changed_network_words=0,model_training_steps=0,new_random_worlds=0,
                      independent_holdout=False,declared_worlds=plan['world_order'],
                      source_model_and_program_bytes_unchanged=True,production_adoption=False,
                      process_crash_compensation_qualified=False,standalone_native_driver=True,
                      original_program_restoration_verified=True,elapsed_seconds=time.monotonic()-started,
                      driver_cpu_seconds=time.process_time()-cpu_started,children_cpu_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                      host={'platform':platform.platform(),'libc':platform.libc_ver(),'cpu_affinity':[affinity],'fegetround':ctypes.CDLL(None).fegetround()},
                      native_body_calls=3*sum(row['states'] for row in independent),native_additional_head_calls=0,
                      independent_decimal_precision=100,native_calls=calls)
    except BaseException as error:
        result.update(status='FAILED',error=repr(error),native_calls=calls,elapsed_seconds=time.monotonic()-started)
        raise
    finally:
        (output/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'result_sha256':sha((output/'RESULT.json').read_bytes()),
                      'elapsed_seconds':result['elapsed_seconds'],'calls':len(calls)}))


if __name__=='__main__':
    main()
