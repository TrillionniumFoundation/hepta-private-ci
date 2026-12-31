"""One local CPU2 execution of the unchanged R12 package; no automatic replay."""
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import uuid

BASE = Path("/tmp/hcsn-joint-rate-fano-r12-local-20261231-v1")
REQUEST = "hcsn-joint-rate-fano-edit-r12-20261231-v1"
PAYLOAD_SHA = "28912f3632d29d65f7d89b0e1fc7a1a6dcd0740a734b359227c9a238a20bc762"
MANIFEST_SHA = "028add7630ca68aa22b6ba628fdaf8c2c46f512771360e810b11c62e716538ad"
MIB = 1024**2

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def write_json(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    require(path.read_bytes() == raw, "Dispatch receipt readback failed")

def memory():
    result = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:", "VmRSS:")):
            key, value, unit = line.split()
            result[key[:-1]+"_bytes"] = int(value)*1024
    return result

def main():
    require(BASE.is_dir() and not BASE.is_symlink(), "Pinned package missing")
    start_path, finish_path = BASE/"LOCAL_DISPATCH_STARTED.json", BASE/"LOCAL_DISPATCH_FINISHED.json"
    require(not start_path.exists() and not finish_path.exists(),
            "Local execution already has an identity; recover without replay")
    require(2 in os.sched_getaffinity(0), "CPU2 unavailable")
    os.sched_setaffinity(0, {2})
    require(os.sched_getaffinity(0) == {2}, "Actual CPU2 pin failed")
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
    began = time.monotonic()
    signal.setitimer(signal.ITIMER_REAL, 360.0, 0.0)
    before = memory()
    parent_b = max(256*MIB, math.ceil(before["VmSize_bytes"]/(64*MIB))*64*MIB+64*MIB)
    require(parent_b <= 4096*MIB, "Dispatch parent baseline too large")
    hard_as = resource.getrlimit(resource.RLIMIT_AS)[1]
    require(hard_as == resource.RLIM_INFINITY or hard_as >= max(parent_b, 768*MIB),
            "Inherited hard AS cannot admit worker")
    resource.setrlimit(resource.RLIMIT_AS, (parent_b, hard_as))
    usage = resource.getrusage(resource.RUSAGE_SELF)
    soft_cpu = math.ceil(usage.ru_utime+usage.ru_stime)+60
    hard_cpu = resource.getrlimit(resource.RLIMIT_CPU)[1]
    require(hard_cpu == resource.RLIM_INFINITY or hard_cpu >= max(soft_cpu+5, 210),
            "Inherited hard CPU cannot admit worker")
    resource.setrlimit(resource.RLIMIT_CPU, (soft_cpu, hard_cpu))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*MIB, 64*MIB))
    require(signal.getsignal(signal.SIGALRM) == signal.SIG_DFL
            and signal.SIGALRM not in signal.pthread_sigmask(signal.SIG_BLOCK, set())
            and 0 < signal.getitimer(signal.ITIMER_REAL)[0] <= 360,
            "Kernel wall-clock timer is inactive")
    fields = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()
    execution_id = str(uuid.uuid4())
    report = dict(execution_id=execution_id, request_id=REQUEST,
        provider="Local CPU2 fallback after HeptaRuntime pre-submit failures",
        science_commit="0db0566a3bc844420d91b080091f115829db0f46",
        wrapper_commit="8f002e40209b849d55f56a33a35f3e006a63bf70",
        manifest_sha256=MANIFEST_SHA,
        dispatcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        payload_sha256=PAYLOAD_SHA, cpu=2,
        parent_identity=dict(pid=os.getpid(), pgid=os.getpgrp(), start_ticks=int(fields[19])),
        parent_bootstrap_address_limit_bytes=parent_b,
        scientific_pair_limit="actual frozen-wrapper parent B + worker 768 MiB",
        timer=dict(kind="OS ITIMER_REAL / unblocked default SIGALRM", seconds=360,
            remaining=signal.getitimer(signal.ITIMER_REAL)[0], separate_resident_supervisor=False,
            hard_expiry="kernel terminates parent; worker retains original PDEATHSIG",
            missing_finish_is_not_success_or_reaped=True),
        rlimit_as_before=list(resource.getrlimit(resource.RLIMIT_AS)),
        rlimit_cpu_before=list(resource.getrlimit(resource.RLIMIT_CPU)),
        affinity_before=sorted(os.sched_getaffinity(0)), memory_before=memory(),
        prior_ROG_metadata_status="UNKNOWN; not retired or declared unexecuted/reaped",
        prior_ROG_metadata_key="hcsn-r12-provider-only-rog-build-20261231-v1",
        local_payload_entry_intent=True, payload_entry_attempts=0,
        scientific_calls_before_start_record=0, scientific_result_accepted=False,
        runtime_adopted=False, accepted=False)
    write_json(start_path, report)
    payload = BASE/"r12_local_execute.py"
    old_cwd = Path.cwd()
    try:
        raw = payload.read_bytes()
        require(len(raw) == 1936408 and hashlib.sha256(raw).hexdigest() == PAYLOAD_SHA,
                "Pinned local payload changed")
        manifest = BASE/"root/tools/hcsn/joint_rate_fano_edit_20261231_r12/EXECUTION_MANIFEST.json"
        require(hashlib.sha256(manifest.read_bytes()).hexdigest() == MANIFEST_SHA,
                "Pinned manifest changed")
        report["source_binding_before_payload"] = True
        report["payload_entry_attempts"] = 1
        write_json(BASE/"LOCAL_PAYLOAD_ENTRY_INTENT.json",
                   dict(execution_id=execution_id, request_id=REQUEST,
                        payload_sha256=PAYLOAD_SHA, payload_entry_attempts=1))
        os.chdir(BASE)
        with (BASE/"LOCAL_STDOUT.log").open("x") as output, \
             (BASE/"LOCAL_STDERR.log").open("x") as errors, \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            exec(compile(raw, str(payload), "exec"),
                 {"__name__": "__main__", "__file__": str(payload)})
            output.flush(); errors.flush()
            os.fsync(output.fileno()); os.fsync(errors.fileno())
        final_path = BASE/("run-"+REQUEST)/"FINAL_TRANSPORT_RECEIPT.json"
        final_raw = final_path.read_bytes()
        final = json.loads(final_raw)
        report["final_transport_receipt"] = dict(path=str(final_path), bytes=len(final_raw),
            sha256=hashlib.sha256(final_raw).hexdigest(), value=final)
        require(final["request_id"] == REQUEST and final["science_accepted"] is True
                and final["owned_worker_reaped"] is True
                and final["worker_creation_unknown"] is False
                and final["science_gate_writes"] == 1 and final["gate_write_intent"] is True
                and not final["archive_failures"] and final["archive"]["within_32MiB"] is True,
                "Original transport/ownership acceptance failed")
        require(hashlib.sha256(payload.read_bytes()).hexdigest() == PAYLOAD_SHA,
                "Payload changed after execution")
        require(signal.getsignal(signal.SIGALRM) == signal.SIG_DFL
                and signal.SIGALRM not in signal.pthread_sigmask(signal.SIG_BLOCK, set())
                and 0 < signal.getitimer(signal.ITIMER_REAL)[0] <= 360,
                "Total timer changed during execution")
        report["scientific_result_accepted"] = True
        report["accepted"] = True
    except BaseException as error:
        report["failure"] = dict(type=type(error).__name__, message=str(error),
                                 traceback=traceback.format_exc())
        report["accepted"] = False
    finally:
        os.chdir(old_cwd)
        report["wall_seconds_through_original_archive"] = time.monotonic()-began
        report["timer_remaining_before_final_receipt"] = signal.getitimer(signal.ITIMER_REAL)[0]
        report["affinity_after"] = sorted(os.sched_getaffinity(0))
        report["rlimit_as_after"] = list(resource.getrlimit(resource.RLIMIT_AS))
        report["rlimit_cpu_after"] = list(resource.getrlimit(resource.RLIMIT_CPU))
        report["memory_after"] = memory()
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["parent_rusage"] = dict(user_seconds=usage.ru_utime,
            system_seconds=usage.ru_stime, maximum_rss_bytes=usage.ru_maxrss*1024)
        report["raw_files_preserved"] = True
        if report["wall_seconds_through_original_archive"] >= 360:
            report["accepted"] = False
        write_json(finish_path, report)
        signal.setitimer(signal.ITIMER_REAL, 0.0, 0.0)
    print(json.dumps(dict(execution_id=execution_id, request_id=REQUEST,
        accepted=report["accepted"], scientific_result_accepted=report["scientific_result_accepted"],
        payload_entry_attempts=report["payload_entry_attempts"],
        wall_seconds=report["wall_seconds_through_original_archive"],
        receipt=str(finish_path)), allow_nan=False), flush=True)
    return 0 if report["accepted"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
