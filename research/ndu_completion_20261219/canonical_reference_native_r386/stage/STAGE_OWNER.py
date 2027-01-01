"""Create-only staging for the reviewed canonical reference; no science imports."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zlib

ROOT = Path("/tmp/ndu-r386-canonical-reference-source-282018-v1")
RUN = Path("/tmp/ndu-r386-canonical-reference-282018-native-v1")
PAYLOAD_CAP = 2 << 20
FILE_CAP = 1 << 20
EXPECTED_NAMES = {
    "RUN_FREEZE.json",
    "runtime/canonical_reference_common.py", "runtime/canonical_reference_projection.py",
    "runtime/canonical_reference_recurrence.py", "runtime/bridge_native_io.py",
    "runtime/bridge_native_loader.py", "runtime/canonical_native_inputs.py",
    "runtime/canonical_native_select.py", "runtime/canonical_native_stream.py",
    "runtime/canonical_native_supervisor.py", "runtime/canonical_native_work.py",
    "runtime/canonical_native_inventory.py", "runtime/CANONICAL_WORKER.py",
    "runtime/CANONICAL_OWNER.py", "runtime/NATIVE_ACCEPTANCE.original.json",
    "runtime/NATIVE_LINEAGE.original.json", "runtime/ORIGINAL_OWNER_RESULT.json",
    "runtime/ORIGINAL_WORKER_RESULT.json", "runtime/CANONICAL_MATH_SOURCE_PACKAGE.original.json",
}
S = {"schema": "hepta.canonical.create-only-source-stage.v1",
     "passed": False, "source_files": [], "science_calls": 0, "created": False,
     "cleanup_errors": []}


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        remaining = memoryview(data)
        while remaining:
            count = os.write(fd, remaining)
            need(count > 0, "zero write")
            remaining = remaining[count:]
        os.fsync(fd)
    finally:
        os.close(fd)


def read_complete(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and before.st_size <= FILE_CAP,
             "owned bounded regular staged file")
        blocks, total = [], 0
        while True:
            block = os.read(fd, min(65536, FILE_CAP + 1 - total))
            if not block:
                break
            blocks.append(block)
            total += len(block)
            need(total <= FILE_CAP, "file grew")
        after, named = os.fstat(fd), path.lstat()
        fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_nlink",
                  "st_size", "st_mtime_ns", "st_ctime_ns")
        identity = lambda s: tuple(getattr(s, f) for f in fields)
        need(identity(before) == identity(after) == identity(named), "file identity changed")
        data = b"".join(blocks)
        need(pin(data) == expected and len(data) == before.st_size, "whole staged source pin")
        return {"path": str(path), **expected, "device": before.st_dev,
                "inode": before.st_ino, "mode": oct(stat.S_IMODE(before.st_mode))}
    finally:
        os.close(fd)


created = False
try:
    need(len(sys.argv) == 3 and sys.flags.isolated and sys.flags.no_site
         and sys.flags.dont_write_bytecode, "exact source and payload hashes; -I -S -B")
    wire = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(wire) <= 1 << 20, "bounded transport")
    envelope = json.loads(wire)
    owner = envelope["owner_source"].encode()
    need(hashlib.sha256(owner).hexdigest() == sys.argv[1], "owner source pin")
    compressed = base64.b64decode(envelope["gzip_base64"], validate=True)
    need(len(compressed) <= 768 << 10, "compressed source cap")
    decoder = zlib.decompressobj(31)
    payload = decoder.decompress(compressed, PAYLOAD_CAP + 1)
    need(len(payload) <= PAYLOAD_CAP and decoder.eof and not decoder.unused_data
         and not decoder.unconsumed_tail, "one complete bounded gzip payload")
    need(hashlib.sha256(payload).hexdigest() == sys.argv[2], "payload byte pin")
    rows = json.loads(payload)
    need(type(rows) is list and len(rows) == 19, "nineteen source members")
    need({r["name"] for r in rows} == EXPECTED_NAMES, "exact source member names")
    for row in rows:
        data = row["text"].encode()
        need(len(data) <= FILE_CAP and pin(data) == row["pin"], "source member bytes")
    freeze = next(r["text"] for r in rows if r["name"] == "RUN_FREEZE.json")
    need(pin(freeze.encode()) == {"bytes": 70657,
         "sha256": "fdc2da24113ecbc25d3f887ac653b9130016e96c99efb622e6623a192aadd49f"},
         "fixed accepted run freeze")
    need(not os.path.lexists(ROOT) and not os.path.lexists(RUN), "fresh source and reserved run roots")
    os.mkdir(ROOT, 0o700)
    created = True
    S["created"] = True
    os.mkdir(ROOT / "runtime", 0o700)
    write_new(ROOT / "STAGE_OWNER.py", owner)
    for row in rows:
        destination = ROOT / row["name"]
        write_new(destination, row["text"].encode())
        S["source_files"].append(read_complete(destination, row["pin"]))
    need(not os.path.lexists(RUN), "reserved run root remained absent")
    fsync_dir(ROOT / "runtime")
    fsync_dir(ROOT)
    fsync_dir(ROOT.parent)
    S.update(passed=True, payload=pin(payload), compressed=pin(compressed),
             owner=pin(owner), reserved_run_root_created=False)
except BaseException as error:
    S["first_error"] = {"type": type(error).__name__, "message": str(error)}
finally:
    encoded = (json.dumps(S, sort_keys=True, indent=2) + "\n").encode()
    if created:
        try:
            write_new(ROOT / "STAGE_RECEIPT.json", encoded)
            fsync_dir(ROOT)
        except BaseException as error:
            S["passed"] = False
            S["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)})
    print(json.dumps(S, sort_keys=True), flush=True)
sys.exit(0 if S["passed"] and not S["cleanup_errors"] else 1)
