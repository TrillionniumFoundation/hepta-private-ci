"""Bounded create-only retention and byte identity. No torch dependency."""
import hashlib, io, json, math, os, resource, signal, stat, time, zipfile
from pathlib import Path, PurePosixPath
import nir_contract as C

def require(ok, why):
    if not ok: raise ValueError(why)

def exact(a,b):
    if type(a) is not type(b): return False
    if isinstance(a,dict): return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
    if isinstance(a,(tuple,list)): return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
    return a==b

def sha(raw): return hashlib.sha256(raw).hexdigest()
def pin(raw): return dict(bytes=len(raw),sha256=sha(raw))

def parse(raw):
    def finite(s):
        x=float(s); require(math.isfinite(x),"Nonfinite JSON float"); return x
    def pairs(rows):
        d={}
        for k,v in rows:
            require(k not in d,"Duplicate JSON key"); d[k]=v
        return d
    return json.loads(raw,parse_float=finite,parse_constant=lambda s: (_ for _ in ()).throw(ValueError("Nonfinite constant")),object_pairs_hook=pairs)

def jb(obj): return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def token(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def safe_parents(path):
    path=Path(path); require(path.is_absolute(),"Absolute path required")
    for x in (path.parent,*path.parent.parents):
        s=os.lstat(x); require(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode),"Directory symlink/special")

def read(path,cap,expected=None):
    path=Path(path); safe_parents(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        a=os.fstat(fd); require(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,"Regular single-link bounded source required")
        raw=b""
        while len(raw)<a.st_size:
            part=os.read(fd,min(1024**2,a.st_size-len(raw))); require(bool(part),"Early EOF"); raw+=part
        require(os.read(fd,1)==b"" and token(a)==token(os.fstat(fd)) and token(a)==token(os.stat(path,follow_symlinks=False)),"Unstable file/EOF")
    finally: os.close(fd)
    out=dict(path=str(path),**pin(raw),token=token(a))
    if expected is not None: require(exact(pin(raw),expected),"Whole file pin")
    return raw,out

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def new_directory(path):
    p=Path(path); safe_parents(p); os.mkdir(p,0o700); sync_dir(p.parent); sync_dir(p)

def source_snapshot(root,mf_sha):
    root=Path(root); raw,mp=read(root/"SOURCE_MANIFEST.json",C.SOURCE_MAX)
    require(mp["sha256"]==mf_sha,"Source manifest identity")
    mf=parse(raw); require(mf["schema"]==C.SCHEMA+".source-manifest","Source manifest schema")
    rows=mf["files"]; require(type(rows) is list and len(rows)<C.SOURCE_NAMES_MAX,"Source names cap")
    expected={x["path"] for x in rows}|{"SOURCE_MANIFEST.json"}
    require(len(expected)==len(rows)+1,"Duplicate source path")
    actual=set();result=[];total=0
    for d,ds,fs in os.walk(root,followlinks=False):
        for n in ds: require(stat.S_ISDIR(os.lstat(Path(d)/n).st_mode),"Non-directory source entry")
        for n in fs: actual.add(str((Path(d)/n).relative_to(root)))
    require(actual==expected,"Exact source closure")
    for x in rows:
        rel=PurePosixPath(x["path"]);require(not rel.is_absolute() and ".." not in rel.parts,"Source relative path")
        body,p=read(root/rel,C.SOURCE_MAX,dict(bytes=x["bytes"],sha256=x["sha256"]))
        total+=len(body);require(total<=C.SOURCE_MAX,"Expanded source cap"); result.append(dict(relative=x["path"],**p))
    result.append(dict(relative="SOURCE_MANIFEST.json",**mp))
    return dict(schema=C.SCHEMA+".source-snapshot",manifest_sha256=mf_sha,members=result)

def zip_members(raw,rows):
    require(type(rows) is list and len(rows)<=C.ZIP_MEMBER_LIMIT,"ZIP registry")
    expected={x["path"]:x for x in rows}; require(len(expected)==len(rows),"Duplicate registry")
    result={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(len(z.infolist())==len(rows) and set(z.namelist())==set(expected),"Exact ZIP member set")
        total=0
        for name in sorted(expected):
            i=z.getinfo(name); r=expected[name]; total+=i.file_size
            require(not i.is_dir() and not name.startswith("/") and ".." not in PurePosixPath(name).parts,"ZIP path")
            require(not stat.S_ISLNK(i.external_attr>>16) and not (i.flag_bits&1),"ZIP link/encryption")
            require(i.file_size==r["bytes"] and total<=16*1024**2,"ZIP expanded budget")
            body=z.read(i);require(exact(pin(body),dict(bytes=r["bytes"],sha256=r["sha256"])),"ZIP member complete SHA/CRC")
            result[name]=body
    return result

class Clock:
    def __init__(self,limits):
        self.started=time.monotonic_ns();self.limits=limits
        self.absolute=self.started+limits["absolute_seconds"]*10**9
        self.state=(False,self.absolute)
    def hard(self,*args): os._exit(124)
    def close(self):
        signals={signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM}
        old=signal.pthread_sigmask(signal.SIG_BLOCK,signals)
        try:
            end=min(self.state[1],self.absolute,time.monotonic_ns()+self.limits["close_seconds"]*10**9)
            self.state=(True,end)
            for s in signals: signal.signal(s,self.hard)
            remaining=end-time.monotonic_ns()
            if remaining<=0:self.hard()
            signal.setitimer(signal.ITIMER_REAL,remaining/1e9)
        finally: signal.pthread_sigmask(signal.SIG_SETMASK,old)
    def work_alarm(self,*args):
        self.close();raise TimeoutError("Original work/CPU deadline")
    def setup(self):
        for s in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM):signal.signal(s,self.work_alarm)
        remaining=self.started+self.limits["work_seconds"]*10**9-time.monotonic_ns()
        if remaining<=0:self.work_alarm()
        signal.setitimer(signal.ITIMER_REAL,remaining/1e9)
        resource.setrlimit(resource.RLIMIT_CPU,(self.limits["cpu_soft"],self.limits["cpu_hard"]))
        resource.setrlimit(resource.RLIMIT_AS,(self.limits["address_space_bytes"],self.limits["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(self.limits["archive_bytes"]+2*1024**2,)*2)
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        if hasattr(os,"sched_getaffinity"):
            cpus=os.sched_getaffinity(0);require(bool(cpus),"CPU affinity");os.sched_setaffinity(0,{min(cpus)})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    def record(self):
        r=resource.getrusage(resource.RUSAGE_SELF)
        return dict(start_monotonic_ns=self.started,observed_monotonic_ns=time.monotonic_ns(),
          close_state=list(self.state),absolute_deadline_ns=self.absolute,
          user_seconds=r.ru_utime,system_seconds=r.ru_stime,maxrss_kib=r.ru_maxrss,limits=self.limits)

class Sink:
    def __init__(self,path,cap):
        self.fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);self.cap=cap
        self.state=(0,0,0);self.pos=0
    def write(self,raw):
        n=len(raw);high,requested,calls=self.state
        require(self.pos+n<=self.cap and requested+n<=self.cap+2*1024**2,"Archive nonrefunded reservation")
        self.state=(max(high,self.pos+n),requested+n,calls+1)
        done=0
        while done<n:
            k=os.write(self.fd,memoryview(raw)[done:]);require(k>0,"Short ZIP write");done+=k
        self.pos+=n;return n
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        self.pos=os.lseek(self.fd,offset,whence);require(0<=self.pos<=self.cap,"ZIP seek cap");return self.pos
    def flush(self):os.fsync(self.fd)
    def seekable(self):return True
    def close(self):self.flush();os.close(self.fd)

class Writer:
    def __init__(self,root,limits):
        self.root=Path(root);new_directory(self.root);self.limits=limits;self.state=(0,0);self.files={};self.reserved=set()
    def put(self,name,raw):
        require(type(raw) is bytes,"Bytes only")
        rel=PurePosixPath(name);require(not rel.is_absolute() and ".." not in rel.parts and 1<=len(rel.parts)<=3 and len(name.encode())<=128,"Output path")
        require(name not in self.reserved and len(raw)<=self.limits["file_bytes"],"Exclusive file cap")
        names,total=self.state
        require(names+1<=self.limits["names"] and total+len(raw)<=self.limits["output_bytes"],"Nonrefunded total cap")
        self.state=(names+1,total+len(raw));self.reserved.add(name)
        target=self.root/rel
        for parent in reversed(list(target.parent.parents)):
            if parent==self.root or self.root in parent.parents:
                if not parent.exists():new_directory(parent)
        if target.parent!=self.root and not target.parent.exists():new_directory(target.parent)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view=memoryview(raw);done=0
            while done<len(raw):
                k=os.write(fd,view[done:]);require(k>0,"Short retained write");done+=k
            os.fsync(fd)
        finally:os.close(fd)
        again,p=read(target,self.limits["file_bytes"],pin(raw));require(again==raw,"Retained full bytes")
        sync_dir(target.parent);self.files[name]=pin(raw);return self.files[name]
    def json(self,name,obj):return self.put(name,jb(obj))
    def finish(self,passed,process):
        self.json("PROCESS.json",process)
        indexed=dict(self.files)
        self.json("FILE_INDEX.json",dict(schema=C.SCHEMA+".file-index",members=indexed,reservations=dict(names=self.state[0],bytes=self.state[1],refunds=0)))
        target=self.root/"ORIGINALS.zip";sink=Sink(target,self.limits["archive_bytes"])
        try:
            with zipfile.ZipFile(sink,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
                for name in sorted(self.files):
                    raw,_=read(self.root/name,self.limits["file_bytes"],self.files[name])
                    zi=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_STORED
                    zi.external_attr=(stat.S_IFREG|0o600)<<16;z.writestr(zi,raw)
        finally:sink.close()
        sync_dir(self.root);whole,ap=read(target,self.limits["archive_bytes"])
        with zipfile.ZipFile(io.BytesIO(whole)) as z:
            require(z.namelist()==sorted(self.files),"Retained archive names")
            for name in z.namelist():require(exact(pin(z.read(name)),self.files[name]),"Retained ZIP complete member")
        report=dict(schema=C.SCHEMA+".archive-report",archive={k:ap[k] for k in ("path","bytes","sha256")},
                    members=dict(self.files),write_high_water=sink.state[0],requested_bytes=sink.state[1],write_calls=sink.state[2],reservation_refunds=0)
        self.json("ARCHIVE_REPORT.json",report)
        self.json("RECEIPT.json",dict(schema=C.SCHEMA+".receipt",passed=bool(passed),archive=report["archive"],report=self.files["ARCHIVE_REPORT.json"],result=self.files.get("RESULT.json"),failure=self.files.get("FAILURE.json")))
        return report

def review(raw,role,mf_sha):
    obj=parse(raw);flags=C.PRODUCER_FLAGS if role=="producer" else C.READER_FLAGS
    require(obj["schema"]==C.SCHEMA+"."+role+"-root-review" and obj["source_manifest_sha256"]==mf_sha,"Root source review identity")
    require(type(obj["flags"]) is dict and set(obj["flags"])==set(flags) and all(obj["flags"][f] is True for f in flags),"Root review not admitted")
    return obj

