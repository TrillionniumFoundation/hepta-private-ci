"""Materialize the fixed v14 source set; no build, model, network or old-tree writes."""
import hashlib, json, os, stat, sys, time
from pathlib import Path
ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v14")
OLD = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13/source_v1")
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
    check(len(rows) == 64 and sum(x["bytes"] for x in rows) == 1994152,
          "fixed complete materialization set")
    check(plan["target_root"] == str(DEST) and plan["create_only"] and plan["no_links"],
          "fixed destination and create-only source plan")
    check(len({x["relative"] for x in rows}) == 64, "unique names")
    check(DEST.resolve(strict=True) == DEST, "canonical prepared source directory")
    first = {}
    for row in rows:
        name = row["relative"]
        check(Path(name).name == name and row["destination"] == str(DEST / name),
              "one flat exact source destination")
        wanted = {"bytes": row["bytes"], "sha256": row["sha256"]}
        if row["source_kind"] == "unchanged_v13_payload":
            origin = OLD / name
            check(row["reuse_native_source"] == str(origin), "fixed original source")
            content, prior = read(origin, wanted)
            write(DEST / name, content)
            CREATED.append(name)
            check(identity(origin.lstat()) == prior, "original still unchanged")
        else:
            check(row["source_kind"] == "new_immutable_blob", "known source kind")
            _, first[name] = read(DEST / name, wanted)
        DONE.append(name)
    check(len(CREATED) == 52 and len(first) == 12, "fixed old/new split")
    actual = {}
    for row in rows:
        path = DEST / row["relative"]
        wanted = {"bytes": row["bytes"], "sha256": row["sha256"]}
        _, observed = read(path, wanted)
        if row["relative"] in first:
            check(observed == first[row["relative"]], "new supplied input unchanged")
        actual[row["relative"]] = wanted
    check({p.name for p in DEST.iterdir()} == set(actual), "exact final source directory")
    record = {"schema": "hepta.root.worker-v14.source-preparation.v1",
        "passed": True, "files": actual, "files_count": 64, "bytes": 1994152,
        "created_by_this_process": CREATED, "existing_new_inputs": sorted(first),
        "IO_before_receipt": dict(IO), "compiler_calls": 0, "model_calls": 0,
        "old_tree_writes": 0, "seconds_before_receipt": time.monotonic() - START}
    content = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
    write(TRANS / "PREPARED.json", content)
    pin = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    read(TRANS / "PREPARED.json", pin)
    print(json.dumps({"passed": True, "files": 64, "bytes": 1994152,
                     "receipt": pin, "IO": IO, "created": len(CREATED)}), flush=True)
if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        failure = {"schema": "hepta.root.worker-v14.source-preparation.failure.v1",
            "passed": False, "error": {"type": type(exc).__name__, "message": str(exc)},
            "completed_names": DONE, "created_names": CREATED, "IO": IO}
        raw = (json.dumps(failure, sort_keys=True) + "\n").encode()
        try:
            write(TRANS / "PREPARATION_FAILED.json", raw)
        except BaseException as later:
            failure["record_error"] = {"type": type(later).__name__, "message": str(later)}
        print(json.dumps(failure, sort_keys=True), flush=True)
        raise
