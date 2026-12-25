"""Materialize the fixed v16 source set; no build, model, network or old-tree writes."""
import hashlib, json, os, stat, sys, time
from pathlib import Path
ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16")
OLD = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v15/source_v1")
DEST = ROOT / "source_v1"
TRANS = ROOT / "transport_v1"
START = time.monotonic()
IO = {"read_calls": 0, "read_bytes": 0, "write_bytes": 0}
LIMIT = 8 * 1024 * 1024
DONE = []
CREATED = []
def check(ok, label):
    if not ok:
        raise RuntimeError(label)
    if time.monotonic() - START > 45:
        raise TimeoutError("fixed source preparation work limit")
def identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
def read(path, wanted):
    check(path.resolve(strict=True) == path, "canonical regular input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        check(stat.S_ISREG(before.st_mode) and before.st_size == wanted["bytes"],
              "regular exact input size")
        remaining = wanted["bytes"]
        chunks = []
        while remaining:
            check(IO["read_bytes"] + remaining <= LIMIT, "bounded complete source reads")
            block = os.read(fd, min(65536, remaining))
            IO["read_calls"] += 1
            check(bool(block), "unexpected source EOF")
            IO["read_bytes"] += len(block)
            chunks.append(block)
            remaining -= len(block)
        check(os.read(fd, 1) == b"", "source exact EOF")
        IO["read_calls"] += 1
        raw = b"".join(chunks)
        check(identity(before) == identity(os.fstat(fd)), "opened source identity stable")
        check(hashlib.sha256(raw).hexdigest() == wanted["sha256"], "source full SHA")
        return raw, identity(before)
    finally:
        os.close(fd)
def write(path, raw):
    check(path.parent.resolve(strict=True) == path.parent, "canonical output parent")
    check(IO["write_bytes"] + len(raw) <= 3 * 1024 * 1024, "bounded new source writes")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            check(n > 0, "write makes progress")
            IO["write_bytes"] += n
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
def main():
    check(len(sys.argv) == 3 and sys.argv[1].isdigit(), "exact map size/hash arguments")
    map_pin = {"bytes": int(sys.argv[1]), "sha256": sys.argv[2]}
    raw, _ = read(TRANS / "MATERIALIZATION_MAP.json", map_pin)
    plan = json.loads(raw)
    rows = plan["files"]
    check(len(rows) == 64 and sum(x["bytes"] for x in rows) == 2037903,
          "fixed complete materialization set")
