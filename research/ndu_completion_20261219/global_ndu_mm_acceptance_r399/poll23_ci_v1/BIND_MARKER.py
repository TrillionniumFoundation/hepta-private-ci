"""Create one exact marker after Root has published and read back the staged source."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

if len(sys.argv) != 4 or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
    raise ValueError("staged40commit requestSHA256 new-marker-file required")
source = Path(__file__).resolve().parent
raw = (source / "CI_REQUEST.json").read_bytes()
if len(raw) > 32768 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
    raise ValueError("exact reviewed request required")
request = json.loads(raw)
marker = {
    "schema": "hepta.poll23.github-marker.v1",
    "run_key": request["run_key"],
    "request_pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
    "source_commit": sys.argv[1],
    "normal_launch_authorized": True}
data = (json.dumps(marker, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
destination = Path(sys.argv[3])
first, fd = None, None
try:
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    offset = 0
    while offset < len(data):
        n = os.write(fd, data[offset:])
        if n <= 0:
            raise OSError("zero marker write")
        offset += n
    os.fsync(fd)
except BaseException as error:
    first = error
if fd is not None:
    try:
        os.close(fd)
    except BaseException as error:
        if first is None:
            first = error
        else:
            first.add_note("marker close secondary: " + repr(error))
if first is not None:
    raise first
directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    os.fsync(directory)
except BaseException as error:
    first = error
try:
    os.close(directory)
except BaseException as error:
    if first is None:
        first = error
    else:
        first.add_note("marker directory close secondary: " + repr(error))
if first is not None:
    raise first
if destination.read_bytes() != data:
    raise ValueError("marker complete byte readback")
print(json.dumps({"marker": str(destination), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                  "ordinary_refs_changed": False, "CI_started": False}))
