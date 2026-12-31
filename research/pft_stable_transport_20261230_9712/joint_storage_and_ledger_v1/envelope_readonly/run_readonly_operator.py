"""Bounded actual runner; requires a separately reviewed source/input/context freeze."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def record(path):
    data=path.read_bytes()
    return {'name':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def limits():
    os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    os.nice(15)


def main(args):
    args.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    os.umask(0o077)
    profile={'schema':'hepta.affine-ledger.readonly-operator.v1','status':'failed',
             'child_started':False,'child_terminal_received':False,'freeze_expected':args.freeze_sha256,
             'limits':{'single_cpu':True,'threads':1,'per_process_address_space_bytes':512*1024**2,
                       'root_cpu_seconds':180,'process_group_wall_seconds':180,'per_file_bytes':8*1024**2},
             'candidate_constructions':0,'model_forwards':0,'optimizer_calls':0,'network_distributed_experiments':0}
    child=None;child_started_at=None;child_ended_at=None
    started=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        freeze=record(args.freeze)
        if args.freeze.is_symlink() or freeze['sha256']!=args.freeze_sha256:raise ValueError('source freeze identity')
        source=json.loads(args.freeze.read_text())
        if source.get('schema')!='hepta.affine-ledger.readonly-freeze.v1' or not source.get('qualification',{}).get('passed'):
            raise ValueError('qualified reviewed-source freeze required')
        own=source['files']['run_readonly_operator.py']
        observed=record(Path(__file__))
        if own['sha256']!=observed['sha256'] or own['bytes']!=observed['bytes']:
            raise ValueError('executing operator source changed')
        env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
            NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
        with (args.out/'RUNNER_STDOUT.private.log').open('xb') as stdout,(args.out/'RUNNER_STDERR.private.log').open('xb') as stderr:
            child_started_at=time.perf_counter()
            child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).with_name('run_readonly_ledger.py')),
                '--freeze',str(args.freeze),'--freeze-sha256',args.freeze_sha256,'--out',str(args.out/'audit')],
                stdout=stdout,stderr=stderr,env=env,preexec_fn=limits,start_new_session=True)
            profile.update(child_started=True,child_pid=child.pid)
            try:code=child.wait(timeout=180)
            except subprocess.TimeoutExpired:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                code=child.wait();profile['timeout']=True
            profile.update(child_terminal_received=True,child_exit_code=code)
            child_ended_at=time.perf_counter()
        if code!=0:raise RuntimeError('read-only runner failed')
        public=args.out/'audit/READONLY_LEDGER_PUBLIC.json'
        result=json.loads(public.read_text())
        if result.get('status')!='passed' or not result.get('bound_bytes_unchanged'):
            raise RuntimeError('read-only result failed its binding or comparison gates')
        profile['public']=record(public);profile['status']='passed'
    except BaseException as exc:
        profile['error']={'type':type(exc).__name__,'message':str(exc)}
        if child is not None:
            try:os.killpg(child.pid,signal.SIGKILL);profile['failure_process_group_kill_requested']=True
            except ProcessLookupError:pass
            if child.poll() is None:
                profile['child_exit_code']=child.wait();profile['child_terminal_received']=True
            child_ended_at=time.perf_counter()
    finally:
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        profile.update(whole_operator_wall_seconds=time.perf_counter()-started,
            whole_child_tree_wall_seconds=None if child_started_at is None else (child_ended_at or time.perf_counter())-child_started_at,
            whole_child_tree_cpu_seconds=(usage.ru_utime+usage.ru_stime)-(before.ru_utime+before.ru_stime),
            waited_process_peak_rss_kib=usage.ru_maxrss)
        try:profile['freeze_unchanged']=record(args.freeze)['sha256']==args.freeze_sha256
        except Exception as exc:profile['freeze_unchanged']=False;profile['final_freeze_error']=str(exc)
        if not profile['freeze_unchanged']:profile['status']='failed'
        with (args.out/'READONLY_OPERATOR_RECEIPT.json').open('x') as out:
            out.write(json.dumps(profile,sort_keys=True,indent=2,allow_nan=False)+'\n')
        print(json.dumps(profile,sort_keys=True,indent=2,allow_nan=False))
    return 0 if profile['status']=='passed' else 2


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',type=Path,required=True)
    parser.add_argument('--freeze-sha256',required=True)
    parser.add_argument('--out',type=Path,required=True)
    raise SystemExit(main(parser.parse_args()))
