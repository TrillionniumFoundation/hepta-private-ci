#!/usr/bin/env python3
"""Validate copied source-bound research ELF files; never accepts model requests."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import time

SOURCE = "860ea4e1d0722f7fab3a5c1736b7cab59dc53830"
TREE = "c54697b42c1f8d5adc6ebf1e14ae4ddba83ae036"
BROOT = Path("/home/qian-qi/.local/share/hepta-wsp/workloads/neuron3fa-b49-sign-then-q-v1")
DEST = BROOT / "original4324_single_row_execution_v1/bin"
LOADER_NAMES = ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "GLIBC_TUNABLES")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_file(path, expected=None, cap=64 * 1024 * 1024):
    path = Path(path)
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
    assert before.st_uid == os.getuid() and before.st_size <= cap
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        opened = os.fstat(f.fileno())
        assert (opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino)
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    end = path.lstat()
    fields = ("st_dev", "st_ino", "st_nlink", "st_size", "st_mode", "st_mtime_ns", "st_ctime_ns")
    assert all(getattr(before, k) == getattr(after, k) == getattr(end, k) for k in fields)
    assert len(raw) == before.st_size and len(raw) <= cap
    if expected is not None:
        assert len(raw) == expected["bytes"] and sha(raw) == expected["sha256"]
    return raw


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


def main():
    start = time.monotonic()
    spec_raw = checked_file(DEST / "INTAKE_SPEC.json", cap=1024 * 1024)
    spec = json.loads(spec_raw)
    assert spec["schema"] == "hepta.original4324.two-binary-intake.v1"
    assert spec["source_commit"] == SOURCE and spec["source_tree"] == TREE
    assert spec["destination_bin"] == str(DEST)
    d = DEST.lstat()
    assert stat.S_ISDIR(d.st_mode) and stat.S_IMODE(d.st_mode) == 0o700 and d.st_uid == os.getuid()
    assert all(os.environ.get(k) is None for k in LOADER_NAMES)
    assert platform.machine() == "x86_64" and ctypes.CDLL(None).fegetround() == 0
    assert set(spec["binaries"]) == {"partial", "original"}
    names = [x["name"] for x in spec["transfers"]]
    assert 4 <= len(names) <= 8 and len(set(names)) == len(names)
    assert not any(x in {"INTAKE_SPEC.json", "intake_receiver.py", "BINARY_RUNTIME_RECEIPT.json"} or x.startswith("SERDE_") for x in names)
    validated = {}
    for entry in spec["transfers"]:
        assert re.fullmatch(r"[A-Za-z0-9_.-]+", entry["name"])
        p = DEST / entry["name"]
        raw = checked_file(p, entry)
        validated[entry["name"]] = {"path": str(p), "bytes": len(raw), "sha256": sha(raw)}
    source_raw = checked_file(DEST / spec["source_seal_name"])
    controls_raw = checked_file(DEST / spec["controls_result_name"])
    assert sha(source_raw) == spec["source_seal_sha256"]
    assert sha(controls_raw) == spec["controls_result_sha256"]
    # The complete control receipt is retained verbatim and independently reviewed
    # before this spec is sealed. No prior binary's scientific PASS is inherited.
    source = json.loads(source_raw)
    controls = json.loads(controls_raw)
    assert source["source_commit"] == controls["source_commit"] == SOURCE
    assert source["source_tree"] == controls["source_tree"] == TREE
    assert source["source_files"] == 5599 and source["compiler"].startswith("rustc 1.95.0 ")
    assert source["new_private_neural_forwards"] == controls["new_private_neural_forwards"] == 0
    assert controls["status"] == "QUALIFIED_RELEASE_HELPERS" and controls["failure"] is None
    records = {x["name"]: x for x in controls["results"]}
    assert set(records) == {"fmt", "clippy_all", "clippy_min", "tests_all", "tests_min", "build_release"}
    assert all(x["returncode"] == 0 and x["error"] is None for x in records.values())
    assert all(x in records["build_release"]["argv"] for x in ("--locked", "--all-features", "--release"))
    certified = {Path(x["path"]).name: x for x in controls["artifacts"]}
    assert set(certified) == {x["name"] for x in spec["binaries"].values()}
    for entry in spec["binaries"].values():
        item = certified[entry["name"]]
        assert item["sha256"] == entry["sha256"] and item["bytes"] == entry["bytes"]
        assert item["implementation_sha256"] == entry["identities"]["--implementation-sha256"]
        if "--guard-implementation-sha256" in entry["identities"]:
            assert item["guard_implementation_sha256"] == entry["identities"]["--guard-implementation-sha256"]
    library_map = {}
    binaries = {}
    for label in ("partial", "original"):
        entry = spec["binaries"][label]
        assert entry["name"] in validated
        p = DEST / entry["name"]
        raw = checked_file(p, entry)
        assert raw[:6] == b"\x7fELF\x02\x01"
        p.chmod(0o500)
        flags = entry["identities"]
        expected_flags = {"--implementation-sha256"} if label == "partial" else {
            "--implementation-sha256", "--guard-implementation-sha256"}
        assert set(flags) == expected_flags
        got = {}
        for flag in sorted(flags):
            run = subprocess.run([str(p), flag], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 check=True, timeout=10)
            tag = label + "." + flag[2:]
            write(DEST / (tag + ".stdout"), run.stdout)
            write(DEST / (tag + ".stderr"), run.stderr)
            value = run.stdout.decode("ascii").strip()
            assert re.fullmatch(r"[0-9a-f]{64}", value) and value == flags[flag]
            got[flag] = value
        link = subprocess.run(["/usr/bin/ldd", str(p)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True, timeout=10)
        write(DEST / (label + ".ldd.stdout"), link.stdout)
        write(DEST / (label + ".ldd.stderr"), link.stderr)
        libs = sorted({str(Path(x).resolve()) for x in re.findall(r"(/[^\s()]+)", link.stdout.decode())})
        assert len(libs) >= 2
        for name in libs:
            data = Path(name).read_bytes()
            value = {"path": name, "bytes": len(data), "sha256": sha(data)}
            if name in library_map:
                assert value == library_map[name]
            library_map[name] = value
        assert checked_file(p, entry) == raw
        binaries[label] = {**validated[entry["name"]], "mode": "0500",
                           "implementation_identities": got, "libraries": libs}
    assert ctypes.CDLL(None).fegetround() == 0
    assert all(os.environ.get(k) is None for k in LOADER_NAMES)
    serde = {}
    for name, entry in spec["serde_files"].items():
        raw = checked_file(DEST / name, entry, cap=1024 * 1024)
        serde[name] = {"bytes": len(raw), "sha256": sha(raw)}
    original = json.loads(checked_file(DEST / "SERDE_FEATURE_RECEIPT.json"))
    assert original["source_commit"] == "f096713ab17af08dbd4383298ef827b4d5e104db"
    assert original["preserve_order_in_feature_tree"] is False
    reuse = json.loads(checked_file(DEST / "SERDE_PARTIAL_REUSE_PROOF.json"))
    assert reuse["source_commit"] == SOURCE and reuse["source_tree"] == TREE
    assert reuse["preserve_order_in_feature_tree"] is False
    receipt = {"schema": "hepta.original4324.partial-row.runtime-intake.v1",
               "source_commit": SOURCE, "source_tree": TREE,
               "intake_spec_sha256": sha(spec_raw),
               "source_seal_sha256": sha(source_raw), "controls_result_sha256": sha(controls_raw),
               "build_kind": "release", "formal_CI_release_claimed": False,
               "binaries": binaries, "transfers": validated, "serde": serde,
               "libraries": list(library_map.values()),
               "platform": platform.platform(), "machine": platform.machine(),
               "uname": list(platform.uname()), "libc": list(platform.libc_ver()),
               "loader_env": {k: os.environ.get(k) for k in LOADER_NAMES},
               "kernel_boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
               "loader_environment": {k: os.environ.get(k) for k in LOADER_NAMES},
               "fegetround": ctypes.CDLL(None).fegetround(),
               "metadata_identity_processes": 3, "private_model_forwards": 0,
               "world_replays": 0, "production_model_pointer_changed": False,
               "wall_seconds": time.monotonic() - start}
    dump(DEST / "BINARY_RUNTIME_RECEIPT.json", receipt)
    print(json.dumps(receipt), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
