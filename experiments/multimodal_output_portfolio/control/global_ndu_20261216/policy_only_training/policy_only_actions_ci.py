"""One Actions execution of the frozen policy-only teacher round; no retries."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import time
import traceback
import types

CONTROL = "experiments/multimodal_output_portfolio/control"
PREFIX = CONTROL+"/global_ndu_20261216/policy_only_training"
TRIGGER = PREFIX+"/RUN_POLICY_ONLY_ACTIONS_20261217.json"
INNER_MANIFEST = PREFIX+"/RUN_POLICY_ONLY_ROUND_20261217.json"
WORKFLOW = ".github/workflows/ndu-policy-only-teacher-round.yml"
PHASE_SOURCE = CONTROL+"/continuation_20261217/step_projection_recovery/priority_transport/priority_phase.py"
FORMAT_BASE = "e0dd48888acd6f8f33901beacd93ba26ac9f8f11"
MAX_SOURCE, MAX_SOURCES = 262144, 2097152
MAX_ARTIFACT, INVENTORY_RESERVE = 272*1024**2, 2*1024**2
PHASE_BUDGET = {"format": 90.0, "install": 360.0, "round": 330.0}


def need(value, message):
    if not value:
        raise RuntimeError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def write(path, value, *, replace=False):
    raw = (json.dumps(value, indent=2, allow_nan=False)+"\n").encode()
    need(len(raw) <= INVENTORY_RESERVE, "metadata reserve exceeded")
    with path.open("wb" if replace else "xb") as stream:
        need(stream.write(raw) == len(raw), "short metadata write")
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def file_bytes(root, name):
    relative = PurePosixPath(name)
    need(not relative.is_absolute() and ".." not in relative.parts
         and relative.as_posix() == name, "noncanonical source path")
    path = root/name
    need(path.is_file() and not path.is_symlink() and path.resolve() == root/name,
         "ordinary source in stable checkout required: "+name)
    with path.open("rb") as stream:
        raw = stream.read(MAX_SOURCE+1)
    need(len(raw) <= MAX_SOURCE, "source byte cap")
    return raw


def sources(root, manifest):
    result, total = {}, 0
    for name, pin in manifest["files"].items():
        raw = file_bytes(root, name)
        total += len(raw)
        need(total <= MAX_SOURCES and identity(raw) == pin, "source identity: "+name)
        result[name] = raw
    return result


def preflight(root, out, manifest, raw):
    out.mkdir()
    started = time.monotonic()
    record = {"status": "running", "files": {}, "python": sys.version,
              "scientific_round_launch_attempts": 0, "model_calls": 0}
    try:
        (out/Path(TRIGGER).name).write_bytes(raw)
        need(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "re-execution is not admitted")
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, timeout=10).strip()
        tracked = subprocess.check_output(["git", "rev-parse", "HEAD:"+TRIGGER], text=True, timeout=10).strip()
        need(commit == os.environ["GITHUB_SHA"] and tracked == identity(raw)["git_blob"],
             "event commit or trigger identity mismatch")
        subprocess.run(["git", "merge-base", "--is-ancestor", FORMAT_BASE, commit], check=True, timeout=10)
        need(manifest["scope"] == "one_policy_only_teacher_round" and manifest["planned_updates"] == 1
             and manifest["format_base"] == FORMAT_BASE
             and len(manifest["files"]) == manifest["source_count"] == 26, "scope or source count")
        write(out/"execution_identity.json", {"commit": commit, "run_id": os.environ["GITHUB_RUN_ID"],
              "attempt": os.environ["GITHUB_RUN_ATTEMPT"], "manifest": identity(raw),
              "old_gates_or_science_reexecuted": False})
        bodies = sources(root, manifest)
        inner = json.loads(bodies[INNER_MANIFEST])
        need(len(inner["sources"]) == 15, "inner source count differs")
        for row in inner["sources"]:
            need(manifest["files"][row["repository_path"]] ==
                 {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "inner/outer source mismatch")
        for name, body in bodies.items():
            target = out/"source"/name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                need(stream.write(body) == len(body), "short source snapshot")
            record["files"][name] = identity(body)
            if name.endswith(".py"):
                compile(body, name, "exec")
        need(time.monotonic()-started <= 60, "preflight deadline")
        record["status"] = "passed"
    except Exception as error:
        record.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        record["elapsed_seconds_before_receipt"] = time.monotonic()-started
        write(out/"source_preflight.json", record)
        if time.monotonic()-started > 60:
            record.update(status="failed", deadline_after_publication=True)
            write(out/"source_preflight.json", record, replace=True)
            raise TimeoutError("preflight publication exceeded60s")
    return started+60


def read_json(path):
    with path.open("rb") as stream:
        raw = stream.read(INVENTORY_RESERVE+1)
    need(len(raw) <= INVENTORY_RESERVE, "bounded JSON input exceeded")
    return json.loads(raw), identity(raw)


def installed_wheels(report, expected):
    actual = {}
    for wheel in report["install"]:
        name = re.sub("[-_.]+", "-", wheel["metadata"]["name"]).lower()
        need(name not in actual and wheel["requested"] is True, "duplicate or unrequested wheel")
        actual[name] = {"version": wheel["metadata"]["version"],
            "sha256": wheel["download_info"]["archive_info"]["hashes"]["sha256"]}
    need(len(actual) == 11 and actual == expected, "installed wheel identities differ")
    return actual


def round_outputs(out, record):
    destination = out/"round"
    record["inner_resource_cleanup_verified"] = False
    record["inner_resource_cleanup_status"] = "unknown until original inner receipt is available"
    receipt, path = None, destination/"receipt.json"
    if path.is_file():
        receipt, record["original_round_receipt"] = read_json(path)
        need(receipt.get("schema") == "hepta.policy-only-single-round-supervisor.v1", "inner receipt schema")
        record["inner_resource_cleanup_verified"] = receipt.get("group_absent") is True
        record["inner_resource_cleanup_status"] = (
            "original inner receipt reports group absent" if record["inner_resource_cleanup_verified"]
            else "inner group cleanup unverified; outer group status is not sufficient")
    result_path = destination/"experiment/round_result.json"
    if result_path.is_file():
        result, record["original_round_result"] = read_json(result_path)
        keys = ("schema", "complete", "synthetic_training_round_complete", "counts", "accepted",
                "acceptance_reason", "natural_media", "global_optimum_claimed", "summaries",
                "comparisons", "failure", "finalization_failure", "deadline_exceeded")
        summary = {key: result[key] for key in keys if key in result}
        encoded = json.dumps(summary, indent=2, allow_nan=False)
        need(len(encoded.encode()) <= 65536, "round summary exceeds CI log allowance")
        write(out/"round_result_summary.json", summary)
        print("ORIGINAL_ROUND_RESULT_SUMMARY\n"+encoded, flush=True)
    return receipt


def command_phase(root, out, venv, manifest, phase):
    started, budget = time.monotonic(), PHASE_BUDGET[phase]
    deadline = started+budget
    record = {"phase": phase, "passed": False, "commands": [], "wall_budget_seconds": budget,
        "python": sys.version, "scientific_round_launch_attempts": 0, "automatic_retries": 0}
    before = None
    try:
        write(out/(phase+"_started.json"), {"monotonic": started, "deadline": deadline})
        need(read_json(out/"source_preflight.json")[0]["status"] == "passed", "preflight failed")
        snapshot = (out/"source").resolve()
        before = sources(snapshot, manifest)
        need(sources(root, manifest) == before, "checkout changed after preflight")
        module = types.ModuleType("_frozen_priority_phase")
        module.__file__ = str(snapshot/PHASE_SOURCE)
        exec(compile(before[PHASE_SOURCE], module.__file__, "exec"), module.__dict__)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        record["affinity"] = sorted(os.sched_getaffinity(0))
        environment = os.environ.copy()
        def run(label, argv, *, require_success=True):
            outcome = module.run_phase(argv, environment=environment,
                logs={stream: out/(label+"."+stream) for stream in ("stdout", "stderr")},
                deadline=deadline, cap=262144)
            record["commands"].append(outcome)
            if require_success:
                need(outcome["complete"], label+" failed; original logs retained")
            return outcome
        if phase == "format":
            os.chdir(root/"codex-rs")
            run("format_version", ["just", "--version"])
            need((out/"format_version.stdout").read_text().strip() == "just 1.51.0", "just version")
            run("format", ["just", "fmt", "--base", FORMAT_BASE])
            run("format_diff", ["git", "diff", "--exit-code"])
        elif phase == "install":
            need(not venv.exists() and not venv.is_relative_to(out) and not out.is_relative_to(venv),
                 "fresh venv must be outside archived artifacts")
            lock_bytes = before[manifest["requirements_lock"]]
            rows = [line for line in lock_bytes.decode().splitlines() if line and not line.startswith("#")]
            need(rows == manifest["cpu_requirements"] and len(rows) == 11, "complete CPU lock differs")
            selected = out/"requirements_cpu.lock"
            with selected.open("xb") as stream:
                need(stream.write(lock_bytes) == len(lock_bytes), "short lock copy")
            python = str(venv/"bin/python")
            run("install_venv", [sys.executable, "-I", "-m", "venv", str(venv)])
            run("install_wheels", [python, "-I", "-m", "pip", "--isolated", "install", "--no-input",
                "--disable-pip-version-check", "--no-cache-dir", "--only-binary=:all:", "--no-deps",
                "--require-hashes", "--retries", "0", "--timeout", "30",
                "--report", str(out/"install_report.json"), "-r", str(selected)])
            run("install_check", [python, "-I", "-m", "pip", "check"])
            run("install_freeze", [python, "-I", "-m", "pip", "freeze", "--all"])
            record["installed_wheels"] = installed_wheels(read_json(out/"install_report.json")[0],
                                                        manifest["expected_wheels"])
        else:
            need(read_json(out/"install_launcher_receipt.json")[0]["passed"] is True, "installation failed")
            need(read_json(out/"format_launcher_receipt.json")[0]["passed"] is True, "format failed")
            record["scientific_round_launch_attempts"] = 1
            outcome = run("round_launcher", [str(venv/"bin/python"), "-I", "-B",
                str(snapshot/PREFIX/"run_policy_only_round_bounded.py"), "--control-root",
                str(snapshot/CONTROL), "--out", str(out/"round")], require_success=False)
            receipt = round_outputs(out, record)
            need(outcome["complete"] and receipt is not None and receipt.get("passed") is True
                 and receipt.get("exit_code") == 0 and receipt.get("group_absent") is True
                 and receipt.get("scientific_round_launch_attempts") == 1,
                 "original fixed round or its group did not complete")
            record["original_experiment_wall_seconds"] = 300
            record["original_budget_changed"] = False
        record["passed"] = True
    except Exception as error:
        record.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        os.chdir(root)
        if phase == "round" and "inner_resource_cleanup_verified" not in record:
            record.update(inner_resource_cleanup_verified=False,
                inner_resource_cleanup_status="unknown; no original inner completion receipt inspected")
        try:
            if before is not None:
                need(sources((out/"source").resolve(), manifest) == before == sources(root, manifest),
                     "source changed during phase")
        except Exception:
            record.update(passed=False, source_after_failure=traceback.format_exc())
        record["elapsed_wall_seconds"] = time.monotonic()-started
        record["passed"] = record["passed"] and record["elapsed_wall_seconds"] <= budget
        record["success_requires_actual_phase_exit_zero"] = True
        receipt_path = out/(phase+"_launcher_receipt.json")
        write(receipt_path, record)
        if time.monotonic() > deadline:
            record.update(passed=False, elapsed_wall_seconds=time.monotonic()-started,
                          deadline_observation="after receipt publication; failure-only rewrite")
            write(receipt_path, record, replace=True)
    print(json.dumps({"phase": phase, "passed": record["passed"]}), flush=True)
    return 0 if record["passed"] and time.monotonic() <= deadline else 1


def inventory(out):
    out.mkdir(exist_ok=True)
    write(out/"workflow_steps.json", json.loads(os.environ.get("NDU_STEP_OUTCOMES", "{}")))
    records, total, error = {}, 0, None
    try:
        for path in sorted(out.rglob("*")):
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                continue
            need(stat.S_ISREG(info.st_mode) and not path.is_symlink() and info.st_nlink == 1,
                 "ordinary single-link artifact required")
            if path == out/"artifact_manifest.json":
                continue
            need(path.resolve().is_relative_to(out), "artifact path")
            total += info.st_size
            need(total <= MAX_ARTIFACT-INVENTORY_RESERVE and len(records) < 8192, "artifact envelope exceeded")
            sha, git, count = hashlib.sha256(), hashlib.sha1(b"blob "+str(info.st_size).encode()+b"\0"), 0
            with path.open("rb") as stream:
                while block := stream.read(1048576):
                    sha.update(block)
                    git.update(block)
                    count += len(block)
            after = path.stat()
            need(count == info.st_size and (info.st_size, info.st_mtime_ns, info.st_ino) ==
                 (after.st_size, after.st_mtime_ns, after.st_ino), "artifact changed while hashed")
            records[path.relative_to(out).as_posix()] = {"bytes": count, "sha256": sha.hexdigest(),
                                                       "git_blob": git.hexdigest()}
        manifest = read_json(out/Path(TRIGGER).name)[0]
        missing = ["source/"+name for name, pin in manifest["files"].items()
                   if records.get("source/"+name) != pin]
        need(not missing and "source/"+WORKFLOW in records, "archived source or hidden workflow missing")
    except Exception as failure:
        error = {"type": type(failure).__name__, "message": str(failure)}
    result = {"schema": "hepta.policy-only-actions.artifact-inventory.v1", "files": records,
        "total_bytes_excluding_manifest": total,
        "source_inventory_status": "complete_on_runner" if error is None else "incomplete", "error": error,
        "actual_uploaded_zip_verified": False, "expected_zip_members": sorted([*records, "artifact_manifest.json"]),
        "final_payload_envelope_bytes": MAX_ARTIFACT, "payload_envelope_is_not_a_filesystem_quota": True,
        "scientific_success_inferred_from_inventory": False,
        "zip_contract": "Reject duplicate/unexpected members; verify exact bytes/SHA256 of every file, and externally anchor this manifest."}
    write(out/"artifact_manifest.json", result)
    return 0 if error is None else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("preflight", "format", "install", "round", "inventory"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--venv", type=Path, required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0 and sys.flags.isolated == 1, "unoptimized isolated launcher required")
    out, venv = args.out.resolve(), args.venv.resolve()
    if args.phase == "inventory":
        return inventory(out)
    need(sys.version_info[:3] == (3, 12, 16), "exact CPython3.12.16 required")
    root = Path.cwd().resolve()
    raw = file_bytes(root, TRIGGER)
    manifest = json.loads(raw)
    if args.phase == "preflight":
        deadline = preflight(root, out, manifest, raw)
        return 0 if time.monotonic() <= deadline else 1
    return command_phase(root, out, venv, manifest, args.phase)


if __name__ == "__main__":
    raise SystemExit(main())
