"""Original file gates; ROOT retains v2 inputs, SOURCE names the build-only successor."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2")
SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
PYTHON = Path("/usr/bin/python3.14")
GIT = Path("/usr/bin/git")
TREE_LIMIT = 128 * 1024 ** 2
FILE_LIMIT = 512 * 1024 ** 2
COUNT_LIMIT = 12000
METADATA_LIMIT = 32 * 1024 ** 2
READ_CAP = 8 * 1024 ** 3
READ_CALL_CAP = 200000
WRITE_CAP = 1024 ** 3
IO = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0, "write_calls": 0}
CLEANUP = []


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def check_time(deadline):
    require(time.monotonic() < deadline, "absolute_deadline")


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def close_one(stream, primary):
    try:
        stream.close()
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
        if primary is None:
            raise


def read_block(stream, amount, deadline):
    check_time(deadline)
    require(0 <= amount <= READ_CAP - IO["read_bytes"] and
            IO["read_calls"] < READ_CALL_CAP, "reserved_read_budget")
    IO["read_calls"] += 1
    data = stream.read(amount)
    IO["read_bytes"] += len(data)
    require(len(data) <= amount and IO["read_bytes"] <= READ_CAP, "actual_read_budget")
    return data


def read_file(path, deadline, limit=FILE_LIMIT, keep=False, dest=None, single=True):
    path = Path(path)
    check_time(deadline)
    require(path.resolve(strict=True) == path, "canonical_file")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and (before.st_nlink == 1 or not single),
            "ordinary_file_link_contract")
    require(0 <= before.st_size <= limit, "file_size_bound")
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    digest, chunks, total = sha256(), [], 0
    try:
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "opened_identity")
        while total < before.st_size:
            data = read_block(stream, min(1048576, before.st_size - total), deadline)
            require(data, "premature_file_eof")
            total += len(data)
            digest.update(data)
            if keep:
                chunks.append(data)
            if dest is not None:
                require(len(data) <= WRITE_CAP - IO["write_bytes"], "reserved_write_budget")
                count = dest.write(data)
                IO["write_bytes"] += count
                IO["write_calls"] += 1
                require(count == len(data), "complete_file_copy_write")
        require(read_block(stream, 1, deadline) == b"", "complete_file_eof")
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "read_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_one(stream, primary)
    require(stamp(path.lstat()) == stamp(before), "after_identity")
    return {"bytes": total, "sha256": digest.hexdigest()}, b"".join(chunks), list(stamp(before))


def file_identity(path, deadline, limit=FILE_LIMIT):
    return read_file(path, deadline, limit)[0]


def raw_file(path, deadline, limit=METADATA_LIMIT):
    return read_file(path, deadline, limit, keep=True)[1]


