"""Original owned lifecycle; deadline-aware, completion-spaced full disk samples."""
from hashlib import sha256
from pathlib import Path
import errno
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def owned_bytes(root):
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        require(not any((Path(directory) / name).is_symlink() for name in dirs), "owned_directory_symlink")
        for name in files:
            path = Path(directory) / name
            try:
                st = path.lstat()
            except FileNotFoundError:
