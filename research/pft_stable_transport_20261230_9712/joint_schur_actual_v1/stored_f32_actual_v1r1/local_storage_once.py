"""One local stored-F32 child; immutable wait4 cleanup; no scientific retries."""
import hashlib
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import time
import types

IO_PIN=(24688,"5d553ebbd51337c54c6d3da6a91d1a4c411ad34332caf2b71864272756652ad7")
CLEANUP_PIN=(5292,"68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2")
R={"schema":"pft.joint76.storage-outer.v1","completed":False,"child_start_attempts":0,
   "child_terminal_received":False,"terminal_unknown":False,"errors":[],
   "source_before":{},"source_after":{},"automatic_retry":False}
START,CPU=time.monotonic(),time.process_time()

def need(ok,code):
    if not ok:
        raise ValueError(code)

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read(path,cap,pin=None):
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd); need(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=cap,"FILE_TYPE_CAP")
        with os.fdopen(fd,"rb",closefd=False) as f:
            raw=f.read(cap+1)
        b=os.fstat(fd)
        need(len(raw)==a.st_size and len(raw)<=cap and
             all(getattr(a,k)==getattr(b,k) for k in
                ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"FILE_CHANGED")
        need(pin is None or (len(raw),hashlib.sha256(raw).hexdigest())==pin,"FILE_PIN")
        return raw
    finally:
        os.close(fd)

def create(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    try:
        p=0
        while p<len(raw):
            n=os.write(fd,raw[p:]); need(n>0,"ZERO_WRITE"); p+=n
    finally:
        os.close(fd)

def encode(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")

def error(stage,exc):
    R["errors"].append({"stage":stage,"type":type(exc).__name__})

def child_limits():
    for k,v in ((resource.RLIMIT_CPU,(29,30)),(resource.RLIMIT_AS,(536870912,)*2),
      (resource.RLIMIT_FSIZE,(1048576,)*2),(resource.RLIMIT_CORE,(0,0)),(resource.RLIMIT_NOFILE,(32,32))):
        resource.setrlimit(k,v)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(max(0,15-os.getpriority(os.PRIO_PROCESS,0)))

def main():
    out=None; proc=None; cleanup=None; streams=[]; pins={}; began=None; manifest_pin=None
    try:
        need(len(sys.argv)==5 and all(len(s)==64 and all(c in "0123456789abcdef" for c in s)
             for s in sys.argv[3:5]),"ARGV")
        need(sys.platform=="linux" and sys.flags.isolated==sys.flags.no_site==1
             and sys.dont_write_bytecode,"RUNTIME")
        resource.setrlimit(resource.RLIMIT_AS,(805306368,)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0)); os.umask(0o077)
        def stop(signum,frame):
            raise TimeoutError("OUTER_WALL")
        signal.signal(signal.SIGALRM,stop); signal.alarm(55)
        own=os.path.abspath(__file__); root=os.path.dirname(own)
        manifest=os.path.abspath(sys.argv[1])
        pins={"outer":(own,(os.stat(own,follow_symlinks=False).st_size,sys.argv[3])),
              "io":(os.path.join(root,"joint_storage_io.py"),IO_PIN),
              "cleanup":(os.path.join(root,"wire_process_cleanup_v2.py"),CLEANUP_PIN),
              "input_manifest":(manifest,(os.stat(manifest,follow_symlinks=False).st_size,sys.argv[4]))}
        raw_sources={}
        for name,(path,pin) in pins.items():
            raw_sources[name]=read(path,32768,pin); R["source_before"][name]=ident(raw_sources[name])
        manifest_pin=R["source_before"]["input_manifest"]
        candidate=types.ModuleType("_joint_storage_owned_cleanup")
        exec(compile(raw_sources["cleanup"],pins["cleanup"][0],"exec"),candidate.__dict__)
        cleanup=candidate
        wanted=os.path.abspath(sys.argv[2]); os.mkdir(wanted,0o700); out=wanted
        command=[sys.executable,"-I","-B","-S",pins["io"][0],manifest,
                 os.path.join(out,"child"),IO_PIN[1],sys.argv[4]]
        R["runtime"]={"python":sys.version,"executable":sys.executable,
             "platform":sys.platform,"isolated":sys.flags.isolated,"no_site":sys.flags.no_site}
        create(os.path.join(out,"OUTER_INTENT.json"),encode({"schema":"pft.joint76.storage-outer-intent.v1",
             "argv":command,"source":R["source_before"],"one_child":True,"cpu":[29,30],
             "child_as_bytes":536870912,"observe_seconds":40,"cleanup_seconds":5,"parent_alarm_seconds":55}))
        for name in ("child.stdout","child.stderr"):
            streams.append(open(os.path.join(out,name),"xb",buffering=0))
        began=time.monotonic()
        R["child_start_attempts"]=1
        proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=streams[0],stderr=streams[1],
             start_new_session=True,preexec_fn=child_limits,cwd=out,
             env={"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","OMP_NUM_THREADS":"1"})
        R["child_handle_available"]=True; R["child_pid"]=proc.pid
        while not R["child_terminal_received"]:
            need(time.monotonic()-began<=40,"CHILD_WALL_DEADLINE")
            waited=os.wait4(proc.pid,os.WNOHANG)
            if waited[0]:
                R["raw_wait_status"]=waited[1]
            terminal=cleanup.observe_terminal(proc,R,waited,"normal_poll")
            if terminal:
                need(time.monotonic()-began<=40,"LATE_TERMINAL_OBSERVATION")
            if not R["child_terminal_received"]:
                time.sleep(0.02)
        need(proc.returncode==0,"CHILD_NONZERO")
    except BaseException as exc:
        error("run",exc)
    finally:
        if cleanup is not None:
            try:
                cleanup.cleanup_child(proc,R)
            except BaseException as exc:
                error("cleanup",exc)
        if R["child_start_attempts"] and proc is None:
            R.update(child_handle_available=False,launch_outcome_unconfirmed=True,terminal_unknown=True)
        if R["child_start_attempts"] and not R["child_terminal_received"]:
            R["terminal_unknown"]=True
        for stream in streams:
            try:
                stream.close()
            except BaseException as exc:
                error("log_close",exc)
        for name,(path,pin) in pins.items():
            try:
                R["source_after"][name]=ident(read(path,32768,pin))
            except BaseException as exc:
                error("source_after_"+name,exc)
        usage=R.get("observed_wait4_usage")
        R["whole_child"]=(dict(usage,elapsed_observation_seconds=time.monotonic()-began,
             scope="single direct child including startup, serialization and exit; no child processes authored")
             if R["child_terminal_received"] and usage is not None and began is not None else None)
    try:
        need(out is not None,"NO_OUTPUT_DIRECTORY")
        raw=read(os.path.join(out,"child","STORAGE_RECEIPT.json"),131072)
        child=json.loads(raw)
        need(child["schema"]=="pft.joint76.storage-receipt.v1" and child["completed"] is True
             and child["errors"]==[] and child["source_before"]==child["source_after"]
             and child["request_identity"]==manifest_pin,"CHILD_RECEIPT")
        core=child["core_trace"]; counts=child["counts"]
        need(core["status"]=="returned" and core["rne_attempted"]==core["rne_returned"]==384
             and core["rne_finite"]==384 and core["residual_subtractions"]==228
             and counts["storage_core_attempted"]==counts["storage_core_returned"]==1
             and counts["feature_f32_validated"]==9728 and counts["input_after_validated"]==5
             and counts["manifest_after_validated"]==1,"COMPLETE_COUNTS")
        need(child["solver_model_npz_native_calls"]==0 and child["qualification_replays"]==0
             and child["candidate_installed"] is False,"SCOPE")
        for name,pin in child["outputs"].items():
            cap={"INTENT.json":32768,"JOINT_ROWS_F32_LE.private.bin":1536,
                 "STORAGE_DIAGNOSTICS.private.json":1048576}[name]
            need(ident(read(os.path.join(out,"child",name),cap))==pin,"OUTPUT_PIN")
        need(set(child["outputs"])=={"INTENT.json","JOINT_ROWS_F32_LE.private.bin",
                                    "STORAGE_DIAGNOSTICS.private.json"},"OUTPUT_ROSTER")
        R["child_receipt_identity"]=ident(raw); R["child_result_outputs"]=child["outputs"]
    except BaseException as exc:
        error("acceptance",exc)
    inventory={}
    if out is not None:
        caps={"OUTER_INTENT.json":32768,"child.stdout":65536,"child.stderr":65536,
              "child/INTENT.json":32768,"child/JOINT_ROWS_F32_LE.private.bin":1536,
              "child/STORAGE_DIAGNOSTICS.private.json":1048576,"child/STORAGE_RECEIPT.json":131072}
        for name,cap in caps.items():
            try:
                path=os.path.join(out,name)
                inventory[name]=ident(read(path,cap)) if os.path.lexists(path) else {"missing":True}
            except BaseException as exc:
                inventory[name]={"read_error":type(exc).__name__}; error("inventory",exc)
    R["artifacts"]=inventory
    R["parent_cutoff"]={"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU,
          "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "excludes":"following receipt/stdout/exit and external publication"}
    R["completed"]=bool(R["child_terminal_received"] and R.get("child_exit_code")==0
         and not R["errors"] and not R.get("cleanup_errors") and R["source_before"]==R["source_after"])
    raw=encode(R); need(len(raw)<=65536,"OUTER_RECEIPT_CAP")
    try:
        need(out is not None,"NO_OUTPUT_DIRECTORY"); create(os.path.join(out,"OUTER_RECEIPT.json"),raw)
    except BaseException as exc:
        error("receipt",exc); R["completed"]=False; raw=encode(R)
    need(len(raw)<=65536,"FINAL_STDOUT_CAP")
    sys.stdout.buffer.write(raw); sys.stdout.buffer.flush(); signal.alarm(0)
    return 0 if R["completed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
