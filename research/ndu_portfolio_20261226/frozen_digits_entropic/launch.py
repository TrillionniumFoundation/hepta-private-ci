"""Freeze source/inputs and enforce one bounded local-CPU experiment attempt."""

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (540, 550))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.inputs, args.output = args.inputs.resolve(), args.output.resolve()
    source = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=False)
    files = sorted(source.glob("*.py")) + [source / "PROTOCOL.json"]
    with zipfile.ZipFile(args.output / "SOURCE.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.name)
    receipt = json.loads((args.inputs / "RESTORE_RECEIPT.json").read_text())
    with zipfile.ZipFile(args.output / "RESTORED_INPUTS.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(receipt["members"]):
            archive.write(args.inputs / name, name)
        archive.write(args.inputs / "RESTORE_RECEIPT.json", "RESTORE_RECEIPT.json")
    write_json(args.output / "SOURCE_MANIFEST.json", {
        "science_protocol_sha256": digest(source / "PROTOCOL.json"),
        "source_files": {path.name: digest(path) for path in files},
        "source_zip_sha256": digest(args.output / "SOURCE.zip"),
        "restored_inputs_zip_sha256": digest(args.output / "RESTORED_INPUTS.zip"),
        "restore_receipt_sha256": digest(args.inputs / "RESTORE_RECEIPT.json"),
        "original_archive_sha256": receipt["archive_sha256"],
        "original_source_snapshot": receipt["source_snapshot"],
        "identity_scope": "Byte identity, not authentication of scientific utility provenance"})
    environment = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        environment[name] = "1"
    environment["PYTHONHASHSEED"] = "0"
    started, timed_out = time.monotonic(), False
    with (args.output / "execution.log").open("w") as log:
        process = subprocess.Popen([sys.executable, str(source / "run.py"), "--inputs", str(args.inputs),
                                    "--output", str(args.output)], env=environment, preexec_fn=limits,
                                   stdout=log, stderr=subprocess.STDOUT)
        try:
            returncode = process.wait(timeout=600)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            returncode = process.wait()
    status_path = args.output / "STATUS.json"
    status = json.loads(status_path.read_text()) if status_path.exists() else {"complete": False, "stage": "startup"}
    write_json(args.output / "EXECUTION.json", {
        "backend": "local CPU fallback, not Colab/Kaggle", "wall_limit_seconds": 600,
        "cpu_limits_seconds": [540, 550], "address_space_limit_bytes": 2147483648,
        "blas_threads": 1, "wall_seconds": time.monotonic() - started,
        "returncode": returncode, "timed_out": timed_out,
        "complete": returncode == 0 and status.get("complete", False), "last_status": status})
    write_json(args.output / "FILE_MANIFEST.json", {
        path.name: {"bytes": path.stat().st_size, "sha256": digest(path)}
        for path in sorted(args.output.iterdir()) if path.is_file() and path.name != "FILE_MANIFEST.json"})
    print(json.dumps(json.loads((args.output / "EXECUTION.json").read_text()), sort_keys=True), flush=True)
    if returncode != 0 or not status.get("complete", False):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
