"""Official private CPU600 entry. Bootstrap verifies bytes; owner runs two separate roles."""
import ast,hashlib,io,json,math,os,resource,signal,stat,sys,time,traceback,zipfile
from pathlib import Path,PurePosixPath
STARTED=time.monotonic_ns()
END=(False,STARTED+560*10**9)
def hard(*_):os._exit(124)
def close():
    global END
    ss={signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ};prior=signal.pthread_sigmask(signal.SIG_BLOCK,ss)
    try:
        END=(True,min(END[1],STARTED+560*10**9,time.monotonic_ns()+60*10**9))
        for s in ss:signal.signal(s,hard)
        remaining=END[1]-time.monotonic_ns()
        if remaining<=0:hard()
        signal.setitimer(signal.ITIMER_REAL,remaining/10**9)
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,prior)
def alarm(*_):close();raise TimeoutError("Original cloud bootstrap deadline")
def need(ok,why):
    if not ok:raise ValueError(why)
def parse(raw):
    def pairs(rows):
        result={}
        for k,v in rows:need(k not in result,"Duplicate JSON key");result[k]=v
        return result
    def reject(s):raise ValueError("No bootstrap JSON floats/constants")
    return json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def token(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(path,cap):
    p=Path(path);need(p.is_absolute() and not any(q.is_symlink() for q in (p,*p.parents)),"No symlink input")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        s=os.fstat(fd);need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<=s.st_size<=cap,"Bounded regular input")
        rows=[];left=s.st_size
        while left:
            b=os.read(fd,min(left,65536));need(bool(b),"Early EOF");rows.append(b);left-=len(b)
        need(os.read(fd,1)==b"" and token(s)==token(os.fstat(fd))==token(p.lstat()),"Stable input/EOF")
        raw=b"".join(rows);return raw,dict(path=str(p),**pin(raw),token=token(s))
    finally:os.close(fd)
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def main():
    for s in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ):signal.signal(s,alarm)
    rem=STARTED+500*10**9-time.monotonic_ns()
    if rem<=0:alarm()
    signal.setitimer(signal.ITIMER_REAL,rem/10**9)
    resource.setrlimit(resource.RLIMIT_CPU,(90,120));resource.setrlimit(resource.RLIMIT_AS,(768<<20,16<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));sys.dont_write_bytecode=True
    try:
        work=Path.cwd();need(work.is_absolute() and work==work.resolve() and str(work).startswith("/content/"),"Official Colab work")
        root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]);need(root.parent==work.parent,"Official input sibling")
        raw,_=read(root/"CARRIER_SOURCE.zip",2<<20);pr,_=read(root/"ROOT_PLAN.json",64<<10);plan=parse(pr)
        own_path=Path(__file__).absolute();own,own_meta=read(own_path,2<<20)
        need(plan["approved"] is True and plan["source_archive"]==pin(raw) and plan["entry"]==pin(own),"Root exact source/entry approval")
        members={}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist();need(len(names)==len(set(names))<64,"Source names")
            mf_raw=z.read("SOURCE_MANIFEST.json");need(hashlib.sha256(mf_raw).hexdigest()==plan["source_manifest_sha256"],"MF SHA")
            mf=parse(mf_raw);expected={r["path"]:r for r in mf["files"]}
            need(len(expected)==len(mf["files"]) and set(names)==set(expected)|{"SOURCE_MANIFEST.json"},"Source exact set")
            total=0
            for n in names:
                rel=PurePosixPath(n);info=z.getinfo(n)
                need(not rel.is_absolute() and ".." not in rel.parts and len(rel.parts)<=12 and len(n.encode())<=256
                     and info.compress_type==zipfile.ZIP_STORED and not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16),"Safe source")
                b=z.read(n);total+=len(b);need(total<=2<<20 and len(b)<=2<<20,"Source expanded cap")
                if n!="SOURCE_MANIFEST.json":need(pin(b)=={k:expected[n][k] for k in ("bytes","sha256")},"Every source SHA/CRC")
                if n.endswith(".py"):ast.parse(b,filename=n)
                members[n]=b
        need(members["COLAB_ENTRY.py"]==own,"Actual entry byte identity")
        source=work/"source_package";os.mkdir(source,0o700);sync(work)
        for n,b in sorted(members.items()):
            p=source/n
            parents=[];q=p.parent
            while q!=source:parents.append(q);q=q.parent
            for q in reversed(parents):
                if not q.exists():os.mkdir(q,0o700);sync(q.parent)
                need(q.is_dir() and not q.is_symlink(),"Safe source directory")
            fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            try:
                v=memoryview(b)
                while v:
                    k=os.write(fd,v);need(k>0,"Source complete write");v=v[k:]
                os.fsync(fd)
            finally:os.close(fd)
            sync(p.parent);need(read(p,2<<20)[0]==b,"Source whole readback")
        sys.path.insert(0,str(source))
        import cloud_owner
        return cloud_owner.run(STARTED,own_path,own,own_meta)
    except BaseException:
        close();sys.stderr.write(traceback.format_exc());sys.stderr.flush();return 1
if __name__=="__main__":
    raise SystemExit(main())

