"""Verify only the ten explicitly planned existing input prefixes; no network or model."""
import hashlib, json, os, resource, shutil, stat, sys, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
OUT = TASK / "verify_01"
MODEL_OLD = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6")
EPIC_OLD = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-original-get-20261218-v1/get_01")
CHUNK = 1048576
CREATED = False
USED = 0
R = {"schema": "hepta.fixed-inputs.prefix-verification.v1", "prefixes": [],
     "prefixes_verified": False, "immutable_lease": False, "network_requests": 0,
     "old_file_payloads_written": False, "model_loaded": False, "encoder_accepted": False,
     "full_model_verified": False, "all_epic16_verified": False, "automatic_next_stage": False}

def need(condition, message):
    if not condition:
        raise RuntimeError(message)

def checkpoint():
    need(time.monotonic() < DEADLINE, "SHARED_840_SECOND_DEADLINE")

def error(exc):
    return {"type": type(exc).__name__, "message": str(exc)[:512]}

def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode()

def fingerprint(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink]

def read_small(path, bound):
    need(path.is_absolute() and path.resolve() == path, "CANONICAL_INPUT")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= bound, "SMALL_REGULAR_INPUT")
        data = bytearray()
        while len(data) <= bound:
            checkpoint()
            part = os.read(fd, min(CHUNK, bound + 1 - len(data)))
            if not part:
                break
            data.extend(part)
        after = os.fstat(fd)
        need(len(data) == before.st_size and len(data) <= bound and fingerprint(before) == fingerprint(after)
             and fingerprint(after) == fingerprint(os.stat(path, follow_symlinks=False)), "SMALL_INPUT_CHANGED")
        return bytes(data), fingerprint(after)
    finally:
        os.close(fd)

def save(name, raw):
    global USED
    need(CREATED and len(raw) <= 262144 and USED + len(raw) <= 1048576, "METADATA_CAP")
    USED += len(raw)
    path = OUT / name
    tmp = path.with_name(path.name + ".preparing")
    with tmp.open("xb") as f:
        need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, path)

def resource_state(plan):
    membership = Path("/proc/self/cgroup").read_text()
    entries = [v.split(":", 2)[2] for v in membership.splitlines() if v.startswith("0::")]
    mounts = [v.split() for v in Path("/proc/self/mountinfo").read_text().splitlines() if " - cgroup2 " in v]
    need(len(entries) == 1 and any(v[3:5] == ["/", "/sys/fs/cgroup"] for v in mounts), "CGROUP_LAYOUT")
    leaf = Path("/sys/fs/cgroup") / entries[0].lstrip("/")
    need(leaf.resolve().is_relative_to(Path("/sys/fs/cgroup")), "CGROUP_PATH")
    mem, cpu = (leaf/"memory.max").read_text().strip(), (leaf/"cpu.max").read_text().strip()
    quota, period = cpu.split()
    need(mem == str(1073741824) and quota != "max" and int(quota) == int(period), "ONE_GIB_ONE_CPU")
    limits = {str(k): resource.getrlimit(k) for k in (resource.RLIMIT_AS, resource.RLIMIT_CPU, resource.RLIMIT_FSIZE)}
    fsize = resource.getrlimit(resource.RLIMIT_FSIZE)[0]
    need(fsize == resource.RLIM_INFINITY or fsize >= 1488915288, "COMPLETE_FINAL_WEIGHT_FSIZE")
    free = shutil.disk_usage(TASK).free
    need(free >= plan["new_resources"]["new_payload_storage_bytes"] + 1073741824, "PLANNED_PAYLOAD_DISK")
    need(membership == Path("/proc/self/cgroup").read_text(), "CGROUP_CHANGED")
    return {"cgroup_membership": membership, "memory_max": mem, "cpu_max": cpu,
            "rlimits_unchanged": limits, "free_disk_bytes": free, "disk_reserved": False}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def check_plan(p):
    need(p["schema"] == "hepta.fixed-model-and-epic16.persistent-extents.v1"
         and p["task"] == str(TASK), "PLAN_SCHEMA")
    objects, prefixes, extents, phases = (p[k] for k in ("objects", "prefixes", "extents", "phases"))
    need((len(objects), len(prefixes), len(extents), len(phases)) == (31, 10, 306, 20), "FROZEN_COUNTS")
    by_prefix = {x["id"]: x for x in prefixes}
    by_extent = {x["id"]: x for x in extents}
    need(len(by_prefix) == 10 and len(by_extent) == 306, "UNIQUE_IDS")
    for i, obj in enumerate(objects):
        need(type(obj["bytes"]) is int and obj["bytes"] > 0 and obj["object_index"] == i, "OBJECT_NUMBER")
        prefix = by_prefix.get(obj["prefix_id"])
        need(prefix is None or prefix["object_index"] == i, "PREFIX_OBJECT_BINDING")
        cursor = prefix["bytes"] if prefix else 0
        need(type(cursor) is int and 0 <= cursor <= obj["bytes"], "PREFIX_BOUNDS")
        for key in obj["extent_ids"]:
            e = by_extent[key]
            need(all(type(e[k]) is int for k in ("first", "last", "bytes", "object_index", "total_bytes")),
                 "EXTENT_INTEGERS")
            need(e["object_index"] == i and e["first"] == cursor and e["total_bytes"] == obj["bytes"]
                 and e["bytes"] == e["last"] - e["first"] + 1 and 0 < e["bytes"] <= 8388608,
                 "NO_GAP_OR_OVERLAP")
            cursor = e["last"] + 1
        need(cursor == obj["bytes"], "FULL_OBJECT_COVERAGE")
    used = []
    for phase in phases:
        ids = phase["extent_ids"]
        need(0 < len(ids) <= 16 and phase["max_network_threads"] == 2
             and sum(by_extent[k]["bytes"] for k in ids) == phase["body_bytes"] <= 134217728,
             "FIXED_PHASE_LIMIT")
        used.extend(ids)
    need(len(used) == 306 and set(used) == set(by_extent), "EXACTLY_ONCE_PHASE_PLAN")
    need(sum(x["bytes"] for x in prefixes) == 1077242946 and
         sum(x["bytes"] for x in extents) == 2404952457 and
         sum(x["bytes"] for x in objects) == 3482195403, "FULL_FROZEN_TOTALS")

def bind_old_receipts(plan):
    originals, parsed = {}, {}
    paths = {"model_stream_v6": MODEL_OLD / "asset_stage_v1/asset_receipt.json",
             "epic16_get_v1": EPIC_OLD / "receipt.json"}
    for key, path in paths.items():
        pin = plan["source_receipts"][key]
        need(pin["path"] == str(path), "EXACT_OLD_RECEIPT_PATH")
        raw, version = read_small(path, 65536)
        observed = identity(raw)
        need(all(observed[k] == pin[k] for k in ("bytes", "sha256", "git_blob")), "OLD_RECEIPT_IDENTITY")
        originals[key] = raw
        parsed[key] = json.loads(raw)
        save(key + ".original.json", raw)
        R.setdefault("old_receipts", {})[key] = dict(observed, stat=version, path=str(path))
    old = parsed["model_stream_v6"]["assets"][7]
    need(old["file"] == "model.safetensors" and old["complete"] is False
         and old["retained_partial"] == "model/model.safetensors.partial", "OLD_WEIGHT_ROW")
    expected = {"p_model_weight": {"source_path": str(MODEL_OLD / old["retained_partial"]),
                "source_receipt": "model_stream_v6", "source_record": "assets[7]",
                "bytes": old["streamed_bytes_before_exception"],
                "expected_sha256": old["streamed_sha256_before_exception"], "expected_md5": None,
                "old_reported_complete": False, "object_index": 7}}
    for i, row in enumerate(parsed["epic16_get_v1"]["responses"]):
        obj = plan["objects"][15 + i]
        need(row["candidate_index"] == i and obj["url"] == row["original_url"]
             and obj["bytes"] == row["expected_bytes"] and obj["publisher_md5"] == row["publisher_md5"],
             "ORIGINAL_EPIC_COHORT")
        if not row["attempted"] or row["written_bytes"] == 0:
            continue
        need(row["file_bytes"] == row["written_bytes"], "OLD_EPIC_SIZE_CONSISTENCY")
        expected["p_epic_" + row["id"]] = {
            "source_path": str(EPIC_OLD / row["file"]), "source_receipt": "epic16_get_v1",
            "source_record": "responses[" + str(i) + "]", "bytes": row["written_bytes"],
            "expected_sha256": row["observed_written_prefix_sha256"],
            "expected_md5": row["observed_written_prefix_md5"],
            "old_reported_complete": row["complete_verified"], "object_index": 15 + i}
    need(set(expected) == {x["id"] for x in plan["prefixes"]}, "EXACT_TEN_PREFIXES")
    for p in plan["prefixes"]:
        need(all(p[k] == v for k, v in expected[p["id"]].items())
             and p["first"] == 0 and p["last"] == p["bytes"] - 1, "PREFIX_ORIGINAL_BINDING")
    return originals, paths

def verify_prefix(p):
    row = {"id": p["id"], "object_index": p["object_index"], "source_path": p["source_path"],
           "first": 0, "last": p["last"], "expected_bytes": p["bytes"],
           "expected_sha256": p["expected_sha256"], "expected_md5": p["expected_md5"],
           "old_reported_complete": p["old_reported_complete"], "verified": False, "read_bytes": 0}
    R["prefixes"].append(row)
    path, fd = Path(p["source_path"]), None
    sha, md5 = hashlib.sha256(), hashlib.md5()
    try:
        need(path.is_absolute() and path.resolve() == path, "CANONICAL_PREFIX")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(fd)
        row["stat_before"] = fingerprint(before)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == p["bytes"],
             "PREFIX_REGULAR_EXACT_SIZE")
        while row["read_bytes"] <= p["bytes"]:
            checkpoint()
            part = os.read(fd, min(CHUNK, p["bytes"] + 1 - row["read_bytes"]))
            if not part:
                break
            sha.update(part)
            md5.update(part)
            row["read_bytes"] += len(part)
        after = os.fstat(fd)
        row["stat_after"] = fingerprint(after)
        need(path.resolve() == path and fingerprint(before) == fingerprint(after)
             and fingerprint(after) == fingerprint(os.stat(path, follow_symlinks=False)), "PREFIX_CHANGED")
        need(row["read_bytes"] == p["bytes"] and sha.hexdigest() == p["expected_sha256"]
             and (p["expected_md5"] is None or md5.hexdigest() == p["expected_md5"]), "PREFIX_FULL_HASH")
        checkpoint()
        row["verified"] = True
    except BaseException as exc:
        row["error"] = error(exc)
        raise
    finally:
        if fd is not None:
            os.close(fd)
        row["observed_read_sha256"] = sha.hexdigest()
        row["observed_read_md5"] = md5.hexdigest()
        save("prefix_" + str(len(R["prefixes"]) - 1).zfill(2) + ".json", encode(row))
    return row

def main():
    global CREATED
    code, source_raw = 1, None
    try:
        need(len(sys.argv) == 3 and all(len(x) == 64 and all(c in "0123456789abcdef" for c in x)
                                     for x in sys.argv[1:]), "EXACT_SOURCE_PLAN_SHA_ARGUMENTS")
        need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
             and sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python",
             "FROZEN_PYTHON_ENTRY")
        need(TASK.resolve() == TASK and TASK.parent.is_dir() and Path(__file__).absolute() == TASK.parent/"ndu-fixed-input-prefix-verify-20261218-v1.py",
             "CANONICAL_NEW_TASK_AND_FLAT_SOURCE")
        source_raw, _ = read_small(Path(__file__).absolute(), 32768)
        need(hashlib.sha256(source_raw).hexdigest() == sys.argv[1], "SOURCE_SHA")
        raw = sys.stdin.buffer.read(262145)
        need(len(raw) <= 262144 and hashlib.sha256(raw).hexdigest() == sys.argv[2], "FROZEN_PLAN_STDIN")
        plan = json.loads(raw)
        check_plan(plan)
        R["source"], R["plan"] = identity(source_raw), identity(raw)
        os.umask(0o077)
        TASK.mkdir(mode=0o700, exist_ok=True)
        need(TASK.resolve() == TASK and TASK.is_dir(), "CANONICAL_CREATED_TASK")
        R["resources"] = resource_state(plan)
        OUT.mkdir(mode=0o700)
        CREATED = True
        save("source.original.py", source_raw)
        save("plan.original.json", raw)
        originals, paths = bind_old_receipts(plan)
        for p in plan["prefixes"]:
            verify_prefix(p)
        for key, path in paths.items():
            after, version = read_small(path, 65536)
            need(after == originals[key], "ORIGINAL_RECEIPT_CHANGED")
            R.setdefault("old_receipts_after", {})[key] = dict(identity(after), stat=version)
        after, _ = read_small(Path(__file__).absolute(), 32768)
        need(after == source_raw, "SOURCE_CHANGED")
        R["source_unchanged"] = True
        checkpoint()
        need(len(R["prefixes"]) == 10 and all(x["verified"] for x in R["prefixes"])
             and sum(x["read_bytes"] for x in R["prefixes"]) == 1077242946, "TEN_PREFIXES_COMPLETE")
        R["prefixes_verified"], code = True, 0
    except BaseException as exc:
        R["prefixes_verified"], R["error"] = False, error(exc)
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START,
                 cpu_seconds=usage.ru_utime+usage.ru_stime, maxrss_bytes=usage.ru_maxrss*1024,
                 metadata_bytes_before_receipt=USED, outer_seconds_requested=900,
                 shared_checkpoint_seconds=840, no_future_input_immutability_claim=True)
        raw = encode(R)
        if CREATED:
            try:
                save("receipt.json", raw)
            except BaseException as exc:
                R.update(prefixes_verified=False, exit_code=1, publication_error=error(exc))
                raw, code = encode(R), 1
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
