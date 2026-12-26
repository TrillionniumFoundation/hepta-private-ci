"""Create-only fixed PEN three-crate workspace and original locked sources; no subprocess."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import base64
import gzip
import io
import json
import os
import stat
import tarfile
import tomllib
import byte_inputs as bio

INFLATED_LIMIT = 128 * 1024 ** 2
MEMBER_LIMIT = 16 * 1024 ** 2
FILE_COUNT_LIMIT = 10000


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
