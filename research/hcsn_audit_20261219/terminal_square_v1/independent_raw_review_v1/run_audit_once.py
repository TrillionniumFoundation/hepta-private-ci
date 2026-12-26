"""One independent read-only audit invocation, separate from producer."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    root=Path(__file__).resolve().parent
    original=Path(sys.argv[1])
    archive=Path(sys.argv[2])
    execution=root/"execution_v1"
    output=root/"results_v1"
    execution.mkdir(exist_ok=False)
    freeze=json.loads((root/"SOURCE_FREEZE.json").read_text())
    before={r["file"]:sha(root/r["file"]) for r in freeze["files"]}
    expected={r["file"]:r["sha256"] for r in freeze["files"]}
    if before!=expected:
        (execution/"source_identity_failure.json").write_text(json.dumps(dict(actual=before,expected=expected),indent=2)+"\n")
        raise RuntimeError("Independent audit source identity mismatch before invocation")
    env=os.environ.copy()
    requested={k:"1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS")}
    env.update(requested)
    command=[sys.executable,"-B",str(root/"verify_terminal_arrays.py"),str(original),str(output),"--archive",str(archive)]
    def limits():
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(90,90))
    started=time.perf_counter()
    exception=None
    timed_out=False
    exit_code=None
    with (execution/"stdout.txt").open("wb") as stdout,(execution/"stderr.txt").open("wb") as stderr:
        try:
            completed=subprocess.run(command,cwd=root,env=env,stdout=stdout,stderr=stderr,preexec_fn=limits,timeout=120,check=False)
            exit_code=completed.returncode
        except subprocess.TimeoutExpired:
            timed_out=True
        except Exception as exc:
            exception=dict(type=type(exc).__name__,message=str(exc))
    elapsed=time.perf_counter()-started
    after={r["file"]:sha(root/r["file"]) for r in freeze["files"]}
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt=dict(schema="hcsn.terminal-square.independent-audit-controller.v1",
        command=command,python=platform.python_version(),exit_code=exit_code,timed_out=timed_out,
        launch_exception=exception,wall_seconds=elapsed,child_user_seconds=usage.ru_utime,
        child_system_seconds=usage.ru_stime,child_maxrss_bytes_linux=usage.ru_maxrss*1024,
        requested_thread_environment=requested,
        limits=dict(address_space_bytes=1024**3,cpu_seconds=90,wall_timeout_seconds=120),
        source_before=before,source_after=after,source_identities_unchanged=before==after,
        source_freeze_sha256=sha(root/"SOURCE_FREEZE.json"),
        stdout_bytes=(execution/"stdout.txt").stat().st_size,
        stderr_bytes=(execution/"stderr.txt").stat().st_size,
        summary_exists=(output/"summary.json").exists(),
        scope="One independent read-only audit, not a producer replay. Limits are ceilings, not elapsed measurements. Native thread/affinity settings are not verified.")
    (execution/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    print(json.dumps(receipt,allow_nan=False))
    return 0 if exit_code==0 and not timed_out and exception is None and before==after else 1

if __name__=="__main__":
    raise SystemExit(main())

