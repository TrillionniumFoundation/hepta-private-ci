"""Create-only launcher for one reviewed 24-call saved-value raw-mass potential bridge.

The group CPU watchdog is sampled, not a kernel cumulative CPU quota.  A pass
also requires final observed group CPU <= 30 s.  RLIMIT_CPU and RLIMIT_AS are
per-process limits.  No retry, alternate key, adaptive potentials or model work.
"""
from pathlib import Path
import ctypes
import hashlib
import datetime
import json
import os
import platform
import resource
import signal
import stat
import sys
import time
import traceback

START = time.monotonic()
ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
if hashlib.sha256((ROOT / "io_support.py").read_bytes()).hexdigest() != "5d0fa5342ee20e04feefdc7343128314e0524554b299a6e5aa91dee9b0881d98":
    raise RuntimeError("retained I/O helper identity before import")
from io_support import canonical, need, parse, pin_read, sha, stable_read, write_new


def save(root, name, value):
    raw = canonical(value) + b"\n"
    write_new(root / name, raw)
    return {"path": name, "bytes": len(raw), "sha256": sha(raw)}


def append(root, value):
    with (root / "LAUNCH_EVENTS.jsonl").open("ab") as stream:
        stream.write(canonical(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def immutable_check(p):
    for pin in p["driver_files"]:
        pin_read(ROOT, pin)
    for pin in p["source_files"]:
        pin_read(Path(p["source_root"]), pin)
    need(p["compiler_calls"] == 0 and p["retained_ELF_only"] is True, "no new compiler/target build")
    for pin in p["bound_files"]:
        value = stable_read(pin["path"], 4 << 20)
        need((len(value), sha(value)) == (pin["bytes"], pin["sha256"]), "bound file " + pin["path"])
    for name, pin in p["host_files"].items():
        value = stable_read(pin["path"], 32 << 20)
        need((len(value), sha(value)) == (pin["bytes"], pin["sha256"]), "host " + name)


def proc_snapshot():
    records = {}
    entries = [x for x in Path("/proc").iterdir() if x.name.isdigit()]
    need(len(entries) <= 4096, "bounded proc inventory")
    page = os.sysconf("SC_PAGE_SIZE")
    for directory in entries:
        try:
            raw = (directory / "stat").read_text()
        except (FileNotFoundError, ProcessLookupError):
            continue
        end = raw.rfind(")")
        need(end > 0, "proc stat comm boundary")
        values = raw[end + 2:].split()
        need(len(values) >= 22, "proc stat fields")
        pid = int(directory.name)
        records[pid] = {
            "pid": pid, "ppid": int(values[1]),
            "pgrp": int(values[2]), "session": int(values[3]),
            "start_ticks": int(values[19]),
            "own_ticks": int(values[11]) + int(values[12]),
            "reaped_child_ticks": int(values[13]) + int(values[14]),
            "rss_bytes": max(0, int(values[21])) * page,
            "state": values[0],
        }
    return records, len(entries)


def sample_tree(worker_pid, hz, identities, worker_unreaped=True):
    # Follow PPID ancestry across sessions. No descendants are permitted in this
    # no-build worker; retained PID/start pairs keep any observed orphan accountable.
    snapshot, count = proc_snapshot()
    owned = {
        pid for pid, row in snapshot.items()
        if (pid, row["start_ticks"]) in identities
    }
    if worker_unreaped and worker_pid in snapshot:
        owned.add(worker_pid)
    changed = True
    while changed:
        changed = False
        for pid, row in snapshot.items():
            if pid not in owned and row["ppid"] in owned:
                owned.add(pid)
                changed = True
    members = [snapshot[pid] for pid in sorted(owned)]
    for row in members:
        identities.add((row["pid"], row["start_ticks"]))
    ticks = sum(row["own_ticks"] + row["reaped_child_ticks"] for row in members)
    rss = sum(row["rss_bytes"] for row in members)
    return {
        "sampled_CPU_seconds": ticks / hz, "sampled_RSS_sum_bytes": rss,
        "members": members, "proc_inventory_count": count,
        "observed_identity_count": len(identities),
        "membership": "PPID transitive closure plus observed PID/start-time identities; sessions may differ",
        "unobserved_short_lived_children": "covered only after reaping in cumulative ticks/final rusage; not independently observed",
    }


def kill_tree(worker_pid, identities, worker_unreaped=True):
    actions = []
    if worker_unreaped:
        try:
            os.killpg(worker_pid, signal.SIGKILL)
            actions.append({"target": worker_pid, "scope": "worker_process_group", "action": "SIGKILL"})
        except ProcessLookupError:
            try:
                os.kill(worker_pid, signal.SIGKILL)
                actions.append({"target": worker_pid, "scope": "own_unreaped_child", "action": "SIGKILL"})
            except ProcessLookupError:
                actions.append({"target": worker_pid, "action": "already_absent"})
    for pid, start in sorted(identities):
        try:
            raw = (Path("/proc") / str(pid) / "stat").read_text()
            end = raw.rfind(")")
            values = raw[end + 2:].split()
            if end <= 0 or len(values) < 20 or int(values[19]) != start:
                actions.append({"target": pid, "action": "identity_mismatch_skip"})
                continue
        except (FileNotFoundError, ProcessLookupError):
            continue
        except (OSError, ValueError) as error:
            actions.append({"target": pid, "action": "identity_unavailable_skip", "error": repr(error)})
            continue
        try:
            os.kill(pid, signal.SIGKILL)
            actions.append({"target": pid, "start_ticks": start,
                            "scope": "observed_descendant_identity", "action": "SIGKILL"})
        except ProcessLookupError:
            actions.append({"target": pid, "start_ticks": start, "action": "already_absent"})
    return actions


def rusage_dict(value):
    return {
        "user_CPU_seconds": value.ru_utime,
        "system_CPU_seconds": value.ru_stime,
        "CPU_seconds": value.ru_utime + value.ru_stime,
        "maxrss_KiB": value.ru_maxrss,
        "minor_faults": value.ru_minflt,
        "major_faults": value.ru_majflt,
    }


def main(protocol_path, protocol_sha256, output_path):
    output = Path(output_path)
    need(output.is_absolute() and output.resolve() == output, "absolute canonical run root")
    # This create-only marker shares this independently owned research volume.
    # Its loss never authorizes another execution; retained tool/Git/Library records remain binding.
    durable = ROOT.parent / "real_value_potential_execution_claim_v1"
    need(not durable.exists() and not durable.is_symlink(), "persistent key already claimed; read-only reconcile")
    durable.mkdir(mode=0o700, exist_ok=False)
    claim = {
        "schema": "hepta-rawmass-real-value24-persistent-claim-v1",
        "execution_key": "wsp601614-rawmass-saved-potentials-threeworld24-20261220-v1",
        "expected_protocol_sha256": protocol_sha256, "temporary_output_path": str(output),
        "argv": sys.argv, "pid": os.getpid(),
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "restart_policy": "no second execution if temporary artifacts disappear",
    }
    save(durable, "CLAIM.json", claim)
    directory = os.open(durable.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    output.mkdir(mode=0o700, exist_ok=False)
    save(output, "CLAIM.json", {
        "schema": "hepta-rawmass-real-value24-one-shot-claim-v1",
        "expected_protocol_sha256": protocol_sha256,
        "argv": sys.argv, "pid": os.getpid(),
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "restart_policy": "read-only reconcile this key after any uncertain terminal",
    })
    p = None
    pid = None
    child_status = None
    child_usage = None
    failure = None
    stop_reason = None
    samples = []
    known_identities = set()
    peak_sample_cpu = 0.0
    peak_sample_rss = 0
    fork_at = None
    child_finished_at = None
    hz = os.sysconf("SC_CLK_TCK")
    try:
        raw = stable_read(protocol_path, 131072)
        need(sha(raw) == protocol_sha256, "frozen protocol SHA")
        p = parse(raw)
        need(p["execution_key"] == "wsp601614-rawmass-saved-potentials-threeworld24-20261220-v1", "one execution key")
        need(str(ROOT) == p["preparation_root"] and str(output) == p["execution_root"]
             and str(durable) == p["durable_claim_root"], "frozen preparation/output/persistent roots")
        need(Path(protocol_path) == ROOT / "PROTOCOL_FROZEN.json", "protocol location")
        need(platform.system() == "Linux" and platform.machine() == "x86_64"
             and sys.byteorder == "little", "frozen host architecture")
        need(sys.flags.isolated == sys.flags.no_site == 1, "isolated launcher")
        need(str(Path(sys.executable).resolve()) == p["host_files"]["python"]["path"], "actual interpreter")
        need(p["cpu"] in os.sched_getaffinity(0), "frozen CPU available")
        need(p["nice"] == 15 and os.getpriority(os.PRIO_PROCESS, 0) <= 15,
             "nice15 can be set by lowering scheduling priority")
        need(not any(name.startswith("HEPTA_HIA_") for name in os.environ), "no compiler owner override")
        immutable_check(p)
        free_bytes = os.statvfs(output).f_bavail * os.statvfs(output).f_frsize
        durable_free = os.statvfs(durable).f_bavail * os.statvfs(durable).f_frsize
        need(free_bytes >= 64 << 20, "64MiB temporary output floor")
        need(durable_free >= 1 << 20, "1MiB persistent receipt floor")
        request_raw = stable_read(ROOT / "REQUEST_FROZEN.json", 16384)
        request = parse(request_raw)
        expected_argv = [
            p["host_files"]["timeout"]["path"], "--signal=KILL", "55s",
            p["host_files"]["python"]["path"], "-I", "-S", str(ROOT / "launch_saved_potentials_once.py"),
            str(ROOT / "PROTOCOL_FROZEN.json"), protocol_sha256, str(output),
        ]
        need(request["execution_key"] == p["execution_key"]
             and request["argv"] == expected_argv
             and request["protocol_sha256"] == protocol_sha256, "exact reviewed request")
        library_raw = stable_read(ROOT / "PREPARATION_LIBRARY_RETENTION.json", 16384)
        library = parse(library_raw)
        need(library["status"] == "succeeded" and library["protocol_sha256"] == protocol_sha256
             and library["current_version_number"] == 0
             and library["library_file_id"].startswith("libfile_")
             and library["local_archive_verified_before_save"] is True
             and library["returned_metadata_and_xattrs_verified"] is True,
             "complete preparation Library retention before any child")
        save(output, "REQUEST_AND_INPUTS.json", {
            "request_sha256": sha(request_raw), "request": request,
            "protocol_sha256": sha(raw), "free_bytes_before": free_bytes,
            "source_files_verified": len(p["source_files"]),
            "retained_ELF_only": True, "new_compile_calls": 0,
            "persistent_free_bytes_before": durable_free,
            "driver_files_verified": len(p["driver_files"]),
            "host_files_verified": sorted(p["host_files"]),
            "preparation_library_receipt_sha256": sha(library_raw),
            "preparation_library_file_id": library["library_file_id"],
        })
        # Soft limits govern the launcher; the retained higher hard limits permit
        # the one child to set its reviewed limits, then the parent lowers its own.
        resource.setrlimit(resource.RLIMIT_CPU, (10, 30))
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 1 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        stdout_fd = os.open(output / "worker.stdout", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        stderr_fd = os.open(output / "worker.stderr", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        parent_pid = os.getpid()
        child_argv = [
            p["host_files"]["python"]["path"], "-I", "-S",
            str(ROOT / "qualify_saved_potentials.py"),
            str(ROOT / "PROTOCOL_FROZEN.json"), protocol_sha256, str(output / "worker"),
        ]
        environment = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                       "PYTHONDONTWRITEBYTECODE": "1", "TZ": "UTC"}
        append(output, {"phase": "before_unique_fork", "child_argv": child_argv,
                        "environment": environment, "one_child_only": True})
        fork_at = time.monotonic()
        pid = os.fork()
        if pid == 0:
            try:
                os.setsid()
                os.sched_setaffinity(0, {p["cpu"]})
                os.setpriority(os.PRIO_PROCESS, 0, p["nice"])
                resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
                resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
                # Existing libc guard, not a generated target kernel or probe.
                libc = ctypes.CDLL(None)
                prctl = libc.prctl
                prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
                prctl.restype = ctypes.c_int
                if prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent_pid:
                    os._exit(125)
                signal.alarm(45)
                null_fd = os.open("/dev/null", os.O_RDONLY)
                os.dup2(null_fd, 0)
                os.dup2(stdout_fd, 1)
                os.dup2(stderr_fd, 2)
                for descriptor in (null_fd, stdout_fd, stderr_fd):
                    if descriptor > 2:
                        os.close(descriptor)
                os.execve(child_argv[0], child_argv, environment)
            except BaseException:
                os._exit(126)
        os.close(stdout_fd)
        os.close(stderr_fd)
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        append(output, {"phase": "unique_child_started", "pid": pid, "process_group": pid})
        last_event = fork_at
        while child_status is None:
            observed, status, usage = os.wait4(pid, os.WNOHANG)
            if observed == pid:
                child_status = status
                child_usage = usage
                child_finished_at = time.monotonic()
                break
            now = time.monotonic()
            sample = sample_tree(pid, hz, known_identities, worker_unreaped=True)
            sample["elapsed_since_fork_seconds"] = now - fork_at
            peak_sample_cpu = max(peak_sample_cpu, sample["sampled_CPU_seconds"])
            peak_sample_rss = max(peak_sample_rss, sample["sampled_RSS_sum_bytes"])
            if now - last_event >= 1 or not samples:
                samples.append(sample)
                append(output, {"phase": "group_sample", **sample})
                last_event = now
            if stop_reason is None:
                if len(sample["members"]) > 1:
                    stop_reason = "unexpected_child_in_no_build_worker"
                elif sample["observed_identity_count"] > 1:
                    stop_reason = "unexpected_descendant_identity_in_no_build_worker"
                elif sample["sampled_CPU_seconds"] >= 30:
                    stop_reason = "sampled_group_CPU_threshold_30s"
                elif now - fork_at >= 45:
                    stop_reason = "group_wall_deadline_45s"
                if stop_reason is not None:
                    append(output, {"phase": "watchdog_stop", "reason": stop_reason,
                                    "action": kill_tree(pid, known_identities, worker_unreaped=child_status is None), **sample})
            if now - fork_at >= 50:
                raise TimeoutError("five-second termination collection budget exhausted")
            time.sleep(0.05)
        remaining = sample_tree(pid, hz, known_identities, worker_unreaped=False)
        if remaining["members"]:
            stop_reason = stop_reason or "descendants_remaining_after_worker_exit"
            append(output, {"phase": "remaining_group_cleanup",
                            "action": kill_tree(pid, known_identities, worker_unreaped=child_status is None), **remaining})
        immutable_check(p)
    except BaseException as error:
        failure = {"error": repr(error), "traceback": traceback.format_exc()}
        if pid is not None and child_status is None:
            append(output, {"phase": "exception_group_stop", "action": kill_tree(pid, known_identities, worker_unreaped=child_status is None),
                            "error": repr(error)})
            collection_end = time.monotonic() + 5
            while time.monotonic() < collection_end:
                observed, status, usage = os.wait4(pid, os.WNOHANG)
                if observed == pid:
                    child_status, child_usage = status, usage
                    child_finished_at = time.monotonic()
                    break
                time.sleep(0.05)
    worker = None
    worker_pin = None
    result_path = output / "worker/RESULT.json"
    if result_path.is_file():
        worker_raw = stable_read(result_path, 131072)
        worker = parse(worker_raw)
        worker_pin = {"path": "worker/RESULT.json", "bytes": len(worker_raw), "sha256": sha(worker_raw)}
    observed_cpu = None if child_usage is None else child_usage.ru_utime + child_usage.ru_stime
    worker_cpu = None if worker is None else worker.get("own_CPU_seconds", 0) + worker.get("completed_child_CPU_seconds", 0)
    cpu_values = [value for value in (observed_cpu, worker_cpu) if value is not None]
    actual_cpu_admitted = bool(cpu_values) and max(cpu_values) <= 30
    returncode = None if child_status is None else os.waitstatus_to_exitcode(child_status)
    group_wall = None if fork_at is None or child_finished_at is None else child_finished_at - fork_at
    passed = bool(
        failure is None and stop_reason is None and returncode == 0
        and worker is not None and worker.get("passed") is True
        and actual_cpu_admitted and group_wall is not None and group_wall <= 45
    )
    result = {
        "schema": "hepta.rawmass-real-value24.launch-result.v1",
        "execution_key": None if p is None else p.get("execution_key"),
        "protocol_sha256": protocol_sha256, "passed": passed,
        "unique_fork_started": int(pid is not None), "child_pid": pid,
        "child_returncode": returncode, "raw_wait_status": child_status,
        "child_group_wall_seconds": group_wall,
        "worker_result": worker_pin, "worker_reported_self_plus_reaped_children_CPU_seconds": worker_cpu,
        "wait4_usage": None if child_usage is None else rusage_dict(child_usage),
        "sampled_group_CPU_peak_seconds": peak_sample_cpu,
        "sampled_RSS_sum_peak_bytes": peak_sample_rss,
        "actual_observed_CPU_within_30s": actual_cpu_admitted,
        "resource_scope": {
            "RLIMIT_CPU": "30s scientific child; no further child permitted",
            "RLIMIT_AS": "1GiB scientific child process; not a cgroup cap",
            "group_CPU_watchdog": "30s sampled threshold at nominal50ms over PPID closure, unexpected descendants cause failure; snapshot and scheduling uncertainty",
            "group_CPU_pass_condition": "worker and wait4 completed CPU observations both <=30s",
            "group_wall": "45s from unique fork, including all source checks, potential construction,24references/24targets",
            "memory_peaks": "wait4/process maxima and sampled RSS sum; no cgroup peak claimed",
            "launcher": "10s own hard CPU, 256MiB AS after fork; separate from scientific child group",
            "outer_timeout": "55s SIGKILL; unique child uses parent-death guard",
        },
        "failure": failure, "stop_reason": stop_reason,
        "native_count_source": "worker durable intents/returns; no inference of success from process exit alone",
        "abnormal_descendant_terminal_scope": "known PID/start identities only; unseen short-lived guard/child terminal may remain unknown",
        "worker_counters": None if worker is None else worker.get("counters"),
        "source_function_entries": None if worker is None else worker.get("source_function_entries"),
        "source_function_entry_caps": None if worker is None else worker.get("source_function_entry_caps"),
        "persistent_claim_root": str(durable),
        "temporary_output_loss_policy": "read-only reconcile; persistent CLAIM forbids another run",
        "NDU_quality_admission": False, "production_admission": False,
        "automatic_retry": False,
        "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "launcher_total_wall_seconds": time.monotonic() - START,
        "launcher_own_usage": rusage_dict(resource.getrusage(resource.RUSAGE_SELF)),
    }
    save(output, "PROCESS_GROUP_SAMPLES.json", {
        "clock_ticks_per_second": hz, "sampling_interval_seconds": 0.05,
        "stored_sample_interval_seconds": 1,
        "atomic_snapshot": False, "samples": samples,
        "observed_pid_start_identities": [{"pid": pid, "start_ticks": start} for pid,start in sorted(known_identities)],
        "normal_descendant_scope": "no new worker descendants allowed; sampled absence does not establish unseen child terminals",
    })
    if p is not None:
        try:
            immutable_check(p)
            result["immutable_inputs_verified_after_terminal"] = True
        except BaseException as error:
            result["immutable_inputs_verified_after_terminal"] = False
            result["final_identity_error"] = repr(error)
            result["passed"] = False
    save(output, "LAUNCH_RESULT.json", result)
    # The small claim-directory mirror is additional local evidence, not a
    # guarantee against loss of this whole volume or a substitute for Library.
    mirror = {"schema": "hepta.rawmass-real-value24.persistent-terminal-mirror.v1",
              "passed": False, "files": [], "full_native_archive_retained": False}
    try:
        if worker is not None:
            write_new(durable / "WORKER_RESULT.json", worker_raw)
            mirror["files"].append({"path": "WORKER_RESULT.json", "bytes": len(worker_raw),
                                    "sha256": sha(worker_raw)})
        calls_path = output / "worker/CALL_RESULTS.json"
        if calls_path.is_file():
            calls_raw = stable_read(calls_path, 1 << 20)
            write_new(durable / "CALL_RESULTS.json", calls_raw)
            mirror["files"].append({"path": "CALL_RESULTS.json", "bytes": len(calls_raw),
                                    "sha256": sha(calls_raw)})
        mirror["files"].append(save(durable, "LAUNCH_RESULT.json", result))
        mirror["passed"] = True
    except BaseException as error:
        mirror["error"] = repr(error)
    save(output, "PERSISTENT_TERMINAL_MIRROR.json", mirror)
    completion = {"schema": "hepta.rawmass-real-value24.completion.v1", "passed": False,
                  "functional_and_resource_passed": result["passed"], "terminal_mirror_passed": mirror["passed"],
                  "output_limit_bytes": 32 << 20, "final_receipt_reserve_bytes": 131072,
                  "scope": "execution and claim roots only; frozen source packet is separate",
                  "files": [], "bytes_before_completion": 0}
    try:
        total = 0
        for label, directory in (("execution", output), ("claim", durable)):
            for path in sorted(directory.rglob("*")):
                need(not path.is_symlink(), "no output symlinks")
                if path.is_dir():
                    continue
                value = stable_read(path, 1 << 20)
                total += len(value)
                need(total <= (32 << 20) - 131072 and len(completion["files"]) < 256,
                     "complete output envelope with final receipt reserve")
                completion["files"].append({"root": label, "path": str(path.relative_to(directory)),
                                            "bytes": len(value), "sha256": sha(value)})
        completion["bytes_before_completion"] = total
        completion["passed"] = bool(result["passed"] and mirror["passed"])
    except BaseException as error:
        completion["error"] = repr(error)
        completion["partial_inventory_only"] = True
    completed_raw = canonical(completion) + b"\n"
    need(len(completed_raw) <= 131072, "bounded final completion receipt")
    write_new(output / "COMPLETION_RECEIPT.json", completed_raw)
    print(json.dumps({"launch_result_passed": result["passed"], "terminal_mirror_passed": mirror["passed"],
                      "completion_passed": completion["passed"], "completion_bytes": len(completed_raw),
                      "completion_sha256": sha(completed_raw), "execution_root": str(output)}, sort_keys=True),
          flush=True)
    return 0 if completion["passed"] else 1


if __name__ == "__main__":
    need(len(sys.argv) == 4, "protocol path SHA and unique run root")
    raise SystemExit(main(*sys.argv[1:]))


