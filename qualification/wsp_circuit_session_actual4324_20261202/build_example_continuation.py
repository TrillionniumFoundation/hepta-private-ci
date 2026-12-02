#!/usr/bin/env python3
"""Source-bound synthetic controls and debug research binary; no private model input."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback

SOURCE_COMMIT = "77a24fae1fadc69e605c659dd76e379f0747aac6"
SOURCE_TREE = "42b64cc1be968dbe6dfae7ee190ca2aadd5ce0ac"
SOURCE = Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-20261202-3fa-source")
ROOT = Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-actual-20261202-3fa")
TARGET = Path("/home/qian-qi/hepta-runtime-wsp-firstexit-20261201-3fa-target")
PRIOR = ROOT / "build_qualification_v1"
OUT = ROOT / "build_example_continuation_v2"
LOADER_NAMES = ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "GLIBC_TUNABLES")
LIMIT = 900.0
PRIOR_NATIVE_STATUS = json.loads("{\"at_unix_ms\":1796216942271,\"audit_recorded\":true,\"automatic_retry\":false,\"cancelled\":false,\"exit_code\":2,\"job_id\":\"1a236d2a2cb-e37d-d2\",\"launch_nonce\":\"a0b0ff13cfa85936533ec80bf41343b1\",\"log_bytes\":{\"stderr\":{\"seen\":0,\"stored\":0},\"stdout\":{\"seen\":4518,\"stored\":4518}},\"log_errors\":{\"stderr\":null,\"stdout\":null},\"log_synced\":{\"stderr\":true,\"stdout\":true},\"log_truncated\":{\"stderr\":false,\"stdout\":false},\"output_complete\":true,\"output_durable\":true,\"state\":\"failed\",\"terminal_publication_confirmed\":true,\"terminal_publication_protocol\":1,\"timed_out\":false}")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def write(path, raw):
    if isinstance(raw, str):
        raw = raw.encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def dump(path, value):
    write(path, json.dumps(value, indent=2, allow_nan=False) + "\n")


def verify(expected):
    bad = []
    for name, wanted in expected.items():
        p = SOURCE / name
        if p.is_symlink() or not p.is_file() or blob(p.read_bytes()) != wanted:
            bad.append(name)
    return bad


def ordered_digest(prefix, paths):
    h = hashlib.sha256(prefix)
    for name, path in paths:
        raw = path.read_bytes()
        h.update(len(name.encode()).to_bytes(8, "little"))
        h.update(name.encode())
        h.update(len(raw).to_bytes(8, "little"))
        h.update(raw)
    return h.hexdigest()


def expected_identities():
    policy_source = (SOURCE / "src/mcp/weight_policy.rs").read_text()
    source_block = policy_source.split("const SOURCES:", 1)[1].split("];", 1)[0]
    pairs = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!\("([^"]+)"\)', source_block)
    assert len(pairs) == 16
    policy = ordered_digest(b"hepta.policy-delta-guard-source.v1\0",
                            [(name, SOURCE / name) for name, _ in pairs])
    circuit_source = (SOURCE / "src/mcp/weight_circuit.rs").read_text()
    circuit_block = circuit_source.split("pub fn implementation_sha256()", 1)[1].split("h"+"ash.finalize()", 1)[0]
    pairs = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!\("([^"]+)"\)', circuit_block)
    assert len(pairs) == 11
    h = hashlib.sha256(b"hepta.circuit-inspection.compiled-closure.v1\0")
    h.update(policy.encode())
    for name, relative in pairs:
        raw = (SOURCE / "src/mcp" / relative).read_bytes()
        h.update(len(name.encode()).to_bytes(8, "little"))
        h.update(name.encode())
        h.update(len(raw).to_bytes(8, "little"))
        h.update(raw)
    circuit = h.hexdigest()
    h = hashlib.sha256(b"hepta.finite-weight-session.compiled-closure.v1\0")
    h.update(circuit.encode())
    h.update(policy.encode())
    for name in ("weight_session.rs", "weight_artifact_session.rs"):
        raw = (SOURCE / "src/mcp" / name).read_bytes()
        h.update(len(raw).to_bytes(8, "little"))
        h.update(raw)
    return {"session_profile": "hepta.joint-renewal.finite-weight-session.v1",
            "session_implementation_sha256": h.hexdigest(),
            "circuit_implementation_sha256": circuit,
            "policy_implementation_sha256": policy}


def main():
    begin = time.monotonic()
    OUT.mkdir(mode=0o700, exist_ok=False)
    records = []
    expected = {}
    result = {"schema": "hepta.circuit-session.synthetic-build-qualification.v1",
              "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
              "build_kind": "debug", "new_private_model_forwards": 0,
              "synthetic_profile_kernel_controls_reused_with_identical_complete_source": True,
              "new_synthetic_control_invocations": 0,
              "purpose": "continue only the uncompleted exact example build; prior 19 controls and prior failure both retained",
              "no_live_model_or_service_pointer_changes": True}
    success = False
    env = dict(os.environ)
    env.update({"CARGO_TARGET_DIR": str(TARGET), "CARGO_BUILD_JOBS": "4",
                "CARGO_INCREMENTAL": "0", "RUSTFLAGS": "",
                "CARGO_ENCODED_RUSTFLAGS": "", "CARGO_TERM_COLOR": "never"})
    try:
        expected_raw = (SOURCE / "CIRCUIT_FENCE_TEST_FIX_V4/EXPECTED_GIT_BLOBS.json").read_bytes()
        expected = json.loads(expected_raw)
        assert len(expected) == 5599 and not verify(expected)
        dump(OUT / "SOURCE_SEAL.json", {"source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
             "expected_git_blobs": expected, "source_count": len(expected)})
        write(OUT / "BUILD_DRIVER.py", Path(__file__).read_bytes())
        assert all(os.environ.get(k) is None for k in LOADER_NAMES)
        assert ctypes.CDLL(None).fegetround() == 0
        toolchain = subprocess.run(["/home/qian-qi/.cargo/bin/rustc", "+1.95.0", "--version", "--verbose"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10)
        cargo_version = subprocess.run(["/home/qian-qi/.cargo/bin/cargo", "+1.95.0", "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10)
        assert toolchain.stdout.startswith(b"rustc 1.95.0 ") and cargo_version.stdout.startswith(b"cargo 1.95.0 ")
        write(OUT / "RUSTC_VERBOSE.stdout", toolchain.stdout)
        write(OUT / "CARGO_VERSION.stdout", cargo_version.stdout)
        prediction = expected_identities()
        dump(OUT / "SOURCE_IMPLEMENTATION_IDENTITY.json", prediction)
        cargo = "/home/qian-qi/.cargo/bin/cargo"
        scope = ("test(weight_circuit::tests) | test(weight_session::tests) | "
                 "test(weight_policy::tests) | "
                 "test(policy_roundtrip_moves_its_single_admission_into_the_retained_owner) | "
                 "test(finite_weight_session_retains_one_effect_admission_across_all_native_attempts)")
        prior_raw = (PRIOR / "RESULT.json").read_bytes()
        assert digest(prior_raw) == "910d25c14be940129b1a96096e178feae0608b1c0eec553aa5bb4d429194a680"
        previous = json.loads(prior_raw)
        assert previous["source_commit"] == SOURCE_COMMIT and previous["source_tree"] == SOURCE_TREE
        assert previous["success"] is False and previous["source_drift"] == []
        assert previous["records"][0]["name"] == "fmt" and previous["records"][0]["exit_code"] == 0
        assert previous["records"][1]["name"] == "scoped_controls" and previous["records"][1]["exit_code"] == 0
        assert previous["records"][2]["name"] == "build_example" and previous["records"][2]["timed_out"] is True
        assert previous["records"][2]["cleanup_exit_code"] == -9
        assert PRIOR_NATIVE_STATUS["job_id"] == "1a236d2a2cb-e37d-d2"
        assert PRIOR_NATIVE_STATUS["state"] == "failed" and PRIOR_NATIVE_STATUS["exit_code"] == 2
        assert PRIOR_NATIVE_STATUS["output_durable"] is True
        prior_source = (PRIOR / "SOURCE_SEAL.json").read_bytes()
        assert digest(prior_source) == "592841a7c06e4e9eab5280266e2f86e5ba509aa6fd21849d1b981d6f872fa340"
        assert (OUT / "SOURCE_SEAL.json").read_bytes() == prior_source
        old_log = (PRIOR / "scoped_controls.stderr").read_bytes()
        assert digest(old_log) == "a8410fcd979e2ac6510791e42f00f481ae7ac9ae39fe05cb1030a684cf1d47ef"
        assert re.search(rb"19 tests run:\s*19 passed", old_log)
        write(OUT / "PRIOR_FAILED_BUILD_RESULT.json", prior_raw)
        write(OUT / "PRIOR_PASSED_19_CONTROLS.log", old_log)
        dump(OUT / "PRIOR_NATIVE_STATUS.json", PRIOR_NATIVE_STATUS)
        commands = [
            ("build_example", [cargo, "+1.95.0", "build", "--locked", "--offline",
                "--all-features", "--example", "weight-session-research"]),
        ]
        for name, argv in commands:
            remaining = LIMIT - (time.monotonic() - begin)
            assert remaining > 10, "compilation budget exhausted before next command"
            dump(OUT / (name + ".REQUESTED.json"),
                 {"argv": argv, "remaining_seconds": remaining, "source_commit": SOURCE_COMMIT})
            t = time.monotonic()
            record = {"name": name, "argv": argv}
            with (OUT / (name + ".stdout")).open("xb") as out, (OUT / (name + ".stderr")).open("xb") as err:
                p = subprocess.Popen(argv, cwd=SOURCE, env=env, stdout=out, stderr=err, start_new_session=True)
                try:
                    record["exit_code"] = p.wait(timeout=max(1, remaining - 5))
                except subprocess.TimeoutExpired:
                    record["timed_out"] = True
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        record["cleanup_exit_code"] = p.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        record["cleanup_unresolved"] = True
            record["wall_seconds"] = time.monotonic() - t
            records.append(record)
            dump(OUT / (name + ".RESULT.json"), record)
            print(json.dumps(record), flush=True)
            assert record.get("exit_code") == 0, "required build/control command failed"
        testlog = (PRIOR / "scoped_controls.stderr").read_text()
        assert re.search(r"19 tests run:\s*19 passed", testlog), "unexpected scoped test count"
        raw_path = TARGET / "debug/examples/weight-session-research"
        raw = raw_path.read_bytes()
        assert raw[:6] == b"\x7fELF\x02\x01" and len(raw) > 100000
        bindir = OUT / "bin"
        bindir.mkdir(mode=0o700)
        binary = bindir / ("weight-session-research-" + SOURCE_COMMIT + ".debug")
        write(binary, raw)
        binary.chmod(0o500)
        identity = subprocess.run([str(binary), "--implementation-identities"], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, check=True, timeout=10, env=env)
        write(OUT / "IDENTITY.stdout", identity.stdout)
        write(OUT / "IDENTITY.stderr", identity.stderr)
        reported = json.loads(identity.stdout)
        assert reported == prediction, "compiled identity differs from frozen source closure"
        link = subprocess.run(["/usr/bin/ldd", str(binary)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True, timeout=10, env=env)
        write(OUT / "LDD.stdout", link.stdout)
        write(OUT / "LDD.stderr", link.stderr)
        paths = sorted({str(Path(x).resolve()) for x in
                        re.findall(r"(/[^\s()]+)", link.stdout.decode())})
        libraries = []
        for name in paths:
            p = Path(name)
            b = p.read_bytes()
            libraries.append({"path": name, "bytes": len(b), "sha256": digest(b)})
        assert len(libraries) >= 2 and any("libc.so" in x["path"] for x in libraries)
        assert not verify(expected), "post-build source drift"
        controls = {"scoped_count": 19, "failed": 0,
                    "scope": scope, "prior_scoped_control_record": previous["records"][1],
                    "prior_result_sha256": digest(prior_raw),
                    "prior_native_job_id": PRIOR_NATIVE_STATUS["job_id"],
                    "prior_native_job_overall_status": "failed; compilation timed out after controls passed",
                    "repeated_control_tests": 0, "new_build_command_records": records}
        dump(OUT / "CONTROLS.json", controls)
        binding = {"schema": "hepta.circuit-session.bound-research-binary.v1",
            "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
            "qualification_controls_passed": True, "new_private_model_forwards": 0,
            "build_kind": "debug", "formal_release_artifact_claimed": False,
            "binary": str(binary), "binary_bytes": len(raw), "binary_sha256": digest(raw),
            "platform": platform.platform(),
            "kernel_boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "loader_environment": {k: os.environ.get(k) for k in LOADER_NAMES},
            "fegetround": ctypes.CDLL(None).fegetround(), "libraries": libraries,
            "implementation_identities": reported, "predicted_source_identities": prediction,
            "cargo_lock_sha256": digest((SOURCE / "Cargo.lock").read_bytes()),
            "source_seal_sha256": digest((OUT / "SOURCE_SEAL.json").read_bytes()),
            "controls_receipt_sha256": digest((OUT / "CONTROLS.json").read_bytes()),
            "build_driver_sha256": digest(Path(__file__).read_bytes()),
            "identity_invocation_has_no_hepta_runtime_init_or_model_input": True,
            "rustc_verbose": toolchain.stdout.decode(), "cargo_version": cargo_version.stdout.decode(),
            "explicit_build_environment": {k: env[k] for k in ("CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS")}}
        assert binding["fegetround"] == 0
        dump(OUT / "BINARY_RUNTIME_RECEIPT.json", binding)
        success = True
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error)}
        write(OUT / "FAILURE.traceback", traceback.format_exc())
    result["success"] = success
    result["records"] = records
    result["source_drift"] = verify(expected) if expected else ["pre-seal failure"]
    result["wall_seconds"] = time.monotonic() - begin
    result["files"] = {}
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            raw = p.read_bytes()
            result["files"][str(p.relative_to(OUT))] = {"bytes": len(raw), "sha256": digest(raw)}
    dump(OUT / "RESULT.json", result)
    print(json.dumps(result), flush=True)
    return 0 if success else 2


if __name__ == "__main__":
    sys.exit(main())
