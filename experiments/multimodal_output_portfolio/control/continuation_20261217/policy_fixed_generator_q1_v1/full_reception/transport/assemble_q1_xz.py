"""Pure saved-byte reconstruction only; never imports or executes archive sources."""
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path
import resource
import signal
import stat
import time

ROOT = Path("/tmp/hepta_ndu_20261217")
CHUNKS = ROOT / "q1_xz_chunks"
HANDOFF = ROOT / "Q1_XZ_RECEPTION_HANDOFF.json"
XZ_OUT = ROOT / "q1_generator_originals_120.received.zip.xz"
ZIP_OUT = ROOT / "q1_generator_originals_120.received.zip"
REPORT = ROOT / "Q1_XZ_RECEPTION_AUDIT.json"
resource.setrlimit(resource.RLIMIT_CPU, (30, 32))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
signal.alarm(120)
START = time.monotonic()


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert 0 <= before.st_size <= cap
        blocks = []
        left = before.st_size
        while left:
            b = os.read(fd, min(left, 65536))
            assert b
            blocks.append(b)
            left -= len(b)
        assert not os.read(fd, 1)
        assert stamp(before) == stamp(os.fstat(fd))
        assert stamp(before) == stamp(os.stat(path, follow_symlinks=False))
        return b"".join(blocks)
    finally:
        os.close(fd)


handoff_raw = read_regular(HANDOFF, 1024 * 1024)
h = json.loads(handoff_raw)
assert h["host"] == "desktop"
assert h["path"] == "/home/qian-qi/HeptaRuntimeTasks/ndu-generator-q1-xz-20261218-v1/originals_120.zip.xz"
assert h["version"] == "2050:56918614:17715628:1797695252130933556:1797695252130933556"
assert h["size"] == 17715628 and h["sha256"] == "062af8a139ab7f8f0bb66e90a876c7a5a68bf95cb2d60b2fb1acd590948faf8b"
assert h["raw_zip"] == {"size": 22907415, "sha256": "d6dc671ca67b6043283f03094c516bbfcbba010c9933e5856b242b2f25b95c87"}
records = {m["index"]: m for m in h["received"]}
errors, batch_pins = [], []
for p in sorted(CHUNKS.glob("audit_batch_*.json")):
    raw = read_regular(p, 1024 * 1024)
    d = json.loads(raw)
    assert (d["host"], d["path"], d["version"]) == (h["host"], h["path"], h["version"])
    assert d["whole_size"] == h["size"] and d["whole_sha256"] == h["sha256"]
    batch_pins.append({"name": p.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    errors.extend(d["failures"])
    for m in d["received"]:
        i = m["index"]
        if i in records:
            for key in ("offset", "next_offset", "size", "version", "chunk_sha256", "eof"):
                assert records[i][key] == m[key]
        records[i] = m
assert set(records) == set(range(385))
assert not XZ_OUT.exists() and not ZIP_OUT.exists() and not REPORT.exists()
xz_sha = hashlib.sha256()
xz_git = hashlib.sha1(b"blob 17715628\0")
offset = 0
with XZ_OUT.open("xb") as out:
    for i in range(385):
        m = records[i]
        expected = 0 if i == 0 else 65535 + (i - 1) * 46080
        assert m["offset"] == expected == offset
        assert m["size"] == h["size"] and m["version"] == h["version"]
        raw_b64 = read_regular(CHUNKS / f"{i:04d}.b64", 100000)
        raw = base64.b64decode(b"".join(raw_b64.splitlines()), validate=True)
        expected_next = min(expected + (65535 if i == 0 else 46080), h["size"])
        assert len(raw) == expected_next - expected == m["next_offset"] - m["offset"]
        assert m["next_offset"] == expected_next and m["eof"] == (i == 384)
        assert hashlib.sha256(raw).hexdigest() == m["chunk_sha256"]
        out.write(raw)
        xz_sha.update(raw)
        xz_git.update(raw)
        offset = expected_next
    out.flush()
    os.fsync(out.fileno())
assert offset == h["size"] and xz_sha.hexdigest() == h["sha256"]

decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 * 1024 * 1024)
zip_sha = hashlib.sha256()
zip_git = hashlib.sha1(b"blob 22907415\0")
expanded = 0
with XZ_OUT.open("rb") as inp, ZIP_OUT.open("xb") as out:
    while not decoder.eof:
        block = inp.read(65536) if decoder.needs_input else b""
        assert block or not decoder.needs_input
        raw = decoder.decompress(block, max_length=min(65536, h["raw_zip"]["size"] - expanded + 1))
        expanded += len(raw)
        assert expanded <= h["raw_zip"]["size"]
        out.write(raw)
        zip_sha.update(raw)
        zip_git.update(raw)
    assert not decoder.unused_data and not inp.read(1)
    out.flush()
    os.fsync(out.fileno())
assert expanded == h["raw_zip"]["size"] and zip_sha.hexdigest() == h["raw_zip"]["sha256"]
report = {
    "schema": "hepta.q1.xz.normal-read-local-assembly.v1",
    "passed": True,
    "source": {key: h[key] for key in ("host", "path", "version", "size", "sha256")},
    "received_chunks": 385,
    "all_chunk_offset_version_length_sha_verified": True,
    "prior_root_chunks": len(h["received"]),
    "batch_metadata": batch_pins,
    "native_read_failures": errors,
    "xz": {"path": str(XZ_OUT), "bytes": offset, "sha256": xz_sha.hexdigest(), "git_blob": xz_git.hexdigest()},
    "raw_zip": {"path": str(ZIP_OUT), "bytes": expanded, "sha256": zip_sha.hexdigest(), "git_blob": zip_git.hexdigest()},
    "lzma_memory_limit_bytes": 64 * 1024 * 1024,
    "zip_sources_executed": False,
    "models_executed": False,
    "archive_member_validation": "delegated to reviewed saved-data receiver; not claimed here",
    "assembly_wall_seconds": time.monotonic() - START,
}
with REPORT.open("x", encoding="utf-8") as f:
    json.dump(report, f, indent=2, sort_keys=True)
    f.write("\n")
print(json.dumps({"passed": True, "received_chunks": 385, "xz": report["xz"], "raw_zip": report["raw_zip"],
                  "report": str(REPORT), "native_read_failures": len(errors)}, sort_keys=True))
