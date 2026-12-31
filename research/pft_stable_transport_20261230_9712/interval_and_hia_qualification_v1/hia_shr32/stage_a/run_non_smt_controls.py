"""One bounded local non-SMT unit process; no compiler/ELF/HIA service calls."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
MEMORY=512*1024**2


def snapshot(freeze):
    observed={}
    for name,ref in freeze['files'].items():
        p=ROOT/name
        if p.is_symlink() or not p.is_file():raise ValueError('regular source required')
        b=p.read_bytes();got=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
        if got!=ref:raise ValueError('frozen source changed: '+name)
        observed[name]=got
    return observed


def limits():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2))


def main():
    freeze_bytes=(ROOT/'SOURCE_PATCH_FREEZE_V1.json').read_bytes()
    freeze=json.loads(freeze_bytes)
    result=dict(schema='pft971240.hia-shr32-non-smt-operator.v1',status='prepared',
        freeze_sha256=hashlib.sha256(freeze_bytes).hexdigest(),
        child_launch_attempted=False,child_launch_completed=False,child_terminated=False,
        requested=dict(cpus=1,memory_bytes=MEMORY,cpu_seconds_soft=30,cpu_seconds_hard=31,wall_seconds=60),
        hia_service_requests=0,native_images_built=0,native_images_loaded=0,smt_solver_calls=0)
    before={};r0=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter()
    try:
        before=snapshot(freeze)
        result['child_launch_attempted']=True
        child=subprocess.Popen([sys.executable,'-I',str(ROOT/'test_scope_decode.py')],cwd=ROOT,
            env={'PATH':os.environ.get('PATH','')},stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=limits)
        result['child_launch_completed']=True
        try:stdout,stderr=child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill();stdout,stderr=child.communicate();result['timed_out']=True
        result.update(child_terminated=True,returncode=child.returncode)
        for name,data in [('NON_SMT_CHILD_STDOUT.txt',stdout),('NON_SMT_CHILD_STDERR.txt',stderr)]:
            with (ROOT/name).open('xb') as f:f.write(data)
        result['child_stdout_sha256']=hashlib.sha256(stdout).hexdigest()
        result['child_stderr_sha256']=hashlib.sha256(stderr).hexdigest()
        if child.returncode!=0:raise ValueError('unit child did not succeed')
        report_bytes=(ROOT/'NON_SMT_CONTROLS_V1.json').read_bytes();report=json.loads(report_bytes)
        if report['status']!='non_smt_units_passed' or report['smt_tests_run']!=0:
            raise ValueError('unit status/scope mismatch')
        observed=report['observed_process']
        if len(observed['cpu_affinity'])!=1 or observed['address_space_limit']!=[MEMORY,MEMORY] or observed['cpu_seconds_limit']!=[30,31]:
            raise ValueError('actual child process limits mismatch')
        result.update(status='non_smt_units_passed_smt_qualification_pending',
            report_sha256=hashlib.sha256(report_bytes).hexdigest(),methods_run=report['methods_run'],
            required_pinned_z3_qualification_pending=True)
    except BaseException as exc:
        result['error']=dict(type=type(exc).__name__,message=str(exc));result['status']='failed'
        raise
    finally:
        r1=resource.getrusage(resource.RUSAGE_CHILDREN)
        result['child_cost']=dict(wall_seconds=time.perf_counter()-start,
            cpu_seconds=r1.ru_utime+r1.ru_stime-r0.ru_utime-r0.ru_stime,
            peak_rss_kib=r1.ru_maxrss,
            scope='wall is operator launch-through-result-validation; CPU/RSS is exactly one child; not HIA/native or full research cost')
        result['source_before']=before
        try:result['source_after']=snapshot(freeze);result['source_unchanged']=result['source_after']==before
        except BaseException as exc:result['source_unchanged']=False;result['source_error']=str(exc)
        if not result['source_unchanged']:result['status']='failed'
        with (ROOT/'NON_SMT_OPERATOR_V1.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    if result['status']=='failed':raise RuntimeError('post-run source identity check failed')
    print(json.dumps({k:result[k] for k in ['status','methods_run','report_sha256','source_unchanged','child_cost']}))


if __name__=='__main__':main()
