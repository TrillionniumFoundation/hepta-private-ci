"""One bounded cached build/native batch; preserves failure and original sources."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def main():
    root = Path(sys.argv[1]).resolve()
    raw_plan = (root / "PLAN.json").read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    binding_raw = (root / "RUN_BINDING.json").read_bytes()
    assert sha(binding_raw) == sys.argv[3]
    binding = json.loads(binding_raw)
    assert binding["plan_sha256"] == sha(raw_plan)
    os.umask(0o077)
    with (root / "NATIVE_STARTED.json").open("xb") as f:
        f.write(encoded({"plan_sha256": sha(raw_plan), "binding_sha256": sha(binding_raw), "unix_ns": time.time_ns()}))
    prior = Path(plan["native"]["prior_root"])
    source = json.loads((root / "inputs/PRIOR_SOURCE_MANIFEST.json").read_bytes())
    dependencies = json.loads((root / "inputs/PRIOR_DEPENDENCY_RECEIPT.json").read_bytes())
    old_execution = json.loads((root / "inputs/PRIOR_NATIVE_EXECUTION.json").read_bytes())
    old_binary = prior / "target/debug/wsp-ndu-path-driver"
    output = root / "output"
    result = {"schema": "hepta.ndu-cost-only-native-execution.v1", "plan_sha256": sha(raw_plan),
              "run_binding_sha256": sha(binding_raw), "passed": False, "build_steps": [],
              "native_process_invocations": 0, "production_admission": False,
              "original_rust_sources_modified": False, "online_runtime_or_guard_changed": False}
    began = time.perf_counter()
    error = None
    def check_inputs():
        for group in ("sources", "inputs"):
            for name, pin in plan[group].items():
                raw = (root / name).read_bytes()
                assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        for name, pin in binding["generated"].items():
            raw = (root / name).read_bytes()
            assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        for group in ("original_sources", "build_inputs"):
            for name, pin in source[group].items():
                raw = (prior / name).read_bytes()
                assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        for dependency in dependencies["dependencies"]:
            for name, pin in dependency["files"].items():
                raw = (prior / "vendor" / name).read_bytes()
                assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        assert sha(old_binary.read_bytes()) == old_execution["native_binary_sha256"]
    try:
        check_inputs()
        assert (root / "driver.rs").read_bytes() == (root / "workspace/driver/src/main.rs").read_bytes()
        tmp = root / "tmp"
        tmp.mkdir(exist_ok=True)
        env = dict(os.environ)
        env.update(TMPDIR=str(tmp), CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(prior / "target"))
        cargo = plan["native"]["cargo"]
        toolchain = "+" + plan["native"]["toolchain"]
        result["cargo_version"] = subprocess.run([cargo, toolchain, "--version"], capture_output=True, text=True, check=True, timeout=10).stdout
        result["rustc_verbose"] = subprocess.run([plan["native"]["rustc"], toolchain, "-vV"], capture_output=True, text=True, check=True, timeout=10).stdout
        result["platform"] = platform.platform()
        manifest = str(root / "workspace/Cargo.toml")
        compile_start = time.perf_counter()
        for name, argv in (("lock", [cargo, toolchain, "generate-lockfile", "--offline", "--manifest-path", manifest]),
                           ("build", [cargo, toolchain, "build", "--offline", "--locked", "--jobs", "1", "--manifest-path", manifest,
                                      "-p", "wsp-ndu-cost-only-driver"])):
            remaining = plan["limits"]["compile_seconds"] - (time.perf_counter() - compile_start)
            assert remaining > 0
            t = time.perf_counter()
            run = subprocess.run(argv, cwd=root / "workspace", env=env, capture_output=True, timeout=remaining)
            (output / (name + ".stdout")).write_bytes(run.stdout)
            (output / (name + ".stderr")).write_bytes(run.stderr)
            result["build_steps"].append({"stage": name, "argv": argv, "exit_code": run.returncode,
                "wall_seconds": time.perf_counter() - t, "stdout_sha256": sha(run.stdout), "stderr_sha256": sha(run.stderr)})
            assert run.returncode == 0, (name, run.returncode)
        result["compile_wall_seconds"] = time.perf_counter() - compile_start
        binary = prior / "target/debug/wsp-ndu-cost-only-driver"
        raw_binary = binary.read_bytes()
        result["binary_path"] = str(binary)
        result["binary_bytes"] = len(raw_binary)
        result["binary_sha256"] = sha(raw_binary)
        result["resolved_lock_sha256"] = sha((root / "workspace/Cargo.lock").read_bytes())
        fixture = output / "NATIVE_FIXTURES.json"
        result["fixture_sha256"] = sha(fixture.read_bytes())
        t = time.perf_counter()
        result["native_process_invocations"] = 1
        run = subprocess.run([str(binary), str(fixture)], capture_output=True, timeout=plan["limits"]["native_seconds"], env=env)
        result["native_wall_seconds"] = time.perf_counter() - t
        (output / "NATIVE_RESULT.json").write_bytes(run.stdout)
        (output / "NATIVE_RESULT.json.gz").write_bytes(gzip.compress(run.stdout, mtime=0))
        (output / "native.stderr").write_bytes(run.stderr)
        result["native_exit_code"] = run.returncode
        result["native_result_sha256"] = sha(run.stdout)
        result["native_stderr_sha256"] = sha(run.stderr)
        assert run.returncode == 0
        value = json.loads(run.stdout)
        assert value["fixture_bytes_sha256"] == result["fixture_sha256"] and value["plan_sha256"] == sha(raw_plan)
        result["native_path_calls"] = value["path_count"]
        result["passed"] = True
    except BaseException as problem:
        error = problem
        result["error"] = repr(problem)
        result["traceback"] = traceback.format_exc()
    finally:
        try:
            check_inputs()
            result["all_sources_and_old_binary_unchanged"] = True
        except BaseException as identity_error:
            result["passed"] = False
            result["final_identity_error"] = repr(identity_error)
            if error is None:
                error = identity_error
        result["total_wall_seconds"] = time.perf_counter() - began
        (output / "NATIVE_EXECUTION.json").write_bytes(encoded(result))
        print(json.dumps(result, indent=2))
    if error is not None:
        raise error


if __name__ == "__main__":
    main()
