"""Read-only primitives for a new saved-artifact audit, no scientific imports."""
import hashlib,json,math,os,stat,time
from pathlib import Path
MIB=1024**2
CASE=Path('/home/qian-qi/HeptaRuntimeTasks/wsp-pred-fresh-seed-bd719729-v4')
SOURCE_FREEZE_SHA='e600fd84cf249b6ef76debe8a002f1896e4ac5ff79029390e7ac052170c25978'
PROTOCOL_SHA='dad498cc18d6026352453f52f280d85e69c908826e105e6d475e1e5efa4c4791'
ENV_SHA='7801ee48e1dab93e9e9315e837210a4cfd36dcc116d48c13328ad7b816852f0c'
RESULT_SHA='7ab8e7c0ab8470e92e950f740513dc81e4aa7aa3f2d9b27f3fe5cf21cc33396a'
JOB='1a2d1dda2fa-5600-11c7'
COUNTS={'explicit_file_bytes_read':0,'hash_files_completed':0,'JSON_documents_decoded':0,
        'archive_members_checked':0,'source_members_checked':0,'runtime_files_hashed':0,
        'trace_frames':0,'trace_slots':0,'trace_stored_words':0,'baseline_log_slabs':0,
        'saved_records':0,'saved_score_rows_aggregated':0,'pair_metric_values':0}
DEADLINE=None
def need(ok,msg):
    if not ok:raise ValueError(msg)
def tick():
    if DEADLINE is not None:need(time.monotonic()<DEADLINE,'SAVED_AUDIT_ABSOLUTE_DEADLINE')
def unique(pairs):
    d={}
    for k,v in pairs:need(k not in d,'DUPLICATE_JSON_KEY');d[k]=v
    return d
def loads(b):
    def bad(x):raise ValueError('NONFINITE_JSON:'+x)
    result=json.loads(b,object_pairs_hook=unique,parse_constant=bad)
    COUNTS['JSON_documents_decoded']+=1
    return result
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def path(raw):
    need(type(raw) is str and '\0' not in raw,'PATH_STRING')
    p=Path(raw);need(p.is_absolute() and p.resolve()==p,'ABSOLUTE_NO_SYMLINK_PATH')
    return p
def read_part(f,n):
    b=f.read(n);COUNTS['explicit_file_bytes_read']+=len(b);tick();return b
def exact(f,n):
    b=read_part(f,n);need(len(b)==n,'TRUNCATED_SAVED_FILE');return b
def hash_file(p,cap=128*MIB):
    p=path(str(p));s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_size<=cap,'REGULAR_BOUNDED_SAVED_FILE')
    h=hashlib.sha256();n=0
    with p.open('rb') as f:
        need(stamp(os.fstat(f.fileno()))==stamp(s),'SAME_OPENED_INODE')
        while True:
            b=read_part(f,MIB)
            if not b:break
            n+=len(b);need(n<=cap,'READ_CAP');h.update(b)
        need(stamp(os.fstat(f.fileno()))==stamp(s),'FILE_CHANGED_DURING_HASH')
    need(n==s.st_size,'COMPLETE_FILE_READ')
    COUNTS['hash_files_completed']+=1
    return {'bytes':n,'sha256':h.hexdigest()}
def read(p,cap=8*MIB):
    p=path(str(p));s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_size<=cap,'BOUNDED_READ')
    with p.open('rb') as f:
        b=exact(f,s.st_size);need(not read_part(f,1),'TRAILING_CHANGED_FILE')
        need(stamp(os.fstat(f.fileno()))==stamp(s),'FILE_CHANGED_DURING_READ')
    return b
def document(p,cap=8*MIB):return loads(read(p,cap))
def descriptor(d,cap=128*MIB):
    need(type(d) is dict and set(d)=={'path','bytes','sha256'},'EXACT_DESCRIPTOR')
    need(hash_file(d['path'],cap)=={k:d[k] for k in ('bytes','sha256')},'INPUT_DESCRIPTOR_MISMATCH')
    return path(d['path'])
def inventory(root,cap=384*MIB,max_files=512):
    root=path(str(root));need(root.is_dir(),'INPUT_ROOT_DIRECTORY');d={};n=0
    for p in sorted(root.rglob('*')):
        tick();need(not p.is_symlink(),'SYMLINK_IN_INPUT_TREE')
        s=p.lstat()
        if stat.S_ISDIR(s.st_mode):continue
        need(stat.S_ISREG(s.st_mode),'NONREGULAR_INPUT')
        rel=str(p.relative_to(root));v=hash_file(p)
        d[rel]=v;n+=v['bytes']
        need(len(d)<=max_files and n<=cap,'CASE_TREE_BOUNDED')
    return d
def dirsync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(p,b,cap=8*MIB):
    need(len(b)<=cap,'AUDIT_METADATA_FILE_CAP')
    with p.open('xb') as f:
        os.fchmod(f.fileno(),0o600);f.write(b);f.flush();os.fsync(f.fileno())
    dirsync(p.parent)
    return {'bytes':len(b),'sha256':sha(b)}
def at(v,route):
    need(type(route) is list and 1<=len(route)<=32,'BOUNDED_EXPLICIT_JSON_PATH')
    for k in route:
        if k=='@json' and type(v)is str:
            need(len(v)<=2*MIB,'BOUNDED_EMBEDDED_TOOL_JSON');v=loads(v);continue
        if type(v) is dict:need(type(k) is str and k in v,'JSON_FIELD_PATH');v=v[k]
        elif type(v) is list:need(type(k) is int and 0<=k<len(v),'JSON_INDEX_PATH');v=v[k]
        else:raise ValueError('PATH_ENTERS_SCALAR')
    return v
def finite(x):
    need(type(x) in (int,float) and math.isfinite(x),'FINITE_SAVED_SCALAR');return x
