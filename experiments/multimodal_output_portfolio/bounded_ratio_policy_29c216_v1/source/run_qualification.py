"""Single bounded future ratio-policy qualification; author does not run it."""
import argparse, hashlib, json, math, os, resource, signal, struct, sys, time, traceback, zipfile
from fractions import Fraction
from pathlib import Path

WORK=480.0
CLOSE=60.0
TOTAL=540.0
FRAME=131072
RAW_CAP=16<<20
ZIP_CAP=20<<20
MAX_FILES=16

def project(x):
    if x is None or type(x) in (str,int,bool): return x
    if type(x) is Fraction:return {"$fraction":[str(x.numerator),str(x.denominator)]}
    if type(x) is float:
        if not math.isfinite(x):raise ValueError("Finite metadata/input F64 only")
        return {"$f64le":struct.pack("<d",x).hex()}
    if type(x) is tuple:return {"$tuple":[project(v) for v in x]}
    if type(x) is list:return [project(v) for v in x]
    if type(x) is dict:
        if all(type(k) is str for k in x):return {k:project(v) for k,v in x.items()}
        return {"$map":[[project(k),project(v)] for k,v in x.items()]}
    raise TypeError("Complete explicit JSON projection: "+type(x).__name__)
def encoded(x):return (json.dumps(project(x),sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(p,obj):
    b=encoded(obj)
    if len(b)>512<<10:raise ValueError("Single control cap")
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    sync_dir(p.parent)
    if p.read_bytes()!=b:raise IOError("Control full readback")
    return pin(b)

class Deadline:
    def __init__(self):
        self.start=time.monotonic();self.deadline=self.start+WORK;self.closing=False
        self.close_deadline=None
        signal.signal(signal.SIGALRM,self.alarm);self.check()
    def alarm(self,*_):
        if self.closing:os._exit(124)
        # Arm a non-extendible hard close BEFORE any exception cleanup.
        self.close_phase()
        raise TimeoutError("Predeclared exact-algebra work deadline")
    def check(self):
        remaining=self.deadline-time.monotonic()
        if remaining<=0:
            if self.closing:os._exit(124)
            self.alarm()
        signal.setitimer(signal.ITIMER_REAL,remaining)
    def close_phase(self):
        if self.close_deadline is None:
            self.close_deadline=min(self.start+TOTAL,time.monotonic()+CLOSE)
        self.closing=True
        self.deadline=self.close_deadline
        self.check()

class Journal:
    def __init__(self,path,deadline):
        self.path=path;self.d=deadline;self.f=path.open("xb")
        self.requests=self.returns=self.failures=self.frames=self.bytes=0
        sync_dir(path.parent)
    def append(self,doc):
        self.d.check();b=encoded(doc)
        if len(b)>FRAME or self.frames>=52 or self.bytes+len(b)>8<<20:
            raise ValueError("Fixed complete frame/count/byte cap")
        self.f.write(b);self.f.flush();os.fsync(self.f.fileno())
        self.frames+=1;self.bytes+=len(b)
    def call(self,label,request,fn):
        self.requests+=1
        self.append({"id":self.requests,"label":label,"phase":"request","value":request})
        try:value=fn()
        except BaseException as e:
            self.failures+=1
            self.append({"id":self.requests,"label":label,"phase":"failure",
                         "exception":type(e).__name__,"message":str(e)})
            raise
        self.returns+=1
        self.append({"id":self.requests,"label":label,"phase":"return","value":value})
        return value
    def close(self):
        if not self.f.closed:self.f.flush();os.fsync(self.f.fileno());self.f.close()
        sync_dir(self.path.parent)
        return {"requests":self.requests,"returns":self.returns,"failures":self.failures,
                "frames":self.frames,"bytes":self.bytes}

def source_identity(root,sha):
    b=(root/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(b).hexdigest()!=sha:raise ValueError("Frozen source manifest")
    m=json.loads(b);seen={}
    for name,expected in m["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:raise ValueError("Source name")
        p=root/name
        if p.is_symlink() or not p.is_file():raise ValueError("Regular frozen source")
        value=pin(p.read_bytes())
        if value!=expected:raise ValueError("Source changed: "+name)
        seen[name]=value
    return {"manifest":pin(b),"files":seen}

def main():
    # Cover argument/source/output admission too; never start a fresh deadline
    # after filesystem work. The parent normal also bounds interpreter startup.
    d=Deadline()
    ap=argparse.ArgumentParser()
    ap.add_argument("--source-sha",required=True);ap.add_argument("--output",required=True)
    args=ap.parse_args()
    root=Path(__file__).resolve().parent.parent
    out=Path(args.output)
    if out.exists():raise FileExistsError("Create-only qualification root")
    out.mkdir(parents=False);sync_dir(out.parent)
    if os.statvfs(out).f_bavail*os.statvfs(out).f_frsize<64<<20:
        raise RuntimeError("64 MiB free output volume gate")
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(450,480))
    resource.setrlimit(resource.RLIMIT_FSIZE,(ZIP_CAP,ZIP_CAP))
    journal=None;result=None;primary=None;closing_errors=[];archive=None
    before=None
    try:
        before=source_identity(root,args.source_sha)
        write(out/"SOURCE_BEFORE.json",before)
        write(out/"REQUEST.original.json",{"source_sha":args.source_sha,"output":str(out),
            "matrix":"B01-B09 fixed exact bounded-ratio algebra","expected_requests":26,"expected_returns":22,
            "expected_rejections":4,"models_targets_native_exp_log_tanh_cubic":0})
        journal=Journal(out/"CALLS.original.jsonl",d)
        sys.path.insert(0,str(root/"dependencies"))
        sys.path.insert(0,str(root/"source"))
        import qualification
        result=qualification.qualify(journal.call)
        write(out/"RESULT.original.json",result)
        if (journal.requests,journal.returns,journal.failures,journal.frames)!=(26,22,4,52):
            raise AssertionError("Fixed exact named-call counts")
    except BaseException as e:
        primary={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    finally:
        d.close_phase()
        if journal is not None:
            try:counts=journal.close()
            except BaseException as e:counts=None;closing_errors.append(repr(e))
        else:counts=None
        for label,fn in (
            ("primary",lambda:write(out/"ERROR.original.json",primary) if primary is not None else None),
            ("source_after",lambda:write(out/"SOURCE_AFTER.json",source_identity(root,args.source_sha)))):
            try:d.check();fn();d.check()
            except BaseException as e:closing_errors.append(label+": "+repr(e))
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"work_and_close_elapsed_seconds":time.monotonic()-d.start,
            "cpu_user_seconds":usage.ru_utime,"cpu_system_seconds":usage.ru_stime,
            "max_rss_platform_units":usage.ru_maxrss,"counts":counts,
            "primary":primary,"closing_errors":tuple(closing_errors),
            "metadata_float_encoding":"exact little-endian F64 word tag"}
        try:d.check();write(out/"PROCESS.original.json",process);d.check()
        except BaseException as e:closing_errors.append("process: "+repr(e))
        try:
            d.check();files=sorted(p for p in out.iterdir() if p.is_file())
            if len(files)>MAX_FILES or sum(p.stat().st_size for p in files)>RAW_CAP:
                raise ValueError("Raw complete evidence cap")
            pins={p.name:pin(p.read_bytes()) for p in files}
            zp=out/"ORIGINALS.zip"
            with zipfile.ZipFile(zp,"x",compression=zipfile.ZIP_STORED) as z:
                for p in files:d.check();z.write(p,arcname=p.name)
            d.check()
            if zp.stat().st_size>ZIP_CAP:raise ValueError("Stored archive cap")
            with zipfile.ZipFile(zp) as z:
                if sorted(z.namelist())!=sorted(pins) or z.testzip() is not None:
                    raise ValueError("Complete archive inventory/CRC")
                for name,p in pins.items():
                    d.check()
                    if pin(z.read(name))!=p:raise ValueError("Archive SHA/EOF")
            with zp.open("rb") as f:os.fsync(f.fileno())
            sync_dir(out);archive={"file":zp.name,**pin(zp.read_bytes()),"members":pins}
        except BaseException as e:closing_errors.append("archive: "+repr(e))
        d.check()
        passed=(primary is None and not closing_errors and result is not None
                and result.get("passed") is True and archive is not None
                and counts is not None
                and (counts["requests"],counts["returns"],counts["failures"])==(26,22,4))
        receipt={"schema":"ndu.bounded-ratio-policy.exact-nine.receipt.v1","passed":passed,
            "source_sha256":args.source_sha,"result":None if result is None else pin((out/"RESULT.original.json").read_bytes()),
            "counts":counts,"archive":archive,"primary":primary,"closing_errors":closing_errors,
            "elapsed_seconds":time.monotonic()-d.start,
            "actual_scope":"one new exact ratio-policy qualification; no model/native/targets/sampling/exp/log",
            "no_automatic_retry":True}
        write(out/"RECEIPT.original.json",receipt);d.check()
    # The original absolute closing deadline also covers stdout and shutdown.
    d.check()
    print(json.dumps({"passed":passed,"requests":None if counts is None else counts["requests"],
                      "returns":None if counts is None else counts["returns"],
                      "expected_rejections":None if counts is None else counts["failures"]}),flush=True)
    d.check()
    os._exit(0 if passed else 1)

if __name__=="__main__":raise SystemExit(main())

