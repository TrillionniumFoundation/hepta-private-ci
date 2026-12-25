"""Read-only readiness: identities and software, without model or corpus loading."""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import sys
import time
import traceback

SCIENCE_COMMIT = "fb041a61b1796128090b1babcad745d95bdfdc00"
MANIFEST_RELATIVE = "local_parameter_field_v1/actual_v1/MANIFEST.json"
MANIFEST_SHA256 = "a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba"
PROFILE_SHA256 = "6bc335e57e100ab6deafb70ac9414f6a8da227dddde320aea529877abb514a76"


def digest(path):
    before = path.stat()
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            result.update(block)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("input changed while its identity was checked")
    return {"bytes": before.st_size, "sha256": result.hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study-root", required=True, type=Path)
    parser.add_argument("--candidate-dir", required=True, type=Path)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    start = time.monotonic()
    result = {"schema": "pft.local-field.rog-preflight.v1", "all_preflight_checks": False,
        "scientific_source_commit": SCIENCE_COMMIT, "model_loads": 0,
        "model_forward_calls": 0, "corpus_reads": 0, "candidate_fits": 0,
        "package_installs": 0, "resource_limit_changes": 0, "files": {}}
    try:
        manifest_path = args.study_root/MANIFEST_RELATIVE
        observed = digest(manifest_path)
        if observed["sha256"] != MANIFEST_SHA256:
            raise ValueError("scientific manifest differs")
        result["files"][MANIFEST_RELATIVE] = observed
        manifest = json.loads(manifest_path.read_text())
        for group in ("source_sha256", "input_sha256"):
            for name, expected in sorted(manifest[group].items()):
                observed = digest(args.study_root/name)
                result["files"][name] = observed
                if observed["sha256"] != expected:
                    raise ValueError("frozen source or exposed input differs: "+name)
        for name, expected in sorted(manifest["candidate_sha256"].items()):
            observed = digest(args.candidate_dir/name)
            result["files"]["candidate/"+name] = observed
            if observed["sha256"] != expected:
                raise ValueError("frozen candidate differs: "+name)
        profile_path = args.study_root/"fresh64/RUNTIME_PROFILE.json"
        if digest(profile_path)["sha256"] != PROFILE_SHA256:
            raise ValueError("runtime profile differs")
        profile = json.loads(profile_path.read_text())
        for name, expected in sorted(profile["model_files"].items()):
            observed = digest(args.model_path/name)
            result["files"]["model/"+name] = observed
            if observed["sha256"] != expected:
                raise ValueError("frozen model file differs: "+name)
        os.environ.update(profile["environment_overrides"])
        packages = {name: importlib.metadata.version(name) for name in profile["packages"]}
        result["python"] = platform.python_version()
        result["packages"] = packages
        if result["python"] != profile["python"] or packages != profile["packages"]:
            raise ValueError("existing environment differs from original runtime profile")
        modules = {name: importlib.import_module(name) for name in profile["packages"]}
        inside = {name: Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
            for name, module in modules.items()}
        if not all(inside.values()):
            raise ValueError("package outside the existing fixed virtual environment")
        torch = modules["torch"]
        torch.set_num_threads(profile["runtime"]["torch_threads"])
        torch.set_num_interop_threads(profile["runtime"]["interop_threads"])
        torch.use_deterministic_algorithms(True)
        result["execution_configuration"] = {
            "torch_threads": torch.get_num_threads(),
            "torch_interop_threads": torch.get_num_interop_threads(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            "default_dtype": str(torch.get_default_dtype()),
            "packages_inside_existing_venv": inside,
            "blas_threads": [item["num_threads"] for item in modules["threadpoolctl"].threadpool_info()],
            "environment_overrides": profile["environment_overrides"]}
        if any(count > profile["runtime"]["blas_threads"] for count in result["execution_configuration"]["blas_threads"]):
            raise ValueError("threadpool exceeds the fixed profile")
        result["existing_resource_limits"] = {name: list(resource.getrlimit(getattr(resource, name)))
            for name in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NOFILE")}
        result["free_output_bytes"] = shutil.disk_usage(args.output).free
        if result["free_output_bytes"] <= 64 << 20:
            raise ValueError("insufficient output space")
        result["all_preflight_checks"] = True
    except BaseException as error:
        result["error_type"] = type(error).__name__
        result["error"] = str(error)
        (args.output/"FAILURE.private.txt").write_text(traceback.format_exc())
    finally:
        result["wall_seconds"] = time.monotonic()-start
        (args.output/"PREFLIGHT.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
        print(json.dumps({key: result.get(key) for key in ("all_preflight_checks", "python",
            "packages", "error_type", "error", "wall_seconds", "model_forward_calls", "corpus_reads")}, sort_keys=True))


if __name__ == "__main__":
    main()
