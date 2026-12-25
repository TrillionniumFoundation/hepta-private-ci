"""Stdlib admission for one fixed complete two-token protected boundary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SOURCE_NAMES = (
    'launch_protected.py',
    'run_protected.py',
    'protected_math.py',
    'protected_core.py',
    'PROTOCOL.json',
    'deployment/supervise_two_token_protected_boundary.py',
    '../two_token_boundary/boundary_math.py',
    '../two_token_boundary/boundary_io.py',
    '../two_token_boundary/boundary_observer.py',
    '../two_token_boundary/SOURCE_FREEZE.json',
    '../full_parameter_inverse/inverse_math.py',
    '../full_parameter_inverse/parameter_identity.py',
    '../full_parameter_inverse/deployment/supervise_full_parameter.py',
    '../calibration_forward/calibration_forward.py',
    '../calibration_forward/PROTOCOL.json',
    '../calibration_forward/original_worker/natural_protocol.py',
    '../calibration_forward/original_worker/natural_runtime.py',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file(), "absolute regular source required")
    require(not any(item.is_symlink() for item in (path, *path.parents)), "source symlink rejected")
    return path.resolve()


def sha(path):
    with regular(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 1024**2, "launcher receipt exceeds one MiB")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def verify_runtime_sources(protocol):
    sources = protocol["installed_transformers_sources"]
    expected = {"transformers.models.gpt_neox.modeling_gpt_neox", "transformers.modeling_rope_utils"}
    require(len(sources) == 2 and {item["module"] for item in sources} == expected,
            "exact two inspected runtime sources required")
    records = {}
    for item in sources:
        path = regular(item["path"])
        require(path.stat().st_size == item["bytes"] and sha(path) == item["sha256"],
                "installed Transformer source changed: " + item["module"])
        records[item["module"]] = {"path": str(path), "bytes": item["bytes"], "sha256": item["sha256"]}
    return records


def verify_bundle(source, expected):
    source = Path(source)
    manifest_path = regular(source / "SOURCE_FREEZE.json")
    require(sha(manifest_path) == expected, "boundary manifest SHA mismatch")
    manifest = json.loads(manifest_path.read_text())
    require(manifest["schema"] == "pft.two-token-protected-boundary.executable-source-freeze.v1"
            and set(manifest["files"]) == set(SOURCE_NAMES), "boundary source set mismatch")
    bundle_root = source.resolve().parent
    records, directories = {}, set()
    for name in SOURCE_NAMES:
        path = regular(source / name)
        require(bundle_root in path.parents, "source outside admitted bundle")
        actual = sha(path)
        require(actual == manifest["files"][name], "boundary source changed: " + name)
        records[name] = {"path": str(path), "sha256": actual, "bytes": path.stat().st_size}
        directories.add(path.parent)
    for directory in directories:
        require(not (directory / "__pycache__").exists() and not list(directory.glob("*.pyc")),
                "fresh bytecode-free source bundle required")
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    prior_path = regular(source / "../two_token_boundary/SOURCE_FREEZE.json")
    require(sha(prior_path) == protocol["predecessor_unprotected_source_freeze_sha256"],
            "frozen predecessor source identity differs")
    prior = json.loads(prior_path.read_text())
    for name in ("boundary_math.py", "boundary_io.py", "boundary_observer.py"):
        require(records["../two_token_boundary/" + name]["sha256"] == prior["files"][name],
                "reused frozen helper differs: " + name)
    runtime = verify_runtime_sources(protocol)
    return {"schema": "pft.two-token-protected-boundary.source-admission.v1",
            "manifest_sha256": expected, "manifest_path": str(manifest_path), "files": records,
            "runtime_files": runtime, "verification_before_ml_interpreter_start": True,
            "runtime_source_files_checked_before_ml_import": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("model", "config", "inputs", "reference-run", "previous-run",
                 "source-manifest-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    receipt = verify_bundle(HERE, args.source_manifest_sha256)
    output = Path(args.out)
    require(output.is_absolute() and not any(item.is_symlink() for item in (output, *output.parents)),
            "absolute non-symlink new output required")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    admission = output / "SOURCE_ADMISSION.json"
    write_new(admission, receipt)
    command = [sys.executable, "-I", "-B", "-X", "pycache_prefix=/dev/null", str(HERE / "run_protected.py")]
    for name in ("model", "config", "inputs", "reference_run", "previous_run", "source_manifest_sha256", "out"):
        command.extend(["--" + name.replace("_", "-"), getattr(args, name)])
    command.extend(["--admission-receipt-sha256", sha(admission)])
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
    env.update(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
    try:
        child = subprocess.run(command, env=env, check=False)
        write_new(output / "LAUNCH_RESULT.json", {"child_returncode": child.returncode,
            "source_manifest_sha256": args.source_manifest_sha256, "source_admission_sha256": sha(admission),
            "command": command, "wall_seconds": time.perf_counter() - wall,
            "launcher_cpu_seconds": time.process_time() - cpu,
            "scope": "source preflight plus complete ML subprocess, including serialization",
            "automatic_retry": False})
        return child.returncode
    except OSError as error:
        write_new(output / "LAUNCH_FAILED.json", {"complete": False, "error_type": type(error).__name__,
            "error": str(error), "wall_seconds": time.perf_counter() - wall, "automatic_retry": False})
        raise


if __name__ == "__main__":
    raise SystemExit(main())
