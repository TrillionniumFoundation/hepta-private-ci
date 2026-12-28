"""Execute the frozen SDD native qualification with the original ROG binary."""
import ctypes
import hashlib
import json
import lzma
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import time
import traceback
import zipfile


REQUEST_ID = "pft-native-sdd-same-binary-kaggle-cpu-20261214-27970-v2"
TOTAL_WALL_SECONDS = 300
PACKAGING_RESERVE_SECONDS = 30
BINARY_SHA256 = "3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399"
BINARY_BYTES = 16461792
EXPECTED_INPUTS = {'stats_conformance.py': {'bytes': 22383, 'sha256': '1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2'}, 'STATS_PROTOCOL.zh-CN.md': {'bytes': 5251, 'sha256': '62e6162e8f610d7716d6cb2939509ae522852f81dc3980dbedf4e6e856f93964'}, 'native_input.json': {'bytes': 57164, 'sha256': 'a45fa6d51359b4646752fec185693385e1511bcb1a2f4d302487d90c79216ead'}, 'bad_asymmetric_input.json': {'bytes': 57164, 'sha256': 'cd0e39ecad29705b09e4bbd2e1f810c53ed14bafd09378dfdf07cc4ab93bb49f'}, 'bad_sdd_input.json': {'bytes': 57148, 'sha256': '04fac967b92dd25088823857a8fdd84b3234c6d5ef290c3c04cf85c3c9158853'}, 'expected.json': {'bytes': 8504, 'sha256': 'e20d53d6b29f778a5c9e88d6b39c581b08724e0ddf5f04b653b1c04cef55e4e1'}, 'preparation.json': {'bytes': 911, 'sha256': '0dbfc13a756275a2188c08126e793a9706fe5700413c2a272b1f18a7e53f8e66'}, 'head_sdd_compile.xz': {'bytes': 2418780, 'sha256': '43e92b0729d1a94321ce262ae4146f5aa153355355328927c7606ea5b342dcf5'}}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write("\n")


def remaining_timeout(outer_started, stage_limit):
    remaining = (TOTAL_WALL_SECONDS - PACKAGING_RESERVE_SECONDS
                 - (time.perf_counter() - outer_started))
    if remaining <= 0:
        raise TimeoutError("execution budget exhausted; reserving packaging time")
    return min(stage_limit, remaining)


def qualification_summary(qualification):
    record = qualification if isinstance(qualification, dict) else {}
    validation = record.get("validation")
    runs = record.get("runs")
    return {
        "fixture_returncodes": None if not isinstance(runs, dict) else {
            key: value.get("returncode") for key, value in runs.items()
            if isinstance(value, dict)
        },
        "checks": validation.get("checks") if isinstance(validation, dict) else None,
        "candidate_head_digest": (validation.get("candidate_head_digest")
                                  if isinstance(validation, dict) else None),
    }


def capture(out, stage, argv, timeout):
    start = time.perf_counter()
    started_ns = time.time_ns()
    try:
        completed = subprocess.run(argv, capture_output=True, timeout=timeout, check=False)
        rc, stdout, stderr, timed_out = completed.returncode, completed.stdout, completed.stderr, False
    except subprocess.TimeoutExpired as error:
        rc, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    except FileNotFoundError as error:
        rc, stdout, stderr, timed_out = 127, b"", str(error).encode(), False
    (out / (stage + ".stdout.txt")).write_bytes(stdout)
    (out / (stage + ".stderr.txt")).write_bytes(stderr)
    observation = {
        "stage": stage, "argv": argv, "returncode": rc, "timed_out": timed_out,
        "started_unix_ns": started_ns, "elapsed_seconds": time.perf_counter() - start,
        "stdout_bytes": len(stdout), "stdout_sha256": sha(stdout),
        "stderr_bytes": len(stderr), "stderr_sha256": sha(stderr),
    }
    write_json(out / (stage + ".observation.json"), observation)
    return observation, stdout, stderr


def main():
    outer_started = time.perf_counter()
    started_ns = time.time_ns()
    root = Path.cwd()
    out = root / "sdd_native"
    out.mkdir(mode=0o700, exist_ok=False)
    (out / "transport_source.py").write_bytes(Path(__file__).read_bytes())
    write_json(out / "expected_inputs.json", EXPECTED_INPUTS)
    failure = None
    qualification = None
    abi = None
    stages = []
    verified = []
    binary_started = False
    try:
        mounted = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        attestation = json.loads(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).read_bytes())
        if (attestation.get("request_id") != REQUEST_ID
                or attestation.get("all_file_bytes_verified") is not True
                or attestation.get("before_task_execution") is not True):
            raise ValueError("fixed private input attestation mismatch")
        declared = {entry["name"]: {key: entry[key] for key in ("bytes", "sha256")}
                    for entry in attestation["files"]}
        if declared != EXPECTED_INPUTS:
            raise ValueError("input declaration differs from frozen inputs")
        write_json(out / "hepta-input-attestation.json", attestation)
        frozen = out / "frozen-inputs"
        frozen.mkdir(mode=0o700)
        for name, expected in EXPECTED_INPUTS.items():
            path = mounted / name
            if path.is_symlink() or not path.is_file():
                raise ValueError("input is not a regular file")
            data = path.read_bytes()
            if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
                raise ValueError("fixed input byte mismatch: " + name)
            (frozen / name).write_bytes(data)
            verified.append({"name": name, **expected, "matched": True})
        write_json(out / "input_verification.json", verified)
        decode_started = time.perf_counter()
        raw_binary = lzma.decompress((frozen / "head_sdd_compile.xz").read_bytes())
        if len(raw_binary) != BINARY_BYTES or sha(raw_binary) != BINARY_SHA256:
            raise ValueError("original binary identity mismatch")
        binary = out / "head_sdd_compile"
        binary.write_bytes(raw_binary)
        binary.chmod(0o700)
        materialization_seconds = time.perf_counter() - decode_started
        machine = platform.machine()
        libc = ctypes.CDLL(None)
        libc.gnu_get_libc_version.restype = ctypes.c_char_p
        glibc = libc.gnu_get_libc_version().decode("ascii")
        glibc_version = tuple(int(value) for value in glibc.split("."))
        elf_ok = (raw_binary[:4] == b"\x7fELF" and raw_binary[4:6] == b"\x02\x01"
                  and struct.unpack_from("<H", raw_binary, 18)[0] == 62)
        abi = {
            "platform": platform.platform(), "machine": machine,
            "python": sys.version, "glibc_version": glibc,
            "required_glibc_version": "2.34", "elf64_little_endian_x86_64": elf_ok,
            "loader_exists": Path("/lib64/ld-linux-x86-64.so.2").is_file(),
            "binary_bytes": len(raw_binary), "binary_sha256": sha(raw_binary),
            "binary_materialization_seconds": materialization_seconds,
            "read_only_checks_before_qualification": True,
        }
        for stage, argv in [
            ("abi-file", ["file", str(binary)]),
            ("abi-readelf", ["readelf", "--file-header", "--program-headers", "--dynamic", "--version-info", str(binary)]),
            ("abi-ldd", ["ldd", str(binary)]),
        ]:
            observation, stdout, stderr = capture(
                out, stage, argv, remaining_timeout(outer_started, 30))
            stages.append(observation)
            if stage == "abi-ldd":
                text = (stdout + b"\n" + stderr).decode("utf-8", "replace")
                abi["ldd_returncode"] = observation["returncode"]
                abi["all_dynamic_libraries_resolved"] = (
                    observation["returncode"] == 0 and "not found" not in text.lower()
                    and "version `" not in text.lower())
        abi["passed"] = (machine in {"x86_64", "AMD64"} and elf_ok
                         and glibc_version >= (2, 34) and abi["loader_exists"]
                         and abi["all_dynamic_libraries_resolved"])
        write_json(out / "abi_preflight.json", abi)
        if not abi["passed"]:
            raise RuntimeError("target ABI does not support the original binary")
        fixture = out / "fixture"
        fixture.mkdir(mode=0o700)
        for name in ["native_input.json", "bad_asymmetric_input.json", "bad_sdd_input.json", "expected.json", "preparation.json"]:
            shutil.copyfile(frozen / name, fixture / name)
        driver = frozen / "stats_conformance.py"
        qualification_timeout = remaining_timeout(outer_started, 240)
        binary_started = True
        observation, _, _ = capture(out, "qualification", [
            sys.executable, str(driver), "run", "--fixture", str(fixture),
            "--binary", str(binary), "--output", str(out / "conformance-results"),
        ], qualification_timeout)
        stages.append(observation)
        result_file = out / "conformance-results" / "results.json"
        if result_file.is_file():
            qualification = json.loads(result_file.read_bytes())
        if observation["returncode"] != 0 or qualification is None or qualification.get("passed") is not True:
            raise RuntimeError("frozen native qualification failed")
        if qualification["binary_sha256"] != BINARY_SHA256:
            raise ValueError("qualification observed a different binary")
        if qualification["source_sha256"] != EXPECTED_INPUTS["stats_conformance.py"]["sha256"]:
            raise ValueError("qualification observed a different driver")
    except Exception:
        failure = traceback.format_exc()
    execution = {
        "schema": "hepta.sdd-same-binary.cloud-execution.v1",
        "request_id": REQUEST_ID, "source_commit": "25cd3427e015c2a751617d6f6501c55cc375f951",
        "source_sha256": sha(Path(__file__).read_bytes()),
        "started_unix_ns": started_ns, "completed_unix_ns": time.time_ns(),
        "elapsed_seconds": time.perf_counter() - outer_started,
        "inputs_verified": verified, "abi": abi, "stages": stages,
        "native_qualification_started": binary_started,
        "binary_sha256": BINARY_SHA256, "binary_bytes": BINARY_BYTES,
        "failure": failure, "passed": (failure is None and isinstance(qualification, dict)
                                       and qualification.get("passed") is True),
        "total_wall_seconds": TOTAL_WALL_SECONDS,
        "packaging_reserve_seconds": PACKAGING_RESERVE_SECONDS,
        "prepare_executed": False, "compiler_executed": False, "gpu_used": False,
        "thresholds_changed": False, "consumer_rerun": False, "model_adopted": False,
    }
    write_json(out / "execution.json", execution)
    members = []
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.name != "head_sdd_compile":
            data = path.read_bytes()
            members.append({"path": str(path.relative_to(root)), "bytes": len(data), "sha256": sha(data)})
    package = root / "sdd_native_package.zip"
    with zipfile.ZipFile(package, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for entry in members:
            archive.write(root / entry["path"], entry["path"])
    data = package.read_bytes()
    write_json(root / "sdd_native_package_manifest.json", {
        "schema": "hepta.sdd-same-binary.package.v1",
        "archive": {"name": package.name, "bytes": len(data), "sha256": sha(data)},
        "files": members, "binary_included_as_original_xz": any(
            entry["path"] == "sdd_native/frozen-inputs/head_sdd_compile.xz" for entry in members),
        "uncompressed_binary_excluded_to_avoid_duplicate_transfer": True,
    })
    summary = {
        "schema": "hepta.sdd-same-binary.summary.v1", "request_id": REQUEST_ID,
        "passed": execution["passed"], "failure": failure,
        "binary_sha256": BINARY_SHA256, "binary_bytes": BINARY_BYTES,
        "abi_passed": None if abi is None else abi.get("passed"),
        "native_qualification_started": binary_started,
        **qualification_summary(qualification),
        "scope": "Same frozen native binary and three stats-only fixtures on a second platform; no additional model or training experiment.",
    }
    write_json(root / "sdd_native_summary.json", summary)
    print(json.dumps(summary, sort_keys=True))
    if not execution["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
