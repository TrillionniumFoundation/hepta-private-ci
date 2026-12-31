"""Bounded point-oracle synthetic qualification with inherited reviewed cleanup."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import types

ROOT = Path(__file__).resolve().parent
CLEANUP_SOURCE = ROOT.parent / 'all_kappa_storage_aggregate_v1/aggregate_operator_v2.py'
CLEANUP_SHA = '64ca23e486dfe3ab7c3f23d34f7324a830064b22beb50149d6af1ea61bdc601c'
NAMES = ['point_oracle.py', 'test_point_oracle.py', 'THEORY_ZH.md', 'qualification_operator.py']
PROFILE = {'cpus':1, 'threads':1, 'address_space_bytes':536870912, 'file_bytes':67108864, 'cpu_seconds':30, 'wall_seconds':40}


def identities():
    result = {}
    for name in NAMES:
        data = (ROOT / name).read_bytes()
        result[name] = {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    for name in ['convex_joint.py','frozen_scalar.py']:
        data=(ROOT.parent/'joint_convex_readonly_v1/solver_source'/name).read_bytes()
        result['old_reference:'+name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    data = CLEANUP_SOURCE.read_bytes()
    result['inherited_cleanup_helper'] = {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    if result['inherited_cleanup_helper']['sha256'] != CLEANUP_SHA:
        raise ValueError('reviewed cleanup helper identity mismatch')
    return result, data


def constrain():
    os.setsid(); os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for kind, value in [(resource.RLIMIT_AS,536870912),(resource.RLIMIT_FSIZE,67108864),
                        (resource.RLIMIT_CPU,30),(resource.RLIMIT_CORE,0)]:
        resource.setrlimit(kind,(value,value))


def main():
    output = ROOT / 'qualification_v1'; output.mkdir(exist_ok=False)
    start, self0, child0 = time.monotonic(), resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {'schema':'hepta.distributed-point-oracle.qualification-operator.v1','status':'starting','profile':PROFILE,
        'subprocess_attempted':0,'subprocess_started':0,'subprocess_completed':0,'automatic_science_retry':False,
        'real_NPZ_reads':0,'model_forwards':0,'actual_candidate_constructions':0,'actual_bound_instantiations':0,
        'qualification_identity':'pft971240-point-oracle-qualification-20261231-v1',
        'physical_network_measured':False,'initial_distribution_measured':False}
    process, helper, child_start = None, None, None
    try:
        before, cleanup_data = identities(); receipt['source_before'] = before
        protocol_data=(ROOT/'QUALIFICATION_PROTOCOL_V1.json').read_bytes()
        protocol=json.loads(protocol_data)
        if protocol['schema']!='hepta.point-oracle.qualification-protocol.v1' or protocol['sources']!=before:
            raise ValueError('qualification protocol/source identity mismatch')
        receipt['protocol_identity']={'bytes':len(protocol_data),'sha256':hashlib.sha256(protocol_data).hexdigest()}
        helper = types.ModuleType('frozen_cleanup_helper'); helper.__file__ = str(CLEANUP_SOURCE)
        exec(compile(cleanup_data,str(CLEANUP_SOURCE),'exec'),helper.__dict__)
        environment = {k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','TZ')}
        environment.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        receipt['subprocess_attempted'] += 1; child_start = time.monotonic()
        with (output/'CONTROLS.json').open('wb') as stdout, (output/'STDERR.private.txt').open('wb') as stderr:
            process = subprocess.Popen([sys.executable,'-B',str(ROOT/'test_point_oracle.py')],stdout=stdout,stderr=stderr,env=environment,preexec_fn=constrain)
            receipt['subprocess_started'] += 1
            try:
                code = process.wait(timeout=40); receipt['subprocess_completed'] += 1
            except subprocess.TimeoutExpired:
                receipt['wall_timeout_observed'] = True
                raise TimeoutError('qualification child wall limit exceeded')
        receipt['exit_code'] = code
        after, _ = identities(); receipt['source_after'] = after
        receipt['sources_unchanged'] = after == before and (ROOT/'QUALIFICATION_PROTOCOL_V1.json').read_bytes()==protocol_data
        if not receipt['sources_unchanged']: raise RuntimeError('qualified source changed')
        controls = json.loads((output/'CONTROLS.json').read_text())
        receipt['counts'] = controls['counts']; receipt['control_status'] = controls['status']
        receipt['status'] = 'passed' if code == 0 and controls['status'] == 'passed' else 'failed'
    except BaseException as error:
        receipt.update(status='failed',error_type=type(error).__name__,error=str(error))
    finally:
        if helper is not None: helper.cleanup_child(process,receipt)
        else: receipt.update(cleanup_attempted=False,terminal_unknown=False,child_handle_available=False)
        child_end = time.monotonic()
        if receipt['terminal_unknown']: receipt['status'] = 'failed'
        child1, self1 = resource.getrusage(resource.RUSAGE_CHILDREN), resource.getrusage(resource.RUSAGE_SELF)
        receipt['whole_child_cost'] = {'wall_seconds':None if child_start is None else child_end-child_start,
            'cpu_user_seconds':None if receipt['terminal_unknown'] else child1.ru_utime-child0.ru_utime,
            'cpu_system_seconds':None if receipt['terminal_unknown'] else child1.ru_stime-child0.ru_stime,
            'peak_rss_kib':None if receipt['terminal_unknown'] else child1.ru_maxrss,
            'complete_child_cost_available':not receipt['terminal_unknown'],
            'scope':'entire new controls child including interpreter and serialization, through bounded reap; inner time is nested'}
        receipt['operator_main_cost'] = {'wall_seconds':time.monotonic()-start,'cpu_user_seconds':self1.ru_utime-self0.ru_utime,
            'cpu_system_seconds':self1.ru_stime-self0.ru_stime,'scope':'operator main excluding own interpreter startup; child CPU excluded'}
        receipt['artifacts'] = {}
        for name in ['CONTROLS.json','STDERR.private.txt']:
            path=output/name
            if path.exists():
                data=path.read_bytes();receipt['artifacts'][name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        (output/'OPERATOR_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
