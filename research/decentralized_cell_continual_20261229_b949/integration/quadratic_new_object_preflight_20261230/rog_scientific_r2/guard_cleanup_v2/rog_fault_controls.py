"""Zero-model actual-child fault controls; no scientific inputs."""
import argparse, contextlib, hashlib, json, os, signal, subprocess, sys, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rog_contract as fixed
import rog_process_guard as process
import rog_runtime_guard as runtime
from rog_runtime_common import proc_identity, read_regular, same_process, unique_json, write_json_new
CASES = ("first_identity", "survivor_read", "reap_error",
         "wait_to_generic_reap", "final_kill", "final_receipt")
def source_pins():
    return {n: read_regular(Path(__file__).with_name(n), 128 << 10, retain=False)[1]
            for n in fixed.SOURCE_NAMES}
def execute(case, root):
    if root != Path(fixed.TASK_ROOT)/("fault-"+case+"-r2") or root.parent.resolve()!=root.parent:
        raise ValueError("fixed fault-control root differs")
    root.mkdir(mode=0o700)
    guard_root=root/"guard"; before=source_pins()
    handlers={n:signal.getsignal(n) for n in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT)}
    state={"proc_calls":0,"kills":[],"reaps":[],"injections":[]}; instances=[]
    original_proc=process.proc_identity; original_waitpid=os.waitpid
    original_killpg=os.killpg; original_kill=process.SessionGuard.kill_owned_group
    original_write=runtime.write_json_new; original_argv=sys.argv[:]
    class TrackedGuard(process.SessionGuard):
        def __init__(self,*args):
            super().__init__(*args); instances.append(self)
    def observe_proc(pid,boot):
        state["proc_calls"]+=1
        if case=="first_identity" and state["proc_calls"]==1:
            state["initial_child"]=original_proc(pid,boot)
            until=time.monotonic()+1
            while time.monotonic()<until:
                if all((guard_root/"fixture"/(r+".json")).is_file() for r in ("root","child","grandchild")):
                    break
                time.sleep(0.01)
            state["injections"].append(case)
            raise PermissionError("injected first /proc identity failure")
        if case=="survivor_read" and state["proc_calls"]>1:
            state["injections"].append(case)
            raise OSError("injected survivor /proc read failure")
        return original_proc(pid,boot)
    def observe_waitpid(pid,options):
        if case=="reap_error" and pid==-1:
            state["injections"].append(case)
            raise OSError("injected generic reap failure")
        result=original_waitpid(pid,options)
        if result[0]>0:
            state["reaps"].append({"pid":result[0],"status":result[1],"query_pid":pid,
                "monotonic_ns":time.monotonic_ns(),
                "blocked_signals":sorted(int(n) for n in signal.pthread_sigmask(signal.SIG_BLOCK,set()))})
        return result
    def observe_killpg(pid,number):
        state["kills"].append({"pgrp":pid,"signal":int(number),"monotonic_ns":time.monotonic_ns()})
        return original_killpg(pid,number)
    def wait_failure(self,child):
        state["injections"].append(case)
        raise subprocess.TimeoutExpired(child.args,1)
    def final_kill(self):
        if self.owned_child is None and self.session_record is not None:
            state["injections"].append(case)
            raise OSError("injected final kill observation failure")
        return original_kill(self)
    def final_write(path,value):
        if path.name=="ROG_GUARD_FINAL.json":
            state["injections"].append(case)
            raise OSError("injected final receipt write failure")
        return original_write(path,value)
    try:
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(runtime,"SessionGuard",TrackedGuard))
            stack.enter_context(patch.object(process,"proc_identity",observe_proc))
            stack.enter_context(patch.object(os,"waitpid",observe_waitpid))
            stack.enter_context(patch.object(os,"killpg",observe_killpg))
            if case=="wait_to_generic_reap":
                stack.enter_context(patch.object(process.SessionGuard,"wait_owned_child",wait_failure))
            if case=="final_kill":
                stack.enter_context(patch.object(process.SessionGuard,"kill_owned_group",final_kill))
            if case=="final_receipt":
                stack.enter_context(patch.object(runtime,"write_json_new",final_write))
            sys.argv=[str(Path(runtime.__file__)),"control","--case","normal","--root",str(guard_root)]
            stream=stack.enter_context((root/"GUARD.stdout.txt").open("x"))
            stack.enter_context(contextlib.redirect_stdout(stream))
            code=runtime.main()
    finally:
        sys.argv=original_argv
    raw=(root/"GUARD.stdout.txt").read_bytes()
    report=unique_json(raw)
    if code!=2 or report["accepted"] is not False or report["status"]!="FAILED_OR_UNKNOWN":
        raise ValueError("injected failure was not an explicit guard rejection")
    if not state["injections"] or len(instances)!=1:
        raise ValueError("fault path did not execute exactly one guard")
    guard=instances[0]; session=report["session"]
    identities=[unique_json((guard_root/"fixture"/(role+".json")).read_bytes())
                for role in ("root","child","grandchild")]
    if any(same_process(row,proc_identity(row["pid"],guard.boot_id)) for row in identities):
        raise ValueError("actual fixture process survived injected failure")
    if session["group_members_after_cleanup"]!=[] or guard.owned_child is not None:
        raise ValueError("group or ownership remained after cleanup")
    if signal.getitimer(signal.ITIMER_REAL)!=(0.0,0.0) or any(signal.getsignal(n)!=h for n,h in handlers.items()):
        raise ValueError("timer or handlers were not restored")
    if case=="first_identity":
        if session.get("error_type")!="PermissionError" or not state["kills"]:
            raise ValueError("first identity failure did not kill the owned session")
    if case=="survivor_read" and (session["survivors_after_cleanup"] is not None or not session["cleanup_errors"]):
        raise ValueError("unreadable survivors were not retained as unknown")
    if case=="reap_error" and not session["cleanup_errors"]:
        raise ValueError("generic reap error was not retained")
    if case=="wait_to_generic_reap":
        leader=identities[0]["pid"]
        reaps=[r for r in state["reaps"] if r["query_pid"]==-1 and r["pid"]==leader]
        if len(reaps)!=1 or not {2,14,15}<=set(reaps[0]["blocked_signals"]):
            raise ValueError("held leader was not reaped under the complete signal mask")
        if any(k["monotonic_ns"]>reaps[0]["monotonic_ns"] for k in state["kills"]):
            raise ValueError("kill used an already released child PID")
    if case=="final_kill" and "final_cleanup_error" not in report:
        raise ValueError("final cleanup failure was not retained")
    final=guard_root/"ROG_GUARD_FINAL.json"; late=guard_root/"ROG_GUARD_LATE_FAILURE.json"
    if case=="final_receipt":
        if final.exists() or not late.is_file() or "finalization_error" not in report:
            raise ValueError("failed final write did not retain a late failure")
        retained=unique_json(late.read_bytes())
    else:
        retained=unique_json(final.read_bytes())
    if retained!=report:
        raise ValueError("guard stdout differs from retained failure receipt")
    after=source_pins()
    if after!=before:raise ValueError("source changed during fault control")
    result={"schema":"hepta.quadratic.rog-guard-fault-control.v1",
        "status":"ZERO_MODEL_FAULT_CONTROL_PASSED","accepted":True,"case":case,
        "source_before":before,"source_after":after,"guard_return_code":code,
        "guard_report":report,"fixture_identities":identities,"injection_trace":state,
        "group_members_after_cleanup":[],"survivors_after_cleanup":[],
        "owned_child_after_cleanup":None,"timer_disarmed":True,
        "model_calls":0,"fit_calls":0,"checkpoint_or_corpus_reads":0,"scientific_admission":False,
        "driver_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    write_json_new(root/"FAULT_CONTROL.json",result)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case",choices=CASES,required=True)
    parser.add_argument("--root",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    try:
        return execute(args.case,args.root)
    except BaseException as error:
        result={"status":"FAULT_CONTROL_FAILED_OR_UNKNOWN","accepted":False,
            "case":args.case,"error_type":type(error).__name__,"error":str(error),
            "scientific_admission":False}
        if args.root.is_dir():
            try:write_json_new(args.root/"FAULT_CONTROL_FAILURE.json",result)
            except BaseException:pass
        print(json.dumps(result,sort_keys=True),flush=True)
        return 2
if __name__=="__main__":
    raise SystemExit(main())
