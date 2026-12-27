"""One owned reader child; bounded observation/reaping; original F once gate retained."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from binding import load_bound
from common import (HERE,contract,fsync_dir,gate_snapshot,pin,read_json,require,
                    save_json,verify_source)
from pidfd_libc import PidfdBridge
from runtime_metadata import actual_profile,lower_limits,resource_admission,resource_snapshot

STOP = None

def stopped(signum,frame):
    global STOP
    STOP = signum

def preflight_alarm(signum,frame):
    raise TimeoutError("owner preflight exceeded 30 seconds")

def direct_children():
    values=[int(x) for x in Path("/proc/self/task/"+str(os.getpid())+"/children").read_text().split()]
    require(len(values)<=contract()["limits"]["maximum_owned_children"],"owned children cap")
    return values

def child_identity(pid):
    raw=Path("/proc",str(pid),"stat").read_text()
    tail=raw[raw.rindex(")")+2:].split()
    return {"ppid":int(tail[1]),"start_ticks":tail[19]}

def reap_owned(bridge,proc,seconds):
    deadline=time.monotonic()+seconds
    actions=[];reaped=[];errors=[]
    while time.monotonic()<deadline:
        no_children=False
        while True:
            try:
                pid,status=os.waitpid(-1,os.WNOHANG)
            except ChildProcessError:
                no_children=True
                break
            if not pid:
                break
            code=os.waitstatus_to_exitcode(status)
            reaped.append({"pid":pid,"status":status,"returncode":code})
            if proc is not None and pid==proc.pid:
                proc.returncode=code
        children=direct_children()
        if no_children and not children:
            return {"all_children_reaped":True,"signals":actions,"reaped":reaped,"errors":errors}
        if not children:
            # A final waitpid confirms kernel ECHILD; do not equate a missing /proc line with reap.
            continue
        for pid in children:
            fd=None
            try:
                first=child_identity(pid)
                require(first["ppid"]==os.getpid(),"only current direct/adopted child")
                fd=bridge.open_process(pid)
                after=child_identity(pid)
                require(first==after and after["ppid"]==os.getpid(),"pidfd owner/start identity")
                bridge.kill_owned(fd)
                actions.append({"pid":pid,"start_ticks":after["start_ticks"],"signal":"SIGKILL"})
            except (FileNotFoundError,ProcessLookupError):
                pass
            except BaseException as error:
                errors.append({"type":type(error).__name__,"message":str(error)[:500]})
            finally:
                if fd is not None: os.close(fd)
        time.sleep(0.02)
    return {"all_children_reaped":False,"signals":actions,"reaped":reaped,
            "errors":errors,"deadline_reached":True,"remaining_direct_children":direct_children()}

def main():
    global STOP
    start=time.monotonic()
    ap=argparse.ArgumentParser()
    ap.add_argument("--binding",required=True);ap.add_argument("--binding-sha256",required=True)
    args=ap.parse_args()
    c=contract();lim=c["limits"];root=Path(c["task_root"])
    out=root/"attempt_v1"
    # The new attempt directory is never deleted; original F gate takes priority.
    gate_snapshot()
    out.mkdir(mode=0o700,exist_ok=False);fsync_dir(root)
    report={"schema":"hepta.r21.final64.single_owner.v2","status":"STARTED",
            "new_key":c["new_key"],"pid":os.getpid(),"attempt":str(out),
            "reader_children_started":0,"published_program_replays":0,"automatic_retry":False,
            "original_delta_archive_recovered":False}
    save_json(out/"OWNER_INTENT.json",report)
    proc=None;bridge=None;cleanup=None;timely=False;request_seal=None
    signal.signal(signal.SIGINT,stopped);signal.signal(signal.SIGTERM,stopped)
    signal.signal(signal.SIGALRM,preflight_alarm);signal.alarm(lim["owner_preflight_seconds"])
    try:
        p,b,request_seal=load_bound(args.binding,args.binding_sha256)
        require(gate_snapshot()==b["old_gate_state"],"original final gate changed since admission")
        require(not direct_children(),"owner must begin without children")
        inherited=resource_snapshot(out)
        resource_admission(inherited,p["selected_cpu_ids"],strict_h_limits=True)
        save_json(out/"RESOURCE_RECHECK.json",inherited)
        os.sched_setaffinity(0,set(p["selected_cpu_ids"]))
        require(sorted(os.sched_getaffinity(0))==p["selected_cpu_ids"],"CPU affinity not applied")
        bridge=PidfdBridge()
        report["pidfd_capability"]=bridge.self_check()
        libc=ctypes.CDLL(None,use_errno=True)
        require(libc.prctl(36,1,0,0,0)==0,"PR_SET_CHILD_SUBREAPER")
        actual=ctypes.c_int()
        require(libc.prctl(37,ctypes.byref(actual),0,0,0)==0 and actual.value==1,
                "PR_GET_CHILD_SUBREAPER")
        report["subreaper_verified"]=True
        require(actual_profile(p)==b["numeric_profile"],"root-bound numerical profile changed")
        lower_limits(lim["address_space_bytes"],lim["cpu_soft_seconds"],
                     lim["cpu_hard_seconds"],lim["file_bytes"])
        require(time.monotonic()-start<=lim["owner_preflight_seconds"],"owner preflight observed late")
        require(STOP is None,"stop requested before launch")
        command=[p["python_entry"],"-I","-B",str(HERE/"worker.py"),"--binding",args.binding,
                 "--binding-sha256",args.binding_sha256,"--owner-pid",str(os.getpid())]
        save_json(out/"LAUNCH_INTENT.json",{"argv":command,"execution_binding":pin(args.binding),
             "source_seal":request_seal,"selected_cpu_ids":p["selected_cpu_ids"],
             "limits":lim,"single_child":True,"original_F_gate_prevalidation_required":True})
        signal.alarm(0)
        launched=time.monotonic()
        deadline=launched+lim["worker_seconds"]
        with (out/"worker.stdout").open("xb") as stdout,(out/"worker.stderr").open("xb") as stderr:
            proc=subprocess.Popen(command,cwd=str(out),env=dict(os.environ),stdin=subprocess.DEVNULL,
                                  stdout=stdout,stderr=stderr,start_new_session=True,close_fds=True)
            report["reader_children_started"]=1;report["child_pid"]=proc.pid
            report["child_identity"]=child_identity(proc.pid)
            save_json(out/"LAUNCHED.json",{"child_pid":proc.pid,"identity":report["child_identity"],
                "single_child":True,"monotonic_launch":launched,"observation_deadline":deadline})
            while True:
                remaining=deadline-time.monotonic()
                if STOP is not None or remaining<=0:
                    break
                try:
                    proc.wait(timeout=min(0.25,remaining))
                    timely=time.monotonic()<=deadline and STOP is None
                    break
                except subprocess.TimeoutExpired:
                    continue
            # Handles an independent session as a direct/adopted descendant. Never kill an unowned PID.
            cleanup=reap_owned(bridge,proc,lim["cleanup_seconds"])
            stdout.flush();stderr.flush()
            os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        report["child_returncode"]=proc.returncode
        report["observed_child_seconds"]=time.monotonic()-launched
        report["timely_return"]=timely
        report["cleanup"]=cleanup
        report["stop_signal"]=STOP
        require(timely and proc.returncode==0,"child failed or observed past deadline")
        require(cleanup["all_children_reaped"] and not cleanup["signals"] and not cleanup["errors"],
                "normal success requires no forced descendant cleanup")
        complete_path=out/"evidence"/"COMPLETE.json"
        complete=read_json(complete_path)
        require(complete["status"]=="COMPLETE_FROZEN_PUBLIC_FINAL64_READOUT" and
                complete["source_seal"]==request_seal and
                complete["execution_binding"]==pin(args.binding),"scientific completion authority")
        require(pin(out/"evidence"/"F_RESULT.json")==complete["F_result"],"F result bytes")
        report["complete"]=pin(complete_path);report["F_result"]=complete["F_result"]
        require(verify_source()==request_seal,"source changed at owner exit")
        require(time.monotonic()-start<=lim["owner_seconds"],"owner acceptance observed late")
        report["status"]="COMPLETE_READER_SUCCEEDED_REAPED"
        report["accepted"]=True
    except BaseException as error:
        signal.alarm(0)
        report["status"]="FAILED_OR_INDETERMINATE_RETAIN_ORIGINAL_IDENTITY"
        report["accepted"]=False
        report["error"]={"type":type(error).__name__,"message":str(error)[:4000]}
        if proc is not None and bridge is not None and cleanup is None:
            try: cleanup=reap_owned(bridge,proc,lim["cleanup_seconds"])
            except BaseException as second:
                cleanup={"all_children_reaped":False,"error_type":type(second).__name__,
                         "error_message":str(second)[:1000]}
        report["cleanup"]=cleanup
        report["child_returncode"]=None if proc is None else proc.returncode
    finally:
        signal.alarm(0)
    report["owner_elapsed_seconds"]=time.monotonic()-start
    report["owner_CPU_seconds"]=time.process_time()
    report["usage_self"]=list(resource.getrusage(resource.RUSAGE_SELF))
    report["usage_children"]=list(resource.getrusage(resource.RUSAGE_CHILDREN))
    report["child_reaped"]=bool(cleanup and cleanup.get("all_children_reaped"))
    report["worker_stdout"]=pin(out/"worker.stdout") if (out/"worker.stdout").is_file() else None
    report["worker_stderr"]=pin(out/"worker.stderr") if (out/"worker.stderr").is_file() else None
    report["late_or_incomplete_must_not_retry"]=True
    report["durable_final_receipt_not_guaranteed_under_storage_or_external_host_failure"]=True
    receipt=save_json(out/"OWNER_RECEIPT.json",report)
    print(json.dumps({"status":report["status"],"accepted":report["accepted"],
                      "owner_receipt":receipt,"child_reaped":report["child_reaped"]},sort_keys=True))
    return 0 if report["accepted"] else 2

if __name__=="__main__":
    raise SystemExit(main())
