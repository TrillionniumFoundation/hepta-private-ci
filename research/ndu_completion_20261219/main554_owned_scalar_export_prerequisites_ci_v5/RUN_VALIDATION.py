#!/usr/bin/env python3
"""One reviewed main554 TEST -> FIX -> FMT; no outer retry or publication."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
import traceback

class Refusal(Exception):
    pass

def require(value, message):
    if not value:
        raise Refusal(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def describe(error):
    message = str(error).encode("utf-8", "surrogatepass")
    trace = "".join(traceback.format_exception(error)).encode("utf-8", "surrogatepass")
    def retain(raw):
        return {**pin(raw), "prefix": raw[:16384].decode("utf-8", "backslashreplace"),
                "prefix_complete": len(raw) <= 16384}
    return {"type": type(error).__name__, "message": retain(message), "traceback": retain(trace)}

def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]

def exact_read(path, cap):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "input regular/nlink")
    require(0 <= before.st_size <= cap, "input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    secondary = []
    chunks = []
    try:
        require(identity(os.fstat(fd)) == identity(before), "input open identity")
        remaining = before.st_size
        while remaining:
            chunk = os.read(fd, min(65536, remaining))
            require(bool(chunk), "input early EOF")
            chunks.append(chunk)
            remaining -= len(chunk)
        require(os.read(fd, 1) == b"", "input trailing bytes")
        require(identity(os.fstat(fd)) == identity(before), "input fd changed")
        require(identity(path.lstat()) == identity(before), "input path changed")
    except BaseException as error:
        primary = error
    try:
        os.close(fd)
    except BaseException as error:
        secondary.append(describe(error))
        if primary is None:
            primary = error
    if primary is not None:
        if secondary:
            primary.add_note("close observations: " + json.dumps(secondary, sort_keys=True))
        raise primary
    raw = b"".join(chunks)
    return raw, {"path": str(path), "pin": pin(raw), "identity": identity(before)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", required=True, type=Path)
    parser.add_argument("--checkout", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--config-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    report = {"schema": "hepta.main554.plasticity-identity.validation.actual.v1",
              "status": "FAILED_OR_INCOMPLETE", "primary": None, "secondary": [],
              "commands": [], "snapshots": [], "source_observations": [],
              "phases_entered": [], "phases_completed": [], "source_after": []}
    ev = None
    control = None
    cfg = None
    prerequisites = None
    inputs = []
    source_inputs = []
    def stop(signum, _frame):
        raise Refusal("controller received signal " + str(signum))
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        cfg_raw, cfg_receipt = exact_read(args.config, 1048576)
        source_raw, source_receipt = exact_read(Path(__file__), 1048576)
        report["source_observations"].extend([cfg_receipt, source_receipt])
        require(pin(cfg_raw)["sha256"] == args.config_sha256, "config pin")
        require(pin(source_raw)["sha256"] == args.source_sha256, "controller pin")
        source_inputs = [(args.config, pin(cfg_raw)), (Path(__file__), pin(source_raw))]
        cfg = json.loads(cfg_raw)
        require(cfg["schema"] == "hepta.main554.plasticity-identity.ci-control.v1", "config schema")
        require([x["name"] for x in cfg["helpers"]] == ["validation_io.py", "validation_process.py", "validation_effects.py", "validation_prerequisites.py"], "fixed helper order")
        for helper in cfg["helpers"]:
            helper_path = Path(__file__).parent / helper["name"]
            helper_raw, observed = exact_read(helper_path, 1048576)
            report["source_observations"].append(observed)
            require(pin(helper_raw) == helper["pin"], "helper pin")
            source_inputs.append((helper_path, pin(helper_raw)))
            exec(compile(helper_raw, str(helper_path), "exec"), globals())
        memory_limit = cfg["limits"]["command_memory_as_bytes"]
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        report["owner_rlimit_as"] = list(resource.getrlimit(resource.RLIMIT_AS))
        report["termination_scope"] = "Leader return/wait, both outer pipes EOF, owned process group absence; no claim of a proof over arbitrary escaped sessions. GitHub job remains the outer lifecycle owner."
        require(os.environ.get("GITHUB_REPOSITORY") == cfg["repository"], "repository")
        require(os.environ.get("GITHUB_EVENT_NAME") == "push", "push only")
        require(os.environ.get("GITHUB_REF") == "refs/heads/" + cfg["proposed_branch"], "branch")
        require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "no workflow rerun")
        started_ns = int(os.environ["VALIDATION_JOB_START_MONOTONIC_NS"])
        elapsed = (time.monotonic_ns() - started_ns) / 1_000_000_000
        require(0 <= elapsed < cfg["limits"]["work_wall_seconds"], "job work clock")
        deadline = started_ns / 1_000_000_000 + cfg["limits"]["work_wall_seconds"]
        ev = Evidence(args.out, cfg["limits"], report)
        ev.put("CONTROL_CONFIG.original.json", cfg_raw)
        ev.put("RUN_VALIDATION.original.py", source_raw)
        event, receipt = exact_read(Path(os.environ["GITHUB_EVENT_PATH"]), 8388608)
        ev.put("GITHUB_EVENT.original.json", event)
        report["event_receipt"] = receipt
        event_obj = json.loads(event)
        report["event_before"] = event_obj.get("before")
        report["event_after"] = event_obj.get("after")
        require(event_obj.get("after") == os.environ["GITHUB_SHA"], "event head")
        require(not event_obj.get("deleted"), "deleted ref")
        require(Path(os.environ.get("CARGO_TARGET_DIR", str(args.checkout / "codex-rs/target"))).resolve() == (args.checkout / "codex-rs/target").resolve(), "original Cargo target location")
        control = Controller(cfg, args.checkout, args.control, ev, report, deadline)
        actual = control.command("CONTROL_HEAD", ["git", "rev-parse", "HEAD"], cwd=args.control, admitted=False)
        require(actual.decode().strip() == os.environ["GITHUB_SHA"], "control checkout head")
        marker_raw, marker_observation = exact_read(args.control / cfg["marker_path"], 1048576)
        workflow_raw, workflow_observation = exact_read(args.control / cfg["workflow_path"], 1048576)
        report["source_observations"].extend([marker_observation, workflow_observation])
        source_inputs.extend([(args.control / cfg["marker_path"], pin(marker_raw)),
                              (args.control / cfg["workflow_path"], pin(workflow_raw))])
        ev.put("LAUNCH.original.json", marker_raw)
        ev.put("WORKFLOW.original.yml", workflow_raw)
        marker = json.loads(marker_raw)
        report["marker"] = marker
        require(marker.get("schema") == "hepta.main554.plasticity-identity.launch.v1", "marker schema")
        require(marker.get("operation_id") == cfg["operation_id"], "marker operation")
        require(marker.get("base_commit") == cfg["base_commit"], "marker base")
        require(marker.get("patch_packet_blob") == cfg["patch_packet_blob"], "marker patch")
        require(marker.get("controller_sha256") == pin(source_raw)["sha256"], "marker controller")
        require(marker.get("config_sha256") == pin(cfg_raw)["sha256"], "marker config")
        require(marker.get("workflow_sha256") == pin(workflow_raw)["sha256"], "marker workflow")
        source_commit = marker.get("source_commit")
        require(isinstance(source_commit, str) and len(source_commit) == 40
                and all(c in "0123456789abcdef" for c in source_commit), "marker source commit")
        require(event_obj.get("before") == source_commit, "marker parent event binding")
        commit = control.command("LAUNCH_COMMIT", ["git", "cat-file", "-p", "HEAD"],
                                 cwd=args.control, admitted=False)
        headers = commit.split(b"\n\n", 1)[0].splitlines()
        parents = [x[7:].decode("ascii") for x in headers if x.startswith(b"parent ")]
        require(parents == [source_commit], "marker sole parent")
        changed = control.command("LAUNCH_ONLY_PATH", ["git", "diff", "--name-only", "-z",
                                  "--no-renames", source_commit, "HEAD", "--"],
                                  cwd=args.control, admitted=False)
        require(changed == cfg["marker_path"].encode() + b"\0", "launch commit changes only marker")
        previous = control.command("MARKER_PREVIOUS_ABSENCE", ["git", "ls-tree", "-z",
                                   "--full-tree", source_commit, "--", cfg["marker_path"]],
                                   cwd=args.control, admitted=False)
        require(previous == b"", "marker existed in staged source parent")
        report["memory_observation"] = Path("/proc/meminfo").read_text()
        disk = os.statvfs(args.checkout)
        report["disk_before"] = {"available_bytes": disk.f_bavail * disk.f_frsize,
                                 "device": args.checkout.stat().st_dev}
        require(report["disk_before"]["available_bytes"] >= cfg["limits"]["disk_free_floor_bytes"], "disk floor")
        for name, argv in [
            ("GIT_VERSION", ["git", "--version"]), ("RUSTUP_VERSION", ["rustup", "--version"]),
            ("RUSTC_VERSION", ["rustc", "--version", "--verbose"]), ("CARGO_VERSION", ["cargo", "--version"]),
            ("JUST_VERSION", ["just", "--version"]), ("NEXTEST_VERSION", ["cargo", "nextest", "--version"]),
            ("RUSTFMT_VERSION", ["rustfmt", "--version"]), ("CLIPPY_VERSION", ["cargo", "clippy", "--version"]),
            ("PYTHON_VERSION", ["python3", "--version"]), ("CC_VERSION", ["cc", "--version"]),
            ("LD_VERSION", ["ld", "--version"]),
        ]:
            raw = control.command(name, argv, cwd=args.checkout / "codex-rs", admitted=False)
            if name in ("RUSTC_VERSION", "CARGO_VERSION"):
                require(b"1.96.0" in raw, "Rust tool version")
            if name == "JUST_VERSION":
                require(raw.split()[:2] == [b"just", b"1.51.0"], "just version")
            if name == "NEXTEST_VERSION":
                require(b"0.9.103" in raw, "nextest version")
        base_snapshot = control.snapshot("BASE", expect_clean=True)
        control.effects.declare()
        for spec, original in zip(cfg["changes"], base_snapshot["targets"]):
            if spec["before_absent"]:
                require(spec["before"] is None and spec["before_git_blob"] is None,
                        "absent target has no invented before object")
                require(original.get("absent") is True, "original target absence")
            else:
                require(original["pin"] == spec["before"], "original target pin")
            raw, observed = exact_read(args.control / spec["path"], 1048576)
            report["source_observations"].append(observed)
            require(pin(raw) == spec["after"], "candidate target pin")
            inputs.append((args.control / spec["path"], pin(raw)))
            if spec["before_absent"]:
                create_absent_exact(args.checkout / spec["path"], args.checkout, raw, original, report)
            else:
                replace_exact(args.checkout / spec["path"], raw, original)
        control.git("STAGE_FIXED_TARGETS", ["add", "--", *[x["path"] for x in cfg["changes"]]])
        staged = control.snapshot("STAGED")
        require([x["pin"] for x in staged["targets"]] == [x["after"] for x in cfg["changes"]], "staged targets")
        report["tested_source_pins"] = [x["pin"] for x in staged["targets"]]
        prerequisites = ValidationPrerequisites(control)
        prerequisites.prepare()
        prepared = control.snapshot("AFTER_PREREQUISITES")
        require(prepared["source_state"] == staged["source_state"], "prerequisite preparation changed source")
        for phase in cfg["phases"]:
            require(not ev.failed, "retention before phase")
            require(time.monotonic() < deadline, "no time before phase")
            capacity = os.statvfs(args.checkout)
            available = capacity.f_bavail * capacity.f_frsize
            report.setdefault("phase_disk_observations", []).append({"phase": phase["name"], "available_bytes": available})
            require(available >= cfg["limits"]["disk_free_floor_bytes"], "phase disk floor")
            before = control.snapshot("BEFORE_" + phase["name"])
            if phase["name"] == "TEST":
                require([x["pin"] for x in before["targets"]] == report["tested_source_pins"], "test input drift")
                report["tested_source_state"] = before["source_state"]
                prerequisites.check_test_boundary("BEFORE_TEST")
            if phase["name"] == "FMT":
                report["format_applicability"] = {"source": "verified fixed formatter and exact dirty Rust paths",
                                                  "groups": ["Rust"], "paths": before["changed_paths"],
                                                  "all_flag": False}
            control.effects.begin_phase(phase["name"], before)
            report["phases_entered"].append(phase["name"])
            stdout = control.command(phase["name"], phase["argv"], phase["timeout_seconds"],
                                     args.checkout / "codex-rs",
                                     environment=prerequisites.environment if phase["name"] == "TEST" else None)
            if phase["name"] == "FMT":
                require(b"No changed files need formatting." not in stdout, "formatter selected no files")
            after = control.snapshot("AFTER_" + phase["name"])
            if phase["name"] == "TEST":
                require([x["pin"] for x in after["targets"]] == report["tested_source_pins"], "test mutated source")
                junit_path = args.checkout / "codex-rs/target/nextest/local/junit.xml"
                junit, observed = exact_read(junit_path, 16777216)
                report["junit_receipt"] = observed
                ev.put("NEXTEST_JUNIT.original.xml", junit)
                prerequisites.check_test_boundary("AFTER_TEST")
            report["phases_completed"].append(phase["name"])
        report["status"] = "TEST_FIX_FMT_COMMANDS_COMPLETED"
        report["scope"] = "TEST qualifies its exact tested_source_state. Normal scoped FIX and frozen-dirty-path FMT are separate retained postprocessing results; no postprocessed bytes inherit TEST success and no automated retest is claimed."
    except BaseException as error:
        report["primary"] = describe(error)
        if ev is not None and not ev.failed and "TEST" in report["phases_entered"] and "junit_receipt" not in report:
            try:
                junit_path = args.checkout / "codex-rs/target/nextest/local/junit.xml"
                if junit_path.exists():
                    raw, observed = exact_read(junit_path, 16777216)
                    report["failure_junit_observation"] = observed
                    report["failure_junit_scope"] = "Observed file EOF only; producer completion is not inferred."
                    ev.put("NEXTEST_JUNIT.failure-observation.xml", raw)
                else:
                    report["failure_junit_observation"] = {"present_this_read": False}
            except BaseException as later:
                report["secondary"].append(describe(later))
        if control is not None and ev is not None and not ev.failed:
            control.closing = True
            control.close_deadline = time.monotonic() + cfg["limits"]["final_retention_grace_seconds"]
            if prerequisites is not None:
                try:
                    if "TEST" in report["phases_entered"] and prerequisites.environment is not None:
                        prerequisites.check_test_boundary("FAILED_TEST_OBSERVATION")
                    prerequisites.retain_failure_prefix()
                except BaseException as later:
                    report["secondary"].append(describe(later))
            try:
                control.snapshot("FAILURE_AFTER")
            except BaseException as later:
                report["secondary"].append(describe(later))
    finally:
        report["control_source_after_complete"] = False
        try:
            for path, expected in [*source_inputs, *inputs]:
                raw, observed = exact_read(path, 1048576)
                report["source_after"].append(observed)
                require(pin(raw) == expected, "control source changed")
            report["control_source_after_complete"] = bool(source_inputs)
        except BaseException as error:
            if report["primary"] is None:
                report["primary"] = describe(error)
            else:
                report["secondary"].append(describe(error))
            report["status"] = "FAILED_OR_INCOMPLETE"
        if ev is not None:
            report["evidence_bytes_before_result"] = ev.used
            report["stream_bytes"] = ev.stream_used
            report["retention_failed"] = ev.failed
            if ev.failed:
                report["status"] = "FAILED_OR_INCOMPLETE"
            try:
                encoded = (json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
                result = ev.put("RESULT.json", encoded, final=True)
                report_pin = {"bytes": result["bytes"], "sha256": result["sha256"]}
            except BaseException as error:
                report["secondary"].append(describe(error))
                report["status"] = "FAILED_OR_INCOMPLETE"
                report_pin = None
        else:
            report_pin = None
        summary = {"status": report["status"], "result": report_pin,
                   "phases_entered": report["phases_entered"],
                   "phases_completed": report["phases_completed"],
                   "primary": report["primary"], "secondary": report["secondary"],
                   "retention_failed": ev.failed if ev is not None else True}
        print(json.dumps(summary, ensure_ascii=True, sort_keys=True), flush=True)
    return 0 if report["status"] == "TEST_FIX_FMT_COMMANDS_COMPLETED" and not ev.failed else 1

if __name__ == "__main__":
    raise SystemExit(main())
