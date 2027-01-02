"""One Linux-owned invocation of unchanged24 plus raw10 controls. SOURCE_ONLY."""
import argparse
import hashlib
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_common import (create_bytes, create_json, directory, encoded, error,
                               loads, need, pin, read_exact, tree_inventory)
import owned_children as owned

HELD_FREEZE = {"bytes": 8687, "sha256": "2fa1004195988d93f40a35f560fd9bccc0bb0823faa32d0c7b06550983fd406f"}
LIMITS = {"wall_seconds": 20, "cleanup_seconds": 5, "cpu_soft": 10, "cpu_hard": 15,
          "child_as_bytes": 256 << 20, "owner_as_bytes": 512 << 20,
          "file_bytes": 4 << 20, "output_bytes": 8 << 20,
          "stdout_bytes": 262144, "stderr_bytes": 1048576,
          "owner_result_bytes": 1048576, "affinity_count": 1, "nice_minimum": 15}


def source_state(held_root, own_root, own_freeze_pin, io):
    frozen = loads(read_exact(held_root / "SOURCE_FREEZE_V2.json", HELD_FREEZE, io=io))
    need(frozen["schema"] == "pft.held-generation-source-freeze.v2" and
         len(frozen["files"]) == 48 and frozen["controls_executed"] == 0 and
         frozen["original_control_count"] == 24 and frozen["additional_control_count"] == 10 and
         frozen["combined_controls"] == 34,
         "FROZEN_HELD_ROSTER")
    state = {"held_freeze": HELD_FREEZE, "held_files": {}, "owner_files": {}}
    for rel, expected in sorted(frozen["files"].items()):
        need(type(rel) is str and not Path(rel).is_absolute() and ".." not in Path(rel).parts,
             "SOURCE_RELATIVE_PATH")
        state["held_files"][rel] = pin(read_exact(held_root / rel, expected, io=io))
    raw = read_exact(own_root / "CONTROLS_OWNER_FREEZE_V2.json", own_freeze_pin, io=io)
    state["owner_freeze"] = pin(raw)
    small = loads(raw)
    need(set(small["files"]) == {"source/acceptance_common.py", "source/owned_children.py",
                                "source/control_owner_once.py", "source/control_actions_entry.py",
                                "source/exact_setup_python_deploy.py"}, "OWNER_SOURCE_ROSTER")
    for rel, expected in sorted(small["files"].items()):
        state["owner_files"][rel] = pin(read_exact(own_root / rel, expected, io=io))
    return state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admission", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    report = {"schema": "pft.held34-owned-execution.v2", "status": "entered",
              "source_only_template": False, "limits": LIMITS,
              "start_attempted": False, "handle_returned": False,
              "primary_terminal_received": False, "terminal_unknown": False,
              "owned_tree_empty": False, "wait4": [], "errors": [], "io": {},
              "helper_launches": 0, "native_calls": 0, "model_calls": 0,
              "control_calls": None, "accepted_control_result": False,
              "retries": 0, "retention_complete": False}
    out = process = stdout = stderr = None
    admission = None
    before = None
    alarm_count = 0
    deadline = started + 20

    def wall_alarm(signum, frame):
        nonlocal alarm_count
        alarm_count += 1
        if alarm_count > 1:
            os._exit(124)
        raise TimeoutError("OWNER_WALL_OR_CPU_LIMIT")

    signal.signal(signal.SIGALRM, wall_alarm)
    signal.signal(signal.SIGXCPU, wall_alarm)
    signal.setitimer(signal.ITIMER_REAL, 20, 5)
    try:
        need(sys.platform == "linux" and sys.implementation.name == "cpython" and
             sys.version_info >= (3, 11) and hasattr(os, "wait4"), "LINUX_CPYTHON_OWNERSHIP")
        resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), "CPU_AFFINITY")
        os.sched_setaffinity(0, {min(cpus)})
        nice = os.getpriority(os.PRIO_PROCESS, 0)
        if nice < 15:
            os.nice(15 - nice)
        os.umask(0o077)
        admission = loads(read_exact(Path(args.admission), cap=65536, io=report["io"]))
        need(admission["authorized"] is True and admission["mode"] == "controls34" and
             admission["limits"] == LIMITS and admission["no_retry"] is True,
             "ROOT_ADMISSION_REQUIRED")
        own_root = directory(Path(__file__).resolve().parent.parent)
        held = directory(admission["held_root"])
        out = Path(admission["output_root"])
        directory(out.parent)
        need(out.is_absolute() and not out.exists() and not out.is_symlink(), "CREATE_ONLY_OUTPUT")
        out.mkdir(mode=0o700)
        (out / "logs").mkdir(mode=0o700)
        create_json(out / "ROOT_ADMISSION_COPY.json", admission, 65536, report["io"])
        before = source_state(held, own_root, admission["owner_freeze"], report["io"])
        report["source_before"] = before
        exe = Path(admission["python"])
        need(exe.resolve(strict=True) == exe and exe == Path(sys.executable).resolve(strict=True),
             "OWNER_AND_CHILD_SAME_EXACT_EXECUTABLE")
        report["executable_before"] = pin(read_exact(exe, admission["python_pin"], system=True,
                                                  io=report["io"]))
        report["runtime"] = {"python": sys.version, "executable": str(exe),
                             "affinity": sorted(os.sched_getaffinity(0)),
                             "nice": os.getpriority(os.PRIO_PROCESS, 0)}
        report["ownership"] = owned.enable()
        argv = [str(exe), "-I", "-B", "-S", str(held / "controls/check_held_all_v2.py"),
                "--worker-root", str(held / "candidate/workers/weight"),
                "--output", str(out / "controls")]
        environment = {k: v for k, v in os.environ.items()
                       if not k.startswith(("PYTHON", "HEPTA_HIA_"))}
        environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
                           OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        report["argv"] = argv
        create_json(out / "START_INTENT.json", {"argv": argv, "limits": LIMITS,
            "source": before, "executable": report["executable_before"],
            "no_retry": True, "helper_native_model_allowed": False}, 262144, report["io"])
        stdout = (out / "logs/controls.stdout").open("xb", buffering=0)
        stderr = (out / "logs/controls.stderr").open("xb", buffering=0)

        def child_limits():
            resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
            resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
            resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        need(time.monotonic() < deadline, "PREPARATION_DEADLINE")
        launch = time.monotonic()
        report["start_attempted"] = True
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
            env=environment, cwd=str(out), close_fds=True, start_new_session=True,
            preexec_fn=child_limits)
        report.update(handle_returned=True, pid=process.pid)
        while not report["primary_terminal_received"]:
            need(time.monotonic() < deadline, "CONTROL_WALL_DEADLINE")
            need(os.fstat(stdout.fileno()).st_size <= LIMITS["stdout_bytes"] and
                 os.fstat(stderr.fileno()).st_size <= LIMITS["stderr_bytes"], "CONTROL_STREAM_CAP")
            tree_inventory(out, LIMITS["output_bytes"], report["io"])
            waited = os.wait4(process.pid, os.WNOHANG)
            if waited[0]:
                owned.retain_wait(report, waited, "whole_controls_child")
                process.returncode = report["primary_exit_code"]
                report["child_terminal_observed_within_wall"] = time.monotonic() < deadline
                break
            time.sleep(0.02)
        report["child_wall_through_terminal_observation_seconds"] = time.monotonic() - launch
        need(report["child_terminal_observed_within_wall"], "LATE_CONTROL_TERMINAL")
    except BaseException as exc:
        report["status"] = "failed_or_unknown"
        report["errors"].append(error(exc, "owning_execution"))
    finally:
        try:
            if report["start_attempted"]:
                owned.cleanup(report, process, seconds=max(0, min(5, deadline + 5 - time.monotonic())))
            else:
                report.update(owned_tree_empty=True, terminal_unknown=False)
        except BaseException as exc:
            report["terminal_unknown"] = bool(report["start_attempted"])
            report["errors"].append(error(exc, "owned_cleanup"))
        for stream in (stdout, stderr):
            if stream is not None:
                try:
                    stream.flush(); os.fsync(stream.fileno()); stream.close()
                except BaseException as exc:
                    report["errors"].append(error(exc, "stream_retention"))
        try:
            if out is not None:
                if before is not None:
                    report["source_after"] = source_state(held, own_root, admission["owner_freeze"], report["io"])
                    report["source_unchanged"] = report["source_after"] == before
                    report["executable_after"] = pin(read_exact(exe, admission["python_pin"],
                        system=True, io=report["io"]))
                    need(report["source_unchanged"] and report["executable_after"] ==
                         report["executable_before"], "FINAL_SOURCE_OR_EXECUTABLE_CHANGED")
                inventory = tree_inventory(out, LIMITS["output_bytes"] - LIMITS["owner_result_bytes"],
                                           report["io"], full=True)
                report["inventory_before_owner_result"] = inventory
                if report["primary_terminal_received"] and report.get("primary_exit_code") == 0:
                    raw = read_exact(out / "controls/CONTROLS_V2.json", cap=262144, io=report["io"])
                    controls = loads(raw)
                    logs = read_exact(out / "logs/controls.stdout", cap=262144, io=report["io"])
                    old_raw = read_exact(out / "controls/original24/CONTROLS.json",
                                         cap=262144, io=report["io"])
                    old_logs = read_exact(out / "controls/original24.stdout",
                                          cap=262144, io=report["io"])
                    detail_raw = read_exact(out / "controls/original24/DELIVERY_DETAILS.json",
                                            cap=1048576, io=report["io"])
                    new_raw = read_exact(out / "controls/raw_retention10/RAW_RETENTION_CONTROLS.json",
                                         cap=1048576, io=report["io"])
                    new_logs = read_exact(out / "controls/raw_retention10.stdout",
                                          cap=1048576, io=report["io"])
                    old, new = loads(old_raw), loads(new_raw)
                    stages = controls["stages"]
                    need(controls["schema"] == "pft.held34-interface-controls.v2" and
                         controls["status"] == "controls_passed" and
                         controls["planned"] == controls["passed"] == 34 and
                         controls["original_protocol_and_delivery_controls"] == 24 and
                         controls["additional_raw_retention_controls"] == 10 and
                         controls["errors"] == [] and raw == logs and
                         len(stages) == 2 and [x["name"] for x in stages] ==
                             ["original24", "raw_retention10"] and
                         all(x["returned"] is True and x["return_code"] == 0 and
                             x["stdout_equals_result"] is True for x in stages) and
                         all(controls[k] == 0 for k in ("helper_launches", "native_calls",
                                                      "model_calls", "geometry_queries")),
                         "FULL_COMBINED_34_CONTROL_RESULT")
                    need(old_raw == old_logs and old["status"] == "controls_passed" and
                         old["planned"] == old["passed"] == len(old["controls"]) == 24 and
                         all(x["pass"] is True for x in old["controls"]) and
                         sum(x["returned"] is True for x in old["controls"]) == 15 and
                         sum(x["returned"] is False for x in old["controls"]) == 9 and
                         all(old[k] == 0 for k in ("helper_launches", "native_calls",
                                                  "model_calls", "geometry_queries")),
                         "FULL_UNCHANGED_24_CONTROL_RESULT")
                    expected_names = ["complete_known_negative_terminal", "stdout_overflow",
                         "stdout_partial_write_error", "stdin_partial_write_error",
                         "stdin_fsync_error_sticky", "cleanup_reported_error",
                         "cleanup_raised_error", "output_eof_missing", "no_handle_unknown",
                         "raw_inventory_refusal"]
                    need(new_raw == new_logs and new["status"] == "raw_retention_controls_passed" and
                         new["planned"] == new["passed"] == len(new["controls"]) == 10 and
                         [x["name"] for x in new["controls"]] == expected_names and
                         all(x["pass"] is True and x["abort_result"]["accepted_queries"] == 0 and
                             x["abort_result"]["retry_allowed"] is False for x in new["controls"]) and
                         new["errors"] == [] and new["cleanup_double_calls"] == 10 and
                         new["wait4_observations"] == 0 and
                         all(new[k] == 0 for k in ("process_launches", "helper_calls", "ELF_calls",
                                                  "model_calls", "geometry_queries")),
                         "FULL_ADDITIONAL_RAW_10_RESULT")
                    need(stages[0]["result"]["bytes"] == len(old_raw) and
                         stages[0]["result"]["sha256"] == pin(old_raw)["sha256"] and
                         stages[1]["result"]["bytes"] == len(new_raw) and
                         stages[1]["result"]["sha256"] == pin(new_raw)["sha256"],
                         "COMBINED_STAGE_RAW_BINDINGS")
                    report.update(control_calls=34, original_control_calls=24,
                                  original_control_returns=15, original_expected_refusals=9,
                                  additional_raw_retention_calls=10, additional_abort_returns=10,
                                  controls=pin(raw), original_controls=pin(old_raw),
                                  raw_retention_controls=pin(new_raw),
                                  delivery_details=pin(detail_raw),
                                  stdout_equals_complete_controls=True)
                report["retention_complete"] = inventory["complete"] and not report["terminal_unknown"]
                report["accepted_control_result"] = bool(not report["errors"] and
                    report.get("primary_exit_code") == 0 and report["owned_tree_empty"] and
                    report.get("complete_owned_cost_available") and report["control_calls"] == 34 and
                    report.get("source_unchanged") and time.monotonic() < deadline)
                report["status"] = ("controls_accepted_pending_outer_exit" if report["accepted_control_result"]
                                    else "failed_or_unknown")
        except BaseException as exc:
            report["accepted_control_result"] = False
            report["status"] = "failed_or_unknown"
            report["errors"].append(error(exc, "post_terminal_custody"))
        report["owner_prefix_wall_seconds"] = time.monotonic() - started
        report["owner_prefix_cpu_seconds"] = time.process_time() - cpu_started
        report["cost_scope"] = {"owner_prefix": "main entry through final result encoding; excludes imports and own final write",
            "whole_child": "actual wait4, complete control interpreter including imports",
            "cleanup": "shared 5 second deadline; no retries or replacement child",
            "final_acceptance": "requires this owner exit0 and the complete frozen result; no exit0 inferred from a file"}
        raw = encoded(report)
        try:
            if out is not None:
                create_bytes(out / "OWNER_RESULT.json", raw, LIMITS["owner_result_bytes"])
            sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if report["accepted_control_result"] and time.monotonic() < deadline else 1


if __name__ == "__main__":
    raise SystemExit(main())
