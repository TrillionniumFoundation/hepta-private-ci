"""One child, GNU timeout, create-only run; never retries."""
import os, sys, json, time, hashlib, subprocess, signal, resource
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'run_once'
START=time.monotonic()

def descriptor(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def write_json(p,obj):
    b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':str(p.relative_to(ROOT)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    if OUT.exists():raise RuntimeError('ALREADY_HAS_RUN_DIRECTORY_NO_RETRY')
    meta=json.loads((ROOT/'ENVIRONMENT_METADATA.json').read_text())
    freeze=json.loads((ROOT/'SOURCE_FREEZE.json').read_text())
    for p,want in freeze['files'].items():
        if descriptor(ROOT/p)!=want:raise RuntimeError('SOURCE_IDENTITY:'+p)
    for name in ('python','timeout'):
        got=descriptor(Path(meta[name+'_identity']['path']))
        want={k:meta[name+'_identity'][k] for k in ('bytes','sha256')}
        if got!=want:raise RuntimeError('EXECUTABLE_IDENTITY:'+name)
    OUT.mkdir(mode=0o700)
    env=os.environ.copy()
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
        'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[key]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    remaining_success=max(0.001,20.0-(time.monotonic()-START))
    command=[meta['timeout_path'],'--signal=TERM','--kill-after=2s',str(remaining_success)+'s',
        meta['python_executable'],'-I','-B',str(ROOT/'source/run_official_once.py')]
    intent={'schema':'weightloop.official-static-component-execution-intent.v1',
        'single_use_id':'weightloop_reference_component_v1/run_once',
        'command':command,'cpu_affinity':[0],'threads':1,
        'worker_rlimit_as':1073741824,'worker_rlimit_cpu':[15,16],
        'success_wall_s':20,'kill_grace_s':2,
        'source_freeze':descriptor(ROOT/'SOURCE_FREEZE.json'),
        'authorization':'Root explicitly authorized the two official synthetic tests once.',
        'dispatch_count':1,'automatic_retries':0}
    write_json(OUT/'EXECUTION_INTENT.json',intent)
    def child_limits():
        os.sched_setaffinity(0,{0})
        resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
        resource.setrlimit(resource.RLIMIT_CPU,(15,16))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    timed_out=False
    emergency_kill=False
    process=None
    external_error=None
    launch_started=time.monotonic()
    with (OUT/'stdout.log').open('xb') as stdout,(OUT/'stderr.log').open('xb') as stderr:
        try:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_limits)
            try:exit_code=process.wait(timeout=max(0.001,START+22.0-time.monotonic()))
            except subprocess.TimeoutExpired:
                timed_out=True;emergency_kill=True
                os.killpg(process.pid,signal.SIGKILL)
                exit_code=process.wait(timeout=max(0.001,START+22.0-time.monotonic()))
        except BaseException as e:
            external_error={'type':type(e).__name__,'message':str(e)}
            if process is not None and process.poll() is None:
                emergency_kill=True
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                try:process.wait(timeout=max(0.001,START+22.0-time.monotonic()))
                except BaseException:pass
            exit_code=None if process is None else process.returncode
        stdout.flush();os.fsync(stdout.fileno())
        stderr.flush();os.fsync(stderr.fileno())
    elapsed=time.monotonic()-launch_started
    worker=None
    p=OUT/'WORKER_TERMINAL.json'
    if p.exists():worker=json.loads(p.read_text())
    succeeded=(external_error is None and process is not None and exit_code==0
        and not timed_out and time.monotonic()-START<=20.0 and worker is not None and worker['exit_code']==0)
    terminal={'schema':'weightloop.official-static-component-external-terminal.v1',
        'status':'completed' if succeeded else 'failed','external_returncode':exit_code,
        'child_started':process is not None,'child_reaped':process is not None and process.returncode is not None,
        'timeout_observed':timed_out or exit_code in (124,137),'emergency_kill':emergency_kill,
        'external_error':external_error,'process_and_log_fsync_elapsed_s':elapsed,
        'supervisor_elapsed_before_terminal_s':time.monotonic()-START,
        'stdout':descriptor(OUT/'stdout.log'),'stderr':descriptor(OUT/'stderr.log'),
        'worker_terminal':descriptor(p) if p.exists() else None,
        'dispatch_count':1,'automatic_retries':0}
    write_json(OUT/'EXTERNAL_TERMINAL.json',terminal)
    print(json.dumps(terminal,sort_keys=True),flush=True)
    return 0 if succeeded else 1

if __name__=='__main__':
    raise SystemExit(main())
