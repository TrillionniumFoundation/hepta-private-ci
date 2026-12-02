#!/usr/bin/env python3
"""Verify one compiled arithmetic helper; no checkpoint or state is opened."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import stat
import subprocess
import sys
import time

ROOT = Path("/home/qian-qi/.local/share/hepta-wsp/workloads/neuron3fa-b49-sign-then-q-v1/endpoint_factor_cache_native_v1")
OUT = ROOT / "intake_v1"
LOADER = ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "GLIBC_TUNABLES")
START = time.monotonic()
CPU0 = resource.getrusage(resource.RUSAGE_SELF)
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def meta(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mode,
            value.st_uid, value.st_nlink, value.st_mtime_ns, value.st_ctime_ns)


def capture(path, maximum, private=False):
    first = path.lstat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        assert meta(first) == meta(before)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size <= maximum
        if private:
            assert before.st_uid == os.geteuid()
            assert stat.S_IMODE(before.st_mode) in (0o500, 0o600)
        raw = stream.read(maximum + 1)
        assert len(raw) == before.st_size and len(raw) <= maximum
        assert meta(before) == meta(os.fstat(stream.fileno()))
        assert meta(before) == meta(path.lstat())
    return raw


def put(path, raw, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert capture(path, len(raw), private=True) == raw
    directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def command(label, argv):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    process = subprocess.run(argv, capture_output=True, timeout=10, check=False)
    put(OUT / (label + ".stdout"), process.stdout)
    put(OUT / (label + ".stderr"), process.stderr)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {"argv": argv, "exit_code": process.returncode,
              "wall_seconds": time.monotonic() - start,
              "child_cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime}
    put(OUT / (label + ".RESULT.json"), (json.dumps(record, sort_keys=True) + "\n").encode())
    assert process.returncode == 0
    return process.stdout.decode()


def main():
    os.umask(0o077)
    assert len(sys.argv) == 2 and re.fullmatch("[0-9a-f]{64}", sys.argv[1])
    spec_raw = capture(OUT / "INTAKE_SPEC.json", 32768, private=True)
    assert sha(spec_raw) == sys.argv[1]
    spec = json.loads(spec_raw)
    assert spec["schema"] == "hepta.endpoint-cache.exact-binary-intake.v1"
    assert spec["source_commit"] == "1ab43bf67cc1e8008422a1b243cb91b3712603f7"
    assert spec["source_tree"] == "3aaee2a4dd619b1bccfcb15b92acc3336970f693"
    assert spec["destination_bin"] == str(ROOT / "bin")
    assert spec["incoming"] == str(OUT / "incoming")
    assert spec["source_authority"]["state"] == "succeeded"
    assert spec["source_authority"]["exit_code"] == 0
    assert spec["source_authority"]["output_durable"] is True
    for directory in (ROOT, OUT, ROOT / "bin", OUT / "incoming"):
        info = directory.lstat()
        assert stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
        assert stat.S_IMODE(info.st_mode) == 0o700
    assert all(os.environ.get(key) is None for key in LOADER)
    assert ctypes.CDLL(None).fegetround() == 0
    files = {}
    captured = {}
    for item in spec["transfers"]:
        assert re.fullmatch("[A-Za-z0-9_.-]+", item["name"])
        raw = capture(OUT / "incoming" / item["name"], 32 * 1024 * 1024, private=True)
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"]
        captured[item["name"]] = raw
    build = json.loads(captured["DESKTOP_CONTROLS_RESULT.json"])
    binding = json.loads(captured["DESKTOP_BINARY_RUNTIME_RECEIPT.json"])
    seal = json.loads(captured["DESKTOP_SOURCE_SEAL.json"])
    assert build["success"] is True and build["source_drift"] == []
    assert all(row["exit_code"] == 0 and row["error"] is None for row in build["records"])
    for document in (build, binding, seal):
        assert document["source_commit"] == spec["source_commit"]
        assert document["source_tree"] == spec["source_tree"]
    assert seal["source_count"] == len(seal["expected_git_blobs"]) == 5603
    assert binding["implementation_sha256"] == spec["implementation_sha256"]
    assert binding["source_seal_sha256"] == sha(captured["DESKTOP_SOURCE_SEAL.json"])
    assert binding["explicit_build_environment"]["RUSTFLAGS"] == ""
    assert binding["explicit_build_environment"]["CARGO_ENCODED_RUSTFLAGS"] == ""
    name = "weight-endpoint-cache-research.source-bound.release"
    binary_raw = captured[name]
    assert binary_raw[:6] == b"\x7fELF\x02\x01" and binary_raw[18:20] == b"\x3e\x00"
    assert binding["binary_sha256"] == sha(binary_raw)
    assert binding["binary_bytes"] == len(binary_raw)
    for item in spec["transfers"]:
        destination = ROOT / "bin" / item["name"]
        raw = captured[item["name"]]
        put(destination, raw, int(item["mode"], 8))
        files[item["name"]] = {"path": str(destination), "bytes": len(raw), "sha256": sha(raw)}
    binary = ROOT / "bin" / name
    implementation = command("IDENTITY", [str(binary), "--implementation-sha256"]).strip()
    assert implementation == spec["implementation_sha256"]
    ldd = command("LDD", ["/usr/bin/ldd", str(binary)])
    libraries = {}
    for value in re.findall(r"(/[^\s()]+)", ldd):
        path = Path(value).resolve()
        raw = capture(path, 32 * 1024 * 1024)
        libraries[str(path)] = {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}
    assert len(libraries) == 4
    python_path = Path(sys.executable).resolve()
    python_raw = capture(python_path, 64 * 1024 * 1024)
    receipt = {
        "schema": "hepta.endpoint-cache.research-binary-intake.v1",
        "source_commit": spec["source_commit"], "source_tree": spec["source_tree"],
        "build_kind": "release", "formal_CI_release_binary_claimed": False,
        "binary": str(binary), "binary_bytes": len(binary_raw), "binary_sha256": sha(binary_raw),
        "implementation_sha256": implementation, "intake_spec_sha256": sha(spec_raw),
        "desktop_binary_receipt_sha256": sha(captured["DESKTOP_BINARY_RUNTIME_RECEIPT.json"]),
        "source_seal_sha256": sha(captured["DESKTOP_SOURCE_SEAL.json"]),
        "controls_result_sha256": sha(captured["DESKTOP_CONTROLS_RESULT.json"]),
        "transfers": files, "libraries": [libraries[key] for key in sorted(libraries)],
        "uname": list(os.uname()), "libc": list(platform.libc_ver()),
        "kernel_boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "loader_environment": {key: os.environ.get(key) for key in LOADER},
        "fegetround": ctypes.CDLL(None).fegetround(),
        "python": {"path": str(python_path), "bytes": len(python_raw),
                   "sha256": sha(python_raw), "version": sys.version},
        "private_model_forwards": 0, "policy_DP_calls": 0,
        "metadata_native_identity_invocations": 1, "ldd_invocations": 1,
        "production_changes": 0,
    }
    a = resource.getrusage(resource.RUSAGE_SELF)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt["wall_seconds"] = time.monotonic() - START
    receipt["self_cpu_seconds"] = a.ru_utime + a.ru_stime - CPU0.ru_utime - CPU0.ru_stime
    receipt["child_cpu_seconds"] = b.ru_utime + b.ru_stime - CHILD0.ru_utime - CHILD0.ru_stime
    raw = (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    put(ROOT / "bin/BINARY_RUNTIME_RECEIPT.json", raw)
    print(json.dumps({"status": "exact_binary_runtime_intake_pass",
                      "receipt_sha256": sha(raw), "receipt_bytes": len(raw),
                      "binary_sha256": sha(binary_raw), "neural_forwards": 0}), flush=True)


if __name__ == "__main__":
    main()
