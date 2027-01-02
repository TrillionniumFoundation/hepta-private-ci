"""One bounded local invocation; no certificate function is imported here."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

BASE = Path("/workspace/scratch/288d085a0982/signed-oof-tight-q-v1")
RUN = BASE / "actual_8f914bbb"
SOURCE = BASE / "source" / "tight_certificate.py"
INPUTS = {n: BASE / "inputs" / (n + ".json") for n in ("original", "readback", "conservative")}
FREEZE = "8f914bbb738e3804781fff55308bb978923170651df838bfb53d6692557a9a6f"

def write(path, obj):
    body = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    return {"bytes":len(body), "sha256":hashlib.sha256(body).hexdigest()}

def pin(path):
    body = path.read_bytes()
    return {"bytes":len(body), "sha256":hashlib.sha256(body).hexdigest()}

def kill_wait(p, receipt):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        receipt["exit_code"] = p.wait(timeout=2)
        receipt["child_waited"] = True
    except BaseException as error:
        receipt["cleanup_error"] = {"type":type(error).__name__, "message":str(error)}

def main():
    began = time.perf_counter()
    RUN.mkdir(exist_ok=False)
    argv = [sys.executable, "-I", "-B", str(SOURCE)]
    for name, path in INPUTS.items():
        argv.extend(["--" + name, str(path)])
    argv.extend(["--output", str(RUN / "results"), "--freeze-sha256", FREEZE])
    request = {"schema":"hepta.signed-tight-q-execution-request.v1",
        "argv":argv, "wall_timeout_seconds":25, "termination_wait_seconds":2,
        "source_freeze_sha256":FREEZE, "wrapper":pin(Path(__file__)),
        "retry_authorized":False, "new_coordinate_or_model_calls_authorized":False}
    write(RUN / "REQUEST.json", request)
    receipt = {"schema":"hepta.signed-tight-q-external-exit.v1",
        "started":False, "exit_code":None, "timed_out":False, "error":None,
        "child_waited":False, "scientific_completion":False}
    p = None
    try:
        with (RUN / "stdout.bin").open("xb") as out, (RUN / "stderr.bin").open("xb") as err:
            p = subprocess.Popen(argv, stdout=out, stderr=err, start_new_session=True)
            receipt.update(started=True, child_pid=p.pid)
            try:
                receipt["exit_code"] = p.wait(timeout=25)
                receipt["child_waited"] = True
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                kill_wait(p, receipt)
        result_path = RUN / "results" / "RESULT.json"
        if result_path.is_file():
            receipt["result"] = pin(result_path)
            result = json.loads(result_path.read_bytes())
            receipt["scientific_completion"] = result.get("functional_completion") is True
            receipt["work"] = result.get("work")
        else:
            receipt["work"] = None
            receipt["work_unknown_reason"] = "no complete scientific result"
    except BaseException as error:
        receipt["error"] = {"type":type(error).__name__, "message":str(error)}
    finally:
        if p is not None and p.poll() is None:
            kill_wait(p, receipt)
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["child_cpu_seconds"] = usage.ru_utime + usage.ru_stime
        receipt["child_maxrss_kib"] = usage.ru_maxrss
        receipt["external_wall_seconds_before_receipt"] = time.perf_counter() - began
        receipt["wrapper_after"] = pin(Path(__file__))
        receipt["wrapper_unchanged"] = receipt["wrapper_after"] == request["wrapper"]
        for name in ("stdout.bin", "stderr.bin"):
            if (RUN / name).is_file():
                receipt[name] = pin(RUN / name)
        write(RUN / "EXIT.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["exit_code"] == 0 and receipt["scientific_completion"] and receipt[
        "wrapper_unchanged"] and not receipt["timed_out"] and receipt["error"] is None else 1

if __name__ == "__main__":
    raise SystemExit(main())
