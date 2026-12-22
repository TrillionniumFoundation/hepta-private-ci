#!/usr/bin/env python3
"""One create-only, fixed native226 forward event; no automatic retry."""
import argparse, csv, hashlib, json, math, os, pathlib, platform, resource
import signal, struct, subprocess, sys, time
from pathlib import Path

ID = "p15-native226-fixed-sse-round0-d01ae8c518bc-v1"
ATTEMPT_ID = "p15-native226-runtime-qualified-attempt2-d01ae8c518bc-v2"
CPU_SECONDS = 60
WALL_SECONDS = 90
ADDRESS_SPACE = 512 * 1024 * 1024
MAX_OUTPUT = 32 * 1024 * 1024
MAX_FILE = 4 * 1024 * 1024
CONTROL_RESERVE = 1024 * 1024
EXPECTED_SOURCE = "408cb325f0b700e5ce2d03ae80adb2f9a5c7705baa2e5115ee0f513026123019"
EXPECTED_BINARY = "71f50d7425c4f0d0ed8b9458acc12b5238d5b0ff1e58d27e097047e0f08f9352"

class BudgetStop(BaseException):
    pass

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def save_new(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(data) > MAX_FILE:
        raise ValueError("control file exceeds fixed single-file cap")
    with Path(path).open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def file_record(path, root=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("not an actual regular file: " + str(path))
    st = path.stat()
    if st.st_nlink != 1:
        raise ValueError("unexpected hard-link alias: " + str(path))
    return {"path": str(path.relative_to(root)) if root else str(path),
            "bytes": st.st_size, "sha256": sha(path)}

def check_file(pin):
    path = Path(pin["path"])
    if not path.is_file() or path.stat().st_size != pin["bytes"] or sha(path) != pin["sha256"]:
        raise ValueError("runtime pin mismatch: " + str(path))

def verify_bundle(root, freeze, output, guard):
    expected = {row["path"]: row for row in freeze["files"]}
    actual = set()
    for path in sorted(root.rglob("*")):
        if path == output or output in path.parents:
            continue
        if path.is_symlink():
            raise ValueError("source tree symlink")
        if path.is_file() and path != root / "EXECUTION_FREEZE.json":
            actual.add(str(path.relative_to(root)))
    if actual != set(expected):
        raise ValueError("exact execution bundle roster mismatch")
    total = 0
    for rel, row in expected.items():
        guard()
        path = root / rel
        if Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("invalid freeze path")
        got = file_record(path, root)
        if got != row:
            raise ValueError("execution bundle changed: " + rel)
        total += got["bytes"]
    if sha(root / "source/SOURCE_FREEZE.json") != EXPECTED_SOURCE:
        raise ValueError("wrong original source freeze")
    if sha(root / "bin/native226") != EXPECTED_BINARY:
        raise ValueError("wrong compiled native executable")
    return {"files": len(expected), "bytes": total, "all_equal": True}

def verify_runtime(runtime, binary):
    if platform.system() != runtime["platform_system"] or platform.machine() != runtime["machine"]:
        raise ValueError("platform mismatch")
    if sys.version != runtime["python_version"] or Path(sys.executable).resolve() != Path(runtime["python"]["path"]):
        raise ValueError("Python runtime mismatch")
    flags = {"isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
             "dont_write_bytecode": sys.flags.dont_write_bytecode, "pycache_prefix": sys.pycache_prefix}
    if flags != runtime["python_flags"]:
        raise ValueError("Python isolation/bytecode flags differ")
    if Path("/etc/ld.so.preload").exists():
        raise ValueError("new loader preload configuration")
    pins = [runtime["python"], runtime["native_loader"], runtime["ld_so_cache"]]
    pins += runtime["native_dynamic_dependencies"] + runtime["python_native_mappings"]
    pins += [p for p in runtime["python_imported_modules"] if "path" in p]
    unique = {p["path"]: p for p in pins}
    for pin in unique.values():
        check_file(pin)
    if sha(binary) != runtime["native_binary"]["sha256"]:
        raise ValueError("bundled binary does not match inspected ELF")
    current_maps = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(None, 5)
        if len(fields) == 6 and fields[5].startswith("/") and Path(fields[5]).is_file():
            path = Path(fields[5]).resolve()
            if ".so" in path.name or path == Path(sys.executable).resolve():
                current_maps.add(str(path))
    allowed_maps = {p["path"] for p in runtime["python_native_mappings"]}
    if not current_maps <= allowed_maps:
        raise ValueError("unfrozen Python native mapping: " + repr(sorted(current_maps-allowed_maps)))
    return {"unique_external_pins_checked": len(unique), "native_mapping_paths": sorted(current_maps),
            "python_flags": flags, "native_loader_invoked_for_this_preflight": False}

def output_inventory(output, hash_files=False):
    rows = []
    total = 0
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("output symlink")
        if path.is_file():
            size = path.stat().st_size
            total += size
            if size > MAX_FILE:
                raise BudgetStop("single output file cap")
            if hash_files:
                rows.append(file_record(path, output))
    if total > MAX_OUTPUT:
        raise BudgetStop("total output cap")
    return {"bytes": total, "files": rows}

def child_cpu(pid):
    try:
        data = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
        return (int(data[11]) + int(data[12])) / os.sysconf("SC_CLK_TCK")
    except FileNotFoundError:
        return 0.0

def parse_cli(argv=None):
    """The sole actual and metadata CLI initialization path."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-frozen-forward-once", action="store_true", required=True)
    parser.add_argument("--expected-freeze-sha256", required=True)
    return parser.parse_args(argv)

def main():
    args = parse_cli()
    root = Path(__file__).resolve().parent
    output = root / "execution-v2"
    freeze_path = root / "EXECUTION_FREEZE.json"
    if sha(freeze_path) != args.expected_freeze_sha256:
        raise SystemExit("execution freeze hash differs; native not started")
    freeze = json.loads(freeze_path.read_bytes())
    if (freeze["experiment_id"] != ID or freeze["attempt_id"] != ATTEMPT_ID or
            freeze["native_forward_calls_before_freeze"] != 0):
        raise SystemExit("wrong frozen event")
    if output.exists():
        raise SystemExit("create-only execution directory already exists; no retry")
    # Only this attempt creates this directory. Admission failures consume the attempt.
    output.mkdir()
    start = time.monotonic()
    own0 = resource.getrusage(resource.RUSAGE_SELF)
    children0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    native_started = False
    native_exit = None
    phase = "preflight"
    failure = None
    before = after = runtime_check = admission = readback = None
    native_elapsed = None
    before_native = None
    child_usage = None
    received_signal = None
    guard_enabled = True
    stdout = stderr = None

    def cpu_total():
        alive = process is not None and process.poll() is None
        own = resource.getrusage(resource.RUSAGE_SELF)
        kids = resource.getrusage(resource.RUSAGE_CHILDREN)
        value = own.ru_utime + own.ru_stime - own0.ru_utime - own0.ru_stime
        value += kids.ru_utime + kids.ru_stime - children0.ru_utime - children0.ru_stime
        if alive:
            value += child_cpu(process.pid)
        return value

    def guard():
        if not guard_enabled:
            return
        if time.monotonic() - start >= WALL_SECONDS:
            raise BudgetStop("wall budget reached")
        # Reserve half a CPU-second for stop/control handling; never enlarge 60 s.
        if cpu_total() >= CPU_SECONDS - 0.5:
            raise BudgetStop("combined parent/child CPU guard reached")

    def on_signal(signum, frame):
        nonlocal received_signal
        received_signal = signum
        raise BudgetStop("received signal " + str(signum))

    signal.signal(signal.SIGALRM, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGXCPU, on_signal)
    signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)
    try:
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
        # Kernel per-process hard CPU limit complements the combined CPU guard.
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
        before = verify_bundle(root, freeze, output, guard)
        runtime = json.loads((root / "runtime/RUNTIME_PINNED_V2.json").read_bytes())
        runtime_check = verify_runtime(runtime, root / "bin/native226")
        guard()
        available = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            fields = line.split()
            if fields[0].rstrip(":") in ("MemAvailable", "MemTotal"):
                available[fields[0].rstrip(":")] = int(fields[1]) * 1024
        stat = os.statvfs(root)
        disk_free = stat.f_bavail * stat.f_frsize
        affinity = sorted(os.sched_getaffinity(0))
        cpu = runtime["selected_cpu"]
        if available.get("MemAvailable", 0) < 1024*1024*1024 or disk_free < 256*1024*1024:
            raise ValueError("fresh memory/disk admission failed")
        if cpu not in affinity:
            raise ValueError("frozen CPU no longer allowed")
        retirement = [str(p) for p in root.parent.rglob("*")
                      if p.is_file() and any(token in p.name.upper() for token in
                                             ("RETIRED", "RETIREMENT", "CANCELLED", "CANCELED"))]
        if retirement:
            raise ValueError("task-local lifecycle marker requires review: " + repr(retirement))
        os.sched_setaffinity(0, {cpu})
        cgroup = Path("/proc/self/cgroup").read_text()
        admission = {"memory": available, "disk_free_bytes": disk_free,
                     "load_average": list(os.getloadavg()), "allowed_affinity_before": affinity,
                     "selected_cpu": cpu, "effective_affinity": sorted(os.sched_getaffinity(0)),
                     "proc_cgroup": cgroup, "task_local_retirement_markers": retirement,
                     "scope": "fresh local admission; no retired target or other task directory"}
        save_new(output / "ADMISSION.json", admission)
        save_new(output / "RUNTIME_REVALIDATION.json", runtime_check)
        save_new(output / "SOURCE_BEFORE.json", before)
        remaining_cpu = int(CPU_SECONDS - cpu_total())
        if remaining_cpu < 1:
            raise BudgetStop("no child CPU budget remains")
        command = [str(root / "bin/native226"), "--execute-frozen-forward-once",
                   str(root / "source/inputs"), str(output / "native")]
        native_env = runtime["sanitized_native_environment"]
        start_record = {"schema": "hepta.p15.native226.launch-start.v2", "experiment_id": ID,
                        "attempt_id": ATTEMPT_ID,
                        "command": command, "cwd": str(root), "environment": native_env,
                        "freeze_sha256": args.expected_freeze_sha256, "phase": "admitted_before_spawn",
                        "child_cpu_hard_seconds": remaining_cpu, "combined_cpu_guard_seconds": 59.5,
                        "cpu_budget_seconds": CPU_SECONDS, "wall_budget_seconds": WALL_SECONDS,
                        "address_space_bytes": ADDRESS_SPACE, "single_file_bytes_max": MAX_FILE,
                        "output_bytes_max": MAX_OUTPUT, "automatic_retry": False}
        save_new(output / "START.json", start_record)
        def child_limits():
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
            resource.setrlimit(resource.RLIMIT_CPU, (remaining_cpu, remaining_cpu))
            resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
            os.sched_setaffinity(0, {cpu})
        stdout = (output / "native.stdout.log").open("xb")
        stderr = (output / "native.stderr.log").open("xb")
        phase = "native_forward"
        before_native = time.monotonic()
        process = subprocess.Popen(command, cwd=root, env=native_env,
                                   stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   preexec_fn=child_limits, close_fds=True)
        native_started = True
        save_new(output / "NATIVE_PID.json", {"pid": process.pid, "started": True, "retries": 0})
        while process.poll() is None:
            guard()
            if output_inventory(output)["bytes"] > MAX_OUTPUT - CONTROL_RESERVE:
                raise BudgetStop("output control reserve reached")
            time.sleep(0.05)
        native_exit = process.returncode
        native_elapsed = time.monotonic() - before_native
        stdout.close(); stdout = None
        stderr.close(); stderr = None
        kids = resource.getrusage(resource.RUSAGE_CHILDREN)
        child_usage = {"user_seconds": kids.ru_utime-children0.ru_utime,
                       "system_seconds": kids.ru_stime-children0.ru_stime,
                       "maximum_rss_kib": kids.ru_maxrss,
                       "wall_seconds": native_elapsed, "exit_code": native_exit}
        phase = "saved_output_readback"
        namespace = {"__name__": "frozen_native226_output_readback"}
        exec(compile((root / "check_outputs_v1.py").read_bytes(),
                     str(root / "check_outputs_v1.py"), "exec"), namespace)
        readback = namespace["check_outputs_v1"](root / "source", output / "native", guard)
        save_new(output / "READBACK.json", readback["summary"])
        save_new(output / "READBACK_CHECKS.json", readback["checks"])
        phase = "post_source_revalidation"
        after = verify_bundle(root, freeze, output, guard)
        save_new(output / "SOURCE_AFTER.json", after)
        runtime_after = verify_runtime(runtime, root / "bin/native226")
        save_new(output / "RUNTIME_AFTER.json", runtime_after)
        guard()
        output_inventory(output)
        if native_exit != 0:
            failure = "native exit " + str(native_exit)
        elif readback["summary"]["status"] != "passed":
            failure = "output readback did not pass"
    except BaseException as exc:
        failure = type(exc).__name__ + ": " + str(exc)
    finally:
        guard_enabled = False
        signal.setitimer(signal.ITIMER_REAL, 0)
        # Only our known direct native child is stopped. It creates no child processes.
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
            native_exit = process.returncode
        if stdout is not None:
            stdout.close()
        if stderr is not None:
            stderr.close()
        if native_started and child_usage is None:
            kids = resource.getrusage(resource.RUSAGE_CHILDREN)
            child_usage = {"user_seconds": kids.ru_utime-children0.ru_utime,
                           "system_seconds": kids.ru_stime-children0.ru_stime,
                           "maximum_rss_kib": kids.ru_maxrss, "exit_code": native_exit,
                           "wall_seconds_until_stop": time.monotonic()-before_native}
        # No model or retry is permitted in cleanup. A failed post-check stays visible.
        if after is None:
            try:
                after = verify_bundle(root, freeze, output, lambda: None)
                save_new(output / "SOURCE_AFTER_FAILURE.json", after)
            except BaseException as exc:
                after = {"all_equal": False, "error": type(exc).__name__+": "+str(exc)}
        elapsed = time.monotonic() - start
        own = resource.getrusage(resource.RUSAGE_SELF)
        total_cpu = cpu_total()
        if (elapsed > WALL_SECONDS or total_cpu > CPU_SECONDS) and failure is None:
            failure = "measured event budget exceeded"
        result = {"schema": "hepta.p15.native226.launch-result.v2", "experiment_id": ID,
                  "attempt_id": ATTEMPT_ID,
                  "prior_attempt": {"job_id": "1a29df5416b-d253-aa5f", "native_started": False,
                                    "cpu_seconds": 0.031178999999999995,
                                    "wall_seconds": 0.03190925996750593},
                  "status": "succeeded" if failure is None else "failed", "phase_at_end": phase,
                  "failure": failure, "received_signal": received_signal,
                  "native_started": native_started, "native_exit_code": native_exit,
                  "native_forward_calls": (readback["summary"].get("actual_work", {}).get("forward_attempts")
                                           if readback else None),
                  "model_call_count_scope": "recorded complete protocol only; incomplete internal work unknown",
                  "child": child_usage,
                  "parent_user_seconds": own.ru_utime-own0.ru_utime,
                  "parent_system_seconds": own.ru_stime-own0.ru_stime,
                  "parent_maximum_rss_kib": own.ru_maxrss,
                  "combined_cpu_seconds_before_final_receipt": total_cpu,
                  "wall_seconds_before_final_receipt": elapsed,
                  "final_small_control_write_cost": "included in durable H outer job, after this timestamp",
                  "source_before": before, "source_after": after,
                  "output_readback_status": readback["summary"]["status"] if readback else None,
                  "automatic_retry": False, "failed_prefixes_retained": True,
                  "freeze_sha256": args.expected_freeze_sha256,
                  "scientific_meaning": "negative CE classification is a valid observation, not an execution failure"}
        save_new(output / "LAUNCH_RESULT.json", result)
        inventory = output_inventory(output, True)
        save_new(output / "OUTPUT_MANIFEST.json",
                 {"schema": "hepta.p15.native226.actual-output-manifest.v2",
                  "self_excluded": True, "files": inventory["files"],
                  "file_count": len(inventory["files"]), "bytes": inventory["bytes"]})
        output_inventory(output)
        print(json.dumps({"output": str(output), "status": result["status"],
                          "native_exit_code": native_exit, "failure": failure,
                          "combined_cpu_seconds": total_cpu, "wall_seconds": elapsed,
                          "result_sha256": sha(output / "LAUNCH_RESULT.json"),
                          "manifest_sha256": sha(output / "OUTPUT_MANIFEST.json")}, sort_keys=True))
    return 0 if failure is None else 1

if __name__ == "__main__":
    raise SystemExit(main())
