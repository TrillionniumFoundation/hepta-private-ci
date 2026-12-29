"""Assemble exact cached UTF8/new blobs plus one exact old source tree.
Standard-library source/metadata only; no candidate import or execution.
The input blob map is an external authoritative handoff, not a Git ref.
"""
from pathlib import Path,PurePosixPath
import argparse,ast,hashlib,json,os,resource,signal,stat,time,traceback,zipfile

OLD="a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4"
CAP=32<<20

def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def git_blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def canonical(v):return (json.dumps(v,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+"\n").encode()
def rel(name):
    p=PurePosixPath(name)
    if type(name) is not str or not name or str(p)!=name or p.is_absolute() or "\\" in name or any(x in (".","..") for x in p.parts):
        raise ValueError("Exact confined relative source name")
    return name
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:os.fsync(fd)
    finally:os.close(fd)
def directory(p,exclusive=False):
    p=Path(p)
    if p.exists() or p.is_symlink():
        if exclusive or p.is_symlink() or not p.is_dir():raise FileExistsError(str(p))
        return
    directory(p.parent);p.mkdir(mode=0o700);sync(p);sync(p.parent)
def read(p):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or not 0<=s.st_size<=CAP:raise ValueError("Bounded regular source")
        parts=[];n=0
        while True:
            b=os.read(fd,1<<20)
            if not b:break
            n+=len(b)
            if n>CAP:raise ValueError("Source cap")
            parts.append(b)
        e=os.fstat(fd)
        if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)!=(e.st_dev,e.st_ino,e.st_size,e.st_mtime_ns) or n!=s.st_size:
            raise ValueError("Whole immutable source EOF")
        return b"".join(parts)
    finally:os.close(fd)
def write(p,b):
    directory(Path(p).parent)
    with Path(p).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    sync(Path(p).parent)
    if read(p)!=b:raise ValueError("Create-only complete readback")
    return pin(b)
def main(a):
    entry=time.monotonic()
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.alarm(120)
    resource.setrlimit(resource.RLIMIT_CPU,(100,110));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report=Path(a.report);directory(report,True)
    write(report/"REQUEST.json",canonical(vars(a)))
    installed={};syntax=[];error=None;archive=None;manifest_pin=None
    try:
        mapraw=read(a.blob_map)
        if hashlib.sha256(mapraw).hexdigest()!=a.blob_map_sha:raise ValueError("Root-pinned complete external blob map")
        write(report/"BLOB_MAP.original.json",mapraw);bm=json.loads(mapraw)
        if bm.get("schema")!="repo-audit.active-mask.new-source-blobs.v1":raise ValueError("Blob map schema")
        source=Path(a.new_files).resolve(strict=True);old=Path(a.inherited_source).resolve(strict=True)
        mraw=read(old/"SOURCE_MANIFEST.json")
        if hashlib.sha256(mraw).hexdigest()!=OLD:raise ValueError("Whole exact inherited Joint R1 MF")
        om=json.loads(mraw)
        if len(om["files"])!=240:raise ValueError("Exactly 240 inherited payloads")
        new=bm["files"]
        if not 12<=len(new)<=64 or "executor/build_source_only.py" not in new:raise ValueError("Complete fixed new-source list")
        values={}
        for n,expected in sorted(new.items()):
            rel(n)
            if n.startswith("dependencies/") or n=="SOURCE_MANIFEST.json":raise ValueError("No overriding original dependency")
            b=read(source/n);b.decode("utf-8",errors="strict")
            if len(b)!=expected["utf8_bytes"] or git_blob(b)!=expected["git_blob_sha1"]:
                raise ValueError("Exact immutable source blob "+n)
            if expected.get("sha256") is not None and pin(b)["sha256"]!=expected["sha256"]:raise ValueError("Source SHA "+n)
            values[n]=b
        if values["executor/build_source_only.py"]!=read(__file__):raise ValueError("The exact inventoried builder")
        for n,p in sorted(om["files"].items()):
            rel(n);b=read(old/n)
            if pin(b)!=p:raise ValueError("Inherited original "+n)
            values["dependencies/joint/"+n]=b
        values["dependencies/joint/SOURCE_MANIFEST.json"]=mraw
        values["metadata/INPUT_FILES.json"]=values["dependencies/joint/metadata/INPUT_FILES.json"]
        if sum(map(len,values.values()))>CAP or len(values)>767:raise ValueError("Whole source size/count")
        dst=Path(a.destination);directory(dst,True)
        for n,b in sorted(values.items()):installed[n]=write(dst/n,b)
        for n,b in sorted(values.items()):
            if n.endswith(".py"):
                tree=ast.parse(b,filename=n);compile(tree,n,"exec",dont_inherit=True)
                syntax.append({"path":n,**pin(b),"AST_compile_only":True})
        mf={"schema":"ndu.active-mask.source-manifest.v1","profile":"ndu.local-raw-flow.real-active-mask.qualification.v1",
            "files":installed,"inherited_joint_manifest_sha256":OLD,"candidate_execution":0}
        manifest_pin=write(dst/"SOURCE_MANIFEST.json",canonical(mf))
        arc=report/"SOURCE_ORIGINALS.zip"
        with arc.open("xb") as f:
            with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_STORED) as z:
                for n in sorted(installed):z.writestr(n,read(dst/n))
                z.writestr("SOURCE_MANIFEST.json",read(dst/"SOURCE_MANIFEST.json"))
            f.flush();os.fsync(f.fileno())
        sync(arc.parent)
        expected=dict(installed);expected["SOURCE_MANIFEST.json"]=manifest_pin
        with zipfile.ZipFile(arc) as z:
            if len(z.namelist())!=len(expected) or set(z.namelist())!=set(expected):raise ValueError("Whole source ZIP namespace")
            for n,p in expected.items():
                if pin(z.read(n))!=p:raise ValueError("Whole source ZIP SHA/CRC/EOF "+n)
        archive={"path":str(arc),**pin(read(arc)),"members":len(expected),"full_crc_sha_eof":True}
    except BaseException as e:error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    result={"schema":"ndu.active-mask.source-build.actual.v1","passed":error is None,"error":error,
        "files":installed,"syntax":syntax,"manifest":manifest_pin,"archive":archive,
        "source_only":True,"candidate_imports":0,"scientific_calls":0,"wall_seconds":time.monotonic()-entry}
    write(report/"RESULT.json",canonical(result))
    print(json.dumps({"passed":result["passed"],"files":len(installed),"AST":len(syntax),"manifest":manifest_pin,"error":error}),flush=True)
    os._exit(0 if result["passed"] else 1)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("new-files","blob-map","blob-map-sha","inherited-source","destination","report"):
        p.add_argument("--"+n,required=True)
    main(p.parse_args())
