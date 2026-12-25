"""Single-use configured-host admission and original-byte I/O helpers."""
from pathlib import Path
import hashlib,json,os,resource,stat

PROFILE={'schema':'after-only-exact-row-cpu-60-v97','CPU':[45,46],
    'AS':[1073741824,1073741824],'FSIZE':[4194304,4194304],
    'NOFILE':[64,64],'CORE':[0,0],'wall_seconds':60,'affinity_count':1,'minimum_nice':15}

def need(ok,message):
    if not ok:raise ValueError(message)

def canonical(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(path,cap,expected=None,private=True):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,'canonical file')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,'bounded regular file')
        if private:need(a.st_uid==os.geteuid() and not a.st_mode&0o077,'owned private file')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
        need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in
             ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'complete stable bytes')
    if expected is not None:need(pin(raw)=={k:expected[k] for k in ('bytes','sha256')},'frozen bytes')
    return raw

def write_new(path,raw):
    path=Path(path);need(path.parent.resolve(strict=True)==path.parent and len(raw)<=4194304,'bounded private output')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(path,max(1,len(raw)))==raw,'whole output readback')
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)

def identity(pid=None):
    pid=os.getpid() if pid is None else pid
    with open('/proc/'+str(pid)+'/stat','rb') as f:raw=f.read(8192)
    need(len(raw)<8192,'bounded process identity')
    return {'pid':pid,'start_ticks':raw.rsplit(b')',1)[1].split()[19].decode()}

def manifest(path,expected_sha):
    raw=read(path,65536)
    need(hashlib.sha256(raw).hexdigest()==expected_sha,'exact execution manifest')
    obj=json.loads(raw)
    need(obj['schema']=='after-only-exact-row-carrier-v97' and obj['profile']==PROFILE and
         obj['new_solver_calls']==0 and obj['new_model_calls']==0,'frozen after-only job')
    need(len(obj['inputs'])==3 and sum(x['bytes'] for x in obj['inputs'])==3967189,'fixed original input set')
    return obj,raw

def check_sources(obj):
    root=Path(obj['source_root']);observed=[]
    for name,expected in obj['sources'].items():
        need(name==Path(name).name,'source basename')
        raw=read(root/name,65536,expected)
        observed.append(dict(name=name,**pin(raw)))
    exe=obj['interpreter']
    need(os.path.realpath(exe['path'])==exe['path'],'exact executable path')
    read(exe['path'],16777216,exe,private=False)
    return observed

def check_inputs(obj):
    root=Path(obj['input_root']);observed=[]
    for expected in obj['inputs']:
        name=expected['name'];need(name==Path(name).name,'input basename')
        raw=read(root/name,4194304,expected)
        observed.append(dict(name=name,**pin(raw)))
    return observed

def current_resources():
    limits={k:list(resource.getrlimit(getattr(resource,'RLIMIT_'+k))) for k in ('CPU','AS','FSIZE','NOFILE','CORE')}
    need(all(limits[k]==PROFILE[k] for k in limits),'all fixed child limits inherited before imports')
    affinity=sorted(os.sched_getaffinity(0));nice=os.nice(0)
    need(len(affinity)==1 and nice>=15,'one CPU and nonprivileged priority')
    return {'profile':PROFILE,'actual_limits':limits,'affinity':affinity,'nice':nice,'process':identity(),
            'origin':'configured-host subprocess, not a Colab or Kaggle attestation'}
