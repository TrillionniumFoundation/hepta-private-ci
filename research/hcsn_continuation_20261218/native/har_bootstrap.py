"""Standard-library bootstrap copied into a frozen standalone HAR payload.

Importing this file performs no model execution, network access, or allocation.
"""

import argparse
import base64
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
import time
import traceback
import zlib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()


def relative_path(name):
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("Invalid packaged relative path")
    if PurePosixPath(name).is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError("Packaged paths must stay within the task-owned tree")
    return Path(*PurePosixPath(name).parts)


def save_json(path, value):
    data = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    temporary = path.with_name(path.name + ".partial")
    temporary.write_bytes(data)
    temporary.replace(path)


def import_entry(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    specification.loader.exec_module(module)
    return module


def restore(bundle, root):
    root.mkdir(parents=True, exist_ok=False)
    for name, item in bundle["files"].items():
        content = item["content"].encode("utf-8")
        if len(content) != item["bytes"] or digest(content) != item["sha256"]:
            raise ValueError("Packaged source identity mismatch: " + name)
        destination = root / relative_path(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    for name, item in bundle["files"].items():
        if file_digest(root / relative_path(name)) != item["sha256"]:
            raise ValueError("Restored source identity mismatch: " + name)


def dataset_prepare(bundle, source, owned, receipt, started):
    frozen = json.loads((source / "dataset/dataset_manifest.json").read_text())
    tick = time.perf_counter()
    preparation = import_entry(source / "dataset/prepare_uci_har.py", "hcsn_har_dataset_preparation")
    receipt["phases_seconds"]["dataset_module_import"] = time.perf_counter() - tick
    tick = time.perf_counter()
    actual = preparation.prepare(argparse.Namespace(
        cache_dir=owned / "source_cache", output_dir=owned / "prepared_dataset",
        expected_outer_sha256=frozen["source"]["outer_archive"]["sha256"],
    ))
    receipt["phases_seconds"]["official_download_parse_and_package"] = time.perf_counter() - tick
    tick = time.perf_counter()
    for field in ["outer_archive", "inner_archive", "used_members"]:
        if actual["source"][field] != frozen["source"][field]:
            raise ValueError("Downloaded source differs from frozen dataset identity: " + field)
    if actual["arrays"] != frozen["arrays"] or actual["splits"] != frozen["splits"]:
        raise ValueError("Prepared arrays differ from the frozen public dataset")
    package = owned / "prepared_dataset" / actual["package"]["file"]
    if actual["package"] != frozen["package"] or file_digest(package) != frozen["package"]["sha256"]:
        raise ValueError("Prepared package differs from the frozen package identity")
    receipt["phases_seconds"]["prepared_dataset_identity_check"] = time.perf_counter() - tick
    receipt["prepared_dataset_manifest_sha256"] = file_digest(owned / "prepared_dataset/dataset_manifest.json")
    receipt["package_sha256"] = file_digest(package)
    if time.perf_counter() - started >= bundle["science_budget_seconds"]:
        raise TimeoutError("The shared science budget was exhausted during preparation")
    return package


def archive_outputs(destination, output, owned, source_manifest, status):
    """Preserve all available task outputs, never source archives or the dataset NPZ."""
    selected = []
    if output.exists():
        for path in sorted(output.rglob("*")):
            if path.is_symlink():
                raise ValueError("Unexpected symlink in task output")
            if path.is_file():
                selected.append(("results/" + path.relative_to(output).as_posix(), path))
    for name in ["preparation_receipt.json", "prepared_dataset/dataset_manifest.json"]:
        path = owned / name
        if path.is_file():
            selected.append(("preparation/" + Path(name).name, path))
    manifest = {"schema": "hcsn.har.output-archive.v1", "wrapper_status": status,
                "source_files": source_manifest, "files": [
                    {"path": name, "bytes": path.stat().st_size, "sha256": file_digest(path)}
                    for name, path in selected
                ]}
    encoded = (json.dumps(manifest, indent=2) + "\n").encode()
    temporary = destination.with_name(destination.name + ".partial")
    with temporary.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                member = tarfile.TarInfo("artifact_manifest.json")
                member.size, member.mode, member.mtime = len(encoded), 0o600, 0
                archive.addfile(member, io.BytesIO(encoded))
                for name, path in selected:
                    member = tarfile.TarInfo(name)
                    member.size, member.mode, member.mtime = path.stat().st_size, 0o600, 0
                    with path.open("rb") as content:
                        archive.addfile(member, content)
    temporary.replace(destination)
    return manifest


def run_payload(encoded, expected_payload_sha256):
    started = time.perf_counter()
    sys.dont_write_bytecode = True
    work = Path.cwd().resolve()
    receipt_path = work / "har_wrapper_receipt.json"
    receipt = {"schema": "hcsn.har.wrapper-receipt.v1", "status": "restoring",
               "payload_sha256": expected_payload_sha256, "phases_seconds": {},
               "outer_file_observation": {"status": "unavailable", "reason": "__file__ absent or not a regular file"},
               "source_identity_binding": "Official controller frozen-source SHA256 and the embedded payload SHA256; optional outer-file metadata is observational",
               "provider": "colab", "automatic_retries": 0, "scientific_execution_started": False,
               "failure": None, "archive_failure": None}
    outer_file = globals().get("__file__")
    if isinstance(outer_file, str):
        try:
            candidate = Path(outer_file)
            if candidate.is_file():
                receipt["outer_file_observation"] = {
                    "status": "observed-regular-file", "bytes": candidate.stat().st_size,
                    "sha256": file_digest(candidate),
                }
        except OSError as error:
            receipt["outer_file_observation"] = {"status": "unavailable", "reason": type(error).__name__}
    bundle = json.loads(zlib.decompress(base64.b85decode(encoded)))
    canonical = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    if digest(canonical) != expected_payload_sha256:
        raise ValueError("Embedded HAR payload identity mismatch")
    archive_path = work / relative_path(bundle["archive_name"])
    owned = work / ("har_payload_" + expected_payload_sha256[:16])
    source, output = owned / "source", owned / "results"
    source_manifest = {name: {key: item[key] for key in ["bytes", "sha256"]}
                       for name, item in bundle["files"].items()}
    receipt.update({"mode": bundle["mode"], "seed": bundle.get("seed"),
                    "science_budget_seconds": bundle["science_budget_seconds"],
                    "budget_enforcement_scope": bundle["budget_enforcement_scope"],
                    "source_files": source_manifest, "artifacts": bundle["artifacts"]})
    exit_code = 2
    try:
        tick = time.perf_counter()
        restore(bundle, source)
        receipt["phases_seconds"]["restore_and_hash_sources"] = time.perf_counter() - tick
        protocol_path = source / relative_path(bundle["protocol"])
        if json.loads(protocol_path.read_text())["status"] != "frozen":
            raise ValueError("The packaged protocol is not frozen")
        os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
        for variable in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
            os.environ[variable] = "1"
        sys.path.insert(0, str(source))
        tick = time.perf_counter()
        filename = "qualification.py" if bundle["mode"] == "qualification" else "runner.py"
        entry = import_entry(source / filename, "hcsn_har_scientific_entry")
        receipt["phases_seconds"]["scientific_module_import"] = time.perf_counter() - tick
        package = None
        if bundle["mode"] == "seed":
            package = dataset_prepare(bundle, source, owned, receipt, started)
        preparation = {"elapsed_seconds": time.perf_counter() - started,
                       "package_sha256": receipt.get("package_sha256"),
                       "phases_seconds": dict(receipt["phases_seconds"]),
                       "wrapper_payload_sha256": expected_payload_sha256}
        save_json(owned / "preparation_receipt.json", preparation)
        receipt["preparation_elapsed_seconds"] = preparation["elapsed_seconds"]
        if preparation["elapsed_seconds"] >= bundle["science_budget_seconds"]:
            raise TimeoutError("The shared science budget was exhausted before the scientific entry")
        receipt["scientific_execution_started"] = True
        receipt["status"] = "running"
        save_json(receipt_path, receipt)
        tick = time.perf_counter()
        try:
            if bundle["mode"] == "qualification":
                result = entry.run(protocol_path, output)
                passed = result.get("passed") is True and result.get("complete") is True
            else:
                result = entry.run(argparse.Namespace(
                    protocol=protocol_path,
                    qualification=source / "prior_qualification/summary.json",
                    dataset=package, seed=bundle["seed"], output=output, provider="colab",
                    preparation_receipt=owned / "preparation_receipt.json",
                ))
                passed = result.get("status") == "complete" and result.get("frozen_identity_after") is True
            receipt["scientific_status"] = result.get("status", "passed" if passed else "failed")
            receipt["status"] = "complete" if passed else "scientific-incomplete-or-failed"
            exit_code = 0 if passed else 2
        finally:
            receipt["phases_seconds"]["scientific_entry"] = time.perf_counter() - tick
    except Exception as error:
        receipt["status"] = "failed"
        receipt["failure"] = {"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()}
    finally:
        receipt["source_identity_after"] = source.exists() and all(
            (source / relative_path(name)).is_file()
            and file_digest(source / relative_path(name)) == item["sha256"]
            for name, item in source_manifest.items()
        )
        tick = time.perf_counter()
        try:
            manifest = archive_outputs(archive_path, output, owned, source_manifest, receipt["status"])
            receipt["archive"] = {"file": archive_path.name, "bytes": archive_path.stat().st_size,
                                  "sha256": file_digest(archive_path), "files": manifest["files"]}
            receipt["archive_within_budget"] = archive_path.stat().st_size <= bundle["archive_budget_bytes"]
            if not receipt["archive_within_budget"]:
                receipt["status"], exit_code = "artifact-budget-exceeded", 2
        except Exception as error:
            receipt["archive_failure"] = {"type": type(error).__name__, "message": str(error)}
            receipt["status"], exit_code = "archive-failed", 2
        receipt["phases_seconds"]["archive_packaging"] = time.perf_counter() - tick
        receipt["wrapper_total_seconds"] = time.perf_counter() - started
        receipt["provider_total_scope"] = "Provider allocation, bind, execute, collect, and release elapsed is retained separately by the official lifecycle collector"
        if not receipt["source_identity_after"]:
            receipt["status"], exit_code = "source-identity-failed", 2
        receipt["exit_code"] = exit_code
        save_json(receipt_path, receipt)
        print(json.dumps({"wrapper_status": receipt["status"], "wrapper_total_seconds": receipt["wrapper_total_seconds"],
                          "archive": receipt.get("archive", {}).get("file"), "exit_code": exit_code}), flush=True)
    return exit_code
