"""Lossless endpoint metadata and bounded create-only byte retention.
No generator, codec, target access, interval arithmetic or subprocess at import.
"""
import hashlib,json,os,re,stat,struct
from fractions import Fraction
from pathlib import Path
PROFILE='ndu.digital-endpoint.n2.normalized-utility-four-gross.v1'
ROOT_KEYS=('schema','profile','declaration','source_binding','generation','release','fee_policy','resource_ledger','rows','files','capture_receipt')
KEYS=tuple(('static',i) for i in range(16))+tuple(('paid',m,s) for m in range(4) for s in (-1,1))
PAYOFF_KEYS=(('static',15),)+tuple(('paid',m,s) for m in range(4) for s in (-1,1))
MODES=('T','I','A','V')
WORDS=(16448,3072,16000,12288)
SHAPES=((64,257),(3072,),(16000,),(12288,))
CAPSULE_CAP=32*1024**2
HARD_PAYLOAD_CAP=32768
FILE_CAP=32*1024**2
META_CAP=4*1024**2
MAX_FILES=400
def digest(data):return hashlib.sha256(data).hexdigest()
def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
def sha(value):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}',value) is None:raise ValueError('Exact SHA256 required')
    return value
def word(value):
    if type(value) is not float:raise TypeError('Actual binary64 scalar required')
    raw=struct.pack('<d',value)
    if (int.from_bytes(raw,'little')>>52)&2047==2047:raise ValueError('Finite original word required')
    return {'$f64':raw.hex()}
def project(value):
    if type(value) is float:return word(value)
    if type(value) is Fraction:return {'$ratio':[str(value.numerator),str(value.denominator)]}
    if type(value) is tuple:return {'$tuple':[project(x) for x in value]}
    if type(value) is list:return [project(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):raise TypeError('Explicit ordered key records required')
        return {k:project(v) for k,v in value.items()}
    if value is None or type(value) in (str,int,bool):return value
    raise TypeError('Unregistered endpoint metadata '+type(value).__name__)
def restore(value):
    # This branch is used only in the isolated strict consumer.
    from words import Word
    if type(value) is dict:
        if set(value)=={'$f64'}:return Word(value['$f64'])
        if set(value)=={'$ratio'}:
            n,d=value['$ratio']
            if type(n) is not str or type(d) is not str or len(n)>330 or len(d)>330:raise ValueError('Bounded exact fraction')
            a,b=int(n),int(d)
            if b<=0:raise ValueError('Positive denominator')
            f=Fraction(a,b)
            if str(f.numerator)!=n or str(f.denominator)!=d:raise ValueError('Canonical fraction')
            return f
        if set(value)=={'$tuple'}:return tuple(restore(x) for x in value['$tuple'])
        return {k:restore(x) for k,x in value.items()}
    if type(value) is list:return [restore(x) for x in value]
    if value is None or type(value) in (str,int,bool):return value
    raise TypeError('No plain JSON floats in endpoint problem')
def receipt(value):
    if type(value) is not dict or value.get('durable') is not True or type(value.get('sequence')) is not int or value['sequence']<1:raise ValueError('Complete original durable receipt')
    sha(value.get('sha256'));return dict(value)
def json_document(raw):
    def pairs(items):
        out={}
        for key,value in items:
            if key in out:raise ValueError('Duplicate JSON field')
            out[key]=value
        return out
    def no_float(_):raise ValueError('Only lossless word/fraction JSON is admitted')
    def integer(text):
        if len(text)>330:raise ValueError('Bounded JSON integer')
        return int(text)
    return json.loads(raw,object_pairs_hook=pairs,parse_float=no_float,parse_constant=no_float,parse_int=integer)
def safe_name(name):
    if type(name) is not str or not name or len(name)>180 or re.fullmatch('[A-Za-z0-9_./-]+',name) is None or name.startswith('/') or '\\' in name or any(x in ('','.', '..') for x in name.split('/')):raise ValueError('Bounded relative task path')
    return name
def read_exact(root,info,*,cap=FILE_CAP,materialize=False):
    name=safe_name(info['path'])
    if type(info.get('bytes')) is not int or not 0<=info['bytes']<=cap:raise ValueError('Exact bounded input size')
    sha(info.get('sha256'))
    directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        parts=name.split('/')
        for part in parts[:-1]:
            nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            os.close(directory);directory=nxt
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory)
    finally:os.close(directory)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=cap:raise ValueError('Bounded regular task file')
        if before.st_size!=info['bytes']:raise ValueError('Exact size')
        h=hashlib.sha256();blocks=[];total=0
        while True:
            raw=os.read(fd,1024*1024)
            if not raw:break
            total+=len(raw);h.update(raw)
            if materialize:blocks.append(raw)
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ValueError('Input changed')
        if total!=info['bytes'] or h.hexdigest()!=sha(info['sha256']):raise ValueError('Complete SHA/EOF')
        return b''.join(blocks) if materialize else None
    finally:os.close(fd)
def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
class Files:
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(exist_ok=False);syncdir(self.root.parent)
        self.files=[];self.total=0;self.failed=False
    def put(self,name,data,kind):
        if self.failed:raise RuntimeError('No ACK after storage failure')
        try:
            name=safe_name(name)
            if type(data) is not bytes or len(data)>FILE_CAP or len(self.files)>=MAX_FILES or self.total+len(data)>CAPSULE_CAP:raise ValueError('Endpoint byte/count cap')
            path=self.root/name
            current=self.root
            for part in path.relative_to(self.root).parts[:-1]:
                nxt=current/part
                if not nxt.exists():nxt.mkdir();syncdir(current)
                elif nxt.is_symlink() or not nxt.is_dir():raise ValueError('Task directory only')
                current=nxt
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:
                view=memoryview(data)
                while view:
                    n=os.write(fd,view)
                    if n<=0:raise OSError('Short write')
                    view=view[n:]
                os.fsync(fd)
            finally:os.close(fd)
            syncdir(path.parent)
            info={'path':name,'bytes':len(data),'sha256':digest(data),'kind':kind}
            read_exact(self.root,info)
            self.total+=len(data);self.files.append(info)
            return dict(info)
        except BaseException:self.failed=True;raise
