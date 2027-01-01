"""One fixed QR child; bounded reads and retained wait4 cleanup on every path."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import types

IO_PIN=(10967,"d1cb16269be9c63306748dfe2ec607d5b69b3238c2c8d980721131453e5769b6")
CLEANUP_PIN=(5292,"68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2")
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
             "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
FILES=("run_qr.py","local_once.py","PROTOCOL_V1_ZH.md","wire_process_cleanup_v2.py",
       "data/AFFINE_INPUT_V1.json","data/EXACT_JOINT_ROWS_F32_LE.private.bin")
R={"schema":"pft.joint76.direct-qr-outer.v2","completed":False,"child_start_attempts":0,
   "child_terminal_received":False,"terminal_unknown":False,"errors":[],
   "source_before":{},"source_after":{},"automatic_retry":False}
START,CPU=time.monotonic(),time.process_time()

def need(ok,code):
    if not ok:raise ValueError(code)

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read(path,cap,pin=None):
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=cap,"FILE_TYPE_CAP")
        with os.fdopen(fd,"rb",closefd=False) as f:raw=f.read(cap+1)
        b=os.fstat(fd)
        need(len(raw)==a.st_size and len(raw)<=cap and
             all(getattr(a,k)==getattr(b,k) for k in
                 ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"FILE_CHANGED")
        need(pin is None or (len(raw),hashlib.sha256(raw).hexdigest())==pin,"FILE_PIN")
        return raw
    finally:os.close(fd)

def create(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    try:
        p=0
        while p<len(raw):
            n=os.write(fd,raw[p:]);need(n>0,"ZERO_WRITE");p+=n
        os.fsync(fd)
    finally:os.close(fd)

def encode(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")

def error(stage,exc):
    R["errors"].append({"stage":stage,"type":type(exc).__name__,"code":str(exc)[:160]})

def limits():
    for key,value in ((resource.RLIMIT_CPU,(29,30)),(resource.RLIMIT_AS,(1073741824,)*2),
        (resource.RLIMIT_FSIZE,(1048576,)*2),(resource.RLIMIT_CORE,(0,0)),
        (resource.RLIMIT_NOFILE,(64,64))):
        resource.setrlimit(key,value)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(max(0,15-os.getpriority(os.PRIO_PROCESS,0)))

def main():
    out=None;proc=None;cleanup=None;streams=[];pins={};began=None;terminal_at=None;raws={}
    try:
        need(len(sys.argv)==4 and all(len(s)==64 and all(c in "0123456789abcdef" for c in s)
             for s in sys.argv[2:4]),"ARGV")
        need(sys.platform=="linux" and sys.flags.isolated==sys.flags.no_site==1
             and sys.dont_write_bytecode,"OUTER_RUNTIME")
        resource.setrlimit(resource.RLIMIT_AS,(2147483648,)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
        def stop(signum,frame):raise TimeoutError("OUTER_WALL")
        signal.signal(signal.SIGALRM,stop);signal.alarm(55)
        own=os.path.abspath(__file__);root=os.path.dirname(own)
        freeze_path=os.path.join(root,"SOURCE_FREEZE_V1.json")
        frozen=read(freeze_path,16384)
        need(ident(frozen)["sha256"]==sys.argv[3],"FREEZE_SHA")
        lock=json.loads(frozen)
        need(lock["schema"]=="pft.joint76.direct-qr-freeze.v1" and
             set(lock["files"])==set(FILES),"FREEZE_ROSTER")
        for name in FILES:
            info=lock["files"][name];pin=(info["bytes"],info["sha256"])
            need(type(pin[0]) is int and 0<pin[0]<=131072,"SOURCE_CAP")
            pins[name]=(os.path.join(root,name),pin)
        need(pins["run_qr.py"][1]==IO_PIN and
             pins["wire_process_cleanup_v2.py"][1]==CLEANUP_PIN and
             pins["local_once.py"][1][1]==sys.argv[2],"ENTRY_PINS")
        pins["SOURCE_FREEZE_V1.json"]=(freeze_path,(len(frozen),sys.argv[3]))
        for name,(path,pin) in pins.items():
            raws[name]=read(path,131072,pin);R["source_before"][name]=ident(raws[name])
        candidate=types.ModuleType("_qr_owned_cleanup")
        exec(compile(raws["wire_process_cleanup_v2.py"],pins["wire_process_cleanup_v2.py"][0],"exec"),candidate.__dict__)
        cleanup=candidate
        wanted=os.path.abspath(sys.argv[1]);os.mkdir(wanted,0o700);out=wanted
        child=os.path.join(out,"child");os.mkdir(child,0o700)
        command=[sys.executable,"-I","-B",pins["run_qr.py"][0],child]
        R["runtime"]={"python":sys.version,"executable":sys.executable,
                      "platform":sys.platform,"isolated":sys.flags.isolated,"no_site":sys.flags.no_site}
        create(os.path.join(out,"OUTER_INTENT.json"),encode({"schema":"pft.joint76.direct-qr-intent.v2",
          "request_id":"pft971240-joint76-direct-qr-v1","source":R["source_before"],"argv":command,
          "one_child":True,"cpu":[29,30],"child_as_bytes":1073741824,"observe_seconds":40,
          "cleanup_seconds":5,"parent_alarm_seconds":55}))
        for name in ("child.stdout","child.stderr"):
            streams.append(open(os.path.join(out,name),"xb",buffering=0))
        env={"LANG":"C.UTF-8","LC_ALL":"C.UTF-8",**{key:"1" for key in THREAD_KEYS}}
        began=time.monotonic();R["child_start_attempts"]=1
        proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=streams[0],stderr=streams[1],
             start_new_session=True,preexec_fn=limits,cwd=out,env=env)
        # Popen returns only after the child's pre-exec/setsid boundary completes.
        R["child_handle_available"]=True;R["child_pid"]=proc.pid
        while not R["child_terminal_received"]:
            need(time.monotonic()-began<=40,"CHILD_WALL_DEADLINE")
            waited=os.wait4(proc.pid,os.WNOHANG)
            if waited[0]:R["raw_wait_status"]=waited[1]
            terminal=cleanup.observe_terminal(proc,R,waited,"normal_poll")
            if terminal:
                terminal_at=time.monotonic()
                need(terminal_at-began<=40,"LATE_TERMINAL_OBSERVATION")
            else:time.sleep(0.02)
        need(proc.returncode==0,"CHILD_NONZERO")
    except BaseException as exc:error("run",exc)
    finally:
        if cleanup is not None:
            try:
                cleanup.cleanup_child(proc,R)
                if terminal_at is None and R["child_terminal_received"]:terminal_at=time.monotonic()
            except BaseException as exc:error("cleanup",exc)
        if R["child_start_attempts"] and proc is None:
            R.update(child_handle_available=False,launch_outcome_unconfirmed=True,terminal_unknown=True)
        if R["child_start_attempts"] and not R["child_terminal_received"]:R["terminal_unknown"]=True
        for stream in streams:
            try:stream.close()
            except BaseException as exc:error("log_close",exc)
        for name,(path,pin) in pins.items():
            try:R["source_after"][name]=ident(read(path,131072,pin))
            except BaseException as exc:error("source_after_"+name,exc)
        usage=R.get("observed_wait4_usage")
        R["whole_child"]=(dict(usage,elapsed_parent_observation_seconds=terminal_at-began,
              scope="single direct child including startup, outputs and exit; cleanup elapsed included when needed")
              if R["child_terminal_received"] and usage is not None and began is not None and terminal_at is not None
              else {"cpu_user_seconds":None,"cpu_system_seconds":None,"peak_rss_kib":None,
                    "elapsed_parent_observation_seconds":None,"scope":"terminal or handle unavailable"})
    try:
        need(out is not None and R["child_terminal_received"],"NO_CONFIRMED_CHILD_OUTPUT")
        raw=read(os.path.join(out,"child","RESULTS.json"),131072)
        child=json.loads(raw)
        need(child["schema"]=="pft.joint76.direct-qr-observation.v1" and
             child["status"] in ("completed_equal_reference","completed_different_reference") and
             child["errors"]==[],"CHILD_OBSERVATION")
        counts=child["counts"]
        for stage in ("qr","triangular","delta_matmul","residual_matmul"):
            need(counts[stage+"_attempted"]==counts[stage+"_returned"]==counts[stage+"_validated"]==1,"CALL_LEDGER")
        need(counts["f32_cast_attempted_words"]==counts["f32_cast_returned_words"]==
             counts["f32_cast_validated_words"]==384,"CAST_LEDGER")
        need(child["model_calls"]==child["old_solver_calls"]==child["checkpoint_reads"]==0 and
             child["candidate_installed"] is False,"SCIENCE_SCOPE")
        candidate_raw=read(os.path.join(out,"child","QR_ROWS_F32_LE.private.bin"),1536)
        need(len(candidate_raw)==1536,"CANDIDATE_EXTENT")
        equal=candidate_raw==raws["data/EXACT_JOINT_ROWS_F32_LE.private.bin"]
        need(child["observations"]["identical_to_exact_rne_reference"] is equal and
             child["observations"]["stored_contract_reuse_by_byte_identity"] is equal,"BYTE_IDENTITY")
        need((child["status"]=="completed_equal_reference")==equal,"STATUS_MATCH")
        expected={"QR_ROWS_F64_LE.private.bin":3072,"QR_ROWS_F32_LE.private.bin":1536}
        need(len(child["outputs"])==2 and {x["path"] for x in child["outputs"]}==set(expected),"OUTPUT_ROSTER")
        for item in child["outputs"]:
            actual=read(os.path.join(out,"child",item["path"]),expected[item["path"]])
            need(len(actual)==expected[item["path"]] and ident(actual)=={k:item[k] for k in ("bytes","sha256")},"OUTPUT_PIN")
        R["science_result_identity"]=ident(raw);R["science_status"]=child["status"]
        R["observations"]=child["observations"]
    except BaseException as exc:error("acceptance",exc)
    inventory={}
    if out is not None:
        caps={"OUTER_INTENT.json":32768,"child.stdout":65536,"child.stderr":65536,
              "child/INTENT.json":32768,"child/RESULTS.json":131072,
              "child/QR_ROWS_F64_LE.private.bin":3072,"child/QR_ROWS_F32_LE.private.bin":1536}
        for name,cap in caps.items():
            try:
                path=os.path.join(out,name)
                inventory[name]=ident(read(path,cap)) if os.path.lexists(path) else {"missing":True}
            except BaseException as exc:
                inventory[name]={"read_error":type(exc).__name__};error("inventory",exc)
    R["artifacts"]=inventory
    R["parent_cutoff"]={"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU,
          "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "excludes":"following receipt/stdout/exit and external publication"}
    R["completed"]=bool(R["child_terminal_received"] and R.get("child_exit_code")==0 and
         not R["errors"] and not R.get("cleanup_errors") and R["source_before"]==R["source_after"])
    raw=encode(R);need(len(raw)<=65536,"OUTER_RECEIPT_CAP")
    try:
        need(out is not None,"NO_OUTPUT_DIRECTORY");create(os.path.join(out,"OUTER_RECEIPT.json"),raw)
    except BaseException as exc:error("receipt",exc);R["completed"]=False;raw=encode(R)
    need(len(raw)<=65536,"FINAL_STDOUT_CAP")
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush();signal.alarm(0)
    return 0 if R["completed"] else 1

if __name__=="__main__":
    raise SystemExit(main())

