"""One exclusive bounded qualification invocation; no automatic retries."""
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
FREEZE=ROOT/'ENVELOPE_LEDGER_FREEZE_V1.json'
RESULT=ROOT/'ENVELOPE_LEDGER_RESULTS_V1.json'
STDERR=ROOT/'ENVELOPE_LEDGER_V1.stderr.log'
RECEIPT=ROOT/'ENVELOPE_LEDGER_OPERATOR_V1.json'


def digest(path):
    data=Path(path).read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def bindings(freeze):
    checked,errors={},[]
    for name,record in freeze['files'].items():
        try:
            seen=digest(record['path']);checked[name]=seen
            if seen['bytes']!=record['bytes'] or seen['sha256']!=record['sha256']:
                errors.append(name+': identity mismatch')
        except Exception as exc:errors.append(name+': '+type(exc).__name__+': '+str(exc))
    return dict(checked=checked,errors=errors)


def limits():
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(15)


def main():
    if any(p.exists() for p in (RESULT,STDERR,RECEIPT)):
        raise RuntimeError('existing qualification output; no resubmission permitted')
    frozen=json.loads(FREEZE.read_text())
    started=time.perf_counter()
    before=bindings(frozen)
    record=dict(schema='hepta.affine-ledger.qualification-operator.v1',status='running',
                freeze=digest(FREEZE),bindings_before=before,child_started=False,
                limits=dict(address_space_bytes=512*1024**2,cpu_seconds=180,wall_seconds=180,
                            output_bytes_per_file=8*1024**2,cpu_affinity_count=1,thread_environment=1),
                actual_npz_reads=0,actual_candidate_constructions=0,model_forwards=0,
                optimizer_calls=0,network_distributed_experiments=0)
    usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    code=None
    try:
        if before['errors']:raise RuntimeError('pre-execution source freeze failed')
        env=os.environ.copy()
        env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                   NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
        with RESULT.open('xb') as out,STDERR.open('xb') as err:
            child_started=time.perf_counter()
            child=subprocess.Popen([sys.executable,'-B',str(ROOT/'run_qualification_cases_v1.py')],
                                   stdout=out,stderr=err,env=env,preexec_fn=limits,start_new_session=True)
            record.update(child_started=True,child_pid=child.pid)
            try:code=child.wait(timeout=180)
            except subprocess.TimeoutExpired:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                code=child.wait();record.update(timeout=True,process_group_kill_requested=True)
            finally:record['whole_child_tree_wall_seconds']=time.perf_counter()-child_started
        record['child_exit_code']=code
        if code!=0:raise RuntimeError('qualification child did not exit successfully')
        result=json.loads(RESULT.read_text())
        if result.get('status')!='passed':raise RuntimeError('qualification sections did not pass')
        record['status']='passed'
    except BaseException as exc:
        record.update(status='failed',error_type=type(exc).__name__,error=str(exc),child_exit_code=code)
    finally:
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        record['whole_child_tree_cpu_seconds']=(usage.ru_utime+usage.ru_stime)-(usage_before.ru_utime+usage_before.ru_stime)
        record['waited_child_peak_rss_kib']=usage.ru_maxrss
        record['bindings_after']=bindings(frozen)
        if record['bindings_after']['errors']:record['status']='failed'
        record['outputs']={p.name:digest(p) for p in (RESULT,STDERR) if p.is_file()}
        record['whole_operator_wall_seconds']=time.perf_counter()-started
        with RECEIPT.open('x') as out:out.write(json.dumps(record,sort_keys=True,indent=2,allow_nan=False)+'\n')
        print(json.dumps(record,sort_keys=True,indent=2,allow_nan=False))
    return 0 if record['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
