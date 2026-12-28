from pathlib import Path
import hashlib,json,os,resource,subprocess,time
ROOT=Path(__file__).parent
P=ROOT/'PROTOCOL_FROZEN.json'
need='cc05d5aa76737cb1fa3dc1ab21e5fa6785715a5e42686402ad8e20172dae68f4'
assert hashlib.sha256(P.read_bytes()).hexdigest()==need
assert not (ROOT/'output').exists()
argv=['/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3','-I','-B',str(ROOT/'map_and_bound.py'),str(P),need]
env=os.environ.copy()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
request={'argv':argv,'protocol_sha256':need,'automatic_retry':False,'new_optimizer_Actor_DP':0,
         'wall_supervisor_seconds':30,'science_identity':'closed2272_fixed99_readonly_v1'}
def write(name,obj):
    with (ROOT/name).open('xb') as f:f.write((json.dumps(obj,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
write('UNIQUE_LAUNCH_CLAIM.json',request)
begin=time.monotonic();usage=resource.getrusage(resource.RUSAGE_CHILDREN)
with (ROOT/'stdout').open('xb') as out,(ROOT/'stderr').open('xb') as err:
    child=subprocess.Popen(argv,env=env,stdout=out,stderr=err)
    error=None
    try:code=child.wait(timeout=30)
    except subprocess.TimeoutExpired as exc:
        child.kill();code=child.wait();error=repr(exc)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
result={'request':request,'exit_code':code,'error':error,'wall_seconds':time.monotonic()-begin,
        'child_CPU_seconds':after.ru_utime+after.ru_stime-usage.ru_utime-usage.ru_stime,
        'child_maxrss_KiB':after.ru_maxrss,'automatic_retry':False}
for name in ('stdout','stderr'):
    b=(ROOT/name).read_bytes();result[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
write('EXECUTION_RECEIPT.json',result)
print(json.dumps(result,sort_keys=True))
raise SystemExit(code)
