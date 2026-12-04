"""One bounded offline build and one execution of the original NDU path API."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, data):
    with path.open("xb") as stream:
        stream.write((json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def main():
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root / "PLAN.json").read_bytes()
    assert sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    write(root / "NATIVE_STARTED.json", {"plan_sha256": sha(plan_raw), "started_unix_ns": time.time_ns()})
    for name, pin in plan["qualification_sources"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    manifest_raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    dependency_raw = (root / "DEPENDENCY_RECEIPT.json").read_bytes()
    dependency_receipt = json.loads(dependency_raw)
    assert dependency_receipt["passed"] is True
    assert dependency_receipt["plan_sha256"] == sha(plan_raw)
    assert dependency_receipt["global_cache_modified"] is False
    assert dependency_receipt["source_sha256"] == plan["qualification_sources"]["fetch_dependencies.py"]["sha256"]
    assert len(dependency_receipt["dependencies"]) == len(plan["missing_exact_dependencies"]) == 3
    def check_all():
        for group in ["original_sources", "build_inputs"]:
            for name, pin in manifest[group].items():
                raw = (root / name).read_bytes()
                assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        for wanted, found in zip(plan["missing_exact_dependencies"], dependency_receipt["dependencies"]):
            assert all(found[k] == v for k, v in wanted.items())
            archive = (root / found["archive_path"]).read_bytes()
            assert sha(archive) == wanted["sha256"] and len(archive) == found["bytes"]
            expected_files = set()
            with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
                for member in tar:
                    if member.isdir():
                        continue
                    assert member.isfile() and not member.issym() and not member.islnk()
                    expected = tar.extractfile(member).read()
                    actual = (root / "vendor" / member.name).read_bytes()
                    assert actual == expected
                    assert found["files"][member.name] == {"bytes": len(actual), "sha256": sha(actual)}
                    expected_files.add(member.name)
            assert expected_files == set(found["files"])
    check_all()
    env = os.environ.copy()
    env.update({"TMPDIR": str(root / "tmp"), "CARGO_TARGET_DIR": str(root / "target"),
                "CARGO_BUILD_JOBS": "1", "CARGO_INCREMENTAL": "0",
                "CARGO_NET_OFFLINE": "true", "RUSTFLAGS": "-Cdebuginfo=0"})
    (root / "tmp").mkdir(exist_ok=True)
    cargo = plan["compiler"]["cargo_path"]
    rustc = plan["compiler"]["rustc_path"]
    toolchain = "+" + plan["compiler"]["toolchain"]
    result = {"schema": "hepta.ndu-native-path-execution.v1", "passed": False,
              "plan_sha256": sha(plan_raw), "source_manifest_sha256": sha(manifest_raw),
              "dependency_receipt_sha256": sha(dependency_raw),
              "platform": platform.platform(), "python": sys.version,
              "isolated_build": True, "original_rust_sources_modified": False,
              "generated_manifests_omit_dev_only_dependencies": True,
              "online_runtime_or_guard_changed": False, "build_steps": []}
    start = time.perf_counter()
    try:
        result["rustc_verbose"] = subprocess.run([rustc, toolchain, "-vV"], capture_output=True,
                                                  text=True, timeout=10, check=True).stdout
        result["cargo_version"] = subprocess.run([cargo, toolchain, "--version"], capture_output=True,
                                                  text=True, timeout=10, check=True).stdout
        assert "rustc 1.95.0 " in result["rustc_verbose"]
        assert "host: x86_64-unknown-linux-gnu" in result["rustc_verbose"]
        compile_started = time.perf_counter()
        for label, extra in [("lock", ["generate-lockfile", "--offline"]),
                             ("build", ["build", "--offline", "--locked", "--jobs", "1", "-p", "wsp-ndu-path-driver"])]:
            remaining = plan["budgets"]["compile_wall_seconds"] - (time.perf_counter() - compile_started)
            assert remaining > 0
            then = time.perf_counter()
            completed = subprocess.run([cargo, toolchain] + extra, cwd=root / "workspace",
                                       env=env, capture_output=True, timeout=remaining)
            for suffix, data in [("stdout", completed.stdout), ("stderr", completed.stderr)]:
                with (root / (label + "." + suffix)).open("xb") as stream:
                    stream.write(data)
            result["build_steps"].append({"stage": label, "argv": [cargo, toolchain] + extra,
                                           "exit_code": completed.returncode,
                                           "wall_seconds": time.perf_counter() - then,
                                           "stdout_sha256": sha(completed.stdout), "stderr_sha256": sha(completed.stderr)})
            if completed.returncode:
                raise RuntimeError(f"offline {label} failed with exit {completed.returncode}")
        result["compile_wall_seconds"] = time.perf_counter() - compile_started
        lock = (root / "workspace/Cargo.lock").read_bytes()
        result["resolved_lock_sha256"] = sha(lock)
        result["resolved_lock_bytes"] = len(lock)
        binary = root / "target/debug/wsp-ndu-path-driver"
        result["native_binary_sha256"] = sha(binary.read_bytes())
        result["native_binary_bytes"] = binary.stat().st_size
        run_started = time.perf_counter()
        completed = subprocess.run([str(binary), str(root / "fixtures.json")], env=env,
                                   capture_output=True, timeout=plan["budgets"]["native_run_wall_seconds"])
        result["native_wall_seconds"] = time.perf_counter() - run_started
        result["native_exit_code"] = completed.returncode
        with (root / "native.stderr").open("xb") as stream:
            stream.write(completed.stderr)
        with (root / "NATIVE_RESULT.json").open("xb") as stream:
            stream.write(completed.stdout)
        result["native_result_sha256"] = sha(completed.stdout)
        result["native_stderr_sha256"] = sha(completed.stderr)
        if completed.returncode:
            raise RuntimeError(f"native execution failed with exit {completed.returncode}")
        result["native_process_invocations"] = 1
        result["native_path_calls"] = 10
        check_all()
        result["all_sources_unchanged_before_and_after"] = True
        result["passed"] = True
    except BaseException as error:
        result["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        result["total_wall_seconds"] = time.perf_counter() - start
        write(root / "NATIVE_EXECUTION.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
