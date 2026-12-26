"""Original file gates reused for fixed MiniLM dependency deployment."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2")
SOURCE = ROOT / "source_v3"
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
