#!/usr/bin/env python3
"""One real prior batch; q40 lifecycle reused, external normal admission required."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent

def record(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def identity(pid):
    tail = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return (int(tail[1]), int(tail[2]), int(tail[3]), int(tail[19]))

def validate_artifacts(out, protocol, protocol_sha, owner_observation):
    def bounded(name, cap, spec=None):
        with (out/name).open("rb") as f:
            raw=f.read(cap+1)
        if len(raw)>cap:
            raise ValueError("Artifact cap: "+name)
        pin={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        if spec is not None and pin!=spec:
            raise ValueError("Artifact identity: "+name)
        return raw
    result=json.loads(bounded("RESULT.private.json",65536))
    count=protocol["static_work"]["source_records"]
    if not (result["status"]=="COMPLETED_SOURCE_BATCH_PENDING_EXTERNAL_RECEIPT"
            and result["protocol_sha256"]==protocol_sha
            and result["parent"]==protocol["parent"] and result["batch_index"]==protocol["batch_index"]
            and result["source_bookends_match"] and result["input_bookends_match"]
            and result["source_records_verified"]==count and result["complete_pairs"]==105
            and result["normal_owner_binding"]==owner_observation["binding"]):
        raise ValueError("Completed scientific result binding")
    for key in ("make_attempts","make_returned","verify_attempts","verify_returned",
                "observed_verified_records","flushed_verified_records"):
        if result[key]!=count:raise ValueError("Incomplete scientific count: "+key)
    if result["ledger_file_identity"]!=result["ledger_fsynced_prefix"]:
        raise ValueError("Uncommitted ledger tail")
    raw=bounded("EVENTS.private.jsonl",4<<20,result["ledger_file_identity"])
    lines=raw.splitlines()
    if len(lines)!=count+106 or result["events_fsynced"]!=len(lines):
        raise ValueError("Ledger roster")
    observed=pairs=multiply=add=0
    for line in lines:
        if len(line)+1>2048:raise ValueError("Event size")
        item=json.loads(line)
        if item.get("kind")=="prior_source_statistic":
            observed+=1
            for key in ("make","verify"):
                work=item[key];counts=work["counts"]
                if work["status"]!="completed":raise ValueError("Incomplete source operation")
                if (counts["integer_multiplications_completed"]!=counts["integer_multiplications_reserved"]
                    or counts["integer_additions_completed"]!=counts["integer_additions_reserved"]):
                    raise ValueError("Interrupted integer loop")
                multiply+=counts["integer_multiplications_completed"]
                add+=counts["integer_additions_completed"]
        elif item.get("kind")=="prior_pair_complete":pairs+=1
    work=protocol["static_work"]
    if (observed!=count or pairs!=105 or multiply!=work["integer_multiplications"]
        or add!=work["integer_additions"]
        or result["batch_budget"]["totals"]["typed_arithmetic"]!=work["all_original_Work_arithmetic_without_postprocessing"]
        or result["batch_budget"]["totals"]["typed_operations"]!=work["original_Typed_operations"]):
        raise ValueError("Frozen complete loop/Work totals")
    bounded("PRIOR_CACHE.private.bin",4<<20,result["cache"])
    if result["external_scientific_completion_admitted"] is not False:
        raise ValueError("Worker cannot grant external admission")
    before=result["owner_receipts_before"];after=result["owner_receipts_after"]
    if (before!=after or before["role"]!="worker"
        or before["link_identity"]!=owner_observation["link_identity"]
        or before["source_process"]!=owner_observation["source_process"]
        or before["binding"]!=owner_observation["binding"]):
        raise ValueError("Same observed normal owner receipt chain")
    start=json.loads(bounded("PROCESS_START.private.json",65536))
    child=before["observer_process"]
    if (start["pid"]!=child["pid"] or start["identity"][3]!=child["starttime_ticks"]
        or start["identity"][0]!=owner_observation["source_process"]["pid"]):
        raise ValueError("Scientific child PID/starttime binding")
    return True

def main():
    if len(sys.argv) != 3:
        raise ValueError("Protocol relative path and external SHA required")
    protocol_path = ROOT / sys.argv[1]
    if not protocol_path.resolve().is_relative_to(ROOT):
        raise ValueError("Protocol outside task root")
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    if len(protocol_raw) > 131072 or hashlib.sha256(protocol_raw).hexdigest() != sys.argv[2]:
        raise ValueError("Externally frozen protocol required")
    if protocol["schema"] != "pft.real-physical-prior-normal-owner-contract.v2" or protocol["state"] != "FROZEN_OWNER_RECEIPTS_REQUIRED":
        raise ValueError("Prepared inputs do not admit execution")
    OUT = ROOT / ("attempt_" + protocol["parent"] + "_" + str(protocol["batch_index"]))
    if protocol["parent"] not in ("configured_parent", "latest_retained") or type(protocol["batch_index"]) is not int or protocol["batch_index"] not in (0, 1):
        raise ValueError("Frozen parent/batch roster")
    for name, pin in protocol["sources"].items():
        raw = (ROOT / name).read_bytes()
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("source changed before launch: " + name)
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("external SIGCHLD reaper disallowed")
    owner_raw=(ROOT/"owner_receipts.py").read_bytes()
    owner_pin=protocol["sources"]["owner_receipts.py"]
    if len(owner_raw)!=owner_pin["bytes"] or hashlib.sha256(owner_raw).hexdigest()!=owner_pin["sha256"]:
        raise ValueError("Frozen owner receipt source")
    owner={"__file__":str(ROOT/"owner_receipts.py"),"__name__":"frozen_normal_owner_receipts"}
    exec(compile(owner_raw,owner["__file__"],"exec"),owner)
    owner_observation=owner["verify_chain"](ROOT,protocol,protocol_raw,sys.argv[2],"supervisor")
    OUT.mkdir(mode=0o700, exist_ok=False)
    parent = os.getpid()
    cpu = min(os.sched_getaffinity(0))
    def preexec():
        if os.getppid() != parent:
            os._exit(120)
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(1, int(signal.SIGKILL), 0, 0, 0) != 0 or os.getppid() != parent:
            os._exit(121)
        resource.setrlimit(resource.RLIMIT_CPU, (550, 560))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {cpu})
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    command = [sys.executable, "-I", "-B", str(ROOT / "run_real_prior_batch.py"),
               "--protocol", str(protocol_path),
               "--protocol-sha256", sys.argv[2], "--output", str(OUT)]
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    terminal = {"status": "TERMINAL_UNCONFIRMED", "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest()}
    with (OUT / "STDOUT.txt").open("xb") as stdout, (OUT / "STDERR.txt").open("xb") as stderr:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 start_new_session=True, preexec_fn=preexec,
                                 env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
                                      "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                                      "MKL_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
                                      "NUMEXPR_NUM_THREADS": "1",
                                      "HEPTA_PRIVATE_INPUT_ROOT":os.environ["HEPTA_PRIVATE_INPUT_ROOT"],
                                      "HEPTA_PRIVATE_INPUT_ATTESTATION":os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"],
                                      "PFT_OWNER_LINK_PATH":os.environ["PFT_OWNER_LINK_PATH"],
                                      "PFT_OWNER_LINK_SHA256":os.environ["PFT_OWNER_LINK_SHA256"]})
        ident = None
        timed_out = False
        try:
            ident = identity(child.pid)
            if ident[:3] != (parent, child.pid, child.pid):
                raise RuntimeError("new child session identity mismatch")
            record(OUT / "PROCESS_START.private.json", {
                "pid": child.pid, "identity": ident, "command": command,
                "protocol_sha256": terminal["protocol_sha256"], "affinity": [cpu],
                "limits": {"cpu": [550, 560], "address_space": 512 << 20,
                           "file_size": 4 << 20, "file_descriptors": 64,
                           "core_dump": 0, "nice": 15, "parent_death_signal": 9,
                           "wall_seconds": 575}})
            while True:
                if child.returncode is not None or identity(child.pid) != ident:
                    raise RuntimeError("owned unreaped leader identity changed")
                event = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if event is not None:
                    break
                if time.monotonic() - started >= 575:
                    timed_out = True
                    os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(0.05)
            if child.returncode is not None or identity(child.pid) != ident:
                raise RuntimeError("identity changed before final reap")
            # Keep the authenticated leader unreaped until any owned descendants
            # have received the cleanup signal. This scalar source spawns none.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            code = child.wait(timeout=5)
            terminal.update({"status": "PROCESS_REAPED", "exit_code": code, "timed_out": timed_out})
        except BaseException as e:
            terminal["error"] = {"type": type(e).__name__, "message": str(e)}
            if child.returncode is None:
                try:
                    if ident is None:
                        # Direct child remains owned/unreaped; no process-group identity was admitted.
                        os.kill(child.pid, signal.SIGKILL)
                        terminal["cleanup_returncode"] = child.wait(timeout=5)
                    elif identity(child.pid) == ident:
                        os.killpg(child.pid, signal.SIGKILL)
                        terminal["cleanup_returncode"] = child.wait(timeout=5)
                except BaseException as ce:
                    terminal["cleanup_error"] = str(ce)
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    terminal.update({
        "supervisor_wall_seconds": time.monotonic() - started,
        "os_child_user_cpu_seconds": usage1.ru_utime - usage0.ru_utime,
        "os_child_system_cpu_seconds": usage1.ru_stime - usage0.ru_stime,
        "result_present": (OUT / "RESULT.private.json").is_file(),
        "stdout_bytes": (OUT / "STDOUT.txt").stat().st_size,
        "stderr_bytes": (OUT / "STDERR.txt").stat().st_size,
    })
    terminal["source_bookends_match"] = True
    for name,pin in protocol["sources"].items():
        raw=(ROOT/name).read_bytes()
        if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
            terminal["source_bookends_match"]=False
    if (OUT/"RESULT.private.json").is_file():
        raw=(OUT/"RESULT.private.json").read_bytes()
        terminal["result_identity"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    terminal["protocol_bookends_match"] = protocol_path.read_bytes() == protocol_raw
    terminal["result_artifacts_validated"] = False
    if terminal.get("exit_code") == 0 and not terminal.get("timed_out", True):
        try:
            final_owner=owner["verify_chain"](ROOT,protocol,protocol_raw,sys.argv[2],"supervisor")
            if final_owner!=owner_observation:
                raise ValueError("Normal owner receipt bookends")
            terminal["normal_owner_observation"]=owner_observation
            terminal["result_artifacts_validated"] = validate_artifacts(OUT, protocol, terminal["protocol_sha256"], owner_observation)
        except BaseException as e:
            terminal["validation_error"] = {"type": type(e).__name__, "message": str(e)[:2048]}
    terminal["supervisor_wall_seconds_before_terminal"] = time.monotonic() - started
    record(OUT / "PROCESS_STATUS.private.json", terminal)
    print(json.dumps(terminal, sort_keys=True))
    return 0 if (terminal.get("status") == "PROCESS_REAPED" and terminal.get("exit_code") == 0
                 and not terminal.get("timed_out", True) and terminal["result_present"]
                 and terminal["source_bookends_match"] and terminal["protocol_bookends_match"]
                 and terminal["result_artifacts_validated"]) else 1

if __name__ == "__main__":
    raise SystemExit(main())

