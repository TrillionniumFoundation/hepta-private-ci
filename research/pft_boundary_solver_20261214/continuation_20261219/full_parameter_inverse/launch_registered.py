"""Verify the registered source bundle before starting the ML interpreter."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SOURCE_NAMES = ("launch_registered.py", "run_full_parameter.py", "inverse_math.py",
    "parameter_identity.py", "full_parameter_probe.py", "PROTOCOL.json",
    "../calibration_forward/calibration_forward.py", "../calibration_forward/PROTOCOL.json",
    "../calibration_forward/SOURCE_FREEZE.json", "../calibration_forward/original_worker/natural_protocol.py",
    "../calibration_forward/original_worker/natural_runtime.py")


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file(), "absolute regular file required")
    require(not any(item.is_symlink() for item in (path, *path.parents)), "symlink path component is not allowed")
    return path.resolve()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def verify_bundle(root, expected_manifest_sha):
    manifest_path = regular(Path(root) / "SOURCE_FREEZE.json")
    require(sha(manifest_path) == expected_manifest_sha, "source manifest SHA mismatch")
    manifest = json.loads(manifest_path.read_text())
    require(manifest["schema"] == "pft.full-parameter-inverse.source-freeze.v1", "source manifest schema mismatch")
    require(set(manifest["files"]) == set(SOURCE_NAMES), "source manifest file set mismatch")
    files, source_directories = {}, set()
    for name in SOURCE_NAMES:
        path = regular(Path(root) / name)
        actual = sha(path)
        require(actual == manifest["files"][name], "source SHA mismatch: " + name)
        files[name] = {"path": str(path), "sha256": actual, "file_bytes": path.stat().st_size}
        source_directories.add(path.parent)
    for directory in source_directories:
        require(not (directory / "__pycache__").exists() and not list(directory.glob("*.pyc")), "fresh bytecode-free bundle required")
    return {"schema": "pft.full-parameter-inverse.source-admission.v1",
            "manifest_sha256": expected_manifest_sha, "manifest_path": str(manifest_path),
            "files": files, "verification_before_ml_interpreter_start": True,
            "bytecode_free_source_directories": sorted(str(path) for path in source_directories)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "config", "inputs", "source-manifest-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    wall = time.perf_counter()
    receipt = verify_bundle(HERE, args.source_manifest_sha256)
    output = Path(args.out)
    require(output.is_absolute(), "absolute new output directory required")
    output.mkdir(parents=True, exist_ok=False)
    receipt_path = output / "SOURCE_ADMISSION.json"
    write_json(receipt_path, receipt)
    environment = os.environ.copy()
    environment.update(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4",
                       HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
    environment.pop("PYTHONPATH", None)
    command = [sys.executable, "-B", str(HERE / "run_full_parameter.py")]
    for name in ("model", "config", "inputs", "source_manifest_sha256", "out"):
        command.extend(["--" + name.replace("_", "-"), getattr(args, name)])
    command.extend(["--admission-receipt-sha256", sha(receipt_path)])
    try:
        completed = subprocess.run(command, env=environment, check=False)
        write_json(output / "LAUNCH_RESULT.json", {"child_returncode": completed.returncode,
            "source_manifest_sha256": args.source_manifest_sha256,
            "source_admission_sha256": sha(receipt_path), "wall_seconds": time.perf_counter() - wall,
            "scope": "source preflight plus child process, including child result serialization"})
        raise SystemExit(completed.returncode)
    except OSError as error:
        write_json(output / "LAUNCH_FAILED.json", {"complete": False, "error_type": type(error).__name__,
            "error": str(error), "wall_seconds": time.perf_counter() - wall})
        raise


if __name__ == "__main__":
    main()
