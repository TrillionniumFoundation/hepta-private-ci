"""Create-only source installation; metadata/AST only, no installed-code imports."""
import ast,base64,gzip,hashlib,io,json,os,signal,stat,sys,time,zipfile,resource
from pathlib import Path
TASK="ndu-q4-joint-policy-parameter-29c21622-v1"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks")/TASK
EXPECTED_MANIFEST="24fb65ee8b018c6d2fca445548392996e0625c42148ebf77758c0b94d0a67a53"
EXPECTED_ZIP={"bytes":970654,"sha256":"6ea9cb6cc35d704f351453736db1cddeff2b5e36e0a6ac44e4411cbf26e6c729"}
EXPECTED_GZIP={"bytes":252568,"sha256":"5b26607e99df2f5a845eac3614709922da3e9c440c02183b335b41e88f9d8928"}
def need(x,m):
    if x is not True:raise ValueError(m)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def parse(b):
    def pairs(v):
        d={}
        for k,x in v:
            need(k not in d,"Duplicate JSON key");d[k]=x
        return d
    def bad(_):raise ValueError("No noninteger JSON")
    return json.loads(b,object_pairs_hook=pairs,parse_float=bad,parse_constant=bad)
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def main():
    start=time.monotonic_ns();end=[start+90*10**9]
    mask={signal.SIGALRM,signal.SIGXCPU,signal.SIGXFSZ}
    def hard(_s,_f):os._exit(124)
    def close():
        old=signal.pthread_sigmask(signal.SIG_BLOCK,mask)
        try:
            end[0]=min(end[0],start+90*10**9,time.monotonic_ns()+30*10**9)
            for sig in mask:signal.signal(sig,hard)
            left=end[0]-time.monotonic_ns()
            if left<=0:hard(None,None)
            signal.setitimer(signal.ITIMER_REAL,left/10**9)
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,old)
    def work(_s,_f):
        close();raise TimeoutError("Source metadata work deadline")
    for sig in mask:signal.signal(sig,work)
    signal.setitimer(signal.ITIMER_REAL,60)
    for k,v in ((resource.RLIMIT_CPU,(30,45)),(resource.RLIMIT_AS,(256<<20,)*2),
                (resource.RLIMIT_FSIZE,(4<<20,)*2),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(k,v)
    cpus=os.sched_getaffinity(0);need(bool(cpus),"Available CPU");os.sched_setaffinity(0,{min(cpus)})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
    made=False;reserved=[0,frozenset()]
    def put(path,b):
        need(type(b)is bytes and len(b)<=3<<20 and reserved[0]+len(b)<=8<<20
            and str(path)not in reserved[1] and len(reserved[1])<96,"Install reservation")
        reserved[:]=[reserved[0]+len(b),reserved[1]|{str(path)}]
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            v=memoryview(b)
            while v:
                n=os.write(fd,v);need(n>0,"Whole source write");v=v[n:]
            os.fsync(fd)
        finally:os.close(fd)
        sync(path.parent);need(path.read_bytes()==b,"Whole install readback")
    try:
        packet=sys.stdin.buffer.read((2<<20)+1)
        need(0<len(packet)<=2<<20,"Full bounded metadata packet")
        obj=parse(packet)
        need(type(obj)is dict and set(obj)=={"schema","archive_gzip_base64"}
            and obj["schema"]=="ndu.q4.joint-source-install-packet.v1","Exact install schema")
        encoded=base64.b64decode(obj["archive_gzip_base64"],validate=True)
        need(pin(encoded)==EXPECTED_GZIP,"Exact compressed source original")
        raw=gzip.decompress(encoded)
        need(pin(raw)==EXPECTED_ZIP and len(raw)<=3<<20,"Exact whole source original")
        members={}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            need(0<len(infos)<=64 and len(infos)==len(set(z.namelist())) and not z.comment
                and sum(x.file_size for x in infos)<=2<<20,"Finite source namespace")
            for x in infos:
                n=x.filename
                need(not x.is_dir() and x.compress_type==zipfile.ZIP_STORED and not x.flag_bits&1 and not x.extra
                    and stat.S_ISREG(x.external_attr>>16) and not n.startswith("/") and "\\"not in n
                    and len(n.encode())<=256 and len(n.split("/"))<=2
                    and all(y not in ("",".","..")for y in n.split("/")) and x.file_size<=1<<20,"Regular source member")
                b=z.read(x);need(len(b)==x.file_size,"Member EOF/CRC");members[n]=b
        mf=members["SOURCE_MANIFEST.json"]
        need(pin(mf)["sha256"]==EXPECTED_MANIFEST,"Unique source manifest")
        manifest=parse(mf)
        need(set(members)==set(manifest["files"])|{"SOURCE_MANIFEST.json"},"Full source closure")
        ast_count=0
        for n,p in manifest["files"].items():
            need(pin(members[n])==p,"Every source byte pin")
            if n.endswith(".py"):ast.parse(members[n],filename=n);ast_count+=1
        need(ROOT==ROOT.resolve() and ROOT.parent.is_dir() and not ROOT.exists(),"New canonical task root")
        ROOT.mkdir(mode=0o700);sync(ROOT.parent);made=True
        source=ROOT/"source_package";source.mkdir(mode=0o700);sync(ROOT)
        put(ROOT/"INSTALL_PACKET.original.json",packet)
        put(ROOT/"CARRIER_SOURCE.zip",raw)
        for n,b in sorted(members.items()):
            target=source/n
            if not target.parent.exists():target.parent.mkdir(mode=0o700);sync(source)
            put(target,b)
        (ROOT/"review_staging").mkdir(mode=0o700);sync(ROOT)
        close()
        result={"schema":"ndu.q4.joint-source-install-result.v1","passed":True,"task":TASK,
                "manifest":pin(mf),"archive":pin(raw),"files":{n:pin(b)for n,b in members.items()},
                "ast_files":ast_count,"new_mathematical_calls":0,"actual":None}
        body=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
        put(ROOT/"INSTALL_RESULT.json",body)
        print(json.dumps({"passed":True,"result":pin(body)},sort_keys=True),flush=True)
        return 0
    except BaseException as exc:
        close()
        result={"schema":"ndu.q4.joint-source-install-failure.v1","passed":False,
                "error_type":type(exc).__name__,"message":str(exc),"reserved_bytes":reserved[0],
                "reserved_names":sorted(reserved[1]),"actual":None}
        if made:
            put(ROOT/"INSTALL_FAILURE.json",(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode())
        print(json.dumps(result,sort_keys=True),file=sys.stderr,flush=True)
        return 1
    finally:close()
if __name__=="__main__":raise SystemExit(main())
