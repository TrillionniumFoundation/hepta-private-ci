"""Single-process create-only launcher; one shared CPU/wall/memory budget."""
import time
START=time.monotonic();CPU_START=time.process_time()
import hashlib,io,json,os,resource,signal,sys,zipfile
from pathlib import Path

RUN=Path('/tmp/wsp601614-fixed-head-score-screen-20261218-v2')
BUNDLE=Path('/tmp/wsp601614-fixed-head-score-screen-frozen-20261218-v2.private.zip')
BUNDLE_SHA='b8d7614e93e90baf8ebd20203358557d8a691129a5bff501a2cd9b319df62074'
PROTOCOL_SHA='d2cd8537bbe49fed3385dbf00905fa7bdc3782840f54d64d923c083117acd5fe'

def need(ok,label):
    if not ok:raise ValueError(label)

def save(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with open(path,'xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def expire(signum,frame):raise TimeoutError('complete launcher plus screen wall60 reached')

signal.signal(signal.SIGALRM,expire)
signal.setitimer(signal.ITIMER_REAL,max(.001,60-(time.monotonic()-START)))
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
need(sys.flags.isolated==sys.flags.no_site==1 and sys.dont_write_bytecode,'isolated no-site no-bytecode')
RUN.mkdir(mode=0o700,exist_ok=False)
save(RUN/'EXECUTION_CLAIM.json',{'protocol_sha256':PROTOCOL_SHA,'bundle_sha256':BUNDLE_SHA,
     'pid':os.getpid(),'automatic_retry':False,'single_process_shared_limits':True})
code=1;error=None
try:
    need(BUNDLE.is_file() and not BUNDLE.is_symlink() and BUNDLE.stat().st_size==20191,'exact bounded source archive')
    raw=BUNDLE.read_bytes();need(hashlib.sha256(raw).hexdigest()==BUNDLE_SHA,'source archive SHA')
    destination=RUN/'source_payload';destination.mkdir(mode=0o700)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();need(len(names)==len(set(names))==8,'exact8-file source archive')
        manifest=json.loads(z.read('FROZEN_REVIEW_MANIFEST.json'))
        expected={x['path']:x for x in manifest['files']}
        need(set(names)==set(expected)|{'FROZEN_REVIEW_MANIFEST.json'},'complete archive manifest')
        for name in names:
            rel=Path(name);need(not rel.is_absolute() and '..' not in rel.parts,'contained member')
            data=z.read(name);need(len(data)<=65536,'small source member')
            if name in expected:
                pin=expected[name];need((len(data),hashlib.sha256(data).hexdigest())==(pin['bytes'],pin['sha256']),'source file pin')
            path=destination/rel;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    protocol=destination/'PROTOCOL_FROZEN.json'
    need(hashlib.sha256(protocol.read_bytes()).hexdigest()==PROTOCOL_SHA,'exact frozen protocol')
    p=json.loads(protocol.read_bytes());need(p['execution_root']==str(RUN),'same unique output root')
    save(RUN/'PREPARATION_RECEIPT.json',{'protocol_sha256':PROTOCOL_SHA,'bundle_sha256':BUNDLE_SHA,
         'source_files':p['source_files'],'wall_seconds':time.monotonic()-START,
         'CPU_seconds':time.process_time()-CPU_START,'before_screen':True})
    sys.path.insert(0,str(destination/'source'))
    sys.argv=[str(destination/'source/screen_saved.py'),str(protocol),PROTOCOL_SHA]
    import screen_saved
    # Calling entry intentionally keeps this launcher's single absolute wall
    # timer and shared process limits; no worker, kernel or optimizer child.
    code=screen_saved.entry()
except BaseException as e:
    error=repr(e)
finally:
    result=RUN/'output/RESULT.json'
    save(RUN/'EXECUTION_RECEIPT.json',{'protocol_sha256':PROTOCOL_SHA,'bundle_sha256':BUNDLE_SHA,
         'exit_code':code,'error':error,'wall_seconds':time.monotonic()-START,
         'CPU_seconds':time.process_time()-CPU_START,'process_total_CPU_seconds':time.process_time(),
         'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         'rlimit_cpu':list(resource.getrlimit(resource.RLIMIT_CPU)),
         'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),
         'result_sha256':hashlib.sha256(result.read_bytes()).hexdigest() if result.exists() else None,
         'single_process_shared_limits':True,'automatic_retry':False})
print(json.dumps({'exit_code':code,'error':error,'execution_root':str(RUN)},sort_keys=True),flush=True)
sys.exit(code)
