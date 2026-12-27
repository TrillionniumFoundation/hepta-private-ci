"""Single owned integration child with fixed resource and measured completion gates."""
import argparse,hashlib,json,os,pathlib,resource,shutil,signal,subprocess,sys,time

def pin(p):
    b=pathlib.Path(p).read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,d):
    with pathlib.Path(p).open('xb') as f:f.write((json.dumps(d,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
def main():
    p=argparse.ArgumentParser();p.add_argument('--request',required=True);p.add_argument('--out',required=True);p.add_argument('--process-out',required=True);a=p.parse_args()
    request=json.loads(pathlib.Path(a.request).read_text());output=pathlib.Path(a.process_out);output.mkdir(parents=True,exist_ok=False)
    assert pin(__file__)==request['inputs']['driver']['identity']
    env=dict(os.environ)
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    argv=[sys.executable,request['inputs']['runner']['path'],'--request',a.request,'--out',a.out]
    freeze={'schema':'hepta.wsp.native-shared-process-freeze.v1','argv':argv,'request':pin(a.request),'started_unix_ns':time.time_ns(),
            'CPU_limit_seconds':120,'wall_limit_seconds':300,'address_space_bytes':2147483648,'file_size_bytes':67108864,
            'minimum_output_free_bytes':536870912,'observed_output_free_bytes':shutil.disk_usage(output).free,
            'numeric_thread_env':{k:env[k] for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')}}
    save(output/'FREEZE.private.json',freeze)
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(120,121));resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
        resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic();code=None;killed=False;error=None
    try:
        if freeze['observed_output_free_bytes']<536870912:raise RuntimeError('insufficient fixed output free space')
        with (output/'stdout.log').open('xb') as out,(output/'stderr.log').open('xb') as err:
            child=subprocess.Popen(argv,stdout=out,stderr=err,env=env,start_new_session=True,preexec_fn=limits)
            try:code=child.wait(timeout=300)
            except subprocess.TimeoutExpired:
                killed=True;os.killpg(child.pid,signal.SIGTERM)
                try:code=child.wait(timeout=5)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);code=child.wait()
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc)}
    after=resource.getrusage(resource.RUSAGE_CHILDREN);elapsed=time.monotonic()-wall
    cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    rp=pathlib.Path(a.out)/'RESULT.public.json';worker=json.loads(rp.read_text()) if rp.exists() else None
    okay=(code==0 and not killed and error is None and cpu<=120 and elapsed<=300 and worker is not None
          and worker['completed'] is True and worker['request']==pin(a.request) and worker['actual_native_calls']==248)
    result={'schema':'hepta.wsp.native-shared-process-result.v1','completed':okay,'CPU_total_seconds':cpu,'wall_seconds':elapsed,
            'exit_code':code,'forced_owned_group_kill':killed,'error':error,'maximum_RSS_KiB':after.ru_maxrss,
            'worker_result':pin(rp) if rp.exists() else None,'request':pin(a.request),'freeze':pin(output/'FREEZE.private.json'),
            'scope':'Entire one child including imports, model arithmetic, native loading, comparisons, serialization and exit.'}
    save(output/'PROCESS_COST.public.json',result);print(json.dumps(result));return 0 if okay else 1
if __name__=='__main__':sys.exit(main())
