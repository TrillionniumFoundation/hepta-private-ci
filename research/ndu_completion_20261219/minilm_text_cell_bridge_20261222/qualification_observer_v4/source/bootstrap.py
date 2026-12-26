"""Small stdlib-only first gate; no local helper is loaded before its frozen bytes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file:" + str(path))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single_link_file:" + str(path))
