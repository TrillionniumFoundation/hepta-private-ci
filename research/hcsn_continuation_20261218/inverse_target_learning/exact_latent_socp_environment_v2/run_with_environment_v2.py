"""Supply frozen supplemental dependencies and invoke the unchanged V1 mathematics."""

import argparse
from email.parser import BytesParser
import hashlib
import importlib
from importlib import metadata
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import sys
import sysconfig
import time
import zipfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest(directory, filename, expected_digest):
    manifest_path = directory / filename
    if digest(manifest_path) != expected_digest:
        raise ValueError("manifest SHA256 mismatch: " + filename)
    manifest = json.loads(manifest_path.read_text())
    identities = []
    for entry in manifest["files"]:
        path = directory / entry["path"]
        identity = {"path": entry["path"], "bytes": path.stat().st_size, "sha256": digest(path)}
        if identity != entry:
            raise ValueError("frozen file mismatch: " + entry["path"])
        identities.append(identity)
    return {"manifest_sha256": expected_digest, "files": identities}


def directory_identity(directory):
    return {str(path.relative_to(directory)): {"bytes": path.stat().st_size, "sha256": digest(path)}
            for path in sorted(directory.rglob("*")) if path.is_file()}


def write_new_json(path, value):
    with path.open("x") as handle:
        handle.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def stage_one_wheel(specification, wheel_directory, vendor, package):
    wheel_path = wheel_directory / specification["filename"]
    if wheel_path.stat().st_size != specification["bytes"] or digest(wheel_path) != specification["sha256"]:
        raise ValueError("pinned supplemental wheel mismatch: " + specification["name"])
    with zipfile.ZipFile(wheel_path) as archive:
        infos = archive.infolist()
        if len(infos) > 1000 or sum(info.file_size for info in infos) > 50_000_000:
            raise ValueError("unexpected wheel archive size")
        prefix = specification["name"] + "-" + specification["version"] + ".dist-info/"
        for member, filename, expected in (
                ("METADATA", specification["metadata_file"], specification["metadata_sha256"]),
                ("WHEEL", specification["wheel_metadata_file"], specification["wheel_metadata_sha256"])):
            raw = archive.read(prefix + member)
            if hashlib.sha256(raw).hexdigest() != expected or raw != (package / filename).read_bytes():
                raise ValueError("frozen supplemental wheel metadata mismatch")
        parsed = BytesParser().parsebytes(archive.read(prefix + "METADATA"))
        if (parsed["Name"].lower() != specification["name"] or parsed["Version"] != specification["version"]
                or (parsed.get_all("Requires-Dist") or []) != specification["requires_dist"]
                or parsed["Requires-Python"] != specification["requires_python"]):
            raise ValueError("supplemental dependency declaration mismatch")
        for info in infos:
            relative = PurePosixPath(info.filename)
            if (relative.is_absolute() or ".." in relative.parts or not relative.parts
                    or stat.S_ISLNK(info.external_attr >> 16)
                    or relative.suffix == ".pth"):
                raise ValueError("unsupported supplemental wheel member")
            target = vendor.joinpath(*relative.parts)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(archive.read(info))
    return {"name": specification["name"], "version": specification["version"],
            "wheel_sha256": specification["sha256"], "wheel_bytes": specification["bytes"]}


def imported_identity(name, expected_version, vendor, vendor_files):
    already_loaded = name in sys.modules
    module = importlib.import_module(name)
    actual_version = str(getattr(module, "__version__", "missing"))
    origin = Path(module.__file__).resolve()
    if actual_version != expected_version or not origin.is_relative_to(vendor):
        raise ValueError("supplemental native import identity mismatch: " + name)
    relative = str(origin.relative_to(vendor))
    if relative not in vendor_files or digest(origin) != vendor_files[relative]["sha256"]:
        raise ValueError("imported supplemental module differs from wheel bytes")
    distribution = "cffi" if name == "_cffi_backend" else name
    distribution_version = metadata.version(distribution)
    if distribution_version != expected_version:
        raise ValueError("supplemental distribution version mismatch")
    return {"version": actual_version, "distribution_version": distribution_version,
            "origin": str(origin), "origin_sha256": digest(origin),
            "already_loaded_through_same_process_imports": already_loaded}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment-commit", required=True)
    parser.add_argument("--environment-manifest-sha256", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--wheel-directory", type=Path, required=True)
    parser.add_argument("--clarabel-wheel", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.environment_commit):
        parser.error("published environment commit SHA required")
    if not re.fullmatch(r"[0-9a-f]{64}", args.environment_manifest_sha256):
        parser.error("published environment manifest SHA256 required")
    package = Path(__file__).resolve().parent
    output = args.output_root.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    record = {"schema": "hcsn.exact-latent-socp.environment-execution.v2",
              "environment_commit": args.environment_commit, "child_started": False,
              "empirical_training": False, "heldout": False, "system_installation": False,
              "pip_called": False, "network_access": False, "phases": []}
    environment_before = source_before = vendor_before = None
    environment = None
    source_package = None
    child_exit = None
    vendor = output / "vendor"
    try:
        tick = time.perf_counter()
        environment_before = verify_manifest(package, "FROZEN_ENVIRONMENT_V2.json",
                                              args.environment_manifest_sha256)
        environment = json.loads((package / "ENVIRONMENT_V2.json").read_text())
        required = environment["platform"]
        actual_platform = {"python_version": platform.python_version(),
                           "implementation": sys.implementation.name,
                           "system": platform.system(), "machine": platform.machine(),
                           "soabi": sysconfig.get_config_var("SOABI"),
                           "py_gil_disabled": sysconfig.get_config_var("Py_GIL_DISABLED")}
        if actual_platform != required:
            raise ValueError("Python/platform ABI differs from ENVIRONMENT_V2")
        if not sys.dont_write_bytecode:
            raise ValueError("launch the frozen wrapper with Python -B")
        source_root = args.source_root.resolve()
        mathematical = environment["mathematical_source"]
        source_package = source_root / mathematical["package_path"]
        source_before = verify_manifest(source_package, "FROZEN_SOURCES_V1.json",
                                        mathematical["manifest_sha256"])
        if digest(source_package / "protocol_v1.json") != mathematical["protocol_sha256"]:
            raise ValueError("mathematical protocol identity mismatch")
        if digest(args.clarabel_wheel) != environment["clarabel_wheel"]["sha256"]:
            raise ValueError("original Clarabel wheel identity mismatch")
        record["phases"].append({"phase": "environment_and_source_validation",
                                 "seconds": time.perf_counter() - tick})
        record.update({"platform": actual_platform, "mathematical_source_commit": mathematical["commit"],
                       "mathematical_manifest_sha256": mathematical["manifest_sha256"]})
        tick = time.perf_counter()
        vendor.mkdir()
        staged = [stage_one_wheel(specification, args.wheel_directory.resolve(), vendor, package)
                  for specification in environment["wheels"]]
        vendor_before = directory_identity(vendor)
        sys.path.insert(0, str(vendor))
        identities = {}
        for name, version in (("pycparser", "2.23"), ("cffi", "2.0.0"), ("_cffi_backend", "2.0.0")):
            identities[name] = imported_identity(name, version, vendor, vendor_before)
        record["phases"].append({"phase": "supplemental_staging_and_native_import",
                                 "seconds": time.perf_counter() - tick})
        write_new_json(output / "ENVIRONMENT_RUNTIME_V2.json",
                       {"environment_identity": environment_before, "source_identity": source_before,
                        "staged_wheels": staged, "vendor_files": vendor_before,
                        "module_identities": identities, "platform": actual_platform})
        child_environment = os.environ.copy()
        child_environment.update({"PYTHONPATH": str(vendor), "PYTHONNOUSERSITE": "1",
                                  "PYTHONDONTWRITEBYTECODE": "1",
                                  "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
        arguments = [sys.executable, "-B", "-m", mathematical["module"],
                     "--source-commit", mathematical["commit"],
                     "--manifest-sha256", mathematical["manifest_sha256"],
                     "--clarabel-wheel", str(args.clarabel_wheel.resolve()),
                     "--output", str(output / "qualification_v2")]
        remaining = environment["resources"]["wall_seconds"] - (time.perf_counter() - started)
        if remaining <= 0:
            raise TimeoutError("environment preparation consumed the entire wall budget")
        tick = time.perf_counter()
        record["child_started"] = True
        record["child_arguments"] = arguments
        with (output / "runner_stdout.txt").open("xb") as stdout, (output / "runner_stderr.txt").open("xb") as stderr:
            completed = subprocess.run(arguments, cwd=source_root, env=child_environment,
                                       stdout=stdout, stderr=stderr, timeout=remaining, check=False)
        child_exit = completed.returncode
        record["phases"].append({"phase": "original_runner_process",
                                 "seconds": time.perf_counter() - tick})
        record["child_exit_code"] = child_exit
        summary_path = output / "qualification_v2/summary.json"
        child_summary = json.loads(summary_path.read_text()) if summary_path.is_file() else None
        record["child_summary_sha256"] = digest(summary_path) if summary_path.is_file() else None
        record["child_summary_status"] = child_summary.get("status") if child_summary else None
        record["child_qualification_passed"] = bool(child_summary and child_summary.get("qualification_passed"))
        record["status"] = "original_runner_completed"
    except Exception as error:
        record.update({"status": "wrapper_or_runner_failure",
                       "exception_type": type(error).__name__, "reason": str(error),
                       "child_exit_code": child_exit})
    try:
        environment_after = verify_manifest(package, "FROZEN_ENVIRONMENT_V2.json",
                                             args.environment_manifest_sha256)
        source_after = verify_manifest(source_package, "FROZEN_SOURCES_V1.json",
                                       environment["mathematical_source"]["manifest_sha256"]) if source_package else None
        vendor_after = directory_identity(vendor) if vendor.is_dir() else None
        record["environment_unchanged"] = environment_before == environment_after
        record["mathematical_sources_unchanged"] = source_before is not None and source_before == source_after
        record["supplemental_vendor_unchanged"] = vendor_before is not None and vendor_before == vendor_after
    except Exception as error:
        record.update({"environment_unchanged": False, "mathematical_sources_unchanged": False,
                       "supplemental_vendor_unchanged": False,
                       "recheck_error": {"exception_type": type(error).__name__, "reason": str(error)}})
    passed = (record["status"] == "original_runner_completed" and child_exit == 0
              and record.get("child_qualification_passed", False) and record["environment_unchanged"]
              and record["mathematical_sources_unchanged"] and record["supplemental_vendor_unchanged"])
    record["qualification_passed"] = bool(passed)
    record["wall_seconds_before_final_summary"] = time.perf_counter() - started
    write_new_json(output / "ENVIRONMENT_EXECUTION_V2.json", record)
    print(json.dumps({"status": record["status"], "qualification_passed": bool(passed),
                      "child_started": record["child_started"], "child_exit_code": child_exit,
                      "wall_seconds_after_final_summary": time.perf_counter() - started}, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
