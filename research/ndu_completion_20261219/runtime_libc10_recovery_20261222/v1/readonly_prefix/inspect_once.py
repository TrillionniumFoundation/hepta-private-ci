"""Read-only local-header inspection of one pinned saved prefix; never writes recovered bytes."""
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

PREFIX = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v1/wheels/torch-2.14.0+cpu-cp314-cp314-manylinux_2_28_x86_64.whl.part")
SIZE = 103809024
SHA = "0031a183fba66152b3c130e2a4ca905ed1f7e73fbcb996c41ecf76c611e04340"
TARGET = "torch/lib/libc10.so"
TARGET_SIZE = 1553824
TARGET_SHA = "9c142dbe5f1c5291e57605586bf22eaa07cd27da720825b1cf02fc2f6eb8047e"
BEGAN, CPU = time.monotonic(), time.process_time_ns()
read_bytes, headers, header_bytes = 0, 0, 0


def need(ok, name):
    if not ok:
        raise ValueError(name)


def check(final=False):
    need(time.monotonic() - BEGAN < (55 if final else 45), "readonly_prefix_deadline")


def sig(st):
    return tuple(getattr(st, k) for k in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read(stream, pos, count):
    global read_bytes
    check()
    need(0 <= pos <= SIZE and 0 <= count <= 65536 and pos + count <= SIZE
         and read_bytes + count <= 256 << 20, "bounded_fixed_block_read")
    stream.seek(pos)
    raw = stream.read(count)
    read_bytes += len(raw)
    need(len(raw) == count, "complete_prefix_read")
    return raw


def whole_hash(stream):
    digest = hashlib.sha256()
    for pos in range(0, SIZE, 65536):
        digest.update(read(stream, pos, min(65536, SIZE - pos)))
    need(digest.hexdigest() == SHA, "whole_original_prefix_sha")


def target_bytes(stream, offset, size, expanded, method, crc):
    need(expanded == TARGET_SIZE and size <= 4 << 20 and offset + size <= SIZE, "complete_bounded_target")
    dec = zlib.decompressobj(-15) if method == 8 else None
    digest, checksum, expanded_seen = hashlib.sha256(), 0, 0
    for pos in range(offset, offset + size, 65536):
        raw = read(stream, pos, min(65536, offset + size - pos))
        value = dec.decompress(raw, TARGET_SIZE - expanded_seen + 1) if dec else raw
        expanded_seen += len(value)
        need(expanded_seen <= TARGET_SIZE and (dec is None or not dec.unconsumed_tail), "bounded_target_expansion")
        digest.update(value)
        checksum = zlib.crc32(value, checksum)
        if dec is not None:
            need(not dec.unused_data, "no_trailing_compressed_target")
    need(dec is None or (dec.eof and not dec.unused_data and not dec.unconsumed_tail), "complete_raw_deflate")
    need(expanded_seen == TARGET_SIZE and checksum & 0xFFFFFFFF == crc
         and digest.hexdigest() == TARGET_SHA, "exact_original_library_sha_and_crc")
    return dict(bytes=expanded_seen, sha256=digest.hexdigest(), crc32=checksum & 0xFFFFFFFF)


def scan(stream):
    global headers, header_bytes
    names, pos, previous_end, found, end_reason = set(), 0, 0, None, None
    while pos + 30 <= SIZE:
        need(headers < 20000 and pos >= previous_end, "header_count_and_nonoverlap")
        magic, version, flags, method, mt, md, crc, size, expanded, namesz, extrasz = struct.unpack(
            "<IHHHHHIIIHH", read(stream, pos, 30))
        need(magic == 0x04034B50, "unhandled_nonlocal_record")
        need(version <= 20 and flags & ~(2 | 4 | 2048) == 0 and method in (0, 8)
             and size != 0xFFFFFFFF and expanded != 0xFFFFFFFF,
             "unsupported_ZIP64_descriptor_encryption_or_method")
        need(0 < namesz <= 4096 and extrasz <= 65535, "local_name_and_extra_bound")
        header_bytes += 30 + namesz + extrasz
        need(header_bytes <= 8 << 20, "total_local_header_byte_cap")
        name = read(stream, pos + 30, namesz).decode("utf-8" if flags & 2048 else "cp437")
        extra = read(stream, pos + 30 + namesz, extrasz)
        need(name not in names and not name.startswith("/") and ".." not in name.split("/")
             and "\x00" not in name, "duplicate_or_unsafe_member_name")
        names.add(name)
        cursor = 0
        while cursor < len(extra):
            need(cursor + 4 <= len(extra), "complete_extra_header")
            kind, n = struct.unpack_from("<HH", extra, cursor)
            cursor += 4
            need(cursor + n <= len(extra) and kind != 1, "unsupported_ZIP64_or_truncated_extra")
            cursor += n
        data_offset, headers = pos + 30 + namesz + extrasz, headers + 1
        need(data_offset <= SIZE, "complete_local_header")
        end = data_offset + size
        if end > SIZE:
            end_reason = dict(kind="trailing_member_not_complete_in_saved_prefix", name=name,
                              header_offset=pos, declared_end=end, prefix_end=SIZE)
            break
        if name == TARGET:
            need(found is None, "duplicate_target")
            found = dict(header_offset=pos, data_offset=data_offset, compressed_bytes=size,
                         expanded_bytes=expanded, method=method,
                         observed=target_bytes(stream, data_offset, size, expanded, method, crc))
        previous_end, pos = end, end
    else:
        end_reason = dict(kind="prefix_boundary", next_header_offset=pos, remaining_bytes=SIZE - pos)
    need(found is not None, "target_not_in_complete_inspected_members")
    return found, end_reason


def main():
    result = dict(passed=False, errors=[], scope="Only pinned prefix local headers and exact target bytes.",
                  prefix=dict(path=str(PREFIX), bytes=SIZE, sha256=SHA),
                  complete_wheel_attested=False, central_directory_checked=False,
                  whole_archive_uniqueness_proved=False, target_written=False,
                  runtime_paths_modified=False, downloads=0, installations=0, model_calls=0)
    try:
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
             "isolated_stdlib_only")
        need(PREFIX.resolve(strict=True) == PREFIX, "canonical_saved_prefix")
        before = PREFIX.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == SIZE,
             "fixed_regular_prefix")
        with PREFIX.open("rb") as stream:
            need(sig(os.fstat(stream.fileno())) == sig(before), "opened_prefix_identity")
            whole_hash(stream)
            found, end_reason = scan(stream)
            whole_hash(stream)
            need(sig(os.fstat(stream.fileno())) == sig(before), "opened_prefix_stable")
        need(sig(PREFIX.lstat()) == sig(before), "saved_prefix_stable")
        result.update(passed=True, target=found, scan_end=end_reason,
                      checked_prefix_header_names_unique=True, checked_prefix_extents_nonoverlapping=True,
                      source_device=before.st_dev, source_inode=before.st_ino, source_nlink=before.st_nlink)
    except BaseException:
        result["errors"].append(traceback.format_exc())
    result.update(actual_prefix_read_bytes=read_bytes, local_headers=headers, local_header_bytes=header_bytes,
                  wall_before_stdout_ns=int((time.monotonic() - BEGAN) * 1e9), cpu_before_stdout_ns=time.process_time_ns() - CPU)
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    need(len(raw.encode()) <= 16384, "bounded_complete_stdout")
    check(final=True)
    print(raw, end="", flush=True)
    check(final=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
