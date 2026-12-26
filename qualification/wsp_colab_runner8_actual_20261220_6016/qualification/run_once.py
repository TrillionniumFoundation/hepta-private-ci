"""Create-only parent for one admitted eight-case offline suite."""
import hashlib,json,os,resource,signal,subprocess,sys,time
from pathlib import Path

def save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())

def main():
    assert len(sys.argv)==3
    protocol=Path(sys.argv[1]).resolve();raw=protocol.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==sys.argv[2]
    p=json.loads(raw);root=protocol.parent
    assert p['schema']=='hepta.private-chunk-runner-contract-functional-protocol.v1' and p['case_count']==8
    assert p['CPU_soft_seconds']==5 and p['CPU_hard_seconds']==6 and p['wall_seconds']==15
    assert p['address_space_bytes']==268435456 and p['maximum_executions']==1 and p['automatic_retry'] is False
    for name,pin in p['files'].items():
        body=(root/name).read_bytes()
        assert (len(body),hashlib.sha256(body).hexdigest())==(pin['bytes'],pin['sha256']),name
    out=Path(p['execution_directory']);out.mkdir(mode=0o700)
    save(out/'EXECUTION_CLAIM.json',{'protocol_sha256':sys.argv[2],'pid':os.getpid(),'maximum_executions':1})
    save(out/'PARENT_PINS_VERIFIED.json',p['files'])
    available=sorted(os.sched_getaffinity(0));assert available
    def bounds():
        os.setsid();os.sched_setaffinity(0,{available[0]});os.setpriority(os.PRIO_PROCESS,0,15)
        for key,value in {resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(268435456,268435456),
            resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}.items():
            resource.setrlimit(key,value)
    argv=[sys.executable,'-I','-S','-u',str(root/'child_once.py'),str(protocol),sys.argv[2]]
    save(out/'LAUNCH_INTENT.json',{'argv':argv,'CPU':[5,6],'AS_bytes':268435456,'wall_seconds':15,
         'affinity':[available[0]],'nice':15,'new_cases':p['case_names']})
    started=time.monotonic();usage0=resource.getrusage(resource.RUSAGE_CHILDREN);process=None;timeout=False;error=None
    with (out/'stdout.log').open('xb') as stdout,(out/'stderr.log').open('xb') as stderr:
        try:
            process=subprocess.Popen(argv,cwd=out,stdout=stdout,stderr=stderr,preexec_fn=bounds)
            save(out/'CHILD_PID.json',{'pid':process.pid})
            try:process.wait(timeout=max(0.001,15-(time.monotonic()-started)))
            except subprocess.TimeoutExpired:
                timeout=True;os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=3)
        except BaseException as exc:
            error=type(exc).__name__
            if process is not None and process.poll() is None:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=3)
    usage1=resource.getrusage(resource.RUSAGE_CHILDREN)
    streams={}
    for name in ('stdout.log','stderr.log'):
        body=(out/name).read_bytes();streams[name]={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
    receipt={'schema':'hepta.private-chunk-runner-contract-functional-execution.v1','protocol_sha256':sys.argv[2],
      'child_returncode':None if process is None else process.returncode,'timeout':timeout,'launch_error':error,
      'Popen_stage_wall_seconds':time.monotonic()-started,'child_cpu_user_seconds':usage1.ru_utime-usage0.ru_utime,
      'child_cpu_system_seconds':usage1.ru_stime-usage0.ru_stime,'streams':streams,'automatic_retry':False,
      'source_only_until_this_unique_call':True,'cloud_or_science_calls':0}
    save(out/'EXECUTION_RECEIPT.json',receipt);print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if process is not None and process.returncode==0 and not timeout and error is None else 2

if __name__=='__main__':sys.exit(main())
