#!/usr/bin/env python3
"""Read-only task cancellation/source inspection; no Cargo/native/source writes."""
import hashlib, importlib.util, json, os, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path("/home/qian-qi/hepta-cell-fcf2-cj04-sequence-20261223-v1")
JOB = "1a2a5b2bd90-d253-173ab"
JOBDIR = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs") / JOB
OUT = ROOT / "ORDINARY_FULL_CANCEL_DIAGNOSIS_V9_R2"

def write(name, data):
    with (OUT / name).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def dump(name, value):
    return write(name, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())

def proc_identity(pid):
    try:
        data = (Path("/proc") / str(pid) / "stat").read_text()
    except FileNotFoundError:
        return {"pid": pid, "present": False}
    fields = data.rsplit(")", 1)[1].split()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    return {"pid": pid, "present": True, "state": fields[0],
            "start_ticks_identity": boot + ":" + fields[19]}

def main():
    if not __debug__:
        raise RuntimeError("optimized Python refused")
    OUT.mkdir(exist_ok=False)
    result = {"status": "FAIL", "new_cargo": 0, "new_native": 0, "automatic_retry": False,
              "job_id": JOB, "observed_unix_ns": time.time_ns()}
    try:
        path = ROOT / "validation_common_v3.py"
        if hashlib.sha256(path.read_bytes()).hexdigest() != "72ff62839c69b1a522bec96329dfe8b905051fa38843c5f04771ffc267fbf1ef":
            raise RuntimeError("original artifact guard changed")
        spec = importlib.util.spec_from_file_location("cancel_guard", path)
        common = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(common)
        records = {}
        for name in ("cancel-request.json", "child.json", "exit.json", "exit.witness.json",
                     "started.json", "request.json", "owner-intent.json", "launch.json",
                     "runner.py", "stdout.log", "stderr.log"):
            raw = (JOBDIR / name).read_bytes()
            records[name] = {"original_path": str(JOBDIR / name), **write("job-" + name, raw)}
        terminal = json.loads((OUT / "job-exit.json").read_text())
        witness = json.loads((OUT / "job-exit.witness.json").read_text())
        if terminal["exit_code"] != -15 or terminal["cancelled"] is not True or terminal["timed_out"] is not False:
            raise RuntimeError("unexpected original terminal")
        if witness["exit_sha256"] != records["exit.json"]["sha256"]:
            raise RuntimeError("original terminal witness differs")
        started = json.loads((OUT / "job-started.json").read_text())
        child = json.loads((OUT / "job-child.json").read_text())
        identities = [proc_identity(started["supervisor_pid"]), proc_identity(child["pid"])]
        group = {"pgid": child["pid"]}
        try:
            os.killpg(child["pid"], 0)
            group["exists"] = True
        except ProcessLookupError:
            group["exists"] = False
        except PermissionError:
            group["exists"] = "permission_denied"
        argv = ["/usr/bin/systemctl", "--user", "show", "hepta-runtime-job-" + JOB,
                "--property=LoadState,ActiveState,SubState,MainPID,ControlGroup,Result,ExecMainStatus,KillMode,RuntimeMaxUSec"]
        p = subprocess.run(argv, capture_output=True, timeout=20, check=False)
        command = {"argv": argv, "exit_code": p.returncode,
                   "stdout": write("unit.stdout", p.stdout), "stderr": write("unit.stderr", p.stderr)}
        props = dict(line.split("=", 1) for line in p.stdout.decode().splitlines() if "=" in line)
        cg = props.get("ControlGroup", "")
        cgroup_pids = None
        if cg:
            base = Path("/sys/fs/cgroup") / cg.lstrip("/")
            if base.exists():
                files = list(base.rglob("cgroup.procs"))
                if len(files) > 64:
                    raise RuntimeError("exact-unit cgroup inspection bound exceeded")
                cgroup_pids = sorted({int(pid) for f in files for pid in f.read_text().split()})
            else:
                cgroup_pids = []
        no_residual = (all(not x["present"] for x in identities) and group["exists"] is False and
                       props.get("ActiveState") in {"inactive", "failed"} and
                       props.get("MainPID", "0") == "0" and cgroup_pids in (None, []))
        result.update(job_originals=records, identities=identities, process_group=group,
                      unit=props, unit_command=command, exact_unit_cgroup_pids=cgroup_pids,
                      no_observed_residual=no_residual,
                      cancellation_initiator="not present in retained cancel request")
        journal_argv = ["/usr/bin/journalctl", "--user", "--unit", "hepta-runtime-job-" + JOB,
                        "--since", "@1798076284", "--until", "@1798076978",
                        "--lines", "80", "--no-pager", "--output", "short-iso"]
        journal = subprocess.run(journal_argv, capture_output=True, timeout=20, check=False)
        result["exact_unit_journal"] = {"argv": journal_argv, "exit_code": journal.returncode,
                                        "stdout": write("unit-journal.stdout", journal.stdout),
                                        "stderr": write("unit-journal.stderr", journal.stderr)}
        runtime_request = json.loads((OUT / "job-request.json").read_text())
        cancel = json.loads((OUT / "job-cancel-request.json").read_text())
        supervisor = (OUT / "job-runner.py").read_text()
        if records["runner.py"]["sha256"] != "65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1":
            raise RuntimeError("original supervisor source identity changed")
        if runtime_request["timeout_seconds"] != 6166:
            raise RuntimeError("original declared runtime budget differs")
        if cancel["job_id"] != JOB or cancel["launch_nonce"] != terminal["launch_nonce"]:
            raise RuntimeError("cancel binding differs")
        result["cancellation_control"] = {
            "cancel_request_fields": sorted(cancel),
            "cancel_request_unix_ms": cancel["at_unix_ms"],
            "terminal_unix_ms": terminal["at_unix_ms"],
            "requested_timeout_seconds": runtime_request["timeout_seconds"],
            "timed_out": terminal["timed_out"],
            "supervisor_source": records["runner.py"],
            "supervisor_observation": "cancel_requested is set by SIGTERM/SIGINT handler; timeout uses a separate timed_out flag",
            "initiator_or_reason": "not recorded in retained cancel request; no attribution inferred",
        }
        if not no_residual:
            raise RuntimeError("original task termination not fully observed")
        request = common.read_json(ROOT / "EXECUTION_REQUEST_FULL_V9.json")
        common.check(ROOT / "EXECUTION_REQUEST_FULL_V9.json",
                     {"bytes": 101918, "sha256": "6f706716df9649d86f0f4e9434ad00b612ba951095a4682ac687d14d2962e6a5"})
        source = common.read_json(Path(request["composition"]) / "SOURCE_MANIFEST.json")
        common.check(Path(request["composition"]) / "SOURCE_MANIFEST.json", request["composition_manifest"])
        for name, expected in request["runners"].items():
            common.check(ROOT / common.rel(name), expected)
        current = common.guard(OUT, "AFTER_CANCEL", request, source, common.environment(request))
        old = common.read_json(ROOT / "evidence-v5/ordinary-v9-full/BEFORE.SOURCE.json")
        if current != old:
            raise RuntimeError("full source snapshot differs after cancellation")
        stage = ROOT / "evidence-v5/ordinary-v9-full"
        retained = [{"name": path.name, "original_path": str(path), **common.pin(path)}
                    for path in sorted(stage.iterdir())]
        dump("ORIGINAL_ORDINARY_FILES.json", retained)
        for name in ("full-three-crates.stderr", "full-three-crates.stdout",
                     "full-three-crates.INTENT.json"):
            raw = (stage / name).read_bytes()
            if write(name, raw) != common.pin(stage / name):
                raise RuntimeError("original full-stage file changed while copying")
        stderr = (stage / "full-three-crates.stderr").read_text()
        stdout = (stage / "full-three-crates.stdout").read_text()
        text = stdout + "\n" + stderr
        import re
        markers = re.findall(r"(?m)^\s*(?:Starting \d+ tests? across|Nextest run ID|PASS\s|FAIL\s|Summary \[)", text)
        absent = ("full-three-crates.COMMAND.json", "full-three-crates.junit.xml",
                  "full-three-crates.NEXTEST_GATE.json", "full-three-crates.NEXTEST_OBSERVED.json",
                  "AFTER.SOURCE.json", "RESULT.json", "SHARED_DEADLINE_EXPIRED.json")
        if markers or any((stage / name).exists() for name in absent):
            raise RuntimeError("new full execution evidence appeared; zero-test conclusion refused")
        result["recorded_recipe_signal15_line"] = (
            "error: recipe `test` was terminated on line 89 by signal 15" in stderr)
        # The durable runtime terminal is authoritative; this stderr line is optional.
        # Keep the first diagnostic failure, which incorrectly required the V7 wording.
        prior_path = stage / "full-three-crates.PRIOR.junit.xml"
        prior = None
        if prior_path.exists():
            prior = common.check(prior_path, {"bytes": 1364,
                "sha256": "3ab5fded82c4eb3b35629985bb4c09e02add85d2e7e592f2b17dc2a21ee730c1"})
            write("full-three-crates.PRIOR.junit.xml", prior_path.read_bytes())
        live_junit_path = Path(request["checkout"]) / "codex-rs/target/nextest/local/junit.xml"
        live_junit = {"path": str(live_junit_path), "present": live_junit_path.exists()}
        if live_junit["present"]:
            live_junit.update(common.pin(live_junit_path))
            write("ACTUAL_CURRENT.junit.xml", live_junit_path.read_bytes())
            raise RuntimeError("current JUnit present; preserve and inspect it before a zero-test conclusion")
        result["actual_junit"] = live_junit
        result["prior_junit"] = prior
        if (runtime_request["request_digest"] !=
            "9aed33221eabbb54ba37b9f7e170ee9c0ed586307f52c5e573b0e21fe1bc7128" or
            started["invocation_id"] != "217b73502e454bd0848031d31a1072fe" or
            terminal["launch_nonce"] != "2751c419d1334a142686a1ef93c09273"):
            raise RuntimeError("exact full runtime identity mismatch")
        session_path = ROOT / "ORDINARY_PHASED_V7/SESSION.json"
        session_pin = common.check(session_path, {"bytes": 709,
            "sha256": "f9e83e89b9f21d5daf0b48c8bc7aa95c3046e16490800c5964f180430edd44b4"})
        session = common.read_json(session_path)
        epoch = {"clock": "CLOCK_MONOTONIC",
                 "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                 "time_namespace": os.readlink("/proc/self/ns/time")}
        if epoch != session["clock_epoch"]:
            raise RuntimeError("clock epoch changed")
        now = time.monotonic_ns()
        budget = {"session_pin": session_pin, "clock_epoch": epoch,
                  "observed_monotonic_ns": now, "observed_unix_ns": time.time_ns(),
                  "deadline_monotonic_ns": session["deadline_monotonic_ns"],
                  "remaining_ns": session["deadline_monotonic_ns"] - now,
                  "total_charged_ns": session["original_cancelled_charge_ms"] * 1000000 +
                                      now - session["start_monotonic_ns"],
                  "includes_all_v7_stages_and_waiting": True, "deadline_renewed": False}
        fingerprints = Path(request["target"]) / "debug/.fingerprint"
        if not fingerprints.is_dir() or fingerprints.resolve() != fingerprints:
            raise RuntimeError("original target cache missing")
        rows = []
        for path in sorted(fingerprints.rglob("*")):
            if path.is_file():
                if len(rows) >= 30000 or path.stat().st_size > 1048576:
                    raise RuntimeError("bounded fingerprint metadata inventory exceeded")
                rows.append({"path": str(path.relative_to(fingerprints)), **common.pin(path)})
        fingerprint_pin = dump("TARGET_FINGERPRINTS.json", {"root": str(fingerprints),
            "scope": "Cargo cache metadata only; not executed tests", "count": len(rows), "files": rows})
        journal_text = (OUT / "unit-journal.stdout").read_text()
        mechanism_lines = [line for line in journal_text.splitlines()
            if re.search(r"(?i)oom|out of memory|watchdog|timed out|timeout|runtime.*limit|stopping|stopped|sigterm", line)]
        result["exact_unit_mechanism_observation"] = {
            "matched_lines": mechanism_lines,
            "scope": "only this exact unit and its bounded retained journal",
            "attributable_actor_or_resource_mechanism": "UNKNOWN",
            "absence_of_matching_lines_does_not_exclude_unobserved_events": True}
        result.update(status="PASS_READ_ONLY", source_file_count=source["source_file_count"],
            protected_source_count=len(source["guard_files"]), materialized_files=current["materialized_files"],
            entries_sha256=current["entries_sha256"], source_snapshot=common.pin(OUT / "AFTER_CANCEL.SOURCE.json"),
            fixed_tool_and_external_configuration_guard="PASS", original_stage_files=retained,
            full_stage_new_nextest_runs_observed=0, full_stage_new_tests_observed=0,
            full_command_started=True, full_command_confirmed_completion=False,
            inherited_targeted_passed=12, retained_prior_report_is_old_agentd=prior is not None,
            full_raw_stderr_tail=stderr.splitlines()[-24:], absence_checked=list(absent),
            occupied_outer_interval_ms=terminal["at_unix_ms"] - 1798076284304,
            clock_budget=budget, cache_fingerprints=fingerprint_pin,
            cache_fingerprint_count=len(rows), compilation_cache_is_not_qualification=True)
    except BaseException as error:
        result["error"] = repr(error)
        dump("RESULT.json", result)
        raise
    dump("RESULT.json", result)
    print(json.dumps({k: result[k] for k in ("status", "source_file_count",
                     "protected_source_count", "materialized_files", "entries_sha256",
                     "no_observed_residual", "full_stage_new_tests_observed", "clock_budget")}))
if __name__ == "__main__":
    main()
