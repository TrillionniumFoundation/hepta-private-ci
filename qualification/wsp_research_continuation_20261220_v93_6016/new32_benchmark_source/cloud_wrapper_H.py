"""Normal public Colab supervisor; CONFIG/SOURCES are injected data literals.

This file is source only. Running the generated cloud program requires the
normal reviewed plan and exactly one execute, outside this assembler.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def need(condition, reason):
    if not condition: raise RuntimeError(reason)


def write_new(path, raw):
    with open(path, "xb") as stream:
        os.chmod(path, 0o600)
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(descriptor)
    finally: os.close(descriptor)


def pin(path):
    need(not path.is_symlink() and stat.S_ISREG(path.stat().st_mode), "output_regular_file")
    digest, count = hashlib.sha256(), 0
    with open(path, "rb") as stream:
        while True:
            block = stream.read(1024**2)
            if not block: break
            digest.update(block); count += len(block)
    return {"bytes": count, "sha256": digest.hexdigest()}


def main():
    start, cpu = time.monotonic(), time.process_time()
    key, phase = CONFIG["key"], CONFIG["phase"]
    need(re.fullmatch("[a-z0-9][a-z0-9-]{15,119}", key) is not None and phase in ("A", "B", "D", "H"), "frozen_phase_key")
    cloud_wall, worker_deadline = (300, 285) if phase == "A" else (600, 585)
    entry = "inspection_worker.py" if phase == "A" else "validation_worker.py"
    output, work = Path.cwd() / key, Path.cwd() / (key + "-work")
    if output.exists():
        need(not output.is_symlink() and output.is_dir() and os.stat(output).st_uid == os.getuid() and
             not any(output.iterdir()), "nonempty_or_foreign_prior_output_not_replayed")
    else: output.mkdir(mode=0o700)
    work.mkdir(mode=0o700)
    code = work / "code"; code.mkdir(mode=0o700)
    need(set(SOURCES) == set(CONFIG["worker_sources"]) and entry in SOURCES, "source_closure_names")
    for name, source in SOURCES.items():
        need(Path(name).name == name and name.endswith(".py"), "source_basename")
        raw, expected = source.encode(), CONFIG["worker_sources"][name]
        need(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"], "source_identity")
        write_new(code / name, raw)
    confpath = code / "CONFIG.json"
    write_new(confpath, encoded(CONFIG))
    need(Path(sys.executable).is_absolute(), "absolute_actual_cloud_python")
    command = [sys.executable, "-B", "-u", str(code / entry), str(confpath), str(output), str(work)]
    intent = {"schema": "wsp-v4-public-worker-once-intent-v1", "key": key, "phase": phase, "command": command,
        "worker_sources": CONFIG["worker_sources"], "config": pin(confpath), "worker_processes_max": 1,
        "worker_wall_seconds_max": worker_deadline, "interrupt_grace_seconds": 5, "force_kill_wait_seconds": 2,
        "automatic_retries": 0, "private_CPU_profile_applied": False}
    write_new(work / "WORKER_INTENT.json", encoded(intent))
    for directory in (code, work, output, Path.cwd()): sync_dir(directory)
    record = {"schema": "wsp-v4-normal-public-controller-v1", "scientific_key": key, "phase": phase,
        "durable_prelaunch_intent": intent, "intent_sha256": hashlib.sha256(encoded(intent)).hexdigest(),
        "new_worker_process_intents": 1, "new_worker_processes_started": 0,
        "provider_wall_seconds": cloud_wall, "worker_deadline_seconds": worker_deadline,
        "worker_interrupt_grace_seconds": 5, "private_cpu_profile_applied": False,
        "cgroup_cpu_memory_claim": False, "attempts": 1, "automatic_retries": 0,
        "timeout": False, "unknown_launch_outcome": False,
        "stdout_stderr_each_monitor_threshold_bytes": 1024**2,
        "stream_threshold_is_cooperative_not_instantaneous": True}
    child = None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        with open(output / "CLOUD_STDOUT.bin", "xb") as so, open(output / "CLOUD_STDERR.bin", "xb") as se:
            environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
                "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                "TOKENIZERS_PARALLELISM": "false", "CUBLAS_WORKSPACE_CONFIG": ":4096:8"}
            try:
                child = subprocess.Popen(command, cwd=work, stdin=subprocess.DEVNULL, stdout=so,
                                         stderr=se, start_new_session=True, env=environment)
            except BaseException:
                record["unknown_launch_outcome"] = True
                raise
            record["new_worker_processes_started"], record["pid"] = 1, child.pid
            while child.poll() is None:
                elapsed = time.monotonic() - start
                oversized = os.fstat(so.fileno()).st_size > 1024**2 or os.fstat(se.fileno()).st_size > 1024**2
                if elapsed >= worker_deadline or oversized:
                    record["timeout"], record["stream_bound_exceeded"] = elapsed >= worker_deadline, oversized
                    os.killpg(child.pid, signal.SIGINT)
                    try: child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=2); record["forced_kill"] = True
                    break
                time.sleep(0.2)
            record["returncode"] = child.returncode
            so.flush(); se.flush(); os.fsync(so.fileno()); os.fsync(se.fileno())
    except BaseException as error:
        record.update({"exception_type": type(error).__name__, "exception": str(error), "traceback": traceback.format_exc()})
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=2)
            except BaseException as stop_error: record["stop_exception"] = str(stop_error)
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record["waited_child_rusage_delta"] = {"user": usage_after.ru_utime - usage_before.ru_utime,
        "system": usage_after.ru_stime - usage_before.ru_stime,
        "scope": "waited worker and its reaped descendants; do not add inner pip CPU again"}
    record["parent_own_cpu_seconds"] = time.process_time() - cpu
    record["whole_wall_seconds_before_artifact_finalization"] = time.monotonic() - start
    for name in ("CLOUD_STDOUT.bin", "CLOUD_STDERR.bin"):
        path = output / name
        if path.exists() and path.stat().st_size > 1024**2: record["stream_bound_exceeded"] = True
    result_path = output / "RESULT.json"
    if result_path.is_file() and result_path.stat().st_size <= 4 * 1024**2:
        try:
            result = json.loads(result_path.read_bytes())
            expected_schema = {"A": "wsp-v4-inspection-result-v1", "B": "wsp-v4-validation-result-v1",
                               "D": "wsp-v5-eight-subset-diagnostics-result-v1",
                               "H": "wsp-known-source-excluded32-three-endpoint-v1"}[phase]
            need(result.get("schema") == expected_schema and result.get("scientific_key") == key and result.get("phase") == phase,
                 "actual_worker_result_identity")
            record["scientific_result_completed"] = result.get("completed") is True
            record["capsule_ready_for_one_editor"] = result.get("capsule_ready_for_one_editor")
            record["candidate_passed_pragmatic_gate"] = result.get("candidate_passed_pragmatic_gate")
        except BaseException as error:
            record["result_parse_error"] = str(error)
    # Normal fixed-artifact collection needs declared paths on a failed prefix.
    # These markers are explicitly absent outputs, never scientific evidence.
    missing = []
    for name in CONFIG["artifacts"]:
        if name in {"CLOUD_PROCESS.json", "OUTPUT_INDEX.json"}: continue
        path = output / name
        if not path.exists():
            missing.append(name)
            raw = encoded({"not_produced": True, "artifact": name,
                "reason": "worker did not produce this artifact"}) if name.endswith(".json") else b""
            write_new(path, raw)
    record["not_produced_artifacts"] = missing
    record["overall_passed"] = bool(record.get("returncode") == 0 and record.get("scientific_result_completed") is True and
        not missing and not record["timeout"] and not record["unknown_launch_outcome"] and
        not record.get("stream_bound_exceeded", False))
    record["quality_negative_is_not_execution_failure"] = True
    raw_record = encoded(record)
    need(len(raw_record) <= 65536, "controller_record_bound")
    write_new(output / "CLOUD_PROCESS.json", raw_record)
    entries, total = [], 0
    for name in CONFIG["artifacts"]:
        if name == "OUTPUT_INDEX.json": continue
        identity = pin(output / name)
        entries.append({"name": name, **identity, "not_produced": name in missing}); total += identity["bytes"]
    bounded = len(CONFIG["artifacts"]) <= 32 and all(row["bytes"] <= 4 * 1024**2 for row in entries) and total <= 32 * 1024**2
    index = {"schema": "wsp-v4-public-output-index-v1", "scientific_key": key, "phase": phase,
        "artifacts": entries, "bytes_excluding_index": total, "count_excluding_index": len(entries),
        "all_collection_bounds_passed": bounded, "worker_and_parent_passed": record["overall_passed"],
        "missing_artifact_markers_are_not_real_outputs": True, "index_sha256_is_provided_by_normal_collect": True}
    raw_index = encoded(index)
    bounded = bounded and len(raw_index) <= 65536 and total + len(raw_index) <= 32 * 1024**2
    index["all_collection_bounds_passed"] = bounded; raw_index = encoded(index)
    write_new(output / "OUTPUT_INDEX.json", raw_index); sync_dir(output)
    print(json.dumps({"scientific_key": key, "phase": phase, "overall_passed": record["overall_passed"],
        "returncode": record.get("returncode"), "artifacts": len(entries) + 1,
        "collected_bytes": total + len(raw_index), "collection_bounds_passed": bounded,
        "candidate_passed_pragmatic_gate": record.get("candidate_passed_pragmatic_gate"),
        "timeout": record["timeout"], "unknown": record["unknown_launch_outcome"]}), flush=True)
    if not record["overall_passed"] or not bounded: raise RuntimeError("public_V4_failed_prefix_retained")


if __name__ == "__main__":
    main()
