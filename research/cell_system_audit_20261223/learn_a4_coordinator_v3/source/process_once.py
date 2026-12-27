"""One real child per fixed dispatch; timeout retains termination uncertainty."""
import os
import pathlib
import signal
import subprocess
import time
import traceback
from bindings import require, pinned, pin, put_json

ENV={"PATH":"/usr/local/bin:/usr/bin:/bin","PYTHONOPTIMIZE":"0",
     "PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":"0",
     "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
     "NUMEXPR_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1","BLIS_NUM_THREADS":"1"}

def execute(*,directory,executable_pin,args,deadline_ns,context_pin):
    root=pathlib.Path(directory)
    require(root.is_absolute() and root.is_dir(),"original process evidence directory")
    pinned(executable_pin,128*1024*1024)
    pinned(context_pin)
    require(type(args) is list and all(type(a) is str for a in args),"explicit argv only")
    require(type(deadline_ns) is int and time.monotonic_ns()<deadline_ns,"original remaining deadline")
    command=put_json(root/"COMMAND.json",{
        "schema":"hepta.learn.har.a4-process-command.v2","executable":executable_pin,
        "args":args,"cwd":str(root),"environment":ENV,"original_context":context_pin,
        "absolute_monotonic_deadline_ns":deadline_ns,"automatic_retries":0,
    },65536)
    began=put_json(root/"PROCESS_BEGIN.json",{
        "schema":"hepta.learn.har.a4-process-begin.v2","command":command,
        "supervisor_pid":os.getpid(),"observed_monotonic_ns":time.monotonic_ns(),
        "child_pid":None,"status":"DISPATCH_RESERVED_NOT_STARTED",
    },65536)
    child=None
    errors=[]
    timed_out=False
    signals=[]
    with (root/"STDOUT.log").open("xb") as out, (root/"STDERR.log").open("xb") as err:
        try:
            require(time.monotonic_ns()<deadline_ns,"deadline before sole spawn")
            child=subprocess.Popen([executable_pin["path"],*args],cwd=root,env=ENV,
                                   stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
            put_json(root/"ACTUAL_PID.json",{"pid":child.pid,"command":command,
                     "observed_monotonic_ns":time.monotonic_ns()},65536)
            try:
                child.wait(timeout=max(0,(deadline_ns-time.monotonic_ns())/1e9))
            except subprocess.TimeoutExpired:
                timed_out=True
                for sig in (signal.SIGTERM,signal.SIGKILL):
                    if child.poll() is not None:
                        break
                    os.killpg(child.pid,sig)
                    signals.append({"signal":int(sig),"at_ns":time.monotonic_ns()})
                    try:
                        child.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        pass
        except BaseException:
            errors.append(traceback.format_exc())
            # An exceptional supervisor path does not pretend that dropping
            # Popen cancels work. The original pid and unknown state survive.
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    ended=time.monotonic_ns()
    exited=child is not None and child.poll() is not None
    result={"schema":"hepta.learn.har.a4-process-result.v2","command":command,"begin":began,
            "child_pid":None if child is None else child.pid,
            "spawned":child is not None,"actual_child_exit_observed":exited,
            "returncode":None if child is None else child.poll(),"timed_out":timed_out,
            "signals":signals,"error":errors,"observed_through_monotonic_ns":ended,
            "original_deadline_ns":deadline_ns,"late":ended>=deadline_ns,
            "status":"UNKNOWN" if child is not None and not exited else
                     "FAILED" if errors or timed_out or child is None or child.returncode!=0 or ended>=deadline_ns
                     else "COMPLETE",
            "stdout":pin(root/"STDOUT.log"),"stderr":pin(root/"STDERR.log"),
            "automatic_retries":0}
    result_pin=put_json(root/"PROCESS_RESULT.json",result,1048576)
    return {"result":result,"pin":result_pin,"raw_receipts":[command,began,result_pin]}
