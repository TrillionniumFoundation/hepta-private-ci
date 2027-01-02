"""Create-only materialization of a frozen readonly reader. No candidate import or execution."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

ROOT = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/f64_residual32_v2_readonly_recovery_source_v2")
started = time.monotonic()
def checkpoint():
    if time.monotonic() - started >= 20:
        raise TimeoutError("MATERIALIZE_20_SECONDS")
def alarm(signum, frame):
    raise TimeoutError("MATERIALIZE_20_SECONDS")
signal.signal(signal.SIGALRM, alarm)
signal.setitimer(signal.ITIMER_REAL, 20)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))
raw = sys.stdin.buffer.read(262145)
if len(raw) > 262144 or hashlib.sha256(raw).hexdigest() != sys.argv[1]:
    raise ValueError("EXACT_MATERIALIZATION_PACKET")
packet = json.loads(raw)
if packet["schema"] != "hepta.f64-v2.readonly-recovery-materialization.v2" or packet["root"] != str(ROOT):
    raise ValueError("FROZEN_ROOT")
files = packet["files"]
if len(files) != 12 or len({r["path"] for r in files}) != 12:
    raise ValueError("EXACT_TWELVE_FILES")
for row in files:
    checkpoint()
    name = row["path"]
    data = row["text"].encode("utf-8")
    if not name or "/" in name or name in {".", "..", "MATERIALIZATION_RECEIPT_V2.json"}:
        raise ValueError("FLAT_ALLOWED_NAME")
    if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("SOURCE_BYTES")
for path in reversed(ROOT.parent.parents):
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise ValueError("SYMLINK_OR_NON_DIRECTORY_PARENT")
if not stat.S_ISDIR(ROOT.parent.lstat().st_mode) or ROOT.parent.stat().st_uid != os.getuid():
    raise ValueError("OWNED_PARENT")
ROOT.mkdir(mode=0o700)
for row in files:
    checkpoint()
    with (ROOT / row["path"]).open("xb") as stream:
        stream.write(row["text"].encode("utf-8"))
        stream.flush()
        os.fsync(stream.fileno())
observed = []
for row in files:
    checkpoint()
    path = ROOT / row["path"]
    st = path.lstat()
    data = path.read_bytes()
    item = {"path": row["path"], "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid() or item != {k: row[k] for k in item}:
        raise ValueError("CREATED_IDENTITY")
    observed.append(item)
receipt = {"schema": "hepta.f64-v2.readonly-recovery-materialized.v2", "passed": True,
           "root": str(ROOT), "input_packet": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
           "files": observed, "candidate_calls": 0, "reader_calls": 0,
           "actual_originals_modified": False, "elapsed_seconds": time.monotonic() - started}
out = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
with (ROOT / "MATERIALIZATION_RECEIPT_V2.json").open("xb") as stream:
    stream.write(out)
    stream.flush()
    os.fsync(stream.fileno())
fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    os.fsync(fd)
finally:
    os.close(fd)
checkpoint()
print(json.dumps({"passed": True, "files": len(observed), "root": str(ROOT),
                  "receipt": {"bytes": len(out), "sha256": hashlib.sha256(out).hexdigest()},
                  "candidate_calls": 0, "reader_calls": 0}), flush=True)
checkpoint()
signal.setitimer(signal.ITIMER_REAL, 0)
checkpoint()
