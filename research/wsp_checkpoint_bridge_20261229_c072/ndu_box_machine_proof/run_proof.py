"""One-shot reviewed supplied-ELF proof; never run or recompile the subject."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import sys
import time
import types

HERE = Path(__file__).resolve().parent
LIMITS = {
    "address_space_bytes": 536870912, "cpu_affinity_count": 1, "minimum_nice": 10,
    "shared_checker_timeout_ms": 60000, "cpu_soft_seconds": 90,
    "cpu_hard_seconds": 95, "outer_wall_seconds": 180,
    "single_query_bytes": 16777216, "aggregate_query_bytes": 83886080,
    "minimum_output_free_bytes": 134217728, "solver_query_count": 5,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bootstrap(protocol):
    entry = protocol["catalog"]["extension/proof_custody.py"]
    path = HERE / "proof_custody.py"
    require(str(path) == entry["path"] and path.resolve(strict=True) == path and
            stat.S_ISREG(path.lstat().st_mode), "bootstrap path differs")
    data = path.read_bytes()
    require(len(data) == entry["bytes"] and
            hashlib.sha256(data).hexdigest() == entry["sha256"], "bootstrap source differs")
    module = types.ModuleType("proof_custody")
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(data, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def bounded_resources():
    for name, soft, hard in (
            (resource.RLIMIT_AS, 536870912, 536870912),
            (resource.RLIMIT_CPU, 90, 95),
            (resource.RLIMIT_FSIZE, 16777216, 16777216)):
        old_soft, old_hard = resource.getrlimit(name)
        require((old_soft == resource.RLIM_INFINITY or old_soft >= soft) and
                (old_hard == resource.RLIM_INFINITY or old_hard >= hard),
                "existing process limit is stricter; no automatic increase")
        resource.setrlimit(name, (soft, hard))
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "no allowed CPU")
    os.sched_setaffinity(0, {min(allowed)})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 10:
        os.nice(10 - current_nice)
    require(len(os.sched_getaffinity(0)) == 1 and
            os.getpriority(os.PRIO_PROCESS, 0) >= 10, "resource binding differs")


def stop_signal(signum, frame):
    raise TimeoutError("bounded proof received termination signal " + str(signum))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1, "invoke with Python -I -S")
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "the retained proof environment is Linux x86_64")
    protocol_bytes = (HERE / "PROTOCOL.json").read_bytes()
    require(len(protocol_bytes) <= 131072 and
            hashlib.sha256(protocol_bytes).hexdigest() == args.protocol_sha256,
            "protocol identity differs from invocation")
    protocol = json.loads(protocol_bytes)
    require(protocol["schema"] == "hepta.ndu-box-machine-proof.protocol.v1" and
            protocol["limits"] == LIMITS, "protocol contract differs")
    custody = bootstrap(protocol)
    require(not any(k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST")
                    for k in os.environ), "native HIA selection is outside this proof contract")
    require(not any(k.startswith("Z3_") for k in os.environ),
            "externally selected solver configuration is outside this contract")
    output = HERE / "qualification"
    require(not output.exists(), "one-shot output already exists; no replay")
    output.mkdir(exist_ok=False)
    started_wall, started_cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.ndu-box-machine-proof.execution.v1",
              "status": "INCOMPLETE", "ok": False,
              "protocol_sha256": args.protocol_sha256,
              "limits": dict(LIMITS), "subject_native_calls": 0,
              "subject_recompiled_or_relinked": False, "old_corpus_replayed": False,
              "model_or_training_calls": 0, "retry_count": 0}
    audit = {"prohibited_attempts": [], "python_process_handle_opens": 0,
             "pinned_solver_library_opens": 0}
    loaded = []
    progress = output / "PROGRESS.jsonl"
    with progress.open("xb"):
        pass

    def event(value):
        value = {"wall_elapsed_seconds": time.monotonic() - started_wall, **value}
        with progress.open("ab") as stream:
            stream.write((json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode())
            stream.flush()
            os.fsync(stream.fileno())

    emergency_reserve = bytearray(1048576)
    try:
        bounded_resources()
        signal.signal(signal.SIGALRM, stop_signal)
        signal.signal(signal.SIGTERM, stop_signal)
        signal.signal(signal.SIGXCPU, stop_signal)
        signal.alarm(180)
        require(shutil.disk_usage(output).free >= 134217728,
                "insufficient output capacity; no query started")
        before = custody.verify_catalog(protocol["catalog"])
        result["identities_before"] = before
        modules = {name: protocol["catalog"][key]
                   for name, key in protocol["module_source_keys"].items()}
        sys.dont_write_bytecode = True
        custody.install_loader(modules, loaded)
        solver_lib = protocol["catalog"]["solver/z3/lib/libz3.so"]["path"]
        custody.install_execution_audit(solver_lib, audit)
        event({"phase": "all_declared_inputs_verified", "identity_count": len(before)})
        import z3
        import validate_ndu
        subject = protocol["subject_input_keys"]
        validation = validate_ndu.validate(
            custody.read_exact(protocol["catalog"][subject["core"]]),
            custody.read_exact(protocol["catalog"][subject["object"]]),
            custody.read_exact(protocol["catalog"][subject["elf"]]),
            z3, query_directory=output / "queries",
            original_source_identity=protocol["original_checker_source_identity"],
            expected_solver=protocol["original_solver_identity"], event=event)
        result["validation"] = validation
        custody.write_new(output / "VALIDATION.json", validation)
        after = custody.verify_catalog(protocol["catalog"])
        require(after == before, "a pinned input changed during this run")
        require((HERE / "PROTOCOL.json").read_bytes() == protocol_bytes,
                "protocol bytes changed during this run")
        require(not audit["prohibited_attempts"], "forbidden operation was attempted")
        result["all_pinned_inputs_unchanged"] = True
        result["identities_after"] = after
        result["ok"] = bool(validation["ok"] and validation["complete"] and
                            validation["finished_before_shared_deadline"] and
                            validation["completed_query_count"] == 5)
        result["status"] = "PASS_EXACT_NDU_COMPONENT_REFINEMENT" if result["ok"] else "NO_COMPLETED_PROOF"
        event({"phase": "run_finished", "status": result["status"],
               "completed_query_count": validation["completed_query_count"]})
    except BaseException as exc:
        del emergency_reserve
        result.update(status="FAILED_OR_INTERRUPTED", ok=False,
                      error={"type": type(exc).__name__, "message": str(exc)})
        event({"phase": "run_failed", "error_type": type(exc).__name__, "message": str(exc)})
    result.update(
        elapsed_wall_seconds=time.monotonic() - started_wall,
        elapsed_cpu_seconds=time.process_time() - started_cpu,
        maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)),
        cpu_time_limit=list(resource.getrlimit(resource.RLIMIT_CPU)),
        cpu_affinity=sorted(os.sched_getaffinity(0)),
        nice=os.getpriority(os.PRIO_PROCESS, 0), python_version=sys.version,
        platform=platform.system() + "-" + platform.machine(), audit=audit,
        exact_source_modules_loaded=loaded, cgroup_memory_oom_counters_observed=False,
    )
    custody.write_new(output / "RESULT.json", result)
    files = []
    for path in sorted(output.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            files.append({"path": str(path.relative_to(output)), "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
    custody.write_new(output / "OUTPUT_MANIFEST.json", {
        "schema": "hepta.ndu-box-machine-proof.output-manifest.v1", "files": files,
        "manifest_excludes_itself": True, "total_bytes": sum(x["bytes"] for x in files),
    })
    print(json.dumps({"status": result["status"], "ok": result["ok"],
                      "completed_query_count": result.get("validation", {}).get("completed_query_count", 0),
                      "subject_native_calls": 0}))
    signal.alarm(0)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
