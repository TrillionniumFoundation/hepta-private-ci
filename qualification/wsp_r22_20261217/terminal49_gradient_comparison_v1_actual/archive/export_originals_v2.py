"""Read-only export of one completed fixed GD/Adam experiment; no scientific evaluation."""
import hashlib,json,os,stat,sys,zipfile
from pathlib import Path
SRC=Path("/home/qian-qi/wsp-r22-terminal49-gradient-ef7f2d66edc9-v1/evidence")
OUT=Path("/home/qian-qi/wsp-r22-terminal49-gradient-export-ef7f2d66edc9-v2")
MP={"bytes":20794,"sha256":"c9484f0df799b53329c5b42dc2b5e3321fdc2a7af4ea4791231b59b2cbd85938"}
CP={"bytes":1792,"sha256":"8e4c98038b68d63fd9177042fd972f00a6b9ca4a8dc36030f3048e8dcab16875"}
def need(x,s):
    if not x:raise RuntimeError(s)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(path,p):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size==p["bytes"],"source regular extent")
        with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(p["bytes"]+1)
        z=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"source stable during read")
        need(pin(b)==p,"source complete pin:"+str(path))
        return b
    finally:os.close(fd)
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(path,b):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        n=0
        while n<len(b):
            k=os.write(fd,b[n:]);need(k>0,"positive write");n+=k
        os.fsync(fd)
    finally:os.close(fd)
def main():
    need(not sys.flags.optimize,"non-optimized export entry")
    mb=read(SRC/"MANIFEST.json",MP);cb=read(SRC/"COMPLETE.json",CP)
    m=json.loads(mb);c=json.loads(cb);need(c["manifest"]==MP,"complete chain")
    names=sorted(n for n in m["files"] if "/" not in n or n.startswith(("private/GD/","private/ADAM/")))
    need(len(names)==30,"fixed30 original members")
    files={"MANIFEST.json":mb,"COMPLETE.json":cb}
    for n in names:
        need(not n.startswith("/") and ".." not in Path(n).parts,"safe exact member")
        need(m["files"][n]["bytes"]<=2*1024*1024,"bounded member")
        files[n]=read(SRC/n,m["files"][n])
    need(sum(map(len,files.values()))<4*1024*1024,"bounded original bytes")
    os.umask(0o077);OUT.mkdir(mode=0o700,exist_ok=False);syncdir(OUT.parent)
    started={"source_manifest":MP,"source_complete":CP,"members":len(files),"model_calls":0,"gradient_updates":0}
    create(OUT/"EXPORT_STARTED.json",(json.dumps(started,sort_keys=True,separators=(",",":"))+"\n").encode())
    zp=OUT/"PRIVATE_ORIGINALS.zip"
    with zp.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=False) as z:
            for name,b in sorted(files.items()):
                info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
                z.writestr(info,b)
        f.flush();os.fsync(f.fileno())
    with zipfile.ZipFile(zp,"r") as z:
        need(z.namelist()==sorted(files),"complete ZIP roster")
        need(z.testzip() is None,"complete ZIP CRC")
        for n,b in files.items():need(z.read(n)==b,"ZIP member exact:"+n)
    zb=zp.read_bytes();need(len(zb)<4*1024*1024,"bounded compressed archive")
    receipt={**started,"archive":{"path":str(zp),**pin(zb)},"original_bytes":sum(map(len,files.values())),
             "files":{n:pin(b) for n,b in sorted(files.items())},
             "original_source_files_modified":False,"scientific_rerun":False,"public_git_allowed":False}
    rb=(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
    create(OUT/"EXPORT_COMPLETE.json",rb);syncdir(OUT)
    print(rb.decode(),end="",flush=True)
if __name__=="__main__":main()
