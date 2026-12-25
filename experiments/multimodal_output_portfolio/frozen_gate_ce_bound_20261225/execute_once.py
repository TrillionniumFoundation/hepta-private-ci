"""One fixed first execution; verify sources before importing the scientific child."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
INPUT = Path("/home/qian-qi/work/ndu-optional-originals-audit-29c21622-20261225/SAVED_NUMERICAL_READBACK_V1.json")
INPUT_SHA = "f041954a7c1c7e3e91805b76095808194ff618bddc8db6d48d72a42957227e1f"
EXPECTED_MEMBERS = {"saved_law_bound.py", "THEORY_ZH.md", "PROTOCOL.json", "execute_once.py"}
ARCHIVE_CAP = 2097152

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return identity(raw)

def copy_bytes(path, raw):
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())

def child_limits(cpu):
    resource.setrlimit(resource.RLIMIT_CPU, (20,25))
    resource.setrlimit(resource.RLIMIT_AS, (268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576,1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,64))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    os.sched_setaffinity(0, {cpu})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if (len(args.manifest_sha256) != 64 or len(args.source_commit) != 40
            or any(c not in "0123456789abcdef" for c in args.manifest_sha256+args.source_commit)):
        raise ValueError("immutable source identities")
    os.umask(0o077)
    output = ROOT / "first_analysis_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    started = time.monotonic()
    deadline = started + 35.
    child = None
    record = {"schema":"hepta.frozen-gate-bound.execution.v1",
              "source_commit":args.source_commit, "automatic_retry":False,
              "Popen_entered":False, "Popen_returned":False,
              "child_termination_confirmed":False, "status":"admission"}
    try:
        if sys.version_info[:3] != (3,14,4) or sys.implementation.name != "cpython":
            raise ValueError("fixed CPython 3.14.4")
        manifest_raw = (ROOT/"SOURCE_MANIFEST.json").read_bytes()
        if hashlib.sha256(manifest_raw).hexdigest() != args.manifest_sha256:
            raise ValueError("source manifest identity")
        manifest = json.loads(manifest_raw)
        if set(manifest["files"]) != EXPECTED_MEMBERS:
            raise ValueError("fixed source member set")
        snapshot = output/"source"
        snapshot.mkdir(mode=0o700)
        copy_bytes(snapshot/"SOURCE_MANIFEST.json", manifest_raw)
        for name in sorted(EXPECTED_MEMBERS):
            raw = (ROOT/name).read_bytes()
            if identity(raw) != manifest["files"][name]:
                raise ValueError("source member identity: "+name)
            copy_bytes(snapshot/name, raw)
        input_raw = INPUT.read_bytes()
        if identity(input_raw) != {"bytes":104476,"sha256":INPUT_SHA}:
            raise ValueError("fixed original evidence input")
        copy_bytes(output/"SAVED_INPUT.json", input_raw)
        cpu = min(os.sched_getaffinity(0))
        save(output/"ADMISSION.json", {
            "manifest":identity(manifest_raw),"input":identity(input_raw),
            "source_commit":args.source_commit,"python":sys.version,
            "executable_resolved":str(Path(sys.executable).resolve()),
            "python_executable":identity(Path(sys.executable).resolve().read_bytes()),
            "source_imports_before_child":0,
            "requested_child_limits":{"CPU":[20,25],"AS":[268435456,268435456],
                "FSIZE":[1048576,1048576],"NOFILE":[64,64],"CORE":[0,0],"affinity":[cpu]},
            "wall_deadline_from_parent_start_seconds":35,
            "deadline_scope":"admission and child wait; not a hard real-time bound for I/O/cleanup/archive"
        })
        command = [sys.executable,"-I","-S",str(snapshot/"saved_law_bound.py"),
                   "--input",str(output/"SAVED_INPUT.json"),"--output",str(output/"analysis")]
        save(output/"FIRST_EXECUTION_INTENT.json",{"command":command,
             "remaining_before_opening_logs":deadline-time.monotonic(),
             "automatic_retry":False,"source_commit":args.source_commit})
        with (output/"stdout.txt").open("xb") as stdout, (output/"stderr.txt").open("xb") as stderr:
            if deadline-time.monotonic() <= 0:
                raise TimeoutError("deadline expired before child invocation")
            record["Popen_entered"] = True
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout,
                stderr=stderr, start_new_session=True, cwd=str(ROOT),
                env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"},
                preexec_fn=lambda:child_limits(cpu))
            record.update(Popen_returned=True, child_pid=child.pid)
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError("deadline expired during child creation")
            code = child.wait(timeout=remaining)
            record.update(child_returncode=code, child_termination_confirmed=True)
            stdout.flush(); os.fsync(stdout.fileno())
            stderr.flush(); os.fsync(stderr.fileno())
        if code != 0:
            raise RuntimeError("first child did not complete successfully")
        observed = json.loads((output/"analysis"/"ADMISSION.json").read_bytes())
        if (observed["source_sha256"] != manifest["files"]["saved_law_bound.py"]["sha256"]
                or observed["input_sha256"] != INPUT_SHA or observed["input_bytes"] != 104476):
            raise ValueError("actual child source/input identity differs")
        if observed["CPU_limit_observed"] != [20,25] or observed["AS_limit_observed"] != [268435456,268435456]:
            raise ValueError("actual child CPU/address-space limits differ")
        returned = json.loads((output/"analysis"/"RESULT.json").read_bytes())
        if returned["status"] != "completed":
            raise ValueError("returned analysis not completed")
        record.update(status="completed",outcome=returned["outcome"],
                      returned_result=identity((output/"analysis"/"RESULT.json").read_bytes()),
                      observed_child_CPU=observed["CPU_limit_observed"],
                      observed_child_AS=observed["AS_limit_observed"])
    except BaseException as error:
        record.update(status="failed", error_type=type(error).__name__,error=str(error),
                      traceback=traceback.format_exc())
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=2.)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=3.)
            except BaseException as error:
                record["cleanup_error"] = repr(error)
        if child is not None:
            record["child_returncode"] = child.poll()
            record["child_termination_confirmed"] = child.poll() is not None
        record["elapsed_before_archive_seconds"] = time.monotonic()-started
        record["new_model_forward_reverse_training_calls"] = 0
        save(output/"EXECUTION.json", record)
    if child is not None and not record["child_termination_confirmed"]:
        print(json.dumps({"status":"termination_unknown","automatic_retry":False}))
        return 1
    payload = {}
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("output symlink forbidden")
        if path.is_file():
            payload[str(path.relative_to(output))] = identity(path.read_bytes())
    save(output/"ARCHIVE_MANIFEST.json", {"schema":"hepta.archive.v1","files":payload})
    archive = ROOT/"first_analysis_q1.original.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as target:
        for path in sorted(output.rglob("*")):
            if path.is_file():
                target.write(path,str(path.relative_to(output)))
    archive_raw = archive.read_bytes()
    with zipfile.ZipFile(archive,"r") as target:
        if target.testzip() is not None:
            raise ValueError("archive CRC")
        for name, expected in payload.items():
            if identity(target.read(name)) != expected:
                raise ValueError("archive payload mismatch")
    receipt = {"archive":identity(archive_raw),"members":len(payload)+1,
               "limit_bytes":ARCHIVE_CAP,"within_limit":len(archive_raw)<=ARCHIVE_CAP,
               "execution_status":record["status"],"automatic_retry":False}
    save(ROOT/"TRANSPORT_RECEIPT.json",receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if record["status"]=="completed" and receipt["within_limit"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
