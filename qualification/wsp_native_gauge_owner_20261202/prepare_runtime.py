"""Zero-forward binding of an already qualified native-owner binary on ROG.

Only three public implementation-identity queries are invoked. No request file,
checkpoint, scientific forward or artifact owner is opened by this helper.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import struct
import subprocess
import time


def capture(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        raw = handle.read()
        after = os.fstat(handle.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    assert all(getattr(before, key) == getattr(after, key) for key in fields)
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == expected, str(path)
    return raw


def file_pin(path):
    path = path.resolve(strict=True)
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-receipt-sha256", required=True)
    parser.add_argument("--qualification-result-sha256", required=True)
    parser.add_argument("--binary", type=Path, required=True)
    args = parser.parse_args()
    for value in (args.build_receipt_sha256, args.qualification_result_sha256):
        assert re.fullmatch(r"[0-9a-f]{64}", value)
    root = Path(__file__).resolve().parent
    binary = args.binary
    assert binary.is_absolute() and binary.parent == root / "bin"
    build = json.loads(capture(root / "bin/BUILD_BINARY.json", args.build_receipt_sha256))
    qualification = json.loads(capture(root / "bin/BUILD_QUALIFICATION.json", args.qualification_result_sha256))
    assert qualification["complete"] and qualification["passed"] and qualification["private_model_forwards"] == 0
    assert qualification["binary"] == build
    assert qualification["source_commit"] == build["source_commit"]
    assert qualification["source_tree"] == build["source_tree"]
    assert qualification["full_source_audit"]["mismatches"] == []
    assert [item["name"] for item in qualification["steps"]] == [
        "format", "ledger", "package_tests", "clippy_all", "clippy_minimal",
        "nextest_all", "nextest_minimal", "build"]
    assert all(item["returncode"] == 0 for item in qualification["steps"])
    raw = capture(binary, build["sha256"])
    assert len(raw) == build["bytes"]
    assert raw[:6] == b"\x7fELF\x02\x01" and struct.unpack("<H", raw[18:20])[0] == 62
    del raw
    env = dict(os.environ)
    removed = {}
    for key in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT"):
        removed[key] = key in env
        env.pop(key, None)
    queries, identities = [], {}
    for option, expected in build["identities"].items():
        assert option in ("--implementation-sha256", "--creator-implementation-sha256",
                          "--owned-implementation-sha256")
        result = subprocess.run([str(binary), option], env=env, capture_output=True, timeout=30)
        assert result.returncode == 0 and not result.stderr
        value = result.stdout.decode().strip()
        assert re.fullmatch(r"[0-9a-f]{64}", value) and value == expected
        identities[option] = value
        queries.append({"option": option, "returncode": result.returncode,
                        "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
                        "stderr_sha256": hashlib.sha256(result.stderr).hexdigest()})
    assert len(identities) == 3
    loader = subprocess.run(["/usr/bin/ldd", str(binary)], env=env, capture_output=True,
                            text=True, timeout=30)
    assert loader.returncode == 0 and not loader.stderr and "not found" not in loader.stdout
    paths = sorted({Path(value).resolve(strict=True) for value in re.findall(r"(/[^\s()]+)", loader.stdout)})
    libraries = [file_pin(path) for path in paths]
    assert {Path(item["path"]).name for item in libraries} == {
        "libc.so.6", "libm.so.6", "libgcc_s.so.1", "ld-linux-x86-64.so.2"}
    cpu = {}
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if ":" in line:
            key, value = (part.strip() for part in line.split(":", 1))
            if key in ("model name", "flags") and key not in cpu:
                cpu[key] = value
    fp_round = ctypes.CDLL(None).fegetround()
    assert fp_round == 0
    for item in libraries:
        capture(Path(item["path"]), item["sha256"])
    capture(binary, build["sha256"])
    receipt = {
        "schema": "hepta.native-neutral-owner.binary-runtime.v1",
        "source_commit": build["source_commit"], "source_tree": build["source_tree"],
        "binary": str(binary), "binary_bytes": build["bytes"], "binary_sha256": build["sha256"],
        "identities": identities, "identity_queries": queries, "libraries": libraries,
        "elf": {"class": 64, "endianness": "little", "machine": 62},
        "platform": platform.platform(), "libc": list(platform.libc_ver()), "cpu": cpu,
        "ldd_stdout": loader.stdout, "loader_environment_variables_cleared": removed,
        "fp_rounding_mode": fp_round,
        "native_ftz_daz_admission": "enforced by native numerical_admission on each model graph; identity queries do not claim it",
        "qualified_build_receipt_sha256": args.build_receipt_sha256,
        "qualification_result_sha256": args.qualification_result_sha256,
        "helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "new_model_forwards": 0, "production_eligible": False,
        "published_ci_binary": False, "created_unix": time.time()}
    output = root / "bin/BINARY_RUNTIME_RECEIPT.json"
    encoded = (json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with output.open("xb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"path": str(output), "bytes": len(encoded),
                      "sha256": hashlib.sha256(encoded).hexdigest(), "identities": identities,
                      "new_model_forwards": 0}), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
