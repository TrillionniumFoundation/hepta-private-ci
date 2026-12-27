"""Single local read-only selector launch; scientific training/Actor calls forbidden."""
import time
START=time.monotonic();CPU=time.process_time()
from pathlib import Path
import hashlib,json,os,resource,signal,sys,traceback

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
need(len(sys.argv)==3,'explicit protocol path and SHA')
path=Path(sys.argv[1]).resolve();raw=path.read_bytes();digest=sha(raw)
need(digest==sys.argv[2],'exact frozen execution protocol')
p=json.loads(raw);need(p['schema']=='hepta.fresh128-sq-bp4-selector-execution.v1','frozen execution schema')
need(p['limits']=={'CPU_seconds_hard':30,'AS_bytes':536870912,'wall_seconds':60,'CPU_affinity':[0]},'unchanged hard limits')
root=Path(p['execution_root']);need(not root.exists(),'create-only execution root; no automatic retry')
source=path.parent/'source';pins={x['path']:x for x in p['source_files']}
need(set(pins)=={'build_selector.py','phase2_codec.py','io_support.py'},'complete three-source pin set')
for name,pin in pins.items():
    b=(source/name).read_bytes();need((len(b),sha(b))==(pin['bytes'],pin['sha256']),'frozen source '+name)
resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864));os.sched_setaffinity(0,{0})
def expired(signum,frame):raise TimeoutError('whole selector process wall60')
signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,max(.001,60-(time.monotonic()-START)))
code=1;error=None
try:
    worker={'__name__':'selector_worker','__file__':str(source/'build_selector.py')}
    exec(compile((source/'build_selector.py').read_bytes(),str(source/'build_selector.py'),'exec'),worker)
    code=worker['entry'](p,path,digest)
except BaseException as e:error={'error':repr(e),'traceback':traceback.format_exc()}
receipt={'schema':'hepta.fresh128-target-selector-execution-receipt.v1','protocol_sha256':digest,'exit_code':code,
    'error':error,'CPU_seconds':time.process_time()-CPU,'process_total_CPU_seconds':time.process_time(),
    'wall_seconds':time.monotonic()-START,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    'rlimit_cpu':list(resource.getrlimit(resource.RLIMIT_CPU)),'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),
    'automatic_retry':False,'single_process_shared_limits':True,'new_Actor_DP_optimizer_native_entropy':0}
if root.exists():
    b=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
    with (root/'EXECUTION_RECEIPT.json').open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(code)
