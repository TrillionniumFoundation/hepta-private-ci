"""Recheck only the failed normal native/compute case with original inputs."""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import re
import sys
import time
import traceback


BASE = Path("research/hcsn/stem_weight_programming_20270101")
HERE = BASE / "native_compute_v1"
OLD = BASE / "point_native_v2/workflow_native_v1"
HELPER_SHA = "9ea8a91aca6685b5662064d0fc74e2dac3dbf24c09d6ddadb15c1faa703760d6"
SOURCE_AUTHORITY = "aa47fc2d14e3ab1cb65c7a52a10714bdcca96c23c617c85f8742d7a5c2104a00"
POINT_AUTHORITY = "1018174b19b2067314ef2da28cab594584bc31669c33a7004b5d0546cf8f945d"


def helper(repo):
    path = repo / OLD / "run_workflow.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != HELPER_SHA:
        raise ValueError("original recording helper bytes differ")
    spec = importlib.util.spec_from_file_location(
        "frozen_native_recording_helpers", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module  # Never call its original nine-case main.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "prepared", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    repo, prepared = args.repo.resolve(strict=True), args.prepared.resolve(strict=True)
    output = args.output.resolve()
    if (
        re.fullmatch(r"[0-9a-f]{40}", args.expected_head) is None
        or any(output == x or output.is_relative_to(x) for x in (repo, prepared))
        or Path(__file__).resolve() != repo / HERE / "run.py"
    ):
        raise ValueError(
            "canonical source checkout, frozen head and separate output required"
        )
    output.mkdir(parents=False, exist_ok=False)
    h = helper(repo)
    started = time.monotonic_ns()
    report = {
        "schema": "hepta.native-workflow.compute-one-shot.v1",
        "status": "failed",
        "errors": [],
        "automatic_retries": 0,
        "old_tests_executed": 0,
        "new_builds": 0,
        "device_calls": 0,
        "gpu_used": False,
        "python": sys.version,
        "platform": platform.platform(),
    }
    legacy, point = prepared / "source", prepared / "point-run"
    runtime = output / "runtime"
    lock = frozen = None
    maps = []

    def repository_record(label):
        record = {
            "head": h.git(repo, "rev-parse", "HEAD").decode().strip(),
            "tree": h.git(repo, "rev-parse", "HEAD^{tree}").decode().strip(),
            "dirty": h.git(
                repo, "status", "--porcelain", "--untracked-files=all"
            ).decode(),
            "source_lock": h.identity(repo / HERE / "SOURCE_LOCK.json"),
        }
        h.write(output / ("REPOSITORY_" + label + ".json"), record)
        if (
            record["head"] != args.expected_head
            or record["dirty"]
            or record["source_lock"] != lock_identity
        ):
            raise ValueError("actual source head, clean tree or manifest changed")
        return record

    try:
        raw = (repo / HERE / "SOURCE_LOCK.json").read_bytes()
        if raw != h.git(
            repo, "show", args.expected_head + ":" + str(HERE / "SOURCE_LOCK.json")
        ):
            raise ValueError("source manifest is not the actual reviewed commit")
        lock, lock_identity = json.loads(raw), h.identity_bytes(raw)
        before = repository_record("BEFORE")
        frozen = h.checked_json(
            repo / OLD / "WORKFLOW_SOURCE_LOCK.json",
            lock["original_workflow_lock_sha256"],
        )
        old = h.checked_json(legacy / "SOURCE_LOCK.json", SOURCE_AUTHORITY)
        admission = h.checked_json(prepared / "ROOT_ADMISSION.json", POINT_AUTHORITY)
        if (
            old["files"] != frozen["legacy_files"]
            or admission["files"] != frozen["point_files"]
            or old["root_admission_sha256"] != POINT_AUTHORITY
            or admission["status"] != "independently_checked_point_qualification_passed"
            or admission["source_sha"] != old["point_source_commit"]
        ):
            raise ValueError("independent original inputs or admission differ")
        protocol = json.loads((repo / HERE / "PROTOCOL.json").read_bytes())
        report["numpy"] = importlib.metadata.version("numpy")
        if (
            list(sys.version_info[:2]) != protocol["runtime_python_major_minor"]
            or report["numpy"] != protocol["numpy_version"]
        ):
            raise ValueError("declared Python or NumPy version differs")
        maps = [
            (repo, lock["repository_files"], "SOURCE", False),
            (legacy, frozen["legacy_files"], "LEGACY", False),
            (point, frozen["point_files"], "POINT", True),
        ]
        legacy_runtime = {
            name.removeprefix("runtime/"): item
            for name, item in old["files"].items()
            if name.startswith("runtime/")
        }
        maps.append((legacy / "runtime", legacy_runtime, "LEGACY_RUNTIME", True))
        for root, expected, name, exact in maps:
            h.snapshot(root, expected, output / (name + "_BEFORE.json"), exact=exact)
        if len(lock["runtime_files"]) != 17 or len(legacy_runtime) != 10:
            raise ValueError("the declared source closure changed")
        for name, expected in lock["runtime_files"].items():
            origin = (
                legacy / "runtime" / name if name in legacy_runtime else repo / name
            )
            data = origin.read_bytes()
            if h.identity_bytes(data) != expected:
                raise ValueError("runtime copy source differs: " + name)
            destination = runtime / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)
        maps.append((runtime, lock["runtime_files"], "RUNTIME", True))
        h.snapshot(
            runtime, lock["runtime_files"], output / "RUNTIME_BEFORE.json", exact=True
        )
        authorities = {
            "legacy_source_lock": h.identity(legacy / "SOURCE_LOCK.json"),
            "root_admission": h.identity(prepared / "ROOT_ADMISSION.json"),
            "original_workflow_lock": h.identity(
                repo / OLD / "WORKFLOW_SOURCE_LOCK.json"
            ),
        }
        h.write(output / "AUTHORITY_BEFORE.json", authorities)
        qualification = output / "qualification"
        qualification.mkdir(exist_ok=False)
        command = [
            sys.executable,
            "-B",
            str(repo / HERE / "qualify.py"),
            "--runtime",
            str(runtime),
            "--legacy",
            str(legacy),
            "--point",
            str(point),
            "--protocol",
            str(repo / HERE / "PROTOCOL.json"),
            "--output",
            str(qualification),
        ]
        process = h.execute(command, qualification)
        report["process"] = process
        if process.get("exit_code") != 0 or process.get("timed_out"):
            raise ValueError("the normal-case process did not complete successfully")
        result = json.loads((qualification / "RESULT.json").read_bytes())
        if (
            result["success"] is not True
            or result["tests"] != 1
            or result["failures"]
            or result["errors"]
            or result["skipped"]
            or result["actual_ffi_returns"] != protocol["expected_actual_ffi_returns"]
        ):
            raise ValueError(
                "actual normal-case result differs from the frozen contract"
            )
        report.update(
            status="passed",
            actual_tests=1,
            source_head=before["head"],
            actual_ffi_returns=result["actual_ffi_returns"],
        )
    except BaseException:
        report["errors"].append(traceback.format_exc())
    finally:
        for root, expected, name, exact in maps:
            try:
                h.snapshot(root, expected, output / (name + "_AFTER.json"), exact=exact)
            except BaseException:
                report["errors"].append(traceback.format_exc())
        if lock is not None:
            try:
                repository_record("AFTER")
                after = {
                    "legacy_source_lock": h.identity(legacy / "SOURCE_LOCK.json"),
                    "root_admission": h.identity(prepared / "ROOT_ADMISSION.json"),
                    "original_workflow_lock": h.identity(
                        repo / OLD / "WORKFLOW_SOURCE_LOCK.json"
                    ),
                }
                h.write(output / "AUTHORITY_AFTER.json", after)
                if "authorities" in locals() and after != authorities:
                    raise ValueError("independent authority changed during execution")
            except BaseException:
                report["errors"].append(traceback.format_exc())
        if report["errors"]:
            report["status"] = "failed"
        report["elapsed_ns"] = time.monotonic_ns() - started
        h.write(output / "RUN_RESULT.json", report)
        inventory = {
            str(path.relative_to(output)): h.identity(path)
            for path in sorted(output.rglob("*"))
            if path.is_file()
        }
        h.write(output / "ARTIFACTS.json", inventory)
        print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
