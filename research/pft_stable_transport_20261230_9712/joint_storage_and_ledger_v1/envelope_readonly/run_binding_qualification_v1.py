"""One bounded synthetic binding qualifier; never follows actual NPZ profile paths."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
FREEZE=ROOT/'READONLY_QUALIFICATION_FREEZE_V1.json'
RESULT=ROOT/'QUALIFICATION_RESULTS_V1.json'
STDERR=ROOT/'QUALIFICATION_V1.stderr.log'
RECEIPT=ROOT/'QUALIFICATION_OPERATOR_V1.json'


def record(path):
    data=Path(path).read_bytes();return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def inspect(freeze):
    observed,errors={},{}
    for key,row in freeze['files'].items():
        try:
            if Path(row['path']).suffix=='.npz':raise ValueError('qualification freeze may not include NPZ paths')
            seen=record(row['path']);observed[key]=seen
            if seen['bytes']!=row['bytes'] or seen['sha256']!=row['sha256']:raise ValueError('source identity mismatch')
        except Exception as exc:errors[key]={'type':type(exc).__name__,'message':str(exc)}
    return {'observed':observed,'errors':errors}


def limits():
    os.umask(0o077);os.nice(15)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))


def main():
    if any(p.exists() for p in (RESULT,STDERR,RECEIPT,ROOT/'qualification_v1')):
        raise RuntimeError('prior qualification exists; no resubmission')
    frozen=json.loads(FREEZE.read_text());start=time.perf_counter()
    checked=inspect(frozen)
    result={'schema':'hepta.affine-ledger.binding-qualification-operator.v1','status':'failed',
        'freeze':record(FREEZE),'before':checked,'actual_npz_opened':0,'actual_candidates':0,
        'model_forwards':0,'network_distributed_experiments':0,'child_started':False,
        'limits':{'single_cpu':True,'threads':1,'address_space_bytes':512*1024**2,
                  'cpu_seconds':180,'group_wall_seconds':180,'per_file_bytes':8*1024**2}}
    usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    child=None;child_start=None;child_end=None
    try:
        if checked['errors']:raise RuntimeError('pre-execution source binding failed')
        env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
            NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
        with RESULT.open('xb') as out,STDERR.open('xb') as err:
            child_start=time.perf_counter()
            child=subprocess.Popen([sys.executable,'-B',str(ROOT/'test_readonly_binding_v1.py')],
                stdout=out,stderr=err,env=env,preexec_fn=limits,start_new_session=True)
            result.update(child_started=True,child_pid=child.pid)
            try:code=child.wait(timeout=180)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL);code=child.wait();result['timeout']=True
            child_end=time.perf_counter();result['exit_code']=code
        if code!=0:raise RuntimeError('qualification child failed')
        parsed=json.loads(RESULT.read_text())
        if parsed.get('status')!='passed':raise RuntimeError('qualification case failure')
        result['status']='passed'
    except BaseException as exc:
        result['error']={'type':type(exc).__name__,'message':str(exc)}
        if child is not None:
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            if child.poll() is None:result['exit_code']=child.wait()
            child_end=time.perf_counter()
    finally:
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(whole_child_tree_wall_seconds=None if child_start is None else (child_end or time.perf_counter())-child_start,
            whole_child_tree_cpu_seconds=(usage.ru_utime+usage.ru_stime)-(usage_before.ru_utime+usage_before.ru_stime),
            waited_process_peak_rss_kib=usage.ru_maxrss,whole_operator_wall_seconds=time.perf_counter()-start)
        result['after']=inspect(frozen)
        if result['after']['errors']:result['status']='failed'
        result['outputs']={p.name:record(p) for p in (RESULT,STDERR) if p.is_file()}
        with RECEIPT.open('x') as out:out.write(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
        print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
