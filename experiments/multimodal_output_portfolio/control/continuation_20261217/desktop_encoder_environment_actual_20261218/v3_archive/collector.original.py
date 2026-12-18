"""Archive frozen V3 environment evidence, including a failed original run."""
import argparse, hashlib, json, os, platform, resource, signal, sys, time, traceback, zipfile
from pathlib import Path
BASE="/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v3")
LIMIT=10*1024**2
START,OUT=time.monotonic(),None
R={"schema":"hepta.encoder.environment-original-archive.v3","complete":False,"files":[],"science_executed":False}
def need(ok,why):
    if not ok: raise RuntimeError(why)
def stop(sig,frame): raise TimeoutError("ARCHIVE_DEADLINE_OR_SIGNAL")
def stamp(s): return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def identity(p):
    with p.open("rb") as f:
        a=os.fstat(f.fileno());h=hashlib.sha256()
        for b in iter(lambda:f.read(65536),b""): h.update(b)
        z=os.fstat(f.fileno())
    need(stamp(a)==stamp(z),"FILE_CHANGED")
    return {"bytes":a.st_size,"sha256":h.hexdigest()}
class Sink:
    def __init__(self,f): self.f=f
    def write(self,b):
        need(self.f.tell()+len(b)<=LIMIT-65536,"ZIP_WRITE_LIMIT")
        return self.f.write(b)
    def tell(self): return self.f.tell()
    def seek(self,*a):
        x=self.f.seek(*a);need(0<=x<=LIMIT-65536,"ZIP_SEEK_LIMIT");return x
    def flush(self): return self.f.flush()
    def seekable(self): return True
def copy(z,directory,name,pin):
    need(Path(name).name==name and name not in (".",".."),"PLAIN_MEMBER_NAME")
    p=directory/name
    need(not p.is_symlink() and p.resolve().parent==directory,"MEMBER_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);h=hashlib.sha256();count=0
    with os.fdopen(fd,"rb") as src:
        a=os.fstat(src.fileno());need(a.st_size==pin["bytes"],"MEMBER_SIZE")
        with z.open(name,"w") as dst:
            for b in iter(lambda:src.read(65536),b""):
                need(count+len(b)<=pin["bytes"],"GROWING_MEMBER")
                dst.write(b);h.update(b);count+=len(b)
        end=os.fstat(src.fileno())
    need(stamp(a)==stamp(end) and count==pin["bytes"] and h.hexdigest()==pin["sha256"],"MEMBER_IDENTITY")
    R["files"].append({"name":name,"bytes":count,"sha256":h.hexdigest(),"stat":list(stamp(end))})
def main():
    global OUT
    p=argparse.ArgumentParser();p.add_argument("--source-sha256",required=True);p.add_argument("--receipt-sha256",required=True)
    a=p.parse_args()
    need(sys.executable==BASE and platform.python_version()=="3.12.3" and platform.system()=="Linux","BASE")
    need(ROOT.resolve()==ROOT and ROOT.is_dir(),"OWNED_ROOT")
    R["source"]=identity(Path(__file__))
    need(R["source"]["sha256"]==a.source_sha256,"SOURCE")
    directory=ROOT/"evidence";receipt=directory/"environment_receipt.json"
    need(not receipt.is_symlink() and receipt.stat().st_size<=2097152,"RECEIPT_SIZE")
    pin=identity(receipt);need(pin["sha256"]==a.receipt_sha256,"RECEIPT_PIN")
    raw=receipt.read_bytes();need(hashlib.sha256(raw).hexdigest()==a.receipt_sha256,"RECEIPT_CHANGED")
    body=json.loads(raw);need(body["schema"]=="hepta.encoder.desktop-environment-preparation.v3","RECEIPT_SCHEMA")
    pins=body["evidence"].copy()
    need(isinstance(pins,dict) and 1<=len(pins)<=64 and "environment_receipt.json" not in pins,"DECLARED_MEMBERS")
    need(all(type(v["bytes"]) is int and 0<=v["bytes"]<=8388608 for v in pins.values()),"SMALL_MEMBERS")
    pins["environment_receipt.json"]=pin
    need(sum(v["bytes"] for v in pins.values())<=LIMIT,"RAW_INPUT_LIMIT")
    out=ROOT/"environment_original_archive_v1";out.mkdir(mode=0o700);OUT=out
    R.update(upstream_environment_prepared=body["environment_prepared"],upstream_receipt=pin,raw_bytes=sum(v["bytes"] for v in pins.values()))
    partial=OUT/"evidence.zip.partial"
    with partial.open("xb") as f:
        with zipfile.ZipFile(Sink(f),"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
            for name,pin in sorted(pins.items()): copy(z,directory,name,pin)
        f.flush();os.fsync(f.fileno())
    need(identity(receipt)==R["upstream_receipt"],"RECEIPT_CHANGED_AFTER_COPY")
    result=identity(partial);need(result["bytes"]<=LIMIT-65536 and len(R["files"])==len(pins),"COMPLETE_ARCHIVE")
    os.replace(partial,OUT/"evidence.zip")
    R.update(complete=True,archive=result,archive_path=str(OUT/"evidence.zip"))
if __name__=="__main__":
    code=1
    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT): signal.signal(sig,stop)
    signal.setitimer(signal.ITIMER_REAL,50)
    try: main();code=0
    except BaseException as exc: R.update(complete=False,error=repr(exc),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);u=resource.getrusage(resource.RUSAGE_SELF)
        R.update(elapsed_seconds=time.monotonic()-START,cpu_seconds=u.ru_utime+u.ru_stime,maxrss_bytes=u.ru_maxrss*1024)
        raw=(json.dumps(R,sort_keys=True,allow_nan=False)+"\n").encode()
        if OUT is not None:
            try:
                need(len(raw)<=65536,"ARCHIVE_RECEIPT_LIMIT")
                with (OUT/"archive_receipt.json").open("xb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
            except BaseException as exc: R.update(complete=False,publication_error=repr(exc));code=1
        print(json.dumps(R,sort_keys=True,allow_nan=False))
    sys.exit(code)
