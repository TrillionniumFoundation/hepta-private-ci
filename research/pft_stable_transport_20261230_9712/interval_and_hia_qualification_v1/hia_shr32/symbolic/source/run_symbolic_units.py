"""One bounded symbolic-unit child, with bounded kill, drain and reap."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
MEMORY=512*1024**2
SOLVER={'name':'Z3','version':'4.15.4',
    'binding_sha256':'47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61',
    'library_sha256':'56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3'}


def snapshot(freeze):
    observed={}
    for name,expected in freeze['files'].items():
        p=ROOT/name
        if p.is_symlink() or not p.is_file():raise ValueError('regular frozen source required')
        data=p.read_bytes();got={'bytes':len(data),'sha256':sha256(data).hexdigest()}
        if got!=expected:raise ValueError('source identity mismatch: '+name)
        observed[name]=got
    return observed


def child_limits():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(60,61))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def collect(child,result):
    try:return child.communicate(timeout=60)
    except subprocess.TimeoutExpired as first:
        result['timed_out']=True;result['kill_group_attempted']=True
        try:os.killpg(child.pid,signal.SIGKILL);result['kill_group_sent']=True
        except ProcessLookupError:result['kill_group_already_absent']=True
        try:return child.communicate(timeout=5)
        except subprocess.TimeoutExpired as second:
            result['bounded_pipe_drain_expired']=True
            # No unbounded communicate/wait follows. Keep available bytes and
            # stop waiting on inherited descriptors before the bounded reap.
            for stream in (child.stdout,child.stderr):
                if stream is not None:stream.close()
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:result['bounded_reap_expired']=True
            return second.output or first.output or b'',second.stderr or first.stderr or b''


def output_identities(output):
    records={}
    for path in sorted(output.iterdir()):
        if path.is_symlink() or not path.is_file():raise ValueError('unexpected output kind')
        if path.stat().st_size>16*1024**2:raise ValueError('output file size cap')
        data=path.read_bytes();records[path.name]={'bytes':len(data),'sha256':sha256(data).hexdigest()}
    return records


def main():
    if len(sys.argv)!=2:raise ValueError('exactly one fresh output path required')
    output=Path(sys.argv[1])
    if not output.is_absolute():raise ValueError('absolute output path required')
    output.mkdir(parents=False,exist_ok=False)
    raw=(ROOT/'SYMBOLIC_UNIT_FREEZE_V1.json').read_bytes();freeze=json.loads(raw)
    result={'schema':'pft971240.hia-shr32-symbolic-unit-operator.v1','status':'prepared',
        'freeze_sha256':sha256(raw).hexdigest(),'child_launch_attempted':False,
        'child_launch_completed':False,'child_terminated':False,'hia_service_requests':0,
        'hia_native_images_built':0,'hia_native_images_executed':0,'source_before':None,
        'requested':{'cpus':1,'address_space_bytes':MEMORY,'cpu_soft_seconds':60,
            'cpu_hard_seconds':61,'child_wall_seconds':60,'kill_drain_seconds':5,'final_reap_seconds':2},
        'sys_executable':sys.executable}
    started=time.perf_counter();r0=resource.getrusage(resource.RUSAGE_CHILDREN);child=None
    try:
        result['source_before']=snapshot(freeze)
        result['child_launch_attempted']=True
        child=subprocess.Popen([sys.executable,'-I','-B',str(ROOT/'test_symbolic_shr32.py'),str(output)],
            cwd=ROOT,env={'PATH':os.environ.get('PATH','')},preexec_fn=child_limits,
            start_new_session=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        result['child_launch_completed']=True
        result['child_pid']=child.pid
        stdout,stderr=collect(child,result)
        result.update(child_terminated=child.poll() is not None,returncode=child.returncode)
        for name,data in [('CHILD_STDOUT.txt',stdout),('CHILD_STDERR.txt',stderr)]:
            with (output/name).open('xb') as f:f.write(data)
        report_path=output/'SYMBOLIC_UNIT_RESULTS_V1.json'
        if not report_path.is_file():raise ValueError('symbolic child returned no report; partial query trace retained')
        report_raw=report_path.read_bytes();report=json.loads(report_raw)
        result.update(report_sha256=sha256(report_raw).hexdigest(),
            reported_query_count=len(report['queries']),reported_counts=report['counts'])
        if result.get('timed_out') or child.returncode!=0 or report['status']!='symbolic_units_passed_full_artifact_chain_pending':
            raise ValueError('symbolic child did not pass')
        observed=report['observed_process']
        if (len(observed['cpu_affinity'])!=1 or observed['address_space_limit']!=[MEMORY,MEMORY]
                or observed['cpu_seconds_limit']!=[60,61] or observed['sys_executable']!=sys.executable):
            raise ValueError('actual child profile mismatch')
        if report['solver_identity']!=SOLVER:raise ValueError('original solver version/binding/library mismatch')
        if (report['methods_run']!=6 or len(report['queries'])!=16 or
            sum(q.get('result')=='unsat' for q in report['queries'])!=13 or
            sum(q.get('result')=='sat' for q in report['queries'])!=3):
            raise ValueError('incomplete query inventory')
        result['status']='symbolic_units_passed_full_artifact_chain_pending'
    except BaseException as exc:
        result['status']='failed';result['error']={'type':type(exc).__name__,'message':str(exc)}
    finally:
        # Also bound cleanup after a non-timeout parent-side exception.
        if child is not None and child.poll() is None:
            result['final_cleanup_attempted']=True
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            except BaseException as exc:result['final_kill_error']=str(exc)
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:result['final_reap_expired']=True
            except BaseException as exc:result['final_reap_error']=str(exc)
        if child is not None:
            result.update(child_terminated=child.poll() is not None,returncode=child.returncode)
            for stream in (child.stdout,child.stderr):
                if stream is not None:
                    try:stream.close()
                    except BaseException:pass
        if result['child_launch_completed'] and not result['child_terminated']:result['status']='failed'
        r1=resource.getrusage(resource.RUSAGE_CHILDREN)
        result['cost']={'wall_seconds':time.perf_counter()-started,
            'child_cpu_seconds':(r1.ru_utime+r1.ru_stime-r0.ru_utime-r0.ru_stime) if result['child_terminated'] else None,
            'child_peak_rss_kib':r1.ru_maxrss if result['child_terminated'] else None,
            'scope':'operator launch-through-output-validation wall; one reaped child CPU/RSS; nested query times not added'}
        try:
            result['source_after']=snapshot(freeze)
            result['source_unchanged']=result['source_before']==result['source_after']
        except BaseException as exc:result['source_unchanged']=False;result['source_error']=str(exc)
        if not result['source_unchanged']:result['status']='failed'
        try:result['output_files_before_operator_receipt']=output_identities(output)
        except BaseException as exc:result['status']='failed';result['output_inventory_error']=str(exc)
        with (output/'SYMBOLIC_UNIT_OPERATOR_V1.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({k:result[k] for k in ['status','source_unchanged','cost']}))
    return 0 if result['status']=='symbolic_units_passed_full_artifact_chain_pending' else 1


if __name__=='__main__':sys.exit(main())
