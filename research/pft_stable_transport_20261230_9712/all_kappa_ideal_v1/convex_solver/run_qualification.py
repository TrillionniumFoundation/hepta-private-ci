"""One bounded child; preserve failures and immutable source identities."""
import hashlib,json,os,pathlib,resource,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parent

def identity(p):
    data=p.read_bytes();return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())

def bindings(freeze):
    got={};mismatches=[]
    for item in freeze['files']:
        value=identity(ROOT/item['path']);got[item['path']]=value
        if value!={k:item[k] for k in ('bytes','sha256')}:mismatches.append(item['path'])
    return dict(checked=got,mismatches=mismatches)

def limits():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(15)
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_CPU,(120,120))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))

def main():
    freeze_path=ROOT/'QUALIFICATION_FREEZE_V1.json'
    freeze=json.loads(freeze_path.read_text())
    out=ROOT/'qualification_v1';out.mkdir(exist_ok=False)
    receipt=dict(schema='hepta.convex-joint.qualification-operator.v1',
        source_before=bindings(freeze),freeze=identity(freeze_path),child_started=False,
        child_reaped=False,timed_out=False,actual_npz_reads=0,model_forwards=0,
        actual_candidate_constructions=0,actual_problem_solves=0)
    if receipt['source_before']['mismatches']:raise RuntimeError('source mismatch before execution')
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.perf_counter()
    with (out/'stdout.log').open('xb') as stdout,(out/'stderr.log').open('xb') as stderr:
        child=subprocess.Popen([sys.executable,'-B',str(ROOT/'test_convex_joint.py'),str(out/'RESULTS.json')],
            cwd=ROOT,env=env,stdout=stdout,stderr=stderr,preexec_fn=limits)
        receipt['child_started']=True
        try:code=child.wait(timeout=120)
        except subprocess.TimeoutExpired:
            receipt['timed_out']=True;child.kill();code=child.wait()
        receipt['child_reaped']=True
    elapsed=time.perf_counter()-started;after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt.update(child_exit_code=code,whole_child_wall_seconds=elapsed,
        whole_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
        whole_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
        child_peak_rss_kib=after.ru_maxrss,source_after=bindings(freeze),
        output_identities={p.name:identity(p) for p in out.iterdir() if p.is_file()},
        limits=dict(cpus=1,address_space_bytes=536870912,cpu_seconds=120,wall_seconds=120,file_bytes=8388608))
    receipt['status']='passed' if code==0 and not receipt['source_after']['mismatches'] else 'failed'
    (out/'OPERATOR.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in receipt.items() if k not in ('source_before','source_after','output_identities')}))
    return 0 if receipt['status']=='passed' else 2

if __name__=='__main__':raise SystemExit(main())
