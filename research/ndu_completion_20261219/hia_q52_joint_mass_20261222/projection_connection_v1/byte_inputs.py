"""Original byte gates, isolated exact-Q52 qualification roots and reduced explicit caps."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1")
SOURCE = ROOT / "source_v1"
PYTHON = Path("/usr/bin/python3.14")
GIT = Path("/usr/bin/git")
TREE_LIMIT = 128 * 1024 ** 2
FILE_LIMIT = 512 * 1024 ** 2
COUNT_LIMIT = 12000
METADATA_LIMIT = 32 * 1024 ** 2
READ_CAP = 4 * 1024 ** 3
READ_CALL_CAP = 32768
