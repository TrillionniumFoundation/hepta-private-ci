"""One bounded offline metadata qualification, only after root approval."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import io
import json
import os
import resource
import signal
import sys
import time
import traceback
import unittest


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--protocol',required=True)
    parser.add_argument('--approval',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    protocol_raw=Path(args.protocol).read_bytes()
    protocol=json.loads(protocol_raw)
    approval_raw=Path(args.approval).read_bytes()
    approval=json.loads(approval_raw)
    if (approval.get('execution_authorized') is not True
        or approval.get('protocol_sha256')!=digest(protocol_raw)
        or approval.get('runner_sha256')!=digest(Path(__file__).read_bytes())):
        raise ValueError('APPROVAL_IDENTITY_REQUIRED')
    os.umask(0o077)
    output=Path(args.output)
    output.mkdir(exist_ok=False,parents=True)
    started=time.monotonic();cpu=time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(10,15))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def alarm(_signum,_frame):raise TimeoutError('OFFLINE_ALARM')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(25)
    def snapshot():
        rows=[]
        for entry in protocol['runtime_inputs']:
            path=root/entry['path']
            if path.is_symlink() or not path.is_file():raise ValueError('INPUT_NOT_ORDINARY')
            raw=path.read_bytes()
            actual={'path':entry['path'],'bytes':len(raw),'sha256':digest(raw)}
            if actual!=entry:raise ValueError('INPUT_PIN_MISMATCH:'+entry['path'])
            rows.append(actual)
        return rows
    result={'schema':'cpu600-retirement-offline-qualification-v2','status':'failed',
        'scope':'metadata predicates and synthetic manager receipt; no cloud retirement or scientific outcome',
        'protocol_sha256':digest(protocol_raw),'approval_sha256':digest(approval_raw),
        'cloud_calls':0,'scientific_calls':0,'production_source_writes':0,'ledger_writes':0,
        'actual_provider_inventory_observations':0,'original_event_state':'UNKNOWN_UNCHANGED'}
    stream=io.StringIO()
    try:
        result['before']=snapshot()
        source=root/'tests/test_stage_cpu600_retirement_v2.py'
        spec=importlib.util.spec_from_file_location('offline_stage_cpu600_tests',source)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        suite=unittest.defaultTestLoader.loadTestsFromModule(module)
        test=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
        result.update(unittest_methods=test.testsRun,check_count=len(module.CHECKS),
            checks=module.CHECKS,errors=[str(t) for t,_ in test.errors],
            failures=[str(t) for t,_ in test.failures],actual_source_bound_proofs=module.ACTUAL_PROOFS,
            reconstructed_job_scope='only immutable fields required by phase binding; not an original DB row',
            synthetic_manager_receipt_is_not_live_evidence=True)
        result['after']=snapshot()
        if not test.wasSuccessful() or test.testsRun!=7 or len(module.CHECKS)!=91:
            raise ValueError('OFFLINE_MENU_FAILED')
        result['status']='passed'
    except BaseException as exc:
        result['failure']={'type':type(exc).__name__,'message':str(exc)}
        stream.write(traceback.format_exc())
        try:result['after_failure']=snapshot()
        except BaseException as after:result['after_failure_error']=type(after).__name__
    finally:
        signal.alarm(0)
        result.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            actual_limits={n:list(resource.getrlimit(k)) for n,k in [
                ('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),('FSIZE',resource.RLIMIT_FSIZE)]},
            affinity=sorted(os.sched_getaffinity(0)))
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        (output/'unittest.log').write_text(stream.getvalue(),encoding='utf-8')
        (output/'RESULT.json').write_bytes(raw)
        print(json.dumps({'status':result['status'],'result_bytes':len(raw),
            'result_sha256':digest(raw),'unittest_methods':result.get('unittest_methods'),
            'check_count':result.get('check_count')},sort_keys=True))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
