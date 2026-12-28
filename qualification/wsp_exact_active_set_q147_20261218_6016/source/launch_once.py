"""Bounded single launch of a fixed exact-arithmetic reconstruction."""
from pathlib import Path
import hashlib,json,os,signal,subprocess,sys,time
def sha(b):return hashlib.sha256(b).hexdigest()
def put(p,obj):
    with p.open('xb') as f:f.write((json.dumps(obj,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
BOOT=r"""
import ctypes,os,resource,runpy,signal,sys
parent,cpu=int(sys.argv[1]),int(sys.argv[2]);worker,protocol,digest=sys.argv[3:6]
libc=ctypes.CDLL(None,use_errno=True)
if libc.prctl(1,signal.SIGKILL,0,0,0)!=0:raise OSError(ctypes.get_errno(),'PDEATHSIG')
if os.getppid()!=parent:raise RuntimeError('parent changed')
os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_CPU,(180,180))
resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
sys.dont_write_bytecode=True
sys.argv=[worker,protocol,digest]
runpy.run_path(worker,run_name='__main__')
"""
def main():
    start=time.monotonic();pp=Path(sys.argv[1]);raw=pp.read_bytes();digest=sha(raw)
    if digest!=sys.argv[2]:raise ValueError('protocol SHA')
    p=json.loads(raw);root=Path(p['execution_root'])
    if sha(Path(__file__).read_bytes())!=p['launcher_sha256']:raise ValueError('launcher SHA')
    if sha((root/'source/worker.py').read_bytes())!=p['worker_sha256']:raise ValueError('worker SHA')
    if p['cpu'] not in os.sched_getaffinity(0):raise ValueError('CPU unavailable')
    put(root/'EXECUTION_CLAIM.json',{'protocol_sha256':digest,'one_launch_only':True,'supervisor_pid':os.getpid()})
    child=None;code=None;timed=False;error=None
    try:
        env=dict(os.environ);env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONHASHSEED='0')
        cmd=[sys.executable,'-I','-c',BOOT,str(os.getpid()),str(p['cpu']),str(root/'source/worker.py'),str(pp),digest]
        with (root/'WORKER.stdout').open('xb') as out,(root/'WORKER.stderr').open('xb') as err:
            child=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True,env=env)
            put(root/'WORKER_GROUP.json',{'pid':child.pid,'pgid':child.pid,'cpu':p['cpu'],'CPU_seconds':180,'AS_bytes':1073741824,'wall_seconds':210})
            try:code=child.wait(timeout=max(.001,210-(time.monotonic()-start)))
            except subprocess.TimeoutExpired:
                timed=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait(timeout=5)
    except BaseException as exc:
        error=repr(exc)
        if child is not None and child.poll() is None:
            os.killpg(child.pid,signal.SIGKILL);code=child.wait(timeout=5)
    rp=root/'output/RESULT.json';result=json.loads(rp.read_bytes()) if rp.exists() else None
    receipt={'schema':'hepta.exact-Q147-KKT-supervisor.v1','protocol_sha256':digest,'exit_code':code,'timed_out':timed,'error':error,
      'wall_seconds':time.monotonic()-start,'result_sha256':sha(rp.read_bytes()) if rp.exists() else None,
      'status':result['status'] if result else 'NO_COMPLETE_RESULT','automatic_retry':False}
    for name in ('WORKER.stdout','WORKER.stderr'):
        f=root/name
        if f.exists():receipt[name]={'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())}
    put(root/'SUPERVISOR_RESULT.json',receipt);print(json.dumps(receipt),flush=True)
    return 0 if code==0 and not timed and error is None else 1
if __name__=='__main__':sys.exit(main())
