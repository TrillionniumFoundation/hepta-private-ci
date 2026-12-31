"""One reviewed local child. No retry, H connector, Rust, or model workload."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def read_bound(path, maximum):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink(), "regular nofollow input")
    need(before.st_size <= maximum, "file bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        held = os.fstat(stream.fileno())
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    named = path.lstat()
    def identity(row):
        return row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns
    need(identity(before) == identity(held) == identity(after) == identity(named), "file changed")
    need(len(raw) == before.st_size <= maximum, "full read")
    return raw

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
    need(len(raw) <= 1024 * 1024, "small output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)

def timeout_signal(signum, frame):
    raise TimeoutError("supervisor observed wall bound")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    start = time.monotonic()
    raw = read_bound(args.plan, 65536)
    need(hashlib.sha256(raw).hexdigest() == args.plan_sha256, "plan SHA")
    plan = json.loads(raw)
    root = Path(args.plan).resolve().parent
    need(Path(__file__).resolve() == root / "run_rebind_qualification_supervised_v1.py", "supervisor location")
    need(plan["schema"] == "a053.mib1-rebind.qualification-plan.v1", "schema")
    output = Path(plan["output_root"])
    need(output == root / "first_run_v1" and not os.path.lexists(output),
         "one fresh exact output namespace")
    need(Path(plan["child_output"]) == output / "child", "child namespace")
    limits = plan["limits"]
    need(limits["child_as_bytes"] == 512 * 1024 * 1024
         and limits["child_cpu_seconds"] == [30, 35]
         and limits["child_wall_seconds"] == 45
         and limits["file_bytes"] == 1024 * 1024
         and limits["child_work_seconds"] == 42
         and limits["supervisor_wall_seconds"] == 60, "frozen limits")
    output.mkdir(mode=0o700)
    write_json(output / "INTENT.json", {"attempt": plan["attempt"], "plan_pin": pin(raw),
        "candidate_imported_by_supervisor": False, "maximum_child_launches": 1, "retry": 0,
        "limits": limits})
    before, after, original_outputs = {}, {}, {}
    process, cleanup, child_result, child_final, owned, helper = (None,) * 6
    failure, remaining = None, None
    timed_out, launches = False, 0
    recovery_errors = []
    deadline = start + limits["supervisor_wall_seconds"]
    chosen_cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {chosen_cpu})
    # Per-process address-space limits. No aggregate cgroup memory claim.
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 35))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["file_bytes"], limits["file_bytes"]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, timeout_signal)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, deadline - time.monotonic()))
    try:
        for name, expected in plan["inputs"].items():
            need(pin(read_bound(root / name, expected["bytes"])) == expected, "input " + name)
            before[name] = expected
        interpreter = plan["interpreter"]
        need(pin(read_bound(interpreter["path"], interpreter["bytes"]))
             == {"bytes": interpreter["bytes"], "sha256": interpreter["sha256"]}, "interpreter")
        spec = importlib.util.spec_from_file_location("a053_rebind_owned_v1", root / "owned_children_v3.py")
        need(spec is not None and spec.loader is not None, "owned helper spec")
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        owned = helper.OwnedChildren()
        child_argv = [interpreter["path"], "-I", "-B", str(root / "qualify_nested_rebind_v1.py"),
                      "--plan", str(root / "RUN_PLAN_V1.json"), "--plan-sha256", args.plan_sha256]
        need(child_argv == plan["child_argv_without_plan_hash"] + [args.plan_sha256], "child argv")
        stdout_fd = os.open(output / "CHILD.stdout",
                            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        stderr_fd = os.open(output / "CHILD.stderr",
                            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)

        def child_limits():
            resource.setrlimit(resource.RLIMIT_AS, (limits["child_as_bytes"], limits["child_as_bytes"]))
            resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["child_cpu_seconds"]))
            resource.setrlimit(resource.RLIMIT_FSIZE, (limits["file_bytes"], limits["file_bytes"]))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            os.sched_setaffinity(0, {chosen_cpu})

        launch_time = time.monotonic()
        child_deadline = launch_time + limits["child_wall_seconds"]
        try:
            launches += 1
            process = subprocess.Popen(child_argv, cwd=root, stdin=subprocess.DEVNULL,
                stdout=stdout_fd, stderr=stderr_fd, env={"LANG": "C", "LC_ALL": "C", "TZ": "UTC"},
                start_new_session=True, close_fds=True, preexec_fn=child_limits)
        finally:
            os.close(stdout_fd)
            os.close(stderr_fd)
        resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        try:
            process.wait(timeout=max(0.001, child_deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            cleanup = owned.settle(process, child_deadline, force=timed_out)
        need(not timed_out and cleanup["normal_stage_may_succeed"]
             and not cleanup["signals"] and not cleanup["errors"], "child/owned lifecycle")
        child = Path(plan["child_output"])
        expected_outputs = {"INPUT_SEAL.json", "CANDIDATE_RECORDS.original.jsonl",
                            "CANDIDATE_SEAL.json", "REFERENCE_RECORDS.original.jsonl",
                            "REFERENCE_SUMMARY.json", "RESULT.json", "FINAL_EVENT.json"}
        need({p.name for p in child.iterdir()} == expected_outputs, "child output closure")
        total_output_bytes = 0
        for name in sorted(expected_outputs):
            data = read_bound(child / name, limits["file_bytes"])
            total_output_bytes += len(data)
            original_outputs["child/" + name] = pin(data)
            if name == "RESULT.json":
                child_result = json.loads(data)
            elif name == "FINAL_EVENT.json":
                child_final = json.loads(data)
            elif name.endswith(".jsonl"):
                rows = [json.loads(line) for line in data.splitlines()]
                need(len(rows) == 68, "exact original row count")
                need([row["id"] for row in rows] == plan["case_ids"], "sealed record order")
                if name == "REFERENCE_RECORDS.original.jsonl":
                    need(all(row["passed"] is True for row in rows), "all reference records passed")
            elif name == "CANDIDATE_SEAL.json":
                seal = json.loads(data)
                need(seal["reference_imports"] == 0 and seal["reference_calls"] == 0,
                     "candidate sealing precedes reference")
                need(seal["records_pin"] == pin(read_bound(child / "CANDIDATE_RECORDS.original.jsonl", 262144)),
                     "full sealed candidate records")
        need(total_output_bytes <= 2 * 1024 * 1024, "child aggregate output cap")
        need(child_result["attempt"] == plan["attempt"] and child_result["success_before_final_store"]
             and child_result["failure"] is None, "child result")
        need(child_result["counts"] == plan["expected_runtime_counts"], "actual fixed counts")
        need(child_result["candidate_profile"] == plan["expected"]["candidate_profile"],
             "all observed constructor/entry/codec/step calls")
        reference_summary = child_result["reference_summary"]
        need(reference_summary["counts_match"] is True and reference_summary["passed"] is True
             and reference_summary["metrics"]["weight_updates"] == 21
             and reference_summary["metrics"]["risk_differences"] == 32
             and reference_summary["metrics"]["candidate_calls_by_reference"] == 0
             and reference_summary["metrics"]["long_history_filter_updates"] == 0,
             "independent two-state reference counts")
        for name, expected in child_result["original_output_pins"].items():
            need(original_outputs["child/" + name] == expected, "child original output hash " + name)
        need(child_result["actual_labeled_samples"] is None
             and child_result["external_premises_authenticated"] is False
             and child_result["parameter_coverage_verified"] is False
             and child_result["consumer_commit_performed"] is False
             and child_result["ordinary_consumer_calls"] == child_result["H_calls"]
                 == child_result["model_calls"] == child_result["old_panel_reruns"] == 0,
             "functional arithmetic does not authenticate external premises or commit a consumer")
        need(child_result["resources"] == {"as": [limits["child_as_bytes"]] * 2,
             "cpu": limits["child_cpu_seconds"], "fsize": [limits["file_bytes"]] * 2,
             "affinity": [chosen_cpu]}, "child resource readback")
        need(child_final["success"] and child_final["attempt"] == plan["attempt"]
             and child_final["result_pin"] == original_outputs["child/RESULT.json"], "child final")
        for name, expected in plan["inputs"].items():
            need(pin(read_bound(root / name, expected["bytes"])) == expected, "post input " + name)
            after[name] = expected
        need(child_result["input_pins_before"] == before == child_result["input_pins_after"] == after,
             "before/after pin sets")
        need(read_bound(args.plan, 65536) == raw, "unchanged exact plan after execution")
        need(time.monotonic() < deadline, "supervisor post-read deadline")
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(limit=12)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if process is not None and cleanup is None and owned is not None:
            try:
                cleanup = owned.settle(process, deadline, force=True)
            except BaseException as exc:
                cleanup = {"cleanup_complete": False, "error": type(exc).__name__ + ": " + str(exc)}
        if helper is not None:
            remaining = helper.child_witness()
    # Preserve partial originals even when the child failed. No algorithm replay.
    for relative in ("CHILD.stdout", "CHILD.stderr", "child/INPUT_SEAL.json",
                     "child/CANDIDATE_RECORDS.original.jsonl", "child/CANDIDATE_SEAL.json",
                     "child/REFERENCE_RECORDS.original.jsonl", "child/REFERENCE_SUMMARY.json",
                     "child/RESULT.json", "child/FINAL_EVENT.json"):
        path = output / relative
        try:
            data = read_bound(path, limits["file_bytes"])
            original_outputs[relative] = pin(data)
        except FileNotFoundError:
            original_outputs.setdefault(relative, {"missing": True})
        except BaseException as exc:
            recovery_errors.append({"path": relative, "type": type(exc).__name__, "message": str(exc)})
    if {p.name for p in output.iterdir()} != {"INTENT.json", "CHILD.stdout", "CHILD.stderr", "child"}:
        recovery_errors.append({"path": str(output), "message": "controller output closure before receipt"})
    observed_output_bytes = sum(item.get("bytes", 0) for item in original_outputs.values())
    if observed_output_bytes > 3 * 1024 * 1024:
        recovery_errors.append({"path": str(output), "message": "output aggregate cap"})
    passed = failure is None and launches == 1 and process is not None and process.returncode == 0
    passed = passed and cleanup is not None and cleanup.get("normal_stage_may_succeed") is True
    passed = passed and remaining == [] and not recovery_errors and time.monotonic() < deadline
    result = {"schema": "a053.mib1-rebind.supervision-result.v1", "attempt": plan["attempt"],
              "success_before_final_store": passed, "failure": failure, "launches": launches,
              "child_exit_code": None if process is None else process.returncode,
              "timed_out": timed_out, "owned_cleanup": cleanup, "remaining_child_witness": remaining,
              "chosen_cpu": chosen_cpu, "elapsed_seconds": time.monotonic() - start,
              "input_pins_before": before, "input_pins_after": after,
              "child_original_outputs": original_outputs, "recovery_errors": recovery_errors,
              "child_result": child_result, "limits": limits,
              "memory_scope": "per-process RLIMIT_AS; not aggregate cgroup quota",
              "H_calls": 0, "Rust_calls": 0, "model_calls": 0, "retry": 0,
              "actual_labeled_samples": None, "external_premises_authenticated": False,
              "parameter_coverage_verified": False, "consumer_commit_performed": False,
              "ordinary_consumer_calls": 0, "old_panel_reruns": 0}
    result_pin = write_json(output / "RESULT.json", result)
    final = {"attempt": plan["attempt"], "result_pin": result_pin,
             "success": passed and time.monotonic() < deadline,
             "after_result_seconds": time.monotonic() - start}
    write_json(output / "FINAL_EVENT.json", final)
    fixed_paths = [output / name for name in plan["controller_outputs"]]
    fixed_paths += [output / "child" / name for name in plan["child_outputs"]]
    final_output_bytes = sum(path.lstat().st_size for path in fixed_paths if path.exists())
    post_store_ok = (time.monotonic() < deadline
                     and final_output_bytes <= limits["total_output_bytes"])
    print(json.dumps({"attempt": plan["attempt"], "success": final["success"] and post_store_ok,
                      "result_pin": result_pin, "child_exit_code": result["child_exit_code"],
                      "post_store_output_bytes": final_output_bytes},
                     separators=(",", ":")), flush=True)
    return 0 if final["success"] and post_store_ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
