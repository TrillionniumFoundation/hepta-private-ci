"""Verify already materialized v16 files and exact empty transport locks; no copying."""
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
        check(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid() and before.st_size == wanted["bytes"],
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
LOCK_NAMES = [".hepta-lock-2122f188ab02e7ac66c5112f",".hepta-lock-243ab7270a68824255f6d6e5",".hepta-lock-3f901e49b584841544a5b000",".hepta-lock-49bc623deb4e770f05941ce6",".hepta-lock-50a27b8b37d0baf49c5d8151",".hepta-lock-513ae9cd2e1245b467d1ec1c",".hepta-lock-994731806d1aeb7943def67c",".hepta-lock-a1812fa3f1e28a8fab188d4a",".hepta-lock-ad177c0602fcd6b28a5a5646",".hepta-lock-ca0c25850dec5b25a823bd9d"]
FAILURE_PIN = {"bytes": 3135, "sha256": "337bad9b59119e9386a48d72d3b9bdf7def0afafa36e4016793fd306b36e13b9"}
def main():
    check(len(sys.argv) == 3 and sys.argv[1].isdigit(), "exact map size/hash arguments")
    map_pin = {"bytes": int(sys.argv[1]), "sha256": sys.argv[2]}
    raw, _ = read(TRANS / "MATERIALIZATION_MAP.json", map_pin)
    plan = json.loads(raw)
    rows = plan["files"]
    check(len(rows) == 64 and sum(x["bytes"] for x in rows) == 2037903,
          "fixed complete materialization set")
    check(plan["target_root"] == str(DEST) and plan["create_only"] and plan["no_links"],
          "unchanged create-only source plan")
    check(len({x["relative"] for x in rows}) == 64, "unique source names")
    check(DEST.resolve(strict=True) == DEST, "canonical source directory")
    prior_raw, _ = read(TRANS / "PREPARATION_FAILED.json", FAILURE_PIN)
    prior = json.loads(prior_raw)
    check(prior["passed"] is False and prior["error"] ==
          {"type": "RuntimeError", "message": "exact final source directory"},
          "exact original preparation failure")
    check(len(prior["completed_names"]) == 64 and len(prior["created_names"]) == 53,
          "all source bytes completed before the exact-set failure")
    expected = {r["relative"] for r in rows}
    check(set(prior["completed_names"]) == expected, "complete original source names")
    check(len(LOCK_NAMES) == 10 and len(set(LOCK_NAMES)) == 10, "ten explicit transport locks")
    check({p.name for p in DEST.iterdir()} == expected | set(LOCK_NAMES),
          "exact source and transport entries before")
    empty = {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
    locks_first = {n: read(DEST / n, empty)[1] for n in LOCK_NAMES}
    actual, first, reused = {}, {}, 0
    for row in rows:
        name = row["relative"]
        check(Path(name).name == name and row["destination"] == str(DEST / name),
              "one flat exact source destination")
        wanted = {"bytes": row["bytes"], "sha256": row["sha256"]}
        if row["source_kind"] == "unchanged_v15_payload":
            origin = OLD / name
            check(row["reuse_native_source"] == str(origin), "fixed original source")
            _, origin_stamp = read(origin, wanted)
            check(identity(origin.lstat()) == origin_stamp, "original still unchanged")
            reused += 1
        else:
            check(row["source_kind"] == "new_immutable_blob", "known source kind")
        _, first[name] = read(DEST / name, wanted)
        actual[name] = wanted
        DONE.append(name)
    check(reused == 53, "fixed reuse count")
    for name, wanted in actual.items():
        _, current = read(DEST / name, wanted)
        check(current == first[name], "complete current source identity stable")
    for name, prior_stamp in locks_first.items():
        _, current = read(DEST / name, empty)
        check(current == prior_stamp, "transport lock remains empty and unchanged")
    check({p.name for p in DEST.iterdir()} == expected | set(LOCK_NAMES),
          "exact source and transport entries after")
    record = {"schema": "hepta.root.worker-v16.source-reconciliation.v1",
        "passed": True, "files": actual, "files_count": 64, "bytes": 2037903,
        "transport_lock_names": LOCK_NAMES, "transport_lock_identities": locks_first,
        "all_locks_regular_single_link_empty_same_owner": True,
        "prior_failure": FAILURE_PIN, "prior_H": "1a2af02673b-d253-29932",
        "native_source_writes": 0, "old_tree_writes": 0, "lock_writes": 0,
        "compiler_calls": 0, "model_calls": 0,
        "IO_before_receipt": dict(IO), "seconds_before_receipt": time.monotonic() - START}
    content = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
    write(TRANS / "RECONCILED.json", content)
    pin = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    read(TRANS / "RECONCILED.json", pin)
    print(json.dumps({"passed": True, "files": 64, "bytes": 2037903,
                     "empty_transport_locks": 10, "receipt": pin, "IO": IO}), flush=True)
if __name__ == "__main__":
    main()
