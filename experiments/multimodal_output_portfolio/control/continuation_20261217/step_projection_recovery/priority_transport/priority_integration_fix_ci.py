"""One repaired integration gate; preserve original failure and unchanged limits."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time
import traceback
import types

PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/step_projection_recovery/priority_transport"
TRIGGER = PREFIX + "/RUN_PRIORITY_INTEGRATION_FIX_20261217.json"
WORKFLOW = ".github/workflows/ndu-priority-integration-fix.yml"
MAX_SOURCE, MAX_SOURCES, MAX_ARTIFACT = 262144, 2097152, 8388608


def need(value, message):
    if not value:
        raise RuntimeError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")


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
    record = {"status": "running", "files": {}, "python": sys.version,
              "scientific_executions": 0, "model_calls": 0}
    try:
        (out/Path(TRIGGER).name).write_bytes(raw)
        need(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "automatic or manual re-execution is not admitted")
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        tracked = subprocess.check_output(["git", "rev-parse", "HEAD:"+TRIGGER], text=True).strip()
        need(commit == os.environ["GITHUB_SHA"] and tracked == identity(raw)["git_blob"],
             "event commit or trigger identity mismatch")
        subprocess.run(["git", "merge-base", "--is-ancestor", manifest["format_base"], commit], check=True)
        need(manifest["scope"] == "repair_fixture_namespace_I1_I5_only"
             and manifest["scientific_executions"] == 0
             and len(manifest["files"]) == manifest["source_count"] == 15, "scope or source count")
        write(out/"execution_identity.json", {"commit": commit, "run_id": os.environ["GITHUB_RUN_ID"],
              "attempt": os.environ["GITHUB_RUN_ATTEMPT"], "manifest": identity(raw),
              "repair_parent_commit": manifest["repair_parent_commit"],
              "old_T1_T8_scope20_or_science_reexecuted": False})
        for name, body in sources(root, manifest).items():
            target = out/"source"/name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(body)
            record["files"][name] = identity(body)
            if name.endswith(".py"):
                compile(body, name, "exec")
        record["status"] = "passed"
    except Exception as error:
        record.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        write(out/"source_preflight.json", record)


def command_phase(root, out, manifest, phase):
    started = time.monotonic()
    budget = {"format": 90.0, "integration": 30.0}[phase]
    deadline = started+budget
    record = {"phase": phase, "passed": False, "commands": [], "wall_budget_seconds": budget,
              "python": sys.version, "scientific_executions": 0, "automatic_retries": 0}
    try:
        need(json.loads((out/"source_preflight.json").read_bytes())["status"] == "passed",
             "source preflight did not pass")
        snapshot = (out/"source").resolve()
        before = sources(snapshot, manifest)
        sources(root, manifest)
        module = types.ModuleType("_frozen_priority_phase")
        phase_path = PREFIX+"/priority_phase.py"
        exec(compile(before[phase_path], str(snapshot/phase_path), "exec"), module.__dict__)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        record["affinity"] = sorted(os.sched_getaffinity(0))
        environment = os.environ.copy()
        def run(label, argv):
            result = module.run_phase(argv, environment=environment,
                logs={stream: out/(label+"."+stream) for stream in ("stdout", "stderr")},
                deadline=deadline, cap=262144)
            record["commands"].append(result)
            need(result["complete"], label+" failed; original logs retained")
        if phase == "format":
            os.chdir(root/"codex-rs")
            run("format_version", ["just", "--version"])
            need((out/"format_version.stdout").read_text().strip() == "just 1.51.0", "just version")
            run("format", ["just", "fmt", "--base", manifest["format_base"]])
            run("format_diff", ["git", "diff", "--exit-code"])
        else:
            destination = out/"integration_gate"
            run("integration_launcher", [sys.executable, "-I", "-B",
                str(snapshot/PREFIX/"run_priority_integration_bounded.py"),
                "--source-root", str(snapshot/PREFIX), "--out", str(destination)])
            gate_receipt = (destination/"receipt.json").read_bytes()
            original = json.loads(gate_receipt)
            need(original["passed"] is True, "repaired bounded integration gate failed")
            record["bounded_gate_receipt"] = identity(gate_receipt)
            record["original_gate_budget_changed"] = False
        need(sources(snapshot, manifest) == before and sources(root, manifest) == before,
             "source changed during phase")
        record["passed"] = True
    except Exception as error:
        record.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        os.chdir(root)
        record["elapsed_wall_seconds"] = time.monotonic()-started
        record["passed"] = record["passed"] and record["elapsed_wall_seconds"] <= budget
        receipt = out/(phase+"_launcher_receipt.json")
        write(receipt, record)
        elapsed_after_receipt = time.monotonic()-started
        if elapsed_after_receipt > budget:
            record.update(passed=False, elapsed_wall_seconds=elapsed_after_receipt,
                          deadline_observation="after receipt publication; failure-only rewrite")
            write(receipt, record)
    print(json.dumps({"phase": phase, "passed": record["passed"]}))
    return 0 if record["passed"] else 1


def inventory(out):
    out.mkdir(exist_ok=True)
    write(out/"workflow_steps.json", json.loads(os.environ.get("NDU_STEP_OUTCOMES", "{}")))
    records, total, error = {}, 0, None
    try:
        for path in sorted(out.rglob("*")):
            if not path.is_file() or path == out/"artifact_manifest.json":
                continue
            need(not path.is_symlink() and path.resolve().is_relative_to(out), "artifact path")
            total += path.stat().st_size
            need(total <= MAX_ARTIFACT-2097152, "final artifact byte envelope exceeded")
            records[path.relative_to(out).as_posix()] = identity(path.read_bytes())
        manifest = json.loads((out/Path(TRIGGER).name).read_bytes())
        missing = ["source/"+name for name, pin in manifest["files"].items()
                   if records.get("source/"+name) != pin]
        need(not missing, "incomplete or changed archived source members: "+repr(missing))
        need("source/"+WORKFLOW in records, "hidden workflow missing")
    except Exception as failure:
        error = {"type": type(failure).__name__, "message": str(failure)}
    record = {"schema": "hepta.priority-integration-fix.artifact-inventory.v1",
              "files": records, "total_bytes_excluding_manifest": total,
              "source_inventory_status": "complete_on_runner" if error is None else "incomplete",
              "error": error, "actual_uploaded_zip_verified": False,
              "expected_zip_members": sorted([*records, "artifact_manifest.json"]),
              "final_payload_envelope_bytes": MAX_ARTIFACT,
              "payload_envelope_is_not_a_filesystem_quota": True,
              "zip_contract": "Reject duplicate or unexpected file members; compare exact bytes/SHA-256 for every files entry, then hash this manifest separately."}
    raw = (json.dumps(record, indent=2, allow_nan=False)+"\n").encode()
    need(len(raw) <= 2097152, "inventory reserve exceeded")
    (out/"artifact_manifest.json").write_bytes(raw)
    displayed = 0
    for name in ("integration_launcher_receipt.json", "integration_gate/receipt.json",
                 "integration_gate/verification.json", "integration_gate/stderr.txt"):
        path = out/name
        entry = {"path": name, "available": path.is_file()}
        if entry["available"]:
            data = path.read_bytes()
            entry.update(identity=identity(data), truncated=len(data) > 65536,
                         text=data[:65536].decode("utf-8", errors="replace"))
        line = "REPAIRED_INTEGRATION_EVIDENCE "+json.dumps(entry, ensure_ascii=True)
        displayed += len(line.encode())+1
        need(displayed <= 262144, "diagnostic output cap")
        print(line, flush=True)
    return 0 if error is None else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("preflight", "format", "integration", "inventory"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0 and sys.flags.isolated == 1, "unoptimized isolated launcher required")
    out = args.out.resolve()
    if args.phase == "inventory":
        return inventory(out)
    need(sys.version_info[:3] == (3, 12, 16), "exact CPython 3.12.16 required")
    root = Path.cwd().resolve()
    raw = file_bytes(root, TRIGGER)
    manifest = json.loads(raw)
    if args.phase == "preflight":
        preflight(root, out, manifest, raw)
        return 0
    return command_phase(root, out, manifest, args.phase)


if __name__ == "__main__":
    raise SystemExit(main())
