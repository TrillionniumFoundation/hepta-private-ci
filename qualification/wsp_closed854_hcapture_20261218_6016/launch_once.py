"""Original venv, one shared-limit process, one frozen854 capture identity."""
import time
START=time.monotonic();CPU=time.process_time()
from pathlib import Path
import hashlib,io,json,os,resource,shutil,signal,sys,traceback,zipfile

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
need(len(sys.argv)==4,'explicit source bundle, bundle SHA, protocol SHA')
bundle=Path(sys.argv[1]);blob=bundle.read_bytes()
need(0<len(blob)<=262144 and sha(blob)==sys.argv[2],'exact bounded source bundle')
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    names=z.namelist();need(len(names)==len(set(names))<=32,'bounded unique source bundle')
    entries=z.infolist();need(all(not x.is_dir() and not Path(x.filename).is_absolute() and '..' not in Path(x.filename).parts
         and x.file_size<=1<<20 for x in entries) and sum(x.file_size for x in entries)<=2<<20,'safe bounded ordinary members')
    records=json.loads(z.read('SOURCE_BUNDLE_MANIFEST.json'))['files'];pins={x['path']:x for x in records}
    need(len(pins)==len(records) and set(names)==set(pins)|{'SOURCE_BUNDLE_MANIFEST.json'},'complete source bundle manifest')
    contents={}
    for name,pin in pins.items():
        b=z.read(name);need((len(b),sha(b))==(pin['bytes'],pin['sha256']),'bundle member identity '+name);contents[name]=b
    raw=contents['PROTOCOL_FROZEN.json'];need(sha(raw)==sys.argv[3],'frozen capture protocol')
    p=json.loads(raw);need(p['schema']=='hepta.closed854-original-Actor-capture-execution.v1','one intended capture protocol')
    root=Path(p['execution_root']);need(str(root)=='/tmp/wsp601614-fresh128-closed854-hcapture-20261218-v1' and not root.exists(),'unique create-only execution identity')
    need(p['limits']=={'CPU_seconds_hard':30,'AS_bytes':536870912,'wall_seconds':60,'output_bytes':67108864,
         'minimum_free_bytes':16777216,'original_affinity':list(range(48))},'unchanged shared limits and original affinity')
    need(p['required_real_Actor_calls']==854 and p['old_H_rows_reused']==1387,'frozen capture scope')
    need(shutil.disk_usage('/tmp').free>=p['limits']['minimum_free_bytes'],'original-host output space')
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
    resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864));os.sched_setaffinity(0,set(range(48)))
    need(sorted(os.sched_getaffinity(0))==list(range(48)),'exact original effective affinity')
    def expired(signum,frame):raise TimeoutError('capture shared-process wall60')
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,max(.001,60-(time.monotonic()-START)))
    root.mkdir(mode=0o700);payload=root/'source_payload';payload.mkdir()
    for name,b in contents.items():write(payload/name,b)
    write(payload/'SOURCE_BUNDLE_MANIFEST.json',z.read('SOURCE_BUNDLE_MANIFEST.json'))
write(root/'LAUNCH_CLAIM.json',canonical({'bundle_sha256':sha(blob),'protocol_sha256':sha(raw),'automatic_retry':False,
      'required_real_Actor_calls':854,'old_H_rows_reused':1387,'before_worker_new_Actor':0})+b'\n')
code=1;error=None;worker={}
try:
    sys.path.insert(0,str(payload/'source'))
    worker={'__name__':'closed854_capture_worker','__file__':str(payload/'source/capture_hidden.py')}
    exec(compile(contents['source/capture_hidden.py'],str(payload/'source/capture_hidden.py'),'exec'),worker)
    code=worker['entry'](p,payload,sha(raw))
except BaseException as e:error={'error':repr(e),'traceback':traceback.format_exc()}
result_path=root/'output/RESULT.json'
receipt={'schema':'hepta.closed854-capture-execution-receipt.v1','protocol_sha256':sha(raw),'bundle_sha256':sha(blob),
    'exit_code':code,'error':error,'counts':worker.get('COUNTS',{}),'CPU_seconds':time.process_time()-CPU,
    'process_total_CPU_seconds':time.process_time(),'wall_seconds':time.monotonic()-START,
    'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    'rlimit_cpu':list(resource.getrlimit(resource.RLIMIT_CPU)),'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),
    'result_sha256':sha(result_path.read_bytes()) if result_path.is_file() else None,
    'automatic_retry':False,'single_process_shared_limits':True,'original_affinity_preserved':sorted(os.sched_getaffinity(0))==list(range(48))}
write(root/'EXECUTION_RECEIPT.json',(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(code)
