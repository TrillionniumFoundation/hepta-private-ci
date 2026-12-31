"""One shared-clock two-arm diagnostic with independent session ownership."""
import time
ENTRY_NS = time.monotonic_ns()

import argparse
import hashlib
from pathlib import Path
import resource
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_contract as fixed
from cache_capture import fingerprint
from cache_compare import compare, retained_raw
from rog_process_guard import SessionGuard
from rog_runtime_common import cgroup_observation, read_regular, require, require_cgroup
from rog_runtime_common import unique_json, verify_environment, write_json_new, write_new


def allowed_files():
    names = {"RUN.original.json", "ENVIRONMENT_BEFORE.json", "ENVIRONMENT_AFTER.json",
             "SOURCES_BEFORE.json", "SOURCES_AFTER.json", "INPUTS_BEFORE.json", "INPUTS_AFTER.json",
             "DISPATCH_GATE.json", "COMPARISON.json", "ARTIFACTS_BEFORE_FINAL.json",
             "FINAL.json", "LATE_FAILURE.json"}
    for arm in ("A", "B"):
        for suffix in (".json", ".stdout.txt", ".stderr.txt", ".session.json"):
            names.add("preflight-" + arm + suffix)
        for suffix in (".stdout.txt", ".stderr.txt", ".session.json"):
            names.add("capture-" + arm + suffix)
        for name in ("RESULT.json", "labels.i64", "hidden-000.f32", "hidden-001.f32", "trace-first.f32"):
            names.add(arm + "/" + name)
    return names


def inventory(base, check=lambda: None):
    files = []
    for path in sorted(base.rglob("*")):
        check()
        require(not path.is_symlink(), "redirected diagnostic output")
        if path.is_dir():
            require(path.relative_to(base).as_posix() in ("A", "B"), "unknown output directory")
            continue
        relative = path.relative_to(base).as_posix()
        require(relative in allowed_files(), "unknown diagnostic output file")
        _, pin = read_regular(path, 4 << 20, retain=False, check=check)
        files.append({"path": relative, **pin})
        require(len(files) <= fixed.LIMITS["artifact_files"]
                and sum(row["bytes"] for row in files) <= fixed.LIMITS["artifact_total_bytes"],
                "diagnostic artifact bound exceeded")
    return {"files": files, "total_bytes": sum(row["bytes"] for row in files),
            "file_count": len(files)}


def working_files(root=fixed.ROOT, check=lambda: None):
    count, total = 0, 0
    for path in root.rglob("*"):
        check()
        require(not path.is_symlink(), "redirected diagnostic working tree")
        if path.is_dir():
            continue
        _, pin = read_regular(path, 4 << 20, retain=False, check=check)
        count += 1
        total += pin["bytes"]
        require(count <= 512 and total <= fixed.LIMITS["working_tree_bytes"],
                "complete diagnostic working tree bound exceeded")
    return {"files": count, "bytes": total, "scope": "new object only, not shared installed venv"}


def stage(args, run, base, guard, report, name, arm):
    working_files(check=guard.check)
    label = ("preflight-" if name == "preflight" else "capture-") + arm
    argv = [str(fixed.PYTHON), "-I", "-B", str(fixed.STAGING / "cache_capture.py"),
            name, "--scope", args.mode, "--arm", arm, "--run", str(args.run),
            "--run-sha256", args.run_sha256, "--started-ns", str(ENTRY_NS)]
    if name == "capture":
        report["capture_stage_intents"].append(arm)
    result = guard.run(argv, fixed.ROOT, base / (label + ".stdout.txt"),
                       base / (label + ".stderr.txt"), fixed.environment(arm))
    report["sessions"].append({"stage": label, "receipt": result})
    write_json_new(base / (label + ".session.json"), result)
    working_files(check=guard.check)
    require(result["accepted_exit"], "nonzero, expired or unclean stage: " + label)
    target = base / ("preflight-" + arm + ".json" if name == "preflight" else arm + "/RESULT.json")
    raw, _ = read_regular(target, 2 << 20, check=guard.check)
    value = unique_json(raw)
    require(value["run_sha256"] == args.run_sha256 and value["execution_object"] == fixed.OBJECT
            and value["arm"] == arm and value["stage"] == name, "stage binding differs")
    return value


def known_counts(base, report):
    attempts, completed, rows = 0, 0, []
    unknown = False
    for arm in report["capture_stage_intents"]:
        try:
            raw, _ = read_regular(base / arm / "RESULT.json", 2 << 20)
            value = unique_json(raw)
            a, c = value["forward_attempts"], value["forward_completed"]
            require(type(a) is int and type(c) is int and 0 <= c <= a <= 100, "count domain")
            attempts += a
            completed += c
            rows.append({"arm": arm, "attempts": a, "completed": c})
        except BaseException as error:
            unknown = True
            rows.append({"arm": arm, "attempts": None, "completed": None,
                         "read_error": repr(error)})
    return {"forward_attempts": None if unknown else attempts,
            "forward_completed": None if unknown else completed, "counts_complete": not unknown,
            "arms": rows, "fit_calls": 0, "backward_calls": 0, "validation_forward_calls": 0}


def execute(args, base, guard, report):
    run, original = fixed.read_run(args.run, args.run_sha256, admitted=args.mode == "execute")
    write_new(base / "RUN.original.json", original)
    require(Path(sys.executable) == fixed.PYTHON and Path(sys.prefix) == fixed.VENV,
            "coordinator isolated interpreter binding differs")
    read_regular(fixed.PYTHON, 16 << 20, expected=fixed.INTERPRETER, retain=False, check=guard.check)
    report["limits"] = fixed.apply_limits()
    report["h_envelope_before"] = cgroup_observation()
    memory = 1 << 30 if args.mode == "qualify" else 16 << 30
    require_cgroup(report["h_envelope_before"], memory)
    sources = fixed.verify_sources(run, guard.check)
    inputs = fixed.verify_inputs(run, guard.check)
    env = verify_environment(fixed.VENV, fixed.ENV_MANIFEST, fixed.ENV_PIN, guard.check)
    write_json_new(base / "SOURCES_BEFORE.json", sources)
    write_json_new(base / "INPUTS_BEFORE.json", inputs)
    write_json_new(base / "ENVIRONMENT_BEFORE.json", env)
    a = stage(args, run, base, guard, report, "preflight", "A")
    b = stage(args, run, base, guard, report, "preflight", "B")
    require(a["status"] == b["status"] == "DEPENDENCY_CAPABILITY_READY", "preflight status")
    fixed.check_capabilities(a["runtime"], b["runtime"])
    report["capability_gate"] = {
        "a": a["runtime"]["capability"], "b": b["runtime"]["capability"],
        "verified_before_any_model_call": True, "model_forward_calls_at_gate": 0,
        "b_setting": "ATEN_CPU_CAPABILITY=default",
        "scope": "effective ATen CPU dispatch, not a complete BLAS/libm/backend equivalence claim"}
    write_json_new(base / "DISPATCH_GATE.json", report["capability_gate"])
    if args.mode == "execute":
        fixed.check_clock(ENTRY_NS)
        aa = stage(args, run, base, guard, report, "capture", "A")
        fixed.permit_b(aa)
        retained_raw(base / "A", aa, lambda: fixed.check_clock(ENTRY_NS))
        report["a_reproduced_r3_exactly"] = True
        fixed.check_clock(ENTRY_NS)
        bb = stage(args, run, base, guard, report, "capture", "B")
        require(bb["status"] == "CAPTURE_COMPLETE"
                and bb["forward_attempts"] == bb["forward_completed"] == 100,
                "B capture incomplete")
        fixed.peer_identity(aa, bb)
        for preflight, captured in ((a, aa), (b, bb)):
            require(fingerprint(preflight["runtime"]) == fingerprint(captured["runtime"]),
                    "captured runtime differs from its effective dispatch preflight")
        result = compare(base / "A", base / "B", aa, bb, lambda: fixed.check_clock(ENTRY_NS))
        write_json_new(base / "COMPARISON.json", result)
        report["comparison"] = {key: result[key] for key in
            ("a_cache_sha256", "b_cache_sha256", "changed_hidden_words",
             "b_matches_historical_cache", "historical_root_cause_proved")}
    guard.check()
    after_sources = fixed.verify_sources(run, guard.check)
    after_inputs = fixed.verify_inputs(run, guard.check)
    after_env = verify_environment(fixed.VENV, fixed.ENV_MANIFEST, fixed.ENV_PIN, guard.check)
    require(sources == after_sources and inputs == after_inputs and env == after_env,
            "original source/input/installed environment changed")
    write_json_new(base / "SOURCES_AFTER.json", after_sources)
    write_json_new(base / "INPUTS_AFTER.json", after_inputs)
    write_json_new(base / "ENVIRONMENT_AFTER.json", after_env)
    report["working_tree_after"] = working_files(check=guard.check)
    report["h_envelope_after"] = cgroup_observation()
    require_cgroup(report["h_envelope_after"], memory)
    require(report["h_envelope_after"]["affinity"] == [0, 1], "final affinity differs")
    write_json_new(base / "ARTIFACTS_BEFORE_FINAL.json", inventory(base, guard.check))
    guard.check()
    report.update(status="ZERO_MODEL_QUALIFICATION_COMPLETE" if args.mode == "qualify"
                  else "BOUNDED_DIAGNOSTIC_COMPLETE", accepted=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("qualify", "execute"))
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--run-sha256", required=True)
    args = parser.parse_args()
    seconds = 40 if args.mode == "qualify" else 110
    guard = SessionGuard(ENTRY_NS, seconds)
    base = fixed.ROOT / ("qualification" if args.mode == "qualify" else "run")
    require(base.parent.resolve() == base.parent, "unredirected new diagnostic parent")
    base.mkdir(mode=0o700, exist_ok=False)
    report = {"schema": "hepta.cache-backend-final.v1", "execution_object": fixed.OBJECT,
              "run_sha256": args.run_sha256, "mode": args.mode,
              "started_monotonic_ns": ENTRY_NS, "status": "FAILED_OR_UNKNOWN", "accepted": False,
              "capture_stage_intents": [], "sessions": [], "historical_root_cause_proved": False,
              "old_scientific_request_retried": False}
    errors = []
    try:
        guard.arm()
        execute(args, base, guard, report)
    except BaseException as error:
        report.update(status="FAILED_OR_UNKNOWN", accepted=False, error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    finally:
        try:
            try:
                guard.kill_owned_group()
            except BaseException as error:
                errors.append({"phase": "final_cleanup", "error": repr(error)})
            report["counts"] = known_counts(base, report)
            report["cleanup_errors"] = errors
            if errors or guard.expired or time.monotonic_ns() >= guard.deadline_ns:
                report.update(status="FAILED_OR_UNKNOWN", accepted=False)
            report["finished_monotonic_ns"] = time.monotonic_ns()
            report["elapsed_seconds"] = (report["finished_monotonic_ns"] - ENTRY_NS) / 1e9
            try:
                write_json_new(base / "FINAL.json", report)
                guard.check()
                inventory(base, guard.check)
            except BaseException as error:
                errors.append({"phase": "final_receipt", "error": repr(error)})
                report.update(status="FAILED_OR_UNKNOWN", accepted=False)
                try:
                    write_json_new(base / "LATE_FAILURE.json", {"accepted": False, "errors": errors})
                except BaseException:
                    pass
        finally:
            try:
                guard.disarm_after_cleanup()
            except BaseException as error:
                report.update(status="FAILED_OR_UNKNOWN", accepted=False)
                try:
                    write_json_new(base / "LATE_FAILURE.json", {"accepted": False,
                        "errors": [{"phase": "disarm", "error": repr(error)}]})
                except BaseException:
                    pass
    print({"status": report["status"], "accepted": report["accepted"], "counts": report["counts"]})
    return 0 if report["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
