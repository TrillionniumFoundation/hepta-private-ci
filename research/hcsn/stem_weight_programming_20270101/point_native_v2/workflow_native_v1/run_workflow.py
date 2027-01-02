"""Run one frozen native Workflow qualification using original admitted images."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


BASE = Path("research/hcsn/stem_weight_programming_20270101")
HERE = BASE / "point_native_v2/workflow_native_v1"
OWNER = Path("tools/hcsn/program_cell_20261231/object_tasks/workflow_owner.py")
OLD_LOCK = "aa47fc2d14e3ab1cb65c7a52a10714bdcca96c23c617c85f8742d7a5c2104a00"
ROOT_ADMISSION = "1018174b19b2067314ef2da28cab594584bc31669c33a7004b5d0546cf8f945d"


def identity_bytes(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(path):
    return identity_bytes(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def checked_json(path, expected_sha):
    raw = path.read_bytes()
    if identity_bytes(raw)["sha256"] != expected_sha:
        raise ValueError("independent input identity differs: " + str(path))
    return json.loads(raw)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def repository_snapshot(repo, head, manifest_sha, output):
    actual = {"head": git(repo, "rev-parse", "HEAD").decode().strip(),
              "tree": git(repo, "rev-parse", "HEAD^{tree}").decode().strip(),
              "dirty": git(repo, "status", "--porcelain", "--untracked-files=all").decode(),
              "manifest": identity(repo / HERE / "WORKFLOW_SOURCE_LOCK.json"),
              "manifest_blob": git(repo, "rev-parse", "HEAD:"+str(HERE / "WORKFLOW_SOURCE_LOCK.json")).decode().strip()}
    write(output, actual)
    if actual["head"] != head or actual["dirty"] or actual["manifest"]["sha256"] != manifest_sha:
        raise ValueError("reviewed source head, clean state or manifest changed")
    return actual


def snapshot(root, expected, output, *, exact=False):
    result = {"files": {}, "errors": []}
    for name, expected_identity in expected.items():
        try:
            path = root / name
            if not path.is_relative_to(root) or path.resolve(strict=True) != path:
                raise ValueError("noncanonical frozen input")
            result["files"][name] = identity(path)
            if result["files"][name] != expected_identity:
                result["errors"].append({"path": name, "error": "changed", "expected": expected_identity})
        except Exception as exc:
            result["errors"].append({"path": name, "error": repr(exc)})
    if exact:
        actual = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
        result["actual_files"] = actual
        if actual != sorted(expected):
            result["errors"].append({"error": "missing or additional runtime files"})
    write(output, result)
    if result["errors"]:
        raise ValueError("input snapshot failed: " + str(output))
    return result


def execute(argv, output):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    record = {"argv": argv, "cwd": str(output), "timeout_seconds": 60,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "python_environment": {k: env.get(k) for k in
                                     ("PYTHONPATH", "PYTHONHOME", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE")}}
    started, child = time.monotonic_ns(), None
    try:
        with (output / "qualification.stdout").open("xb") as stdout, (output / "qualification.stderr").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=output, env=env, stdout=stdout, stderr=stderr)
            record["pid"] = child.pid
            try:
                record.update(exit_code=child.wait(timeout=60), timed_out=False, status="completed")
            except subprocess.TimeoutExpired:
                child.kill()
                record.update(exit_code=child.wait(), timed_out=True, status="timed_out")
    except Exception:
        record.update(status="launch_or_wait_failed", error=traceback.format_exc())
        if child is not None and child.poll() is None:
            child.kill()
            record["exit_code"] = child.wait()
        raise
    finally:
        record["elapsed_ns"] = time.monotonic_ns()-started
        write(output / "PROCESS.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "prepared", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    repo, prepared = args.repo.resolve(strict=True), args.prepared.resolve(strict=True)
    output = args.output.resolve()
    if any(output == root or output.is_relative_to(root) for root in (repo, prepared)):
        raise ValueError("fresh output must be outside frozen inputs")
    output.mkdir(parents=False, exist_ok=False)
    started = time.monotonic_ns()
    source, point, runtime = prepared / "source", prepared / "point-run", output / "runtime"
    admission_path = prepared / "ROOT_ADMISSION.json"
    manifest_path = repo / HERE / "WORKFLOW_SOURCE_LOCK.json"
    report = {"schema": "hepta.native-workflow.one-shot.v1", "status": "failed", "errors": [],
              "automatic_retries": 0, "device_calls": 0, "new_compilations": 0,
              "gpu_used": False, "python": sys.version, "platform": platform.platform()}
    lock, manifest_sha = None, None
    try:
        raw = manifest_path.read_bytes()
        if raw != git(repo, "show", args.expected_head+":"+str(HERE / "WORKFLOW_SOURCE_LOCK.json")):
            raise ValueError("workflow manifest differs from the reviewed commit")
        manifest_sha = identity_bytes(raw)["sha256"]
        lock = json.loads(raw)
        if Path(__file__).resolve() != repo / HERE / "run_workflow.py":
            raise ValueError("runner is outside the actual source checkout")
        repository_snapshot(repo, args.expected_head, manifest_sha, output / "REPOSITORY_BEFORE.json")
        if lock["legacy_source_lock_sha256"] != OLD_LOCK or lock["root_admission_sha256"] != ROOT_ADMISSION:
            raise ValueError("original independent authorities changed")
        old = checked_json(source / "SOURCE_LOCK.json", OLD_LOCK)
        admission = checked_json(admission_path, ROOT_ADMISSION)
        if (old["files"] != lock["legacy_files"] or admission["files"] != lock["point_files"]
                or old["root_admission_sha256"] != ROOT_ADMISSION
                or admission["status"] != "independently_checked_point_qualification_passed"
                or admission["source_sha"] != old["point_source_commit"]):
            raise ValueError("legacy source or point admission differs")
        report["numpy"] = importlib.metadata.version("numpy")
        if report["numpy"] != lock["numpy_version"]:
            raise ValueError("NumPy distribution differs")
        snapshot(repo, lock["repository_files"], output / "NEW_SOURCE_BEFORE.json")
        snapshot(source, lock["legacy_files"], output / "LEGACY_INPUTS_BEFORE.json")
        snapshot(point, lock["point_files"], output / "POINT_BEFORE.json")
        legacy_runtime = {name.removeprefix("runtime/"): item for name, item in old["files"].items()
                          if name.startswith("runtime/")}
        snapshot(source / "runtime", legacy_runtime, output / "LEGACY_RUNTIME_BEFORE.json", exact=True)
        write(output / "AUTHORITY_BEFORE.json",
              {"legacy_source_lock": identity(source / "SOURCE_LOCK.json"),
               "root_admission": identity(admission_path), "workflow_manifest": identity(manifest_path)})
        passed = json.loads((repo / lock["prior_session_result_path"]).read_bytes())
        if (passed["success"] is not True or passed["tests"] != 11
                or passed["failures"] or passed["errors"] or passed["skipped"]):
            raise ValueError("the frozen prior Session result is not passed")
        for name, expected in lock["runtime_files"].items():
            origin = repo / OWNER if name == str(OWNER) else source / "runtime" / name
            data = origin.read_bytes()
            if identity_bytes(data) != expected:
                raise ValueError("runtime copy source changed: " + name)
            destination = runtime / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)
        snapshot(runtime, lock["runtime_files"], output / "RUNTIME_BEFORE.json", exact=True)
        argv = [sys.executable, "-B", str(repo / HERE / "qualify_workflow.py"),
                "--runtime", str(runtime), "--point", str(point / "build"),
                "--admission", str(point / "ADMISSION.json"),
                "--integer-parent", str(source / "integer/object_0"),
                "--integer-child", str(source / "integer/object_1"),
                "--parent", str(source / "inputs/strict_parent.json"),
                "--child", str(source / "inputs/recovery_child.json"),
                "--protocol", str(repo / HERE / "QUALIFICATION_PROTOCOL.json"),
                "--output", str(output / "qualification")]
        process = execute(argv, output)
        result = json.loads((output / "qualification/RESULT.json").read_bytes())
        report["qualification"] = result
        if (process["timed_out"] or process["exit_code"] != 0 or not result["success"]
                or result["tests"] != lock["expected_tests"] or result["counts"] != lock["expected_counts"]
                or result["failures"] or result["errors"] or result["skipped"]):
            raise ValueError("first native Workflow qualification did not pass")
        report["status"] = "passed"
    except Exception:
        report["errors"].append(traceback.format_exc())
    finally:
        checks = (
            ("REPOSITORY", lambda p: repository_snapshot(repo, args.expected_head, manifest_sha, p)),
            ("NEW_SOURCE", lambda p: snapshot(repo, lock["repository_files"], p)),
            ("LEGACY_INPUTS", lambda p: snapshot(source, lock["legacy_files"], p)),
            ("POINT", lambda p: snapshot(point, lock["point_files"], p)),
            ("LEGACY_RUNTIME", lambda p: snapshot(source / "runtime",
                {n.removeprefix("runtime/"): v for n, v in lock["legacy_files"].items()
                 if n.startswith("runtime/")}, p, exact=True)),
            ("RUNTIME", lambda p: snapshot(runtime, lock["runtime_files"], p, exact=True)),
            ("AUTHORITY", lambda p: {"legacy_source_lock": identity(source / "SOURCE_LOCK.json"),
                "root_admission": identity(admission_path), "workflow_manifest": identity(manifest_path)}),
        )
        for label, check in checks:
            after = output / (label+"_AFTER.json")
            try:
                value = check(after)
                write(after, value)
                before = output / (label+"_BEFORE.json")
                if not before.exists() or json.loads(before.read_bytes()) != value:
                    raise ValueError("before/after changed: "+label)
            except Exception:
                error = traceback.format_exc()
                if not after.exists():
                    write(after, {"error": error})
                report["status"] = "failed"
                report["errors"].append(error)
        result_path = output / "qualification/RESULT.json"
        if result_path.exists():
            report["qualification_result"] = identity(result_path)
            try:
                report["qualification"] = json.loads(result_path.read_bytes())
            except Exception:
                report["status"] = "failed"
                report["errors"].append(traceback.format_exc())
        report.update(elapsed_ns=time.monotonic_ns()-started, source_head=args.expected_head,
                      workflow_manifest_sha256=manifest_sha, legacy_source_lock_sha256=OLD_LOCK,
                      root_admission_sha256=ROOT_ADMISSION)
        write(output / "RUN_RESULT.json", report)
        files = {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
        write(output / "ARTIFACTS.json", {"files": files, "excludes": ["ARTIFACTS.json"]})
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
