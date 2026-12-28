"""Standalone Colab bootstrap for one frozen boundary-only qualification."""

import base64
import gzip
import hashlib
import importlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
import time
import traceback
import unittest
import zlib


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def run_payload(encoded, expected_hash):
    started = time.perf_counter()
    sys.dont_write_bytecode = True
    raw = zlib.decompress(base64.b85decode(encoded))
    if digest(raw) != expected_hash:
        raise ValueError("Embedded payload identity mismatch")
    bundle = json.loads(raw)
    if bundle["status"] != "frozen":
        raise ValueError("A draft payload cannot execute science")
    owned = Path.cwd() / ("hcsn_boundary_" + expected_hash[:16])
    owned.mkdir(exist_ok=False)
    source, output = owned / "source", owned / "results"
    receipt_path = Path.cwd() / bundle["receipt_name"]
    archive_path = Path.cwd() / bundle["archive_name"]
    manifest = {name: {key: item[key] for key in ("bytes", "sha256")}
                for name, item in bundle["files"].items()}
    receipt = {"schema": "hcsn.boundary-only.wrapper.v1", "status": "restoring",
               "payload_sha256": expected_hash, "source_commit": bundle["source_commit"],
               "source_files": manifest, "provider": "colab", "accelerator": "cpu",
               "provider_wall_limit_seconds": bundle["provider_wall_limit_seconds"],
               "phase_seconds": {}, "scientific_execution_started": False,
               "automatic_retries": 0, "failure": None, "archive_failure": None}
    exit_code = 2
    try:
        tick = time.perf_counter()
        for name, item in bundle["files"].items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
                raise ValueError("Invalid source path")
            content = item["content"].encode()
            if len(content) != item["bytes"] or digest(content) != item["sha256"]:
                raise ValueError("Embedded source differs: " + name)
            path = source.joinpath(*relative.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        write_json(owned / "source_manifest.json", {
            "schema": "hcsn.boundary-only.source-manifest.v1", "source_commit": bundle["source_commit"],
            "files": manifest, "payload_sha256": expected_hash})
        receipt["phase_seconds"]["source_restoration"] = time.perf_counter() - tick
        for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[variable] = "1"
        entry_dir = source / "research/hcsn_boundary_only_20261219"
        sys.path.insert(0, str(entry_dir))
        tick = time.perf_counter()
        entry = importlib.import_module("run_experiment")
        receipt["phase_seconds"]["scientific_import"] = time.perf_counter() - tick
        if entry.PROTOCOL["qualification_seeds"] != bundle["qualification_seeds"]:
            raise ValueError("Qualification seed identity mismatch")
        tick = time.perf_counter()
        stream = io.StringIO()
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name)
                                   for name in ("test_boundary_only", "test_direct_identification"))
        test_result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        (owned / "unit_tests.log").write_text(stream.getvalue())
        receipt["unit_tests"] = {"run": test_result.testsRun, "errors": len(test_result.errors),
                                 "failures": len(test_result.failures), "successful": test_result.wasSuccessful()}
        receipt["phase_seconds"]["unit_tests"] = time.perf_counter() - tick
        if not test_result.wasSuccessful():
            raise ValueError("Frozen regression tests did not pass; qualification was not started")
        receipt["scientific_execution_started"] = True
        receipt["status"] = "running"
        write_json(receipt_path, receipt)
        tick = time.perf_counter()
        try:
            result = entry.run(output, bundle["qualification_seeds"], "qualification")
        finally:
            receipt["phase_seconds"]["qualification"] = time.perf_counter() - tick
        passed = result["all_passed"] is True
        receipt["qualification_summary"] = result
        receipt["status"] = "complete" if passed else "scientific-gate-failed"
        exit_code = 0 if passed else 1
    except Exception as error:
        receipt["status"] = "failed"
        receipt["failure"] = {"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()}
    finally:
        receipt["source_identity_after"] = all(
            (source / name).is_file() and digest((source / name).read_bytes()) == item["sha256"]
            for name, item in manifest.items())
        if not receipt["source_identity_after"]:
            receipt["status"], exit_code = "source-identity-failed", 2
        receipt["elapsed_before_packaging_seconds"] = time.perf_counter() - started
        write_json(owned / "wrapper_before_packaging.json", receipt)
        tick = time.perf_counter()
        try:
            paths = [path for path in sorted(owned.rglob("*")) if path.is_file()]
            if any(path.is_symlink() for path in owned.rglob("*")):
                raise ValueError("Unexpected symlink in outputs")
            records = [{"path": path.relative_to(owned).as_posix(), "bytes": path.stat().st_size,
                        "sha256": digest(path.read_bytes())} for path in paths]
            archive_manifest = {"schema": "hcsn.boundary-only.archive.v1", "source_commit": bundle["source_commit"],
                                "wrapper_status": receipt["status"], "files": records}
            manifest_bytes = (json.dumps(archive_manifest, indent=2) + "\n").encode()
            with archive_path.open("xb") as raw_archive:
                with gzip.GzipFile(fileobj=raw_archive, mode="wb", filename="", mtime=0) as compressed:
                    with tarfile.open(fileobj=compressed, mode="w") as archive:
                        member = tarfile.TarInfo("artifact_manifest.json")
                        member.size, member.mode, member.mtime = len(manifest_bytes), 0o600, 0
                        archive.addfile(member, io.BytesIO(manifest_bytes))
                        for path in paths:
                            member = tarfile.TarInfo(path.relative_to(owned).as_posix())
                            content = path.read_bytes()
                            member.size, member.mode, member.mtime = len(content), 0o600, 0
                            archive.addfile(member, io.BytesIO(content))
            archive_bytes = archive_path.read_bytes()
            receipt["archive"] = {"file": archive_path.name, "bytes": len(archive_bytes),
                                  "sha256": digest(archive_bytes), "files": records}
            if len(archive_bytes) > bundle["archive_budget_bytes"]:
                receipt["status"], exit_code = "archive-budget-exceeded", 2
        except Exception as error:
            receipt["archive_failure"] = {"type": type(error).__name__, "message": str(error)}
            receipt["status"], exit_code = "archive-failed", 2
        receipt["phase_seconds"]["packaging"] = time.perf_counter() - tick
        receipt["wrapper_total_seconds"] = time.perf_counter() - started
        receipt["provider_lifecycle_scope"] = "Allocation, binding, collection and release are independently retained by the official controller."
        write_json(receipt_path, receipt)
        print(json.dumps({key: receipt[key] for key in
                          ("status", "scientific_execution_started", "source_identity_after", "wrapper_total_seconds")}))
    return exit_code
