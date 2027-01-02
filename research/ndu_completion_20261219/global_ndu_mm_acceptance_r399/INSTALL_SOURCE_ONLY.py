"""Create-only metadata materialization; never import a candidate module."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path("/home/agent/ndu-r399-cell-mm-local30-source-v2")
with Path(sys.argv[1]).open("rb") as source:
    raw = source.read(512 * 1024 + 1)
if len(raw) > 512 * 1024 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
    raise ValueError("whole source packet pin/cap")
packet = json.loads(raw)
members = {}
for item in packet["files"]:
    data = item["content"].encode()
    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError("packet member pin: " + item["path"])
    if item["path"] in members:
        raise ValueError("duplicate packet member")
    members[item["path"]] = data
config = json.loads(members["CONFIG.json"])
if config["source_root"] != str(ROOT) or config["output_root"] != str(ROOT / "actual"):
    raise ValueError("exclusive task path contract")
selected = {name: members["runtime/" + name] for name in config["source_pins"]}
selected.update({"CONFIG.json": members["CONFIG.json"],
                 "EXECUTION_REQUEST.json": members["EXECUTION_REQUEST.json"],
                 "SOURCE_FREEZE.json": members["SOURCE_FREEZE.json"]})
os.mkdir(ROOT, 0o700)
receipts = []
for name, data in selected.items():
    if "/" in name or name in (".", "..") or len(data) > 32768:
        raise ValueError("fixed installation name/cap")
    first, written = None, 0
    fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        while written < len(data):
            count = os.write(fd, data[written:])
            if count <= 0:
                raise OSError("zero metadata write")
            written += count
        os.fsync(fd)
    except BaseException as error:
        first = error
    try:
        os.close(fd)
    except BaseException as error:
        if first is None:
            first = error
        else:
            first.add_note("close secondary: " + type(error).__name__ + ": " + str(error))
    if first is not None:
        raise first
    if (ROOT / name).read_bytes() != data:
        raise ValueError("installed full byte readback")
    receipts.append({"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
directory = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
first = None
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
        first.add_note("directory close secondary: " + type(error).__name__ + ": " + str(error))
if first is not None:
    raise first
print(json.dumps({"metadata_installed": receipts, "candidate_imports": 0, "candidate_calls": 0,
                  "actual_directory_exists": (ROOT / "actual").exists()}))
