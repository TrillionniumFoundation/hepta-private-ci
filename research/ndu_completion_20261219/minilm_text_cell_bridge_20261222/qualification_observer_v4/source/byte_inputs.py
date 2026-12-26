"""Original file gates; ROOT retains v2 inputs, SOURCE names the build-only successor."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-282018-v2")
SOURCE = ROOT / "source_v1"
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

