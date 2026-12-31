"""Single-launch stdlib coordinator; never retries a failed replay block."""
from pathlib import Path
import argparse,json,os,resource,shutil,signal,subprocess,sys,time
from diagnostic_common import authorize,checked,pin,canonical

def write(path,value):
    with path.open('xb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())

def disk_bytes(root):return sum(p.stat().st_size for p in root.rglob('*') if p.is_file())

def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
    signal.alarm(60)

def main(args):
    start=time.monotonic();cpu=time.process_time();p,raw=authorize(args.protocol,args.authority)
    resource.setrlimit(resource.RLIMIT_CPU,(60,61))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
    coordinator_resources={'affinity':sorted(os.sched_getaffinity(0)),
        'nice':os.getpriority(os.PRIO_PROCESS,0),'CPU_limit':resource.getrlimit(resource.RLIMIT_CPU),
        'AS_limit':resource.getrlimit(resource.RLIMIT_AS),'FSIZE_limit':resource.getrlimit(resource.RLIMIT_FSIZE)}
    env_receipt=json.loads(checked(p['local_environment_preflight']))
    interpreter=env_receipt['interpreter_executed']  # Preserve the venv entry, not its resolved target.
    if not Path(interpreter).is_absolute():raise ValueError('absolute interpreter')
    root=Path(p['local_execution_identity']['run_root'])
    if root.exists():raise ValueError('single-launch root already exists; inspect, do not rerun')
    if shutil.disk_usage(root.parent).free<p['caps']['total_durable_output_bytes']+p['caps']['disk_reserve_bytes']:
        raise ValueError('durable storage unavailable before launch')
    os.umask(0o077);root.mkdir(mode=0o700)
    write(root/'START.json',{'request_key':p['local_execution_identity']['request_key'],'protocol':pin(raw),
        'interpreter_executed':interpreter,'interpreter_realpath':str(Path(interpreter).resolve()),
        'source_authority':pin(Path(args.authority).read_bytes()),'no_other_host_launch':True,
        'coordinator_resources':coordinator_resources})
    env=os.environ.copy()
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):env[key]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    env['PYTHONINTMAXSTRDIGITS']=str(p['numerical_profile']['integer_decimal_string_digits'])
    here=Path(__file__).resolve().parent;stages=[];status='failed';error=None
    deadline=start+p['caps']['coordinator_wall_deadline_seconds']
    work=[(b['id'],'worker',b) for b in p['worker_blocks']]+[('summary','aggregate',None)]
    try:
        for name,kind,block in work:
            # Planned allowance is a completed-output gate, not an OS quota
            # on all failed writes. Each output/log separately has 4 MiB FSIZE;
            # hard failure may retain partial files and exceed this allowance.
            allowance=((4 if kind=='worker' else 2)<<20)+(256<<10)
            used=disk_bytes(root)
            if used+allowance>p['caps']['total_durable_output_bytes']:raise ValueError('total output allowance')
            if shutil.disk_usage(root).free<allowance+p['caps']['disk_reserve_bytes']:raise ValueError('durable reserve')
            if time.monotonic()>=deadline:raise TimeoutError('coordinator deadline')
            stage=root/name;stage.mkdir(mode=0o700)
            script=here/('diagnostic_worker.py' if kind=='worker' else 'diagnostic_aggregate.py')
            command=[interpreter,str(script),'--protocol',str(Path(args.protocol).resolve()),
                     '--authority',str(Path(args.authority).resolve()),'--output',str(stage)]
            command+=['--block',name] if kind=='worker' else ['--run-root',str(root)]
            before=resource.getrusage(resource.RUSAGE_CHILDREN);phase_start=time.monotonic();timed_out=False
            with (stage/'stdout.txt').open('xb') as out,(stage/'stderr.txt').open('xb') as err:
                process=subprocess.Popen(command,stdout=out,stderr=err,env=env,cwd=str(stage),
                    preexec_fn=child_limits,start_new_session=True)
                try:code=process.wait(timeout=min(65,max(.001,deadline-time.monotonic())))
                except subprocess.TimeoutExpired:
                    timed_out=True;os.killpg(process.pid,signal.SIGKILL);code=process.wait()
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            record={'id':name,'kind':kind,'returncode':code,'outer_timeout':timed_out,
                'child_CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                'all_reaped_children_peak_RSS_KiB':after.ru_maxrss,
                'RSS_scope':'Linux cumulative maximum across all children reaped so far, not an isolated stage peak',
                'wall_seconds':time.monotonic()-phase_start,'outputs':{q.name:pin(q.read_bytes()) for q in sorted(stage.iterdir()) if q.is_file()}}
            stages.append(record);write(stage/'COORDINATOR_RECEIPT.json',record)
            if timed_out or code!=0:raise RuntimeError('stage failed: '+name)
            expected=stage/('OUTPUTS.private.zip' if kind=='worker' else 'RESULT.json')
            if not expected.is_file():raise RuntimeError('stage incomplete: '+name)
            if (stage/'stdout.txt').stat().st_size>65536 or (stage/'stderr.txt').stat().st_size>65536:
                raise ValueError('unexpected diagnostic log volume; retained without trimming')
            if disk_bytes(root)>p['caps']['total_durable_output_bytes']:raise ValueError('durable output cap')
        status='completed'
    except Exception as exc:error={'type':type(exc).__name__,'message':str(exc)}
    result={'schema':'hepta-terminal-development-single-launch-result','request_key':p['local_execution_identity']['request_key'],
        'status':status,'protocol':pin(raw),'stage_attempts':len(stages),'stage_records':stages,'error':error,
        'all_children_CPU_seconds':sum(s['child_CPU_seconds'] for s in stages),
        'coordinator_CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
        'coordinator_resources':coordinator_resources,
        'coordinator_peak_RSS_KiB_at_receipt':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'all_reaped_children_peak_RSS_KiB':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        'durable_output_bytes_before_final_receipt':disk_bytes(root),'no_retry':True,
        'new_public_draws':0,'new_fits':0,'checkpoint_edits':0,'production_adoption':False}
    write(root/'PIPELINE_RESULT.json',result)
    print(json.dumps({'status':status,'pipeline':str(root/'PIPELINE_RESULT.json'),'stages':len(stages)}),flush=True)
    return 0 if status=='completed' else 2

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--authority',required=True)
    raise SystemExit(main(parser.parse_args()))
