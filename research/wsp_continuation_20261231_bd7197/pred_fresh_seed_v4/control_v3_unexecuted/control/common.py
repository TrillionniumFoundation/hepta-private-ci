"""Bounded metadata helpers; no candidate, sampling or scoring imports."""
import hashlib,json,os,stat,time
from pathlib import Path

MIB=1024**2
PACKAGE=Path(__file__).resolve().parents[1]

def need(ok,message):
    if not ok:raise ValueError(message)

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'DUPLICATE_JSON_KEY');out[k]=v
    return out

def loads(raw):
    def bad(s):raise ValueError('NONFINITE_JSON_CONSTANT:'+s)
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad)

def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()

def exact_path(raw):
    need(type(raw) is str and '\x00' not in raw,'PATH_STRING')
    p=Path(raw);need(p.is_absolute() and p.resolve()==p,'ABSOLUTE_NO_SYMLINK_PATH')
    return p

def identity(p,limit=128*MIB):
    p=Path(p);st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_size<=limit,'BOUNDED_REGULAR_FILE')
    h=hashlib.sha256();n=0
    with p.open('rb') as f:
        need((os.fstat(f.fileno()).st_dev,os.fstat(f.fileno()).st_ino)==(st.st_dev,st.st_ino),'OPENED_SAME_INODE')
        for block in iter(lambda:f.read(MIB),b''):
            n+=len(block);need(n<=limit,'READ_BYTE_BOUND');h.update(block)
        after=os.fstat(f.fileno())
    need((after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)==(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns) and n==st.st_size,'FILE_CHANGED_DURING_READ')
    return {'bytes':n,'sha256':h.hexdigest()}

def read_desc(d,limit=8*MIB):
    need(type(d) is dict and set(d)=={'path','bytes','sha256'},'EXACT_DESCRIPTOR')
    p=exact_path(d['path']);need(identity(p,limit)=={k:d[k] for k in ('bytes','sha256')},'DESCRIPTOR_MISMATCH')
    raw=p.read_bytes();need(len(raw)==d['bytes'] and sha(raw)==d['sha256'],'READBACK_IDENTITY')
    return raw

def create(p,raw):
    p=Path(p);need(len(raw)<=8*MIB,'METADATA_FILE_CAP')
    with p.open('xb') as f:
        os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    fsync_dir(p.parent)
    return {'path':str(p),**identity(p,8*MIB)}

def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def package_check(expected_sha):
    p=PACKAGE/'SOURCE_FREEZE.v3.json';raw=p.read_bytes()
    need(len(raw)<=65536 and sha(raw)==expected_sha,'SOURCE_FREEZE_IDENTITY')
    f=loads(raw);need(f['schema']=='hepta.pred-fresh-seed-source-freeze.v3','FREEZE_SCHEMA')
    seen=set()
    for x in f['files']:
        rel=x['path'];parts=Path(rel).parts
        need(not Path(rel).is_absolute() and '..' not in parts and rel not in seen,'UNIQUE_SAFE_RELATIVE_FILE')
        seen.add(rel);p=PACKAGE/rel
        need(p.resolve()==p and identity(p)=={k:x[k] for k in ('bytes','sha256')},'FROZEN_SOURCE_OR_INPUT_CHANGED')
    actual=set()
    for p in PACKAGE.rglob('*'):
        need(not p.is_symlink(),'PACKAGE_SYMLINK')
        if p.is_file():actual.add(str(p.relative_to(PACKAGE)))
    need(actual==seen|{'SOURCE_FREEZE.v3.json'},'EXACT_PACKAGE_CLOSURE')
    return f

def runtime_check(entries):
    need(type(entries) is list and 1<=len(entries)<=8192,'BOUNDED_RUNTIME_CLOSURE')
    total=0;seen=set()
    for d in entries:
        p=exact_path(d['path']);need(str(p) not in seen,'UNIQUE_RUNTIME_PATH');seen.add(str(p))
        got=identity(p,128*MIB);need(got=={k:d[k] for k in ('bytes','sha256')},'RUNTIME_FILE_CHANGED')
        total+=got['bytes'];need(total<=512*MIB,'RUNTIME_CLOSURE_BYTE_CAP')
    return {'files':len(entries),'bytes':total,'all_hashes_equal':True}

def tree_sizes(root):
    total=count=0
    for p in Path(root).rglob('*'):
        need(not p.is_symlink(),'OUTPUT_SYMLINK')
        if p.is_file():
            st=p.stat();need(st.st_size<=128*MIB,'OUTPUT_PER_FILE_CAP')
            total+=st.st_size;count+=1
            need(total<=512*MIB and count<=512,'OUTPUT_COMPLETE_WORK_CAP')
    return {'files':count,'bytes':total}

def require_interpreter(snapshot):
    import sys,platform
    need(sys.implementation.name=='cpython' and sys.version==snapshot['python_version'],'PINNED_PYTHON_VERSION')
    need(sys.platform=='linux' and sys.byteorder=='little' and platform.machine()=='x86_64','LINUX_X86_64_LITTLE_ENDIAN')
    p=Path(sys.executable).resolve();need(str(p)==snapshot['resolved_executable'],'PINNED_EXECUTABLE_PATH')
    need(identity(p)==snapshot['executable_identity'],'PINNED_EXECUTABLE_BYTES')
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME'):
        need(not os.environ.get(key),'UNBOUND_LOADER_ENVIRONMENT:'+key)
