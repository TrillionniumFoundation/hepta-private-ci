"""Resource-bounded execution of the fixed synthetic-only numeric script."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
protocol=json.loads((ROOT/"NUMERIC_PROTOCOL_FROZEN.json").read_bytes())
receipt_path=ROOT/"NUMERIC_PROCESS_RECEIPT.json"
if receipt_path.exists() or (ROOT/"numeric_execution_v1").exists():raise FileExistsError("functional key consumed")
raw=Path(__file__).read_bytes()
if protocol["launcher"]!={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}:raise ValueError("launcher pin")
env=dict(os.environ)
env.update({x:"1" for x in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                            "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","PYTHONDONTWRITEBYTECODE","PYTHONNOUSERSITE")})
env.pop("PYTHONPATH",None);env.pop("PYTHONOPTIMIZE",None)
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(4<<30,4<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.monotonic();timeout=False;process=None;error=None
with (ROOT/"NUMERIC_PROCESS.stdout.log").open("xb") as stdout,(ROOT/"NUMERIC_PROCESS.stderr.log").open("xb") as stderr:
    try:
        process=subprocess.Popen([sys.executable,str(ROOT/"qualify_numeric.py")],env=env,stdout=stdout,stderr=stderr,
                                 start_new_session=True,preexec_fn=limits)
        process.wait(timeout=60)
    except subprocess.TimeoutExpired:timeout=True
    except BaseException as exc:error=repr(exc)
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
        for stream in (stdout,stderr):stream.flush();os.fsync(stream.fileno())
after=resource.getrusage(resource.RUSAGE_CHILDREN)
result={"exit_code":process.returncode if process else None,"timeout":timeout,"error":error,
        "child_reaped":process is not None and process.poll() is not None,"wall_seconds":time.monotonic()-started,
        "user_CPU_seconds":after.ru_utime-before.ru_utime,"system_CPU_seconds":after.ru_stime-before.ru_stime,
        "max_RSS_KiB":after.ru_maxrss,"real_scientific_calls":0,
        "limits":{"CPU_soft_seconds":30,"CPU_hard_seconds":31,"parent_wait_timeout_seconds":60,"AS_bytes":4<<30}}
with receipt_path.open("x") as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write("\n");stream.flush();os.fsync(stream.fileno())
print(json.dumps(result,sort_keys=True))
raise SystemExit(0 if process is not None and process.returncode==0 and not timeout and not error else 1)
