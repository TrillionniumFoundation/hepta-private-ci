"""Bounded create-only evidence and phase-specific exact-path reads."""
from pathlib import Path
import gzip,hashlib,io,json,math,os,stat,sys,zlib


def need(ok, message):
    if not ok: raise ValueError(message)


def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()


def parse(raw):
    def pairs(rows):
        out={}
        for key,value in rows:need(key not in out,'duplicate JSON key');out[key]=value
        return out
    def integer(s):need(len(s.lstrip('-'))<=4933,'pre-int digit cap');return int(s)
    def floating(s):
        v=float(s);need(math.isfinite(v),'finite JSON number');return v
    return json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,
        parse_constant=lambda s:need(False,'nonfinite JSON constant'))


def stable(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def path_ok(path):
    p=Path(path);need(p.is_absolute() and '..' not in p.parts,'absolute path')
    for q in (p,*p.parents):need(not q.is_symlink(),'no path symlink')
    return p


class Scope:
    def __init__(self,output,cap):
        self.output=str(path_ok(output));self.cap=cap;self.allowed={};self.runtime=set()
        self.opened=[];self.extent_charged=0;self.enabled=True

    def admit(self,path,identity):
        p=str(path_ok(path));need(set(identity)>= {'bytes','sha256'},'complete input identity')
        value={k:identity[k] for k in ('bytes','sha256')}
        need(type(value['bytes']) is int and value['bytes']>=0,'input extent')
        need(p not in self.allowed or self.allowed[p]==value,'immutable admitted identity')
        self.allowed[p]=value

    def audit(self,event,args):
        if not self.enabled:return
        if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn'):
            raise PermissionError('no phase network or child dispatch')
        if event!='open':return
        target,mode,flags=args
        if isinstance(target,int):target=os.readlink('/proc/self/fd/'+str(target))
        path=os.path.abspath(os.fspath(target));flags=flags or 0
        writing=bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        runtime=path in self.runtime
        directory=bool(flags & os.O_DIRECTORY)
        if writing:
            allowed=path.startswith(self.output+'/') and bool(flags & os.O_EXCL)
        elif directory:
            allowed=path==self.output or path.startswith(self.output+'/')
        else:
            allowed=path in self.allowed or runtime
        need(len(self.opened)<100000,'bounded open ledger')
        self.opened.append(dict(path=path,writing=writing,runtime=runtime,directory=directory,allowed=allowed))
        need(allowed,'closed phase open: '+path)
        if not writing and not directory and not runtime:
            self.extent_charged+=self.allowed[path]['bytes']
            need(self.extent_charged<=self.cap,'sum of opened input extents cap')


class Reader:
    def __init__(self,scope,cap,expand_cap,check):
        self.scope,self.cap,self.expand_cap,self.check=scope,cap,expand_cap,check
        self.charged=self.completed=self.expanded=0;self.rows=[]

    def raw(self,path,identity=None,limit=8<<20):
        self.check();path=path_ok(path);declared=self.scope.allowed.get(str(path))
        need(declared is not None,'read only after explicit admission')
        if identity is not None:need(declared=={k:identity[k] for k in ('bytes','sha256')},'admitted pin')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            before=os.fstat(fd);n=before.st_size
            need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and n==declared['bytes']
                and n<=limit and self.charged+n<=self.cap,'bounded exact regular read')
            self.charged+=n;parts=[];left=n
            while left:
                self.check();part=os.read(fd,min(left,65536));need(bool(part),'no short input')
                parts.append(part);left-=len(part);self.completed+=len(part)
            need(stable(before)==stable(os.fstat(fd))==stable(path.lstat()),'stable descriptor and path')
        finally:os.close(fd)
        raw=b''.join(parts);need(pin(raw)==declared,'whole input SHA')
        self.rows.append(dict(path=str(path),**declared));return raw

    def json(self,path,identity=None):return parse(self.raw(path,identity))

    def expand(self,raw,limit=32<<20):
        self.check();remaining=min(limit,self.expand_cap-self.expanded)
        need(remaining>=0,'remaining decompression capacity')
        dec=zlib.decompressobj(16+zlib.MAX_WBITS);value=dec.decompress(raw,remaining+1)
        self.expanded+=len(value)
        need(len(value)<=remaining and dec.eof and not dec.unconsumed_tail and not dec.unused_data,
            'one complete gzip; one-byte over-cap probe is charged')
        self.check();return value

    def zipped(self,path,identity=None,limit=32<<20):
        return parse(self.expand(self.raw(path,identity),limit))


class Writer:
    def __init__(self,root,scope,cap,reserve,check):
        self.root=path_ok(root);self.scope=scope;self.cap=cap;self.reserve=reserve;self.check=check
        self.used=0;self.files=[];self.names=set();self.root.mkdir(mode=0o700)

    def raw(self,name,raw,terminal=False,limit=8<<20):
        self.check();p=Path(name)
        need(type(raw) is bytes and not p.is_absolute() and '..' not in p.parts and name not in self.names,'unique owned output')
        need(len(raw)<=limit and self.used+len(raw)<=self.cap-(0 if terminal else self.reserve),'pre-write whole-output reserve')
        self.used+=len(raw);self.names.add(name);target=self.root/p
        target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view=memoryview(raw)
            while view:
                n=os.write(fd,view[:65536]);need(n>0,'complete artifact write');view=view[n:]
            os.fsync(fd);need(os.fstat(fd).st_size==len(raw),'complete artifact extent')
        finally:os.close(fd)
        ref=dict(name=name,path=str(target),**pin(raw));self.files.append(ref)
        self.scope.admit(target,ref);return ref

    def json(self,name,value,terminal=False,limit=8<<20):return self.raw(name,encode(value),terminal,limit)

    def zipped(self,name,value):
        raw=encode(value);need(len(raw)<=32<<20,'bounded raw JSON before compression')
        return self.raw(name,gzip.compress(raw,mtime=0))

    def sync(self):
        for p in sorted({self.root}|{Path(x['path']).parent for x in self.files},key=lambda p:len(p.parts),reverse=True):
            fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:os.fsync(fd)
            finally:os.close(fd)


def first_legal(q,mask):
    need(len(q)==len(mask)==6 and all(type(v) is bool for v in mask),'six action axes')
    legal=[i for i,good in enumerate(mask) if good];need(bool(legal),'nonempty mask');best=legal[0]
    for a in legal[1:]:
        if q[a]>q[best]:best=a
    return best


def error_record(exc):
    rows=[];tb=exc.__traceback__
    while tb is not None and len(rows)<24:
        rows.append(dict(filename=tb.tb_frame.f_code.co_filename,line=tb.tb_lineno,name=tb.tb_frame.f_code.co_name));tb=tb.tb_next
    return dict(type=type(exc).__name__,message=str(exc)[:2048],frames=rows,source_lines_not_read=True)
