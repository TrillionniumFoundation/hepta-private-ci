"""Bounded originals, complete normal logs and streaming archive verification."""
import hashlib,json,os,stat,zipfile
from pathlib import Path

def canonical(v):
    return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def parse(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError('Duplicate JSON key')
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
def path_ok(p):
    p=Path(p)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):raise ValueError('Absolute nonsymlink path')
    return p
def token(s):return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def identity(p,cap=64<<20):
    p=path_ok(p);h=hashlib.sha256();n=0
    with p.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError('Bounded single-link original')
        while True:
            b=f.read(1<<20)
            if not b:break
            h.update(b);n+=len(b)
        z=os.fstat(f.fileno())
    if token(a)!=token(z) or n!=a.st_size:raise ValueError('Original changed')
    return {'bytes':n,'sha256':h.hexdigest()}
def read(p,cap=4<<20):
    expected=identity(p,cap)
    with Path(p).open('rb') as f:raw=f.read(cap+1)
    if len(raw)!=expected['bytes'] or hashlib.sha256(raw).hexdigest()!=expected['sha256']:raise ValueError('Complete bounded reread')
    return raw
def write(p,raw):
    p=path_ok(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        view=memoryview(raw)
        while view:
            n=f.write(view)
            if not n:raise OSError('Nonprogressing original write')
            view=view[n:]
        f.flush();os.fsync(f.fileno())
    want={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if identity(p,len(raw))!=want:raise OSError('Saved original readback')
    return want
def save(p,v):return write(p,canonical(v))
def retain_file(out,name,descriptor,cap=4<<20):
    if set(descriptor)!={'path','bytes','sha256'}:raise ValueError('Actual original descriptor')
    raw=read(descriptor['path'],cap);got=write(out/name,raw)
    if got!={k:descriptor[k] for k in ('bytes','sha256')}:raise ValueError('Actual original pin differs')
    return raw
def relative(name):
    if type(name) is not str or name.startswith('/') or any(x in ('','.','..') for x in name.split('/')):raise ValueError('Relative member')
    return name
def normal(status,logs,job):
    if (status.get('job_id')!=job or logs.get('job_id')!=job or status.get('state')!='succeeded'
        or status.get('exit_code')!=0 or status.get('timed_out') is not False
        or status.get('cancelled') is not False or status.get('automatic_retry') is not False
        or status.get('output_complete') is not True or status.get('output_durable') is not True
        or status.get('terminal_publication_confirmed') is not True):raise ValueError('Actual complete successful normal')
    returned={}
    for name in ('stdout','stderr'):
        row=logs[name];raw=bytes.fromhex(row['bytes_hex']);n=len(raw)
        if (row['offset']!=0 or row['next_offset']!=n or row['size']!=n or row['eof'] is not True
            or row['text'].encode()!=raw or status['log_bytes'][name]!={'seen':n,'stored':n}
            or status['log_truncated'][name] is not False or status['log_synced'][name] is not True
            or status['log_errors'][name] is not None):raise ValueError('Whole normal stream identity/EOF')
        returned[name]=raw
    return returned
def archive_verify(path,expected,rows):
    path=Path(path);before=identity(path,384<<20)
    if before!={k:expected[k] for k in ('bytes','sha256')}:raise ValueError('Whole archive pin')
    names=[r['name'] for r in rows]
    if len(names)>256 or len(set(names))!=len(names):raise ValueError('Bounded distinct archive members')
    if 'members' in expected and expected['members']!=len(names):raise ValueError('Actual complete archive member count')
    with zipfile.ZipFile(path) as z:
        if z.namelist()!=names:raise ValueError('Exact complete archive order/set')
        for row in rows:
            relative(row['name']);h=hashlib.sha256();n=0
            with z.open(row['name']) as f:
                while True:
                    b=f.read(1<<20)
                    if not b:break
                    h.update(b);n+=len(b)
                    if n>row['bytes']:raise ValueError('Archive member grew')
            if {'bytes':n,'sha256':h.hexdigest()}!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Member SHA/CRC/EOF')
    if identity(path,384<<20)!=before:raise ValueError('Archive changed')
    return {'archive':str(path),**before,'members':len(rows),'whole_SHA_CRC_EOF':True}
def preserve(out):
    rows=[]
    for p in sorted(out.rglob('*')):
        if p.is_symlink():raise ValueError('Archive symlink')
        if p.is_dir():continue
        rows.append({'name':str(p.relative_to(out)),**identity(p)})
        if len(rows)>240 or sum(r['bytes'] for r in rows)>256<<20:raise ValueError('Output retention cap')
    save(out/'FILE_MANIFEST.json',{'files':rows})
    rows.append({'name':'FILE_MANIFEST.json',**identity(out/'FILE_MANIFEST.json')})
    path=Path(str(out)+'.original.zip')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for row in rows:z.write(out/row['name'],row['name'])
    with path.open('rb') as f:os.fsync(f.fileno())
    return archive_verify(path,identity(path,384<<20),rows)
