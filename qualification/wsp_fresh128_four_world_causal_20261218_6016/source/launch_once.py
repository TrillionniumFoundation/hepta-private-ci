"""One bounded saved-data attribution launch; retain failure and never retry."""
from pathlib import Path
import hashlib,json,os,signal,subprocess,sys,time
def sha(b):return hashlib.sha256(b).hexdigest()
def put(p,obj):
    with p.open('xb') as f:f.write((json.dumps(obj,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
BOOT=r'''
from pathlib import Path
import ctypes,os,resource,runpy,signal,sys
parent,cpu=int(sys.argv[1]),int(sys.argv[2]);worker,protocol,digest=sys.argv[3:6]
libc=ctypes.CDLL(None,use_errno=True)
if libc.prctl(1,signal.SIGKILL,0,0,0)!=0:raise OSError(ctypes.get_errno(),'PDEATHSIG')
if os.getppid()!=parent:raise RuntimeError('parent changed')
os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(worker).parent))
sys.argv=[worker,protocol,digest]
runpy.run_path(worker,run_name='__main__')
'''
def main():
    start=time.monotonic();pp=Path(sys.argv[1]);raw=pp.read_bytes();digest=sha(raw)
    if digest!=sys.argv[2]:raise ValueError('protocol SHA')
    p=json.loads(raw);root=Path(p['execution_root'])
    if sha(Path(__file__).read_bytes())!=p['source_pins']['launch_once.py']['sha256']:raise ValueError('launcher SHA')
    if p['cpu'] not in os.sched_getaffinity(0):raise ValueError('CPU unavailable')
    if (root/'output').exists():raise ValueError('prior output exists')
    put(root/'EXECUTION_CLAIM.json',{'protocol_sha256':digest,'supervisor_pid':os.getpid(),'single_launch':True})
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    child=None;code=None;error=None;timeout=False
    try:
        cmd=[sys.executable,'-I','-c',BOOT,str(os.getpid()),str(p['cpu']),str(root/'source/run_saved_four.py'),str(pp),digest]
        with (root/'WORKER.stdout').open('xb') as out,(root/'WORKER.stderr').open('xb') as err:
            child=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=err,env=env,start_new_session=True)
            try:code=child.wait(timeout=max(.001,60-(time.monotonic()-start)))
            except subprocess.TimeoutExpired:timeout=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait(timeout=5)
    except BaseException as e:
        error=repr(e)
        if child is not None and child.poll() is None:os.killpg(child.pid,signal.SIGKILL);code=child.wait(timeout=5)
    result=root/'output/RESULT.json'
    receipt={'schema':'four-exposed-world-saved-attribution-execution.v1','protocol_sha256':digest,'exit_code':code,'timed_out':timeout,'error':error,'wall_seconds':time.monotonic()-start,'automatic_retry':False,
      'new_Actor_DP_optimizer_entropy':0,'limits':{'CPU_hard_seconds':30,'AS_bytes':536870912,'wall_seconds':60,'one_CPU':p['cpu']},'result_sha256':sha(result.read_bytes()) if result.exists() else None}
    put(root/'EXECUTION_RECEIPT.json',receipt);print(json.dumps(receipt),flush=True)
    return 0 if code==0 and not timeout and error is None else 1
if __name__=='__main__':sys.exit(main())
