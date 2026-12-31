"""Single bounded child. Exclusive output creation prevents silent reruns."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
FREEZE = ROOT / 'UNIFORM_INDEPENDENT_FREEZE_V1.json'
RESULT = ROOT / 'UNIFORM_INDEPENDENT_RESULTS_V1.json'
STDERR = ROOT / 'UNIFORM_INDEPENDENT_V1.stderr.log'
RECEIPT = ROOT / 'UNIFORM_INDEPENDENT_OPERATOR_V1.json'


def digest(path):
    data = Path(path).read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def bindings(frozen):
    checked,errors = {},[]
    for name,record in frozen['files'].items():
        try:
            observed = digest(record['path'])
            checked[name] = observed
            if observed['bytes'] != record['bytes'] or observed['sha256'] != record['sha256']:
                errors.append(name+': identity mismatch')
        except Exception as exc:
            errors.append(name+': '+type(exc).__name__+': '+str(exc))
    return dict(checked=checked,errors=errors)


def limits():
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(15)


def main():
    frozen = json.loads(FREEZE.read_text())
    start = time.perf_counter()
    before = bindings(frozen)
    record = dict(schema='hepta.uniform-bound.independent-operator.v1',status='running',
                  freeze=digest(FREEZE),bindings_before=before,child_started=False,
                  limits=dict(address_space_bytes=512*1024**2,cpu_seconds=180,
                              wall_seconds=180,output_bytes_per_file=8*1024**2,
                              cpu_affinity_count=1,thread_environment=1),
                  actual_npz_reads=0,actual_candidate_constructions=0,model_forwards=0,
                  native_model_evaluations=0,optimizer_calls=0,packet_decodes=0)
    if any(p.exists() for p in (RESULT,STDERR,RECEIPT)):
        raise RuntimeError('output already exists: no resubmission permitted')
    exitcode = None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        if before['errors']: raise ValueError('pre-execution frozen identities failed')
        env = os.environ.copy()
        env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                   NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
        with RESULT.open('xb') as out, STDERR.open('xb') as err:
            child_start = time.perf_counter()
            child = subprocess.Popen([sys.executable,str(ROOT/'independent_uniform_oracle_v1.py')],
                                     stdout=out,stderr=err,env=env,preexec_fn=limits)
            record.update(child_started=True,child_pid=child.pid)
            try: exitcode = child.wait(timeout=180)
            except subprocess.TimeoutExpired:
                child.kill()
                exitcode = child.wait()
                record['timeout']=True
            finally: record['whole_child_wall_seconds']=time.perf_counter()-child_start
        record['child_exit_code']=exitcode
        if exitcode != 0: raise RuntimeError('synthetic child did not exit successfully')
        parsed = json.loads(RESULT.read_text())
        if parsed.get('status') != 'passed': raise RuntimeError('synthetic qualification failed')
        record['status']='passed'
    except BaseException as exc:
        record.update(status='failed',error_type=type(exc).__name__,error=str(exc),child_exit_code=exitcode)
    finally:
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record['whole_child_cpu_seconds']=(usage_after.ru_utime+usage_after.ru_stime)-(usage_before.ru_utime+usage_before.ru_stime)
        record['child_peak_rss_kib']=usage_after.ru_maxrss
        record['bindings_after']=bindings(frozen)
        if record['bindings_after']['errors']: record['status']='failed'
        record['output_bindings']={p.name:digest(p) for p in (RESULT,STDERR) if p.is_file()}
        record['whole_operator_wall_seconds']=time.perf_counter()-start
        RECEIPT.write_text(json.dumps(record,sort_keys=True,indent=2,allow_nan=False)+'\n')
        print(json.dumps(record,sort_keys=True,indent=2,allow_nan=False))
    return 0 if record['status']=='passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
