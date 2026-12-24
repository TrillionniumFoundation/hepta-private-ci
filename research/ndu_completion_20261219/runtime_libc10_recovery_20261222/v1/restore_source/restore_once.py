"""Restore one missing pinned shared library; no package install or model."""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import traceback
import zlib

SOURCE = Path("/home/qian-qi/.cache/ndu-runtime-libc10-recovery-source-282018167c22-v1")
OUT = Path("/home/qian-qi/.cache/ndu-runtime-libc10-recovery-result-282018167c22-v1")
PREFIX = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v1/wheels/torch-2.14.0+cpu-cp314-cp314-manylinux_2_28_x86_64.whl.part")
DEST = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages/torch/lib/libc10.so")
SIZE, PREFIX_SHA = 103809024, "0031a183fba66152b3c130e2a4ca905ed1f7e73fbcb996c41ecf76c611e04340"
LIB_SIZE, LIB_SHA = 1553824, "9c142dbe5f1c5291e57605586bf22eaa07cd27da720825b1cf02fc2f6eb8047e"
HEADER, DATA, COMPRESSED, CRC = 36049579, 36049628, 541535, 1281767120
BEGAN, CPU = time.monotonic_ns(), time.process_time_ns()
READ_BYTES = 0

def need(ok, label):
    if not ok:
        raise ValueError(label)

def deadline(final=False):
    need(time.monotonic_ns() - BEGAN < (55 if final else 45) * 1000000000, "restoration_deadline")

def signature(st):
    return {k: getattr(st, k) for k in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")}

def read(stream, count):
    global READ_BYTES
    deadline()
    need(0 <= count <= 65536 and READ_BYTES + count <= 256 << 20, "fixed_read_budget")
    value = stream.read(count)
    READ_BYTES += len(value)
    need(len(value) == count, "complete_fixed_read")
    return value

def prefix_hash(stream):
    stream.seek(0)
    h = hashlib.sha256()
    for offset in range(0, SIZE, 65536):
        h.update(read(stream, min(65536, SIZE - offset)))
    need(h.hexdigest() == PREFIX_SHA, "unchanged_full_saved_prefix")

def source_identity(path):
    raw = path.read_bytes()
    need(len(raw) <= 65536 and path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, "small_regular_source")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def save(path, data):
    raw = (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 65536, "bounded_metadata")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, "metadata_readback")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def main():
    result = dict(schema="hepta.runtime.libc10-restoration.v1", passed=False, target_written=False,
        target_path=str(DEST), preserved_old_nlink_observation=3, new_required_nlink=1,
        chosen_restore_mode=0o755, original_mode_not_inferred=True, restored_target=None,
        prefix=dict(path=str(PREFIX), bytes=SIZE, sha256=PREFIX_SHA),
        source_location=dict(header_offset=HEADER, data_offset=DATA, compressed_bytes=COMPRESSED, crc32=CRC),
        complete_wheel_verified=False, downloads=0, installations=0, hardlinks_created=0,
        model_calls=0, reverse_API_calls=0, failure=None)
    OUT.mkdir()
    try:
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1, "isolated_stdlib_no_bytecode")
        need(len(sys.argv) == 3, "script_and_plan_SHA_arguments")
        before_sources = {n: source_identity(SOURCE / n) for n in ("restore_once.py", "PLAN.json")}
        need(before_sources["restore_once.py"]["sha256"] == sys.argv[1] and before_sources["PLAN.json"]["sha256"] == sys.argv[2], "published_source_pins")
        need(PREFIX.resolve(strict=True) == PREFIX and DEST.parent.resolve(strict=True) == DEST.parent, "canonical_paths")
        need(not os.path.lexists(DEST), "destination_must_be_absent")
        before = PREFIX.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == SIZE, "original_regular_prefix")
        with PREFIX.open("rb") as stream:
            need(signature(os.fstat(stream.fileno())) == signature(before), "opened_prefix_identity")
            prefix_hash(stream)
            stream.seek(HEADER)
            raw_header = read(stream, DATA - HEADER)
            magic, version, flags, method, mt, md, crc, compressed, expanded, name_bytes, extra_bytes = struct.unpack("<IHHHHHIIIHH", raw_header[:30])
            need(magic == 0x04034B50 and version <= 20 and flags & ~(2 | 4 | 2048) == 0
                 and method == 8 and crc == CRC and compressed == COMPRESSED and expanded == LIB_SIZE
                 and name_bytes == 19 and extra_bytes == 0 and raw_header[30:] == b"torch/lib/libc10.so", "exact_reviewed_local_header")
            decompressor, material = zlib.decompressobj(-15), bytearray()
            for offset in range(0, COMPRESSED, 65536):
                chunk = read(stream, min(65536, COMPRESSED - offset))
                material.extend(decompressor.decompress(chunk, LIB_SIZE - len(material) + 1))
                need(len(material) <= LIB_SIZE and not decompressor.unused_data and not decompressor.unconsumed_tail, "bounded_member_expansion")
            need(decompressor.eof and len(material) == LIB_SIZE and zlib.crc32(material) & 0xFFFFFFFF == CRC
                 and hashlib.sha256(material).hexdigest() == LIB_SHA, "original_library_bytes")
            prefix_hash(stream)
            need(signature(os.fstat(stream.fileno())) == signature(before), "opened_prefix_unchanged")
        need(signature(PREFIX.lstat()) == signature(before), "path_prefix_unchanged")
        deadline()
        fd = os.open(DEST, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o755)
        result["target_written"] = True
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o755)
            need(stream.write(material) == LIB_SIZE, "complete_library_write")
            stream.flush()
            os.fsync(stream.fileno())
            written = os.fstat(stream.fileno())
            need(stat.S_ISREG(written.st_mode) and written.st_nlink == 1 and written.st_size == LIB_SIZE, "new_single_link_library")
        directory = os.open(DEST.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        after = DEST.lstat()
        need(signature(after) == signature(written), "restored_inode_unchanged_after_close")
        h = hashlib.sha256()
        with DEST.open("rb") as stream:
            need(signature(os.fstat(stream.fileno())) == signature(after), "opened_restored_inode")
            for offset in range(0, LIB_SIZE, 65536):
                h.update(read(stream, min(65536, LIB_SIZE - offset)))
            need(stream.read(1) == b"" and signature(os.fstat(stream.fileno())) == signature(after), "restored_full_EOF")
        need(h.hexdigest() == LIB_SHA and signature(DEST.lstat()) == signature(after), "restored_exact_SHA")
        after_sources = {n: source_identity(SOURCE / n) for n in before_sources}
        need(after_sources == before_sources and signature(PREFIX.lstat()) == signature(before), "source_and_prefix_stable")
        result.update(passed=True, restored_target=dict(bytes=LIB_SIZE, sha256=LIB_SHA, signature=signature(after)),
            source_before=before_sources, source_after=after_sources,
            prefix_signature_before=signature(before), prefix_signature_after=signature(PREFIX.lstat()))
    except BaseException:
        result["failure"] = traceback.format_exc()
    result.update(explicit_data_read_bytes=READ_BYTES, wall_before_result_ns=time.monotonic_ns()-BEGAN,
                  cpu_before_result_ns=time.process_time_ns()-CPU)
    pin = save(OUT / "RESULT.json", result)
    manifest = save(OUT / "MANIFEST.json", dict(schema="hepta.runtime.libc10-restoration-manifest.v1", files={"RESULT.json": pin}))
    directory = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    deadline(final=True)
    print(json.dumps(dict(passed=result["passed"], target_written=result["target_written"],
        result=pin, manifest=manifest, output=str(OUT), failure=result["failure"],
        requires_actual_H_exit_and_complete_streams=True), sort_keys=True, separators=(",", ":")), flush=True)
    deadline(final=True)
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
