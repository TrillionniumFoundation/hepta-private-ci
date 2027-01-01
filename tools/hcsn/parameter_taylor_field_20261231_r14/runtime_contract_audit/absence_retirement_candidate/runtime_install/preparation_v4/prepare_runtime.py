#!/usr/bin/env python3
"""Create unactivated immutable R14 runtime copies; never import candidate code."""
import os
import signal
import time
START = time.monotonic()
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL, 30.0)
import resource
os.sched_setaffinity(0, {2})
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_CPU, (25, 26))
os.umask(0o077)
import hashlib
import json
from pathlib import Path
import stat
import sys
import traceback
import uuid

WORK = Path("/home/qian-qi/.local/state/hcsn-r14-runtime-package-20261231-v4")
PLAN_SHA = "adce9a672dcecbd67757e2470d7ad93180c2befb2e36375e2c30c99666f1cb71"
OUT = WORK / "preparation_v1"
RESULT = {
    "schema": "hepta.hcsn.r14.immutable-runtime-preparation-result.v1",
    "execution_id": str(uuid.uuid4()), "accepted": False, "stage": "bootstrap",
    "historical_scientific_result": "unknown", "historical_scientific_counts": None,
    "resource_state_proved": False, "activation_performed": False,
    "activation_ready": False, "active_before": {}, "active_after": {},
    "provider_calls": 0, "live_ledger_reads": 0, "live_ledger_writes": 0,
    "candidate_imports": 0, "old_entry_modifications": 0,
    "checks": {}, "source_before": {}, "source_after": {},
    "guard_before": {}, "guard_after": {}, "interpreters_before": [],
    "interpreters_after": [], "writes": [], "roots_created": [],
    "directory_listings": {}, "observed_entry_copies": [],
    "cost": {"source_read_attempts": 0, "source_read_completed": 0,
             "destination_write_attempts": 0, "destination_write_completed": 0,
             "destination_readbacks": 0, "bytes_copied": 0}
}
OUT_READY = False

def require(ok, message):
    if not ok:
        raise ValueError(message)

def check(name, ok):
    RESULT["checks"][name] = bool(ok)
    checkpoint()
    require(ok, "CHECK_FAILED:" + name)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def sha(body):
    return hashlib.sha256(body).hexdigest()

def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_JSON_KEY:" + key)
        result[key] = value
    return result

def parse(body):
    return json.loads(body, object_pairs_hook=unique)

def version(s):
    return {"device": s.st_dev, "inode": s.st_ino, "size": s.st_size,
            "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns,
            "mode": stat.S_IMODE(s.st_mode), "uid": s.st_uid, "nlink": s.st_nlink}

def checked_parent(path):
    p = Path(path)
    require(p.is_absolute() and ".." not in p.parts, "BAD_ABSOLUTE_PATH")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in p.parts[1:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
            s = os.fstat(fd)
            require(s.st_uid in (0, os.geteuid()) and not s.st_mode & 0o022,
                    "UNSAFE_PARENT:" + str(path))
        return fd
    except BaseException:
        os.close(fd)
        raise

def read_file(path, expected=None, cap=2097152):
    RESULT["cost"]["source_read_attempts"] += 1
    parent = checked_parent(path)
    fd = None
    try:
        fd = os.open(Path(path).name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and
                a.st_uid in (0, os.geteuid()) and not a.st_mode & 0o022 and a.st_size <= cap,
                "UNSAFE_FILE:" + str(path))
        parts = []
        n = 0
        while True:
            chunk = os.read(fd, min(65536, cap + 1 - n))
            if not chunk:
                break
            parts.append(chunk)
            n += len(chunk)
            require(n <= cap, "FILE_CAP:" + str(path))
        body = b"".join(parts)
        b = os.fstat(fd)
        require(version(a) == version(b) and len(body) == a.st_size, "FILE_CHANGED:" + str(path))
        record = dict(version(b), path=str(path), sha256=sha(body))
        if expected is not None:
            require(record["sha256"] == expected, "SOURCE_HASH_MISMATCH:" + str(path))
        RESULT["cost"]["source_read_completed"] += 1
        return body, record
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)

def fsync_dir(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def checkpoint():
    if not OUT_READY:
        return
    RESULT["elapsed_seconds"] = time.monotonic() - START
    body = (json.dumps(RESULT, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    temporary = OUT / "PROGRESS.next.json"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(body)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temporary, OUT / "PROGRESS.json")
    fsync_dir(OUT)

def create_exact(path, body, mode=0o400):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(body)
            stream.flush()
            os.fsync(fd)
        os.fchmod(fd, mode)
        os.fsync(fd)
    finally:
        os.close(fd)
    fsync_dir(Path(path).parent)

def interpreter(row):
    path = Path(row["path"])
    before = version(path.lstat())
    resolved = path.resolve(strict=True)
    require(resolved.is_absolute(), "INTERPRETER_RESOLUTION")
    body, rec = read_file(resolved, row["expected_sha256"], cap=67108864)
    require(before == version(path.lstat()) and path.resolve(strict=True) == resolved,
            "INTERPRETER_LINK_CHANGED")
    return {"role": row["role"], "requested_path": str(path),
            "requested_lstat": before, "resolved": rec,
            "expected_sha256": row["expected_sha256"],
            "newly_observed_only": row["expected_sha256"] is None}

def mount_record(path):
    target = str(Path(path).resolve(strict=True))
    matches = []
    with open("/proc/self/mountinfo", "r", encoding="utf-8") as stream:
        for line in stream:
            left, right = line.rstrip("\n").split(" - ", 1)
            fields = left.split()
            point = fields[4].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
            if target == point or target.startswith(point.rstrip("/") + "/"):
                matches.append((len(point), point, right.split()[0]))
    require(matches, "MOUNT_UNAVAILABLE")
    longest = max(x[0] for x in matches)
    selected = [x for x in matches if x[0] == longest]
    require(len(selected) == 1 and selected[0][2] not in ("tmpfs", "ramfs"), "NONPERSISTENT_MOUNT")
    return {"mount_point": selected[0][1], "filesystem": selected[0][2]}

def listing(root):
    files = []
    for current, dirs, names in os.walk(root, followlinks=False):
        for name in dirs:
            s = (Path(current) / name).lstat()
            require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid() and
                    stat.S_IMODE(s.st_mode) == 0o700, "UNSAFE_CREATED_DIRECTORY")
        for name in names:
            p = Path(current) / name
            require(stat.S_ISREG(p.lstat().st_mode), "UNEXPECTED_CREATED_OBJECT")
            files.append(str(p.relative_to(root)))
    return sorted(files)

def main():
    global OUT_READY
    require(len(sys.argv) == 2 and len(sys.argv[1]) == 64, "EXPECTED_SELF_SHA_REQUIRED")
    require(sys.flags.isolated and sys.dont_write_bytecode, "ISOLATED_PYTHON_REQUIRED")
    require(Path(__file__).absolute() == WORK / "prepare_runtime.py", "FIXED_SCRIPT_PATH")
    self_body, self_rec = read_file(__file__, sys.argv[1])
    plan_body, plan_rec = read_file(WORK / "PREPARE_PLAN.json", PLAN_SHA)
    plan = parse(plan_body)
    require(plan["schema"] == "hepta.hcsn.r14.immutable-runtime-preparation.v1",
            "PLAN_SCHEMA")
    require(plan["work_root"] == str(WORK) and plan["cpu"] == 2 and
            plan["activation"] is False and plan["provider_calls_allowed"] == 0 and
            plan["live_ledger_reads_allowed"] == 0 and plan["live_ledger_writes_allowed"] == 0 and
            plan["candidate_imports_allowed"] == 0 and plan["old_entry_modifications_allowed"] == 0,
            "PLAN_SCOPE")
    require(len(plan["files"]) == 70 and len(plan["guards"]) == 5 and
            len(plan["active_observations"]) == 2 and plan["activation_ready"] is False, "PLAN_SIZE")
    os.mkdir(OUT, 0o700)
    OUT_READY = True
    RESULT["source"] = self_rec
    RESULT["plan"] = plan_rec
    RESULT["host"] = os.uname().nodename
    RESULT["resources"] = {"affinity": sorted(os.sched_getaffinity(0)),
        "rlimit_as": resource.getrlimit(resource.RLIMIT_AS),
        "rlimit_cpu": resource.getrlimit(resource.RLIMIT_CPU),
        "alarm_seconds_initial": 30, "external_timeout_seconds": 35,
        "single_process": True}
    RESULT["stage"] = "read_all_original_and_candidate_sources"
    checkpoint()
    blobs = {}
    records = {}
    for row in plan["guards"]:
        body, rec = read_file(row["path"], row["sha256"])
        require(len(body) == row["bytes"], "GUARD_LENGTH")
        blobs[row["path"]] = body
        RESULT["guard_before"][row["role"]] = rec
    active_blobs = {}
    for row in plan["active_observations"]:
        body, rec = read_file(row["path"])
        active_blobs[row["path"]] = body
        RESULT["active_before"][row["path"]] = rec
        require(not any(root.encode() in body for root in plan["roots"].values()),
                "TARGET_REFERENCED_BY_ACTIVE_ENTRY")
    sidecar_parent = checked_parent(plan["active_sidecar"])
    try:
        try:
            os.stat(Path(plan["active_sidecar"]).name, dir_fd=sidecar_parent, follow_symlinks=False)
        except FileNotFoundError:
            RESULT["active_sidecar_absent_before"] = True
        else:
            raise ValueError("ACTIVE_SIDECAR_ALREADY_EXISTS")
    finally:
        os.close(sidecar_parent)
    require(len(plan["upstream_guards"]) == 114, "CURRENT_UPSTREAM_CLOSURE_SIZE")
    for path, pin in plan["upstream_guards"].items():
        body, rec = read_file(path, pin["sha256"])
        if "bytes" in pin:
            require(len(body) == pin["bytes"], "CURRENT_UPSTREAM_SOURCE_LENGTH")
        blobs[path], records[path] = body, rec
    old_control_row = next(x for x in plan["guards"] if x["role"] == "old_control_manifest")
    old_compute_row = next(x for x in plan["guards"] if x["role"] == "old_runtime_manifest")
    old_maps = {
        "control": (Path(old_control_row["path"]).parent, parse(blobs[old_control_row["path"]])["files"]),
        "compute": (Path(old_compute_row["path"]).parent, parse(blobs[old_compute_row["path"]])["files"])}
    for kind, (root, members) in old_maps.items():
        for name, expected in sorted(members.items()):
            require(Path(name).parts and not Path(name).is_absolute() and ".." not in Path(name).parts,
                    "MANIFEST_MEMBER_PATH")
            path = str(root / name)
            body, rec = read_file(path, expected)
            blobs[path], records[path] = body, rec
    for row in plan["files"]:
        path = row["source"]
        if row["reused"]:
            root, members = old_maps[row["kind"]]
            require(path == str(root / row["name"]) and members[row["name"]] == row["sha256"],
                    "REUSE_NOT_BOUND_TO_ORIGINAL_MANIFEST")
        body, rec = read_file(path, row["sha256"])
        blobs[path], records[path] = body, rec
        require(row["destination"] == str(Path(plan["roots"][row["kind"]]) / row["name"]),
                "DESTINATION_OUTSIDE_FIXED_ROOT")
    RESULT["source_before"] = records
    for row in plan["interpreters"]:
        RESULT["interpreters_before"].append(interpreter(row))
    global_path = next(x["path"] for x in plan["guards"] if x["role"] == "unchanged_global_map")
    global_map = parse(blobs[global_path])
    require(not any(root.encode() in blobs[global_path] for root in plan["roots"].values()),
            "TARGET_ALREADY_REGISTERED_IN_GLOBAL_MAP")
    check("retained_registry_and_observation",
          sha(canonical(global_map["original_routing"]["job_registry"])) ==
              plan["retained_registry_sha256"] and
          global_map["observation"]["sha256"] == plan["retained_observation_sha256"])
    control_rows = {x["name"]: x for x in plan["files"] if x["kind"] == "control"}
    compute_rows = {x["name"]: x for x in plan["files"] if x["kind"] == "compute"}
    control = parse(blobs[control_rows["CONTROL_MANIFEST.json"]["source"]])
    runtime = parse(blobs[compute_rows["runtime-files.json"]["source"]])
    unsigned = {k: v for k, v in control.items() if k != "sha256"}
    check("complete_control_manifest",
          len(control["files"]) == 34 and
          {n: r["sha256"] for n, r in control_rows.items() if n.endswith(".py")} == control["files"] and
          control["directory"] == plan["roots"]["control"] and
          sha(b"hepta.colab.control-closure.v1\x00" + canonical(unsigned)) == control["sha256"])
    check("complete_compute_manifest",
          len(runtime["files"]) == 29 and
          {n: r["sha256"] for n, r in compute_rows.items()
           if n not in ("runtime-files.json", "bootstrap_fixed.py")} == runtime["files"])
    check("all_sources_verified_before_copy",
          len(plan["files"]) == 70 and
          sum(1 for x in plan["files"] if x["reused"] and x["kind"] == "control") == 29 and
          sum(1 for x in plan["files"] if x["reused"] and x["kind"] == "compute") == 24)
    RESULT["capacity_before"] = {}
    for kind, root_text in plan["roots"].items():
        root = Path(root_text)
        require(not os.path.lexists(root), "DESTINATION_ALREADY_EXISTS:" + str(root))
        parent_fd = checked_parent(root)
        os.close(parent_fd)
        fs = os.statvfs(root.parent)
        free = fs.f_bavail * fs.f_frsize
        RESULT["capacity_before"][kind] = {"available_bytes": free, "mount": mount_record(root.parent)}
        require(free >= plan["limits"]["min_free_bytes"], "CAPACITY_GATE")
    RESULT["stage"] = "exclusive_copy_no_activation"
    checkpoint()
    for kind, root_text in plan["roots"].items():
        root = Path(root_text)
        os.mkdir(root, 0o700)
        RESULT["roots_created"].append(str(root))
        fsync_dir(root.parent)
        checkpoint()
    for row in plan["files"]:
        target = Path(row["destination"])
        for ancestor in reversed(target.relative_to(Path(plan["roots"][row["kind"]])).parents):
            if str(ancestor) == ".":
                continue
            directory = Path(plan["roots"][row["kind"]]) / ancestor
            if not directory.exists():
                os.mkdir(directory, 0o700)
                fsync_dir(directory.parent)
        event = {"destination": str(target), "source": row["source"],
                 "expected_sha256": row["sha256"], "reused": row["reused"],
                 "attempted": True, "completed": False}
        RESULT["writes"].append(event)
        RESULT["cost"]["destination_write_attempts"] += 1
        checkpoint()
        body = blobs[row["source"]]
        create_exact(target, body)
        actual, rec = read_file(target, row["sha256"])
        require(actual == body and rec["mode"] == 0o400 and rec["uid"] == os.geteuid(),
                "DESTINATION_READBACK")
        event["readback"] = rec
        event["completed"] = True
        RESULT["cost"]["destination_write_completed"] += 1
        RESULT["cost"]["destination_readbacks"] += 1
        RESULT["cost"]["bytes_copied"] += len(body)
        checkpoint()
    for kind, root_text in plan["roots"].items():
        names = listing(Path(root_text))
        RESULT["directory_listings"][kind] = names
        require(names == sorted(x["name"] for x in plan["files"] if x["kind"] == kind),
                "EXACT_DIRECTORY_LISTING:" + kind)
    retained = OUT / "observed_entries_before"
    os.mkdir(retained, 0o700)
    for row in plan["active_observations"]:
        target = retained / Path(row["path"]).name
        body = active_blobs[row["path"]]
        create_exact(target, body)
        actual, rec = read_file(target, sha(body))
        require(actual == body, "OBSERVED_ENTRY_COPY")
        RESULT["observed_entry_copies"].append(rec)
    RESULT["stage"] = "bookend_all_original_and_prepared_bytes"
    checkpoint()
    for path, before in records.items():
        _, after = read_file(path, before["sha256"])
        require(before == after, "SOURCE_BOOKEND_CHANGED:" + path)
        RESULT["source_after"][path] = after
    for row in plan["guards"]:
        _, after = read_file(row["path"], row["sha256"])
        require(after == RESULT["guard_before"][row["role"]], "GUARD_BOOKEND_CHANGED")
        RESULT["guard_after"][row["role"]] = after
    for row in plan["interpreters"]:
        RESULT["interpreters_after"].append(interpreter(row))
    for row in plan["active_observations"]:
        body, rec = read_file(row["path"])
        RESULT["active_after"][row["path"]] = rec
        require(not any(root.encode() in body for root in plan["roots"].values()),
                "TARGET_BECAME_REFERENCED_BY_ACTIVE_ENTRY")
    RESULT["active_entry_bookends_equal"] = RESULT["active_before"] == RESULT["active_after"]
    sidecar_parent = checked_parent(plan["active_sidecar"])
    try:
        try:
            os.stat(Path(plan["active_sidecar"]).name, dir_fd=sidecar_parent, follow_symlinks=False)
        except FileNotFoundError:
            RESULT["active_sidecar_absent_after"] = True
        else:
            raise ValueError("ACTIVE_SIDECAR_APPEARED")
    finally:
        os.close(sidecar_parent)
    check("interpreters_unchanged", RESULT["interpreters_before"] == RESULT["interpreters_after"])
    for event in RESULT["writes"]:
        _, after = read_file(event["destination"], event["expected_sha256"])
        require(event["readback"] == after, "DESTINATION_BOOKEND_CHANGED")
        event["final_readback"] = after
    check("seventy_complete_readbacks",
          len(RESULT["writes"]) == 70 and all(x["completed"] for x in RESULT["writes"]) and
          RESULT["cost"]["destination_readbacks"] == 70)
    check("all_old_source_config_bookends", len(RESULT["guard_after"]) == 5 and
          RESULT["source_before"] == RESULT["source_after"])
    check("no_runtime_activation_or_provider_effect",
          RESULT["activation_performed"] is False and RESULT["activation_ready"] is False and
          RESULT["active_sidecar_absent_before"] and RESULT["active_sidecar_absent_after"] and
          RESULT["provider_calls"] == RESULT["live_ledger_reads"] ==
          RESULT["live_ledger_writes"] == RESULT["candidate_imports"] ==
          RESULT["old_entry_modifications"] == 0)
    check("resource_contract", sorted(os.sched_getaffinity(0)) == [2] and
          resource.getrlimit(resource.RLIMIT_AS) == (268435456, 268435456) and
          time.monotonic() - START < 30)
    RESULT["accepted"] = all(RESULT["checks"].values()) and len(RESULT["checks"]) == 9
    require(RESULT["accepted"], "INCOMPLETE_FINAL_CHECKS")
    _, self_after = read_file(__file__, sys.argv[1])
    _, plan_after = read_file(WORK / "PREPARE_PLAN.json", PLAN_SHA)
    require(self_after == self_rec and plan_after == plan_rec, "EXECUTION_SOURCE_CHANGED")
    RESULT["source_after_execution"] = self_after
    RESULT["plan_after_execution"] = plan_after
    RESULT["stage"] = "complete_unactivated"
    return 0

code = 2
try:
    code = main()
except BaseException as exc:
    RESULT["accepted"] = False
    RESULT["failure"] = {"type": type(exc).__name__, "message": str(exc),
                         "traceback": traceback.format_exc()}
finally:
    RESULT["elapsed_seconds"] = time.monotonic() - START
    RESULT["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if OUT_READY:
        try:
            checkpoint()
            body = (json.dumps(RESULT, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
            create_exact(OUT / "PREPARATION_RECEIPT.json", body)
            print(json.dumps({"accepted": RESULT["accepted"], "execution_id": RESULT["execution_id"],
                "result": str(OUT / "PREPARATION_RECEIPT.json"), "bytes": len(body),
                "sha256": sha(body), "elapsed_seconds": RESULT["elapsed_seconds"],
                "checks": RESULT["checks"], "failure": RESULT.get("failure")}, sort_keys=True))
        except BaseException as exc:
            code = 2
            print(json.dumps({"accepted": False, "archive_failure": str(exc),
                              "partial_receipt": str(OUT / "PROGRESS.json")}))
    else:
        print(json.dumps(RESULT, sort_keys=True))
raise SystemExit(code)
