"""Single authorized synthetic qualification; this entry cannot read actual305."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import os
import resource
import signal
import sys
import sysconfig
import time
import traceback
import types


def serial(value):
    if type(value) is F:return str(value)
    if isinstance(value,dict):return {str(k):serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serial(v) for v in value]
    return value


def jb(value):
    return (json.dumps(serial(value),sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


def need(ok,text):
    if not ok:raise ValueError(text)


def main():
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024*1024,4*1024*1024))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.nice(15)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    sys.dont_write_bytecode=True
    root=Path(__file__).resolve().parent
    protocol_raw=(root/"QUALIFICATION_PROTOCOL_FROZEN.json").read_bytes()
    protocol=json.loads(protocol_raw)
    need(protocol["status"]=="FROZEN_PENDING_ROOT_AUTHORIZATION","frozen scientific identity")
    need(len(sys.argv)==2 and sys.argv[1]=="--authorized-once","explicit qualification entry")
    out=root/"output_once";out.mkdir(mode=0o700,exist_ok=False)
    lock=out/"EXECUTION_STARTED.json"
    with lock.open("xb") as f:f.write(jb(dict(protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(),pid=os.getpid())))
    total_bytes=lock.stat().st_size
    log=out/"CASES.jsonl";handle=log.open("xb")
    for name,pin in protocol["inputs"].items():
        b=(root/name).read_bytes()
        need(len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"],"input pin "+name)
    allowed={str((root/name).resolve()) for name in protocol["inputs"]}
    allowed.add(str((root/"QUALIFICATION_PROTOCOL_FROZEN.json").resolve()))
    deps=str(Path(sysconfig.get_path("stdlib")).resolve());opened=[]
    def audit(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system"):
            raise PermissionError("no network/process dispatch in synthetic entry")
        if event!="open":return
        path=args[0];mode=str(args[1] or "");flags=args[2] if len(args)>2 else 0
        writing=any(c in mode for c in "wax+") or bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT))
        if isinstance(path,int):
            need(writing and path in (1,2),"unexpected fd open");return
        path=str(Path(path).resolve())
        permitted=path.startswith(str(out)+"/") if writing else path in allowed or path.startswith(deps+"/")
        opened.append(dict(path=path,writing=writing,allowed=permitted))
        need(permitted,"undeclared open")
    sys.addaudithook(audit)
    def load(name):
        filename=root/(name+".py")
        module=types.ModuleType(name);module.__file__=str(filename)
        sys.modules[name]=module
        exec(compile(filename.read_bytes(),str(filename),"exec"),module.__dict__)
        return module
    box=load("terminal_box");path=load("fixed_path")
    refpath=load("path_reference");brute=load("bruteforce_reference");cases=load("qualification_cases")
    data=json.loads((root/"SYNTHETIC_INPUTS.json").read_bytes())
    counts=cases.new_counts();passed=[]
    def budget(*unused):
        if time.monotonic()-start>40 or time.process_time()-cpu>29:
            raise TimeoutError("frozen qualification budget")
    signal.signal(signal.SIGXCPU,lambda *args: (_ for _ in ()).throw(TimeoutError("CPU soft limit")))
    signal.signal(signal.SIGALRM,lambda *args: (_ for _ in ()).throw(TimeoutError("wall reserve")))
    signal.setitimer(signal.ITIMER_REAL,40)
    def emit(kind,value):
        nonlocal total_bytes
        raw=jb(dict(kind=kind,**value))
        need(total_bytes+len(raw)<=7*1024*1024 and len(raw)<=4*1024*1024,"log reserve")
        handle.write(raw);handle.flush();os.fsync(handle.fileno());total_bytes+=len(raw)
    completed=False;error=None
    try:
        cases.run(data,box,path,refpath,brute,budget,emit,counts,passed)
        budget();completed=True
    except BaseException as exc:
        error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);handle.close()
    allowed.add(str(log.resolve()))  # our sealed log, solely for its final digest
    report=dict(schema="fixed-C-synthetic-qualification-result-v1",completed=completed,error=error,
        counts=counts,passed=passed,protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(),
        log_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),opened_before_result=opened,
        actual_worlds=0,cpu_seconds_before_result=time.process_time()-cpu,
        wall_seconds_before_result=time.monotonic()-start,
        peak_rss_kib_before_result=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        runtime=dict(python=sys.version,executable=sys.executable,uname=list(os.uname()),
                     affinity=sorted(os.sched_getaffinity(0))),output_bytes_total=0)
    for _ in range(16):
        raw=jb(report);size=total_bytes+len(raw)
        if size==report["output_bytes_total"]:break
        report["output_bytes_total"]=size
    else:raise ValueError("result size fixed point")
    need(size<=8*1024*1024 and len(raw)<=4*1024*1024,"final output cap")
    need(time.monotonic()-start<45,"final wall bound")
    with (out/"RESULT.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(sum(p.stat().st_size for p in out.iterdir())==size,"written output accounting")
    print(json.dumps({k:report[k] for k in ("completed","counts","cpu_seconds_before_result","wall_seconds_before_result","output_bytes_total")},sort_keys=True),flush=True)
    return 0 if completed else 1


if __name__=="__main__":
    raise SystemExit(main())
