"""Explicit ROG one-attempt wrapper; the scientific entry is byte unchanged."""
import time
ENTRY_MONOTONIC_NS = time.monotonic_ns()

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rog_contract as fixed
from rog_process_guard import SessionGuard
from rog_runtime_common import canonical, cgroup_observation, proc_identity, read_regular
from rog_runtime_common import require, require_cgroup, same_process, unique_json
from rog_runtime_common import verify_environment, write_json_new, write_new


def restricted_env():
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
            "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"}


def admitted_run(path, digest):
    raw, _ = read_regular(path, 128 << 10)
    require(hashlib.sha256(raw).hexdigest() == digest, "approved RUN SHA differs")
    run = unique_json(raw)
    require(run["schema"] == "hepta.quadratic.rog-frozen-attempt.v1"
            and run["execution_object"] == fixed.OBJECT and run["mode"] == "science"
            and run["run_admitted"] is True and run["review_status"] == "ROOT_FINAL_RUN_REVIEW_PASSED",
            "explicit root reviewed new science object required")
    require(type(run["full_attempts"]) is int and run["full_attempts"] == 1
            and run["dependency_installation"] is False and run["resume_partial"] is False
            and run["old_requests_retried"] is False, "one frozen attempt without installation or retry")
    require(run["host"] == "rog" and run["provider"] == "hepta-runtime/operator-rog"
            and run["source_embedded_request_id"] == fixed.ORIGINAL_SOURCE_OBJECT,
            "new host/provenance binding differs")
    require((run["staging_root"], run["input_root"], run["output_root"], run["audit_root"])
            == (fixed.STAGING, fixed.STAGING + "/inputs", fixed.OUTPUT, fixed.AUDIT), "fixed root differs")
    require(canonical(run["resources"]) == canonical(fixed.RESOURCES)
            and canonical(run["interpreter"]) == canonical(fixed.INTERPRETER)
            and canonical(run["inputs"]) == canonical(fixed.INPUTS)
            and run["seeds"] == fixed.SEEDS and run["scientific_artifacts"] == fixed.ARTIFACT_NAMES,
            "frozen resource/source/seed/artifact contract differs")
    require(run["environment"] == {"venv": fixed.VENV, "manifest": fixed.ENV_MANIFEST},
            "installed environment binding differs")
    require(set(run["sources"]) == set(fixed.SOURCE_NAMES)
            and run["sources"]["cloud_entry.py"] == fixed.FROZEN_ENTRY, "exact source closure required")
    require(Path(sys.executable) == Path(fixed.INTERPRETER["path"]), "guard interpreter differs")
    require([row["case"] for row in run["guard_controls"]] == ["normal", "deadline"],
            "both actual session controls required")
    for row in run["guard_controls"]:
        wanted = Path(fixed.TASK_ROOT) / ("control-" + row["case"] + "-r1") / "ROG_GUARD_FINAL.json"
        require(row["path"] == str(wanted), "control receipt path differs")
        control_raw, _ = read_regular(wanted, 4 << 20, expected=row)
        control_report = unique_json(control_raw)
        require(control_report["status"] == "ZERO_MODEL_SESSION_CONTROL_PASSED"
                and control_report["accepted"] is True and control_report["case"] == row["case"]
                and control_report["sources_before"] == control_report["sources_after"] == run["sources"]
                and control_report["session"]["group_members_after_cleanup"] == [],
                "same-source actual control receipt differs")
    return run, raw


def verify_sources(run, guard):
    observations = {}
    for name in fixed.SOURCE_NAMES:
        _, row = read_regular(Path(fixed.STAGING) / name, 128 << 10,
                              expected=run["sources"][name], retain=False, check=guard.check)
        observations[name] = row
    _, row = read_regular(Path(fixed.INTERPRETER["path"]), 16 << 20,
                          expected=fixed.INTERPRETER, retain=False, check=guard.check)
    observations["actual_interpreter"] = row
    return observations


def verify_inputs(run, guard):
    root = Path(run["input_root"])
    require(root.resolve() == root and {p.name for p in root.iterdir()}
            == {row["name"] for row in fixed.INPUTS}, "exact private archive namespace required")
    rows = []
    for expected in fixed.INPUTS:
        _, row = read_regular(root / expected["name"], 4 << 20,
                              expected=expected, retain=False, check=guard.check)
        rows.append({"name": expected["name"], **row})
    return rows


def science_acceptance(output, guard):
    files, objects, total = [], {}, 0
    for name in fixed.ARTIFACT_NAMES:
        raw, row = read_regular(output / name, 4 << 20, check=guard.check)
        total += row["bytes"]
        require(total <= 32 << 20, "scientific export total exceeded")
        files.append({"file": name, "present": True, **row})
        if name.endswith(".json"):
            objects[name] = unique_json(raw)
        if name == "quadratic_qualification.stderr.txt":
            qualification_log = raw.decode()
    expected = [row for row in files if row["file"] != "quadratic_ARTIFACTS.json"]
    inventory = objects["quadratic_ARTIFACTS.json"]
    require(inventory["files"] == expected and inventory["total_bytes_excluding_this_inventory"]
            == sum(row["bytes"] for row in expected), "original artifact inventory differs")
    qualification = objects["quadratic_QUALIFICATION.json"]
    require(qualification["accepted"] is True and qualification["exit_code"] == 0
            and re.search(r"Ran 18 tests in [0-9.]+s\s+OK\s*\Z", qualification_log),
            "all eighteen original finite controls required")
    supervisor, result = objects["quadratic_SUPERVISOR.json"], objects["quadratic_RESULTS.json"]
    preflight = objects["quadratic_PREFLIGHT.json"]
    require(supervisor["status"] == "complete" and supervisor["complete_four_seed_comparison"] is True
            and len(supervisor["stages"]) == 2 and all(s["accepted"] is True for s in supervisor["stages"]),
            "original supervisor incomplete")
    require(result["status"] == "complete" and result["complete_four_seed_comparison"] is True
            and result["seeds"] == fixed.SEEDS and result["quadratic_fit_attempts"] == 4
            and [row["seed"] for row in result["runs"]] == fixed.SEEDS
            and all(row["status"] == "complete" and row["fit_attempts"] == 1 for row in result["runs"]),
            "four complete one-fit seed results required")
    require(preflight["status"] == "passed" and preflight["all_four_passed_before_any_quadratic_fit"] is True
            and len(preflight["seeds"]) == 4 and preflight["quadratic_fit_attempts"] == 0,
            "original all-seed pre-fit barrier missing")
    require(result["file_gate"]["matched_files"] == result["file_gate"]["required_files"] == 28,
            "all original twenty-eight input pins required")
    return {"scientific_artifacts": files, "scientific_export_bytes": total,
            "finite_controls": 18, "original_seed_count": 4, "quadratic_fit_attempts": 4,
            "complete_four_seed_comparison": True,
            "bootstrap_attestation_sha256": objects["quadratic_BOOTSTRAP.json"]["input_attestation_sha256_at_entry"]}


def science(run_path, run_sha, guard, report):
    run, raw_run = admitted_run(run_path, run_sha)
    output, audit = Path(fixed.OUTPUT), Path(fixed.AUDIT)
    require(output.parent.resolve() == output.parent and audit.parent.resolve() == audit.parent,
            "unredirected new attempt parent required")
    audit.mkdir(mode=0o700)
    report["audit_root"] = str(audit)
    output.mkdir(mode=0o700)
    write_new(audit / "APPROVED_RUN.original.json", raw_run)
    envelope = cgroup_observation()
    require_cgroup(envelope, 16 << 30)
    require({0, 1} <= set(envelope["affinity"]), "two admitted logical CPUs unavailable")
    os.sched_setaffinity(0, [0, 1])
    for kind, bounds in ((resource.RLIMIT_CPU, (550, 560)),
                         (resource.RLIMIT_AS, (16 << 30, 16 << 30)),
                         (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
                         (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, bounds)
        require(resource.getrlimit(kind) == bounds, "guard RLIMIT differs")
    report["h_envelope_before"] = cgroup_observation()
    report["sources_before"] = verify_sources(run, guard)
    report["environment_before"] = verify_environment(fixed.VENV, Path(fixed.ENV_MANIFEST["path"]),
                                                       fixed.ENV_MANIFEST, guard.check)
    before = verify_inputs(run, guard)
    attestation = {"schema": "hepta.quadratic.rog-private-input-attestation.v1",
                   "execution_object": fixed.OBJECT, "source_embedded_request_id": fixed.ORIGINAL_SOURCE_OBJECT,
                   "provider": "hepta-runtime/operator-rog", "colab_receipt": False,
                   "run_sha256": run_sha, "input_root": run["input_root"], "files": before,
                   "all_file_bytes_verified_before_child": True,
                   "all_file_bytes_unchanged_after_child": None,
                   "grants_additional_training_or_reward_rights": False}
    before_raw = canonical(attestation)
    before_pin = write_new(output / "hepta-input-attestation.json", before_raw)
    write_new(audit / "INPUT_ATTESTATION_BEFORE.json", before_raw)
    argv = [fixed.INTERPRETER["path"], "-I", "-B", fixed.STAGING + "/rog_science_child.py",
            "--run", str(run_path), "--run-sha256", run_sha,
            "--outer-started-ns", str(guard.started_ns)]
    report["session"] = guard.run(argv, output, audit / "ENTRY.stdout.txt",
                                   audit / "ENTRY.stderr.txt", restricted_env())
    require(report["session"]["accepted_exit"], "frozen entry did not exit cleanly inside the outer deadline")
    guard.check()
    report["sources_after"] = verify_sources(run, guard)
    report["environment_after"] = verify_environment(fixed.VENV, Path(fixed.ENV_MANIFEST["path"]),
                                                      fixed.ENV_MANIFEST, guard.check)
    after = verify_inputs(run, guard)
    require(after == before, "original input bytes changed")
    report["acceptance"] = science_acceptance(output, guard)
    require(report["acceptance"]["bootstrap_attestation_sha256"] == before_pin["sha256"],
            "frozen bootstrap did not bind the actual before-attestation")
    resources_raw, _ = read_regular(output / "hepta-process-resources.json", 4 << 20, check=guard.check)
    resources = unique_json(resources_raw)
    require(resources["schema"] == "hepta.quadratic.rog-process-resources.v1"
            and resources["run_sha256"] == run_sha and resources["execution_object"] == fixed.OBJECT
            and same_process(report["session"]["leader"], resources["process"])
            and resources["selected_affinity"] == [0, 1], "actual scientific child resource receipt differs")
    require_cgroup(resources["actual_h_envelope"], 16 << 30)
    attestation.update(all_file_bytes_unchanged_after_child=True,
                       before_attestation_sha256=before_pin["sha256"])
    after_raw = canonical(attestation)
    write_new(audit / "INPUT_ATTESTATION_AFTER.json", after_raw)
    temporary = output / "hepta-input-attestation.after.tmp"
    write_new(temporary, after_raw)
    os.replace(temporary, output / "hepta-input-attestation.json")
    report["h_envelope_after"] = cgroup_observation()
    require_cgroup(report["h_envelope_after"], 16 << 30)
    guard.check()
    report.update(status="COMPLETED_NEW_ROG_FROZEN_ATTEMPT", accepted=True,
                  scientific_work_ended_monotonic_ns=time.monotonic_ns())


def control(case, root, guard, report):
    require(root.is_absolute() and root.parent.resolve() == root.parent, "controlled absolute new root required")
    root.mkdir(mode=0o700)
    report["audit_root"] = str(root)
    fixture = root / "fixture"
    fixture.mkdir(mode=0o700)
    envelope = cgroup_observation()
    require_cgroup(envelope, 1 << 30)
    require({0, 1} <= set(envelope["affinity"]), "two control CPUs unavailable")
    os.sched_setaffinity(0, [0, 1])
    report["h_envelope"] = cgroup_observation()
    report["sources_before"] = {name: read_regular(Path(__file__).with_name(name), 128 << 10,
                                                   retain=False)[1] for name in fixed.SOURCE_NAMES}
    argv = [sys.executable, "-I", "-B", str(Path(__file__).with_name("rog_guard_control_fixture.py")),
            "--case", case, "--directory", str(fixture), "--role", "root"]
    report["session"] = guard.run(argv, root, root / "FIXTURE.stdout.txt",
                                   root / "FIXTURE.stderr.txt", restricted_env())
    identities = [unique_json(read_regular(fixture / (role + ".json"), 16384)[0])
                  for role in ("root", "child", "grandchild")]
    leader = report["session"]["leader"]
    require(all(row["pgrp"] == leader["pid"] and row["session"] == leader["pid"]
                and row["boot_id"] == leader["boot_id"] for row in identities), "control process group binding differs")
    require(identities[1]["ppid"] == identities[0]["pid"]
            and identities[2]["ppid"] == identities[1]["pid"], "actual three-generation fixture required")
    require(all(not same_process(row, proc_identity(row["pid"], guard.boot_id)) for row in identities)
            and not report["session"]["survivors_after_cleanup"]
            and report["session"]["group_members_after_cleanup"] == []
            and not report["session"]["cleanup_errors"], "control survivor or cleanup failure")
    if case == "normal":
        require(report["session"]["accepted_exit"], "normal control failed")
    else:
        require(report["session"]["expired"] and report["session"]["exit_code"] != 0,
                "deadline control did not stop the actual fixture")
    report["sources_after"] = {name: read_regular(Path(__file__).with_name(name), 128 << 10,
                                                  retain=False)[1] for name in fixed.SOURCE_NAMES}
    require(report["sources_before"] == report["sources_after"], "control source changed")
    report.update(status="ZERO_MODEL_SESSION_CONTROL_PASSED", accepted=True,
                  case=case, fixture_identities=identities, model_calls=0, fit_calls=0,
                  checkpoint_or_corpus_reads=0, scientific_admission=False)


def partial_artifact_matrix():
    rows = []
    for name in fixed.ARTIFACT_NAMES + ["hepta-input-attestation.json", "hepta-process-resources.json"]:
        path = Path(fixed.OUTPUT) / name
        try:
            _, pin = read_regular(path, 4 << 20, retain=False)
            rows.append({"file": name, "present": True, **pin})
        except FileNotFoundError:
            rows.append({"file": name, "present": False})
        except Exception as error:
            rows.append({"file": name, "present": None, "read_error": repr(error)})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execute = commands.add_parser("science")
    execute.add_argument("--run", type=Path, required=True)
    execute.add_argument("--run-sha256", required=True)
    test = commands.add_parser("control")
    test.add_argument("--case", choices=("normal", "deadline"), required=True)
    test.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    seconds = 600 if args.command == "science" else (6 if args.case == "normal" else 2)
    guard = SessionGuard(ENTRY_MONOTONIC_NS, seconds)
    report = {"schema": "hepta.quadratic.rog-outer-guard.v1", "mode": args.command,
              "outer_started_monotonic_ns": ENTRY_MONOTONIC_NS, "wall_budget_seconds": seconds,
              "status": "FAILED_OR_UNKNOWN", "accepted": False,
              "general_escape_resistant_sandbox_claimed": False}
    try:
        guard.arm()
        if args.command == "science":
            science(args.run, args.run_sha256, guard, report)
        else:
            control(args.case, args.root, guard, report)
    except BaseException as error:
        report.update(status="FAILED_OR_UNKNOWN", accepted=False,
                      error_type=type(error).__name__, error=str(error))
    finally:
        try:
            try:
                guard.kill_owned_group()
            except BaseException as error:
                report.update(status="FAILED_OR_UNKNOWN", accepted=False,
                              final_cleanup_error=repr(error))
            report["session"] = guard.session_record
            report["observed_monotonic_ns"] = time.monotonic_ns()
            report["elapsed_seconds"] = (report["observed_monotonic_ns"] - ENTRY_MONOTONIC_NS) / 1e9
            if args.command == "science":
                if guard.expired or report["observed_monotonic_ns"] >= guard.deadline_ns:
                    report.update(status="FAILED_OR_UNKNOWN", accepted=False, outer_deadline_reached=True)
                report["artifact_receive_matrix"] = partial_artifact_matrix()
            audit = report.get("audit_root")
            if audit is not None:
                write_json_new(Path(audit) / "ROG_GUARD_FINAL.json", report)
            # The timer stays armed through receipt collection. Acceptance also
            # requires H exit 0 and absence of the late-failure marker.
            if args.command == "science" and (guard.expired or time.monotonic_ns() >= guard.deadline_ns):
                report.update(status="FAILED_OR_UNKNOWN", accepted=False,
                              outer_deadline_reached_after_final_write=True)
                if audit is not None:
                    write_json_new(Path(audit) / "ROG_GUARD_LATE_FAILURE.json", report)
        except BaseException as error:
            report.update(status="FAILED_OR_UNKNOWN", accepted=False,
                          finalization_error=repr(error))
            try:
                audit = report.get("audit_root")
                if audit is not None:
                    write_json_new(Path(audit) / "ROG_GUARD_LATE_FAILURE.json", report)
            except BaseException as receipt_error:
                report["failure_receipt_error"] = repr(receipt_error)
        finally:
            try:
                guard.disarm_after_cleanup()
            except BaseException as error:
                report.update(status="FAILED_OR_UNKNOWN", accepted=False,
                              disarm_error=repr(error))
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    return 0 if report["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
