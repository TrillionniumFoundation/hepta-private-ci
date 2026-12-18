"""Assemble one complete frozen input collection from explicitly bound originals; no network."""
import hashlib, json, os, re, resource, stat, sys, time
from pathlib import Path, PurePosixPath

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
HELPER = TASK / "verify_01/source.original.py"
HELPER_SHA = "07ccb597c01a489e4e72a5563d0d46d37e6b302e620231c326bdcf3ce11031df"
HELPER_GIT = "fab5d10da45bc458e50031f3ff1cdae2b91c3bee"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PLAN_GIT = "8e79b282d38ca272c06632b23b1fc5e020213cd4"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
PREFIX_GIT = "8ead1febf31be081c6c8c70e9135db23124bb455"
PHASE_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PHASE_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
CHUNK = 1048576
OUT, C = None, None
CREATED, META_BYTES = False, 0
META_FILES, IMMUTABLE_METADATA = {}, []
R = {"schema": "hepta.fixed-inputs.assembly.v2", "complete": False, "objects": [],
     "network_requests": 0, "automatic_next_stage": False, "old_files_modified": False,
     "full_model_verified": False, "all_epic16_verified": False, "model_loaded": False,
     "encoder_accepted": False, "science_executed": False, "input_snapshot_is_not_immutable_lease": True}

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def checkpoint():
    need(time.monotonic() < DEADLINE, "SHARED_840_SECOND_DEADLINE")

def failure(exc):
    code = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    return {"type": type(exc).__name__, "code": code if re.fullmatch("[A-Z0-9_]+", code) else "OPERATION_FAILED",
            "errno": getattr(exc, "errno", None)}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode()

def frozen_helper():
    need(HELPER.resolve() == HELPER, "HELPER_CANONICAL")
    fd = os.open(HELPER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == 14150, "HELPER_FILE")
        raw = os.read(fd, 32769)
        after = os.fstat(fd)
        fp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(len(raw) == 14150 and fp(before) == fp(after) and fp(after) == fp(os.stat(HELPER, follow_symlinks=False))
             and hashlib.sha256(raw).hexdigest() == HELPER_SHA, "HELPER_FROZEN_BYTES")
    finally:
        os.close(fd)
    namespace = {"__name__": "_frozen_prefix_contract", "__file__": str(HELPER)}
    exec(compile(raw, str(HELPER), "exec"), namespace)
    namespace.update(START=START, DEADLINE=DEADLINE, TASK=TASK, OUT=None, R={}, CREATED=False, USED=0)
    readonly = ("check_plan", "read_small", "resource_state", "fingerprint", "identity")
    return {name: namespace[name] for name in readonly}, raw

def save(name, raw):
    global META_BYTES
    need(CREATED and len(raw) <= 262144 and META_BYTES + len(raw) <= 1048576, "METADATA_BOUND")
    META_BYTES += len(raw)
    path = OUT / name
    tmp = path.with_name(path.name + ".preparing")
    with tmp.open("xb") as f:
        need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, path)
    META_FILES[name] = C["identity"](raw)

def remember(path, bound, expected=None):
    raw, fp = C["read_small"](path, bound)
    observed = C["identity"](raw)
    if expected is not None:
        need(type(expected.get("bytes")) is int and 0 < expected["bytes"] <= bound
             and all(observed[k] == expected[k] for k in ("bytes", "sha256", "git_blob")),
             "ORIGINAL_METADATA_IDENTITY")
    IMMUTABLE_METADATA.append((path, raw))
    return raw, observed, fp

def terminal(raw, expected_job, successful=False):
    need(type(raw) is str and 0 < len(raw.encode()) <= 4096, "TERMINAL_RAW_BOUND")
    s = json.loads(raw)
    need(s.get("job_id") == expected_job and s.get("state") in ("succeeded", "failed", "cancelled", "timed_out")
         and s.get("terminal_publication_confirmed") is True and s.get("output_durable") is True
         and s.get("output_complete") is True and type(s.get("exit_code")) is int, "NORMAL_TERMINAL_REQUIRED")
    if successful:
        need(s["state"] == "succeeded" and s["exit_code"] == 0 and s.get("timed_out") is False
             and s.get("cancelled") is False, "REQUIRED_SUCCESS_TERMINAL")
    return dict(job_id=s["job_id"], state=s["state"], exit_code=s["exit_code"],
                timed_out=s.get("timed_out"), cancelled=s.get("cancelled"),
                raw_status_identity=C["identity"](raw.encode()))

def load_prefix(plan):
    pin = {"bytes": 10194, "sha256": PREFIX_SHA, "git_blob": PREFIX_GIT}
    raw, identity, fp = remember(TASK/"verify_01/receipt.json", 65536, pin)
    v = json.loads(raw)
    need(v["schema"] == "hepta.fixed-inputs.prefix-verification.v1" and v["exit_code"] == 0
         and v["prefixes_verified"] is True and v["source_unchanged"] is True
         and v["source"]["sha256"] == HELPER_SHA and v["source"]["git_blob"] == HELPER_GIT
         and v["plan"]["sha256"] == PLAN_SHA and v["plan"]["git_blob"] == PLAN_GIT,
         "PREFIX_BINDING")
    rows = {r["id"]: r for r in v["prefixes"]}
    need(len(rows) == len(v["prefixes"]) == 10, "TEN_PREFIXES")
    for prefix_index, p in enumerate(plan["prefixes"]):
        r = rows[p["id"]]
        need(r["verified"] is True and r["source_path"] == p["source_path"] and
             r["object_index"] == p["object_index"] and r["first"] == p["first"] and r["last"] == p["last"]
             and r["read_bytes"] == r["expected_bytes"] == p["bytes"]
             and r["observed_read_sha256"] == p["expected_sha256"]
             and (p["expected_md5"] is None or r["observed_read_md5"] == p["expected_md5"])
             and r["stat_before"] == r["stat_after"], "EXACT_PREFIX_OBSERVATION")
        record_path = TASK/"verify_01"/("prefix_%02d.json" % prefix_index)
        record_raw, record_id, _ = remember(record_path, 16384)
        need(json.loads(record_raw) == r, "PREFIX_RECORD_ORIGINAL")
        r["record_identity"], r["record_path"] = record_id, str(record_path)
    return raw, identity, rows

def header(row, key):
    values = row["responses"][-1]["headers"][key]
    need(type(values) is list, "HEADER_ARRAY")
    return values

def check_http(spec, obj, row, phase, tags):
    need(row["complete"] is True and row.get("attempted") is True and row.get("response_admitted") is True
         and row.get("partial_identity_verified") is True
         and row["written_bytes"] == row["response_read_bytes"] == spec["bytes"]
         and all(row[k] == spec[k] for k in spec), "EXACT_COMPLETE_EXTENT")
    need(row["retained_path"] == "extents/" + spec["id"] + ".extent"
         and row["disk_identity"]["bytes"] == spec["bytes"]
         and row["disk_identity"]["sha256"] == row["written_prefix_sha256"], "EXTENT_IDENTITY")
    need(header(row, "Content-Length") == [str(spec["bytes"])] and
         header(row, "Content-Encoding") in ([], ["identity"]) and not header(row, "Transfer-Encoding"),
         "IDENTITY_HTTP_HEADERS")
    last = row["responses"][-1]
    if spec["method"] == "range_get":
        tag = header(row, "ETag")
        need(last["status"] == 206 and header(row, "Content-Range") ==
             ["bytes %d-%d/%d" % (spec["first"], spec["last"], obj["bytes"])]
             and len(tag) == 1 and re.fullmatch(r'"[!#-~]*"', tag[0]) is not None
             and row["request_headers"]["If-Match"] == tag[0]
             and row["request_headers"]["Range"] == "bytes=%d-%d" % (spec["first"], spec["last"]),
             "EXACT_206_AND_STRONG_ETAG")
        need(obj["id"] not in tags or tags[obj["id"]] == tag[0], "CROSS_PHASE_ETAG")
        tags[obj["id"]] = tag[0]
        if spec["collection"] == "model":
            h = phase["heads"][obj["id"]]
            need(h["complete"] is True and h["etag"] == tag[0] and h["total_bytes"] == obj["bytes"]
                 and (obj["etag"] is None or tag[0] == obj["etag"]), "MODEL_HEAD_BINDING")
        else:
            need(tag[0] == obj["etag"] and header(row, "Last-Modified") == [obj["last_modified"]]
                 and row["request_headers"]["If-Unmodified-Since"] == obj["last_modified"]
                 and len(row["responses"]) == row["request_attempts"] == 1
                 and last["location"] == {"scheme": "https", "host": "data.bris.ac.uk",
                     "path": obj["url"].split("data.bris.ac.uk", 1)[1], "signed_query_present": False},
                 "EXACT_EPIC_ORIGIN_AND_VALIDATORS")
    else:
        need(spec["method"] == "full_get" and spec["collection"] == "model"
             and spec["first"] == 0 and spec["bytes"] == obj["bytes"]
             and last["status"] == 200 and not header(row, "Content-Range"), "FULL_SMALL_MODEL")
def load_phases(plan, binding, prefix_raw):
    planned = [x for x in plan["phases"] if x["collection"] == binding["collection"]]
    need([x["phase_index"] for x in binding["phases"]] == [x["phase_index"] for x in planned],
         "EXACT_COLLECTION_PHASES")
    need(len({x["job_id"] for x in binding["phases"]}) == len(planned), "UNIQUE_PHASE_JOBS")
    specs = {x["id"]: x for x in plan["extents"]}
    objects = {x["id"]: x for x in plan["objects"]}
    chosen, tags, observed_phases, missing = {}, {}, [], None
    for declared, phase_plan in zip(binding["phases"], planned):
        checkpoint()
        need(set(declared) == {"phase_index", "job_id", "receipt", "terminal_status_original"}
             and type(declared["phase_index"]) is int
             and re.fullmatch(r"[a-z0-9]+-[a-z0-9]+-[a-z0-9]+", declared["job_id"]), "PHASE_BINDING_FIELDS")
        index = declared["phase_index"]
        label = "phase_%02d" % index
        root = TASK / label
        status = terminal(declared["terminal_status_original"], declared["job_id"])
        raw, ident, _ = remember(root/"receipt.json", 262144, declared["receipt"])
        phase = json.loads(raw)
        need(phase["schema"] == "hepta.fixed-inputs.extent-phase.v1" and phase["phase_index"] == index
             and phase["collection"] == binding["collection"] and phase["source"]["sha256"] == PHASE_SHA
             and phase["source"]["git_blob"] == PHASE_GIT and phase["helper"]["sha256"] == HELPER_SHA
             and phase["plan"]["sha256"] == PLAN_SHA and phase["prefix_receipt"]["sha256"] == PREFIX_SHA
             and phase["requested_extent_ids"] == phase_plan["extent_ids"]
             and phase["requested_body_bytes"] == phase_plan["body_bytes"]
             and phase["automatic_next_stage"] is False and phase["network_retries"] == 0,
             "FROZEN_PHASE_RECEIPT")
        if status["state"] == "succeeded":
            need(status["exit_code"] == phase["exit_code"] == 0 and phase["complete"] is True,
                 "SUCCESS_PHASE_CONSISTENCY")
        evidence = {x["path"]: x for x in phase["evidence"]}
        need(len(evidence) == len(phase["evidence"]), "UNIQUE_EVIDENCE")
        originals = {"source.original.py": phase["source"], "helper.original.py": phase["helper"],
                     "plan.original.json": phase["plan"], "prefix_receipt.original.json": phase["prefix_receipt"]}
        for name, pin in originals.items():
            observed_raw, observed, _ = remember(root/name, 262144, pin)
            need(observed["sha256"] == evidence[name]["sha256"] and observed["bytes"] == evidence[name]["bytes"],
                 "PHASE_ORIGINAL_EVIDENCE")
            if name == "prefix_receipt.original.json":
                need(observed_raw == prefix_raw, "PREFIX_ORIGINAL_EXACT")
            if name == "source.original.py" and not observed_phases:
                save("producer.original.py", observed_raw)
        selected, selected_id, _ = remember(root/"selected_phase.json", 16384)
        need(selected == encode(phase_plan) and selected_id["sha256"] == evidence["selected_phase.json"]["sha256"],
             "SELECTED_PHASE_ORIGINAL")
        need([x["id"] for x in phase["transfers"]] == phase_plan["extent_ids"], "EXACT_TRANSFER_ARRAY")
        for object_id in phase_plan["conditional_head_objects"]:
            name = "head_%02d.json" % objects[object_id]["object_index"]
            head_raw, head_id, _ = remember(root/name, 16384)
            need(head_id["bytes"] == evidence[name]["bytes"] and head_id["sha256"] == evidence[name]["sha256"]
                 and json.loads(head_raw) == phase["heads"][object_id], "HEAD_ORIGINAL")
        for row in phase["transfers"]:
            spec = specs[row["id"]]
            record = root/"records"/(spec["id"]+".json")
            record_raw, record_id, _ = remember(record, 16384, row["record_original_identity"])
            expected = dict(row)
            del expected["record_original_identity"]
            need(json.loads(record_raw) == expected and record_id["sha256"] == evidence["records/"+spec["id"]+".json"]["sha256"],
                 "EXACT_STANDALONE_EXTENT_RECORD")
            if spec["id"] == "e052":
                need(binding["collection"] == "model" and index == 4 and missing is None
                     and ident == {"bytes": 40425, "sha256": "3669d01d4da5388c1c2bd4defbbaa6ea336a3652e8d151f60e88df9deab8b00c",
                         "git_blob": "422616efeeeaadcdf25929e670e2baa51a190b0d"}
                     and status["raw_status_identity"]["git_blob"] == "4cc2d15961151aea4ff1517a108fbb1873466d6b"
                     and status["state"] == "failed" and status["exit_code"] == 2
                     and phase["complete"] is False and row["complete"] is False
                     and row["written_bytes"] == 7340032 and row["partial_identity_verified"] is False
                     and all(row[k] == spec[k] for k in spec), "ONLY_ACTUAL_FAILED_E052")
                missing = {"extent_id": "e052", "original_phase_index": 4, "receipt_identity": ident,
                    "record_identity": record_id, "record_path": str(record), "terminal": status,
                    "unread_partial_path": str(root/row["retained_path"]), "partial_bytes_not_reused": 7340032}
                continue
            check_http(spec, objects[spec["object_id"]], row, phase, tags)
            need(spec["id"] not in chosen, "DUPLICATE_EXTENT")
            chosen[spec["id"]] = {"path": root/row["retained_path"], "disk": row["disk_identity"],
                "receipt_identity": ident, "record_identity": record_id, "record_path": str(record),
                "phase_index": index, "producer_terminal": status}
        save(label+".receipt.original.json", raw)
        save(label+".status.original.json", declared["terminal_status_original"].encode())
        observed_phases.append({"phase_index": index, "path": str(root), "receipt_identity": ident,
            "producer_complete": phase["complete"], "producer_exit_code": phase["exit_code"], "terminal": status})
    expected_ids = [e["id"] for e in plan["extents"] if e["collection"] == binding["collection"]]
    if binding["collection"] == "model":
        need(missing is not None and set(chosen) == set(expected_ids)-{"e052"}, "ONLY_E052_MISSING")
    else:
        need(missing is None and set(chosen) == set(expected_ids), "ALL_REQUIRED_EXTENTS")
    return chosen, tags, observed_phases, missing

def load_e052_recovery(plan, declared, missing, chosen, tags, phases):
    need(type(declared) is dict and set(declared) == {"job_id", "receipt", "terminal_status_original"}
         and missing is not None and "e052" not in chosen, "EXPLICIT_E052_RECOVERY_BINDING")
    need(declared["job_id"] not in {p["terminal"]["job_id"] for p in phases}, "NEW_RECOVERY_JOB")
    status = terminal(declared["terminal_status_original"], declared["job_id"], successful=True)
    root = TASK/"recovery_e052_01"
    raw, ident, _ = remember(root/"receipt.json", 262144, declared["receipt"])
    rec = json.loads(raw)
    need(rec["schema"] == "hepta.fixed-inputs.extent-recovery.v1" and rec["recovery_id"] == "e052_01"
         and rec["recovery_extent_id"] == "e052" and rec["original_phase_index"] == 4
         and rec["complete"] is True and rec["exit_code"] == 0
         and rec["source"]["git_blob"] == "1bf7fc3aad9ee72195bfeea95262d04b06e2fed4"
         and rec["source"]["sha256"] == "d609a9a90348012d403f1e64dc832f6085949845c7f98ccb2bb29102a4c5be70"
         and rec["producer"]["sha256"] == PHASE_SHA and rec["producer"]["git_blob"] == PHASE_GIT
         and rec["helper"]["sha256"] == HELPER_SHA and rec["plan"]["sha256"] == PLAN_SHA
         and rec["prefix_receipt"]["sha256"] == PREFIX_SHA
         and rec["original_failed_receipt"] == missing["receipt_identity"]
         and rec["original_failed_record"] == missing["record_identity"]
         and rec["original_failed_status"] == missing["terminal"]["raw_status_identity"]
         and rec["original_failed_job_id"] == missing["terminal"]["job_id"], "FROZEN_RECOVERY_CHAIN")
    need(rec["old_partial_read"] is False and rec["old_partial_reused"] is False
         and rec["old_files_modified"] is False and rec["original_failed_partial_bytes_not_reused"] == 7340032
         and rec["automatic_next_stage"] is False and rec["network_retries"] == 0
         and rec["additional_planned_body_bytes"] == rec["written_payload_bytes"] == 8388608
         and rec["source_and_original_metadata_unchanged"] is True
         and rec["successful_extent_ids"] == ["e052"] and len(rec["transfers"]) == 1,
         "ONE_COMPLETE_ADDITIONAL_EXTENT")
    evidence = {x["path"]: x for x in rec["evidence"]}
    need(len(evidence) == len(rec["evidence"]), "RECOVERY_UNIQUE_EVIDENCE")
    originals = {"source.original.py": rec["source"], "producer.original.py": rec["producer"],
        "helper.original.py": rec["helper"], "plan.original.json": rec["plan"],
        "prefix_receipt.original.json": rec["prefix_receipt"], "binding.original.json": rec["binding"],
        "original_failed_receipt.json": rec["original_failed_receipt"],
        "original_failed_status.json": rec["original_failed_status"],
        "original_failed_record.json": rec["original_failed_record"]}
    for name, pin in originals.items():
        _, observed, _ = remember(root/name, 262144, pin)
        need(observed["bytes"] == evidence[name]["bytes"] and observed["sha256"] == evidence[name]["sha256"],
             "RECOVERY_ORIGINAL_EVIDENCE")
    spec = next(e for e in plan["extents"] if e["id"] == "e052")
    selected, selected_id, _ = remember(root/"selected_extent.json", 16384)
    need(selected == encode(spec) and selected_id["sha256"] == evidence["selected_extent.json"]["sha256"],
         "ORIGINAL_E052_SELECTION")
    obj = plan["objects"][spec["object_index"]]
    head_raw, head_id, _ = remember(root/"head_07.json", 16384)
    need(head_id["sha256"] == evidence["head_07.json"]["sha256"]
         and json.loads(head_raw) == rec["heads"][obj["id"]], "RECOVERY_HEAD_ORIGINAL")
    row = rec["transfers"][0]
    check_http(spec, obj, row, rec, tags)
    record_path = root/"records/e052.json"
    record_raw, record_id, _ = remember(record_path, 16384, row["record_original_identity"])
    expected = dict(row)
    del expected["record_original_identity"]
    need(json.loads(record_raw) == expected and record_id["sha256"] == evidence["records/e052.json"]["sha256"],
         "RECOVERY_EXTENT_ORIGINAL")
    replacement = {"extent_id": "e052", "original_failed_source": missing, "recovery_receipt_identity": ident,
        "recovery_status": status, "recovery_record_identity": record_id,
        "recovery_directory": str(root), "additional_planned_body_bytes": 8388608,
        "old_partial_bytes_not_reused": 7340032, "original_failed_phase_not_rewritten": True}
    chosen["e052"] = {"path": root/row["retained_path"], "disk": row["disk_identity"],
        "receipt_identity": ident, "record_identity": record_id, "record_path": str(record_path),
        "phase_index": 4, "producer_terminal": status, "replacement": replacement}
    need(set(chosen) == {e["id"] for e in plan["extents"] if e["collection"] == "model"}, "ALL_MODEL_EXTENTS")
    save("recovery_e052.receipt.original.json", raw)
    save("recovery_e052.status.original.json", declared["terminal_status_original"].encode())
    return replacement

def hashers(size):
    return hashlib.sha256(), hashlib.md5(), hashlib.sha1(b"blob " + str(size).encode() + b"\0")

def hash_result(h, size):
    return {"bytes": size, "sha256": h[0].hexdigest(), "md5": h[1].hexdigest(), "git_blob": h[2].hexdigest()}

def stream_input(path, expected, target_fd, aggregate, progress):
    checkpoint()
    need(path.is_absolute() and path.resolve() == path, "CANONICAL_PAYLOAD")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    count, h = 0, hashers(expected["bytes"])
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == expected["bytes"]
             and C["fingerprint"](before) == expected["stat"], "INPUT_SIZE_OR_SNAPSHOT_CHANGED")
        while count <= expected["bytes"]:
            checkpoint()
            block = os.read(fd, min(CHUNK, expected["bytes"]+1-count))
            if not block:
                break
            need(count + len(block) <= expected["bytes"], "INPUT_LONG")
            for f in h:
                f.update(block)
            count += len(block)
            view = memoryview(block)
            while view:
                checkpoint()
                n = os.write(target_fd, view)
                need(n > 0, "ASSEMBLY_SHORT_WRITE")
                for f in aggregate:
                    f.update(view[:n])
                progress["written_bytes"] += n
                view = view[n:]
        after = os.fstat(fd)
        need(count == expected["bytes"] and C["fingerprint"](before) == C["fingerprint"](after)
             and C["fingerprint"](after) == C["fingerprint"](os.stat(path, follow_symlinks=False)),
             "INPUT_CHANGED_DURING_READ")
        found = hash_result(h, count)
        need(found["sha256"] == expected["sha256"] and
             (expected.get("md5") is None or found["md5"] == expected["md5"]) and
             (expected.get("git_blob") is None or found["git_blob"] == expected["git_blob"]),
             "FULL_INPUT_HASH")
        return dict(found, stat_before=C["fingerprint"](before), stat_after=C["fingerprint"](after))
    finally:
        os.close(fd)

def final_disk_hash(path, size):
    checkpoint()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    count, h = 0, hashers(size)
    try:
        before = os.fstat(fd)
        need(path.resolve() == path and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == size, "FINAL_REGULAR_FILE")
        while count <= size:
            checkpoint()
            block = os.read(fd, min(CHUNK, size+1-count))
            if not block:
                break
            count += len(block)
            for f in h:
                f.update(block)
        after = os.fstat(fd)
        need(count == size and C["fingerprint"](before) == C["fingerprint"](after)
             and C["fingerprint"](after) == C["fingerprint"](os.stat(path, follow_symlinks=False)), "FINAL_CHANGED")
        return dict(hash_result(h, count), stat_before=C["fingerprint"](before), stat_after=C["fingerprint"](after))
    finally:
        os.close(fd)

def assemble_object(obj, plan, prefixes, extents, tags):
    parts, cursor = [], 0
    if obj["prefix_id"] is not None:
        p = next(x for x in plan["prefixes"] if x["id"] == obj["prefix_id"])
        observed = prefixes[p["id"]]
        parts.append({"kind": "verified_existing_prefix", "id": p["id"], "first": 0, "last": p["last"],
            "path": Path(p["source_path"]), "expected": {"bytes": p["bytes"], "sha256": p["expected_sha256"],
                "md5": p["expected_md5"], "stat": observed["stat_after"]},
            "receipt": plan["source_receipts"][p["source_receipt"]],
            "record": observed["record_identity"], "record_path": observed["record_path"]})
        cursor = p["bytes"]
    specs = {x["id"]: x for x in plan["extents"]}
    for key in obj["extent_ids"]:
        spec, found = specs[key], extents[key]
        need(spec["first"] == cursor and spec["last"]+1 <= obj["bytes"], "EXACT_ORDERED_COVERAGE")
        parts.append({"kind": "recovered_extent" if found.get("replacement") else "completed_extent", "id": key, "first": spec["first"], "last": spec["last"],
            "path": found["path"], "expected": found["disk"], "receipt": found["receipt_identity"],
            "record": found["record_identity"], "record_path": found["record_path"], "phase_index": found["phase_index"],
            "replacement": found.get("replacement")})
        cursor = spec["last"]+1
    need(cursor == obj["bytes"] and bool(parts), "FULL_OBJECT_COVERAGE")
    rel = PurePosixPath(obj["relative_path"])
    need(not rel.is_absolute() and str(rel) == obj["relative_path"] and
         all(x not in ("", ".", "..") for x in rel.parts), "OUTPUT_RELATIVE_PATH")
    final = OUT / ("model" if obj["collection"] == "model" else "media") / rel
    final.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(final.parent.resolve() == final.parent, "OWNED_OUTPUT_PARENT")
    partial = final.with_name(final.name+".partial")
    row = {"object_id": obj["id"], "object_index": obj["object_index"], "collection": obj["collection"],
        "original_url": obj["url"], "relative_path": obj["relative_path"], "expected_bytes": obj["bytes"],
        "expected_full_identity": obj["full_identity"], "publisher_md5": obj["publisher_md5"],
        "expected_etag": obj["etag"], "observed_extent_etag": tags.get(obj["id"]),
        "written_bytes": 0, "complete": False, "retained_path": str(partial),
        "partial_identity_verified": False, "ordered_provenance": []}
    R["active_object"] = row
    fd, aggregate = None, hashers(obj["bytes"])
    try:
        need(not os.path.lexists(final), "FINAL_ALREADY_EXISTS")
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        for part in parts:
            disk = stream_input(part["path"], part["expected"], fd, aggregate, row)
            row["ordered_provenance"].append({"kind": part["kind"], "id": part["id"],
                "first": part["first"], "last": part["last"], "source_path": str(part["path"]),
                "source_receipt_identity": part["receipt"], "source_record_identity": part["record"],
                "source_record_path": part["record_path"], "phase_index": part.get("phase_index"),
                "independent_input_disk_identity": disk, "replacement": part.get("replacement")})
        need(row["written_bytes"] == obj["bytes"], "FULL_WRITTEN_SIZE")
        streamed = hash_result(aggregate, row["written_bytes"])
        os.fsync(fd)
        need(os.fstat(fd).st_size == obj["bytes"], "FINAL_STREAM_SIZE")
        os.close(fd)
        fd = None
        os.rename(partial, final)
        row["retained_path"] = str(final)
        final.chmod(0o444)
        observed = final_disk_hash(final, obj["bytes"])
        need(all(observed[k] == streamed[k] for k in ("bytes", "sha256", "md5", "git_blob")), "FINAL_DISK_STREAM_IDENTITY")
        pin = obj["full_identity"]
        need((pin["kind"] == "sha256" and observed["sha256"] == pin["sha256"]) or
             (pin["kind"] == "git_blob_sha1" and observed["git_blob"] == pin["git_blob"]) or
             (pin["kind"] == "publisher_md5_then_observed_full_sha256" and observed["md5"] == pin["md5"]),
             "COMPLETE_PUBLISHER_IDENTITY")
        row.update(complete=True, full_original_identity_matched=True, independent_final_disk_hash_verified=True,
                   partial_identity_verified=True, final_disk_identity=observed)
    except BaseException as exc:
        row["error"] = failure(exc)
        raise
    finally:
        if fd is not None:
            try:
                row["file_bytes_on_close"] = os.fstat(fd).st_size
                os.fsync(fd)
            except BaseException as exc:
                row["close_error"] = failure(exc)
            finally:
                os.close(fd)
        row["streamed_identity_before_final_publication"] = hash_result(aggregate, row["written_bytes"])
        name = "objects/%02d.json" % obj["object_index"]
        raw = encode(row)
        save(name, raw)
        summary = {k: row[k] for k in ("object_id", "object_index", "collection", "original_url", "relative_path",
                                      "expected_bytes", "publisher_md5", "written_bytes", "complete", "retained_path")}
        summary.update(record_path=name, record_identity=C["identity"](raw),
                       final_disk_identity=row.get("final_disk_identity"), error=row.get("error"))
        R["objects"].append(summary)
        R.pop("active_object", None)

def main():
    global C, OUT, CREATED
    code = 1
    try:
        need(len(sys.argv) == 3 and all(re.fullmatch("[0-9a-f]{64}", x) for x in sys.argv[1:]), "BOUND_ARGUMENTS")
        need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
             and sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python",
             "FROZEN_PYTHON")
        need(TASK.resolve() == TASK and Path(__file__).absolute() == TASK/"assemble_inputs_v2.py", "CANONICAL_SOURCE")
        C, helper_raw = frozen_helper()
        source_raw, source_id, _ = remember(Path(__file__).absolute(), 65536)
        need(source_id["sha256"] == sys.argv[1], "SOURCE_SHA")
        bind_raw = sys.stdin.buffer.read(65537)
        need(len(bind_raw) <= 65536 and hashlib.sha256(bind_raw).hexdigest() == sys.argv[2], "BINDING_SHA")
        binding = json.loads(bind_raw)
        need(set(binding) == {"schema", "collection", "prefix_status_original", "phases", "recovery"}
             and binding["schema"] == "hepta.fixed-inputs.assembly-binding.v2"
             and binding["collection"] in ("model", "epic16"), "BINDING_SCHEMA")
        prefix_status = terminal(binding["prefix_status_original"], "1a28a8c49fc-774e-6225", successful=True)
        plan_raw, plan_id, _ = remember(TASK/"verify_01/plan.original.json", 262144,
            {"bytes": 210097, "sha256": PLAN_SHA, "git_blob": PLAN_GIT})
        plan = json.loads(plan_raw)
        C["check_plan"](plan)
        prefix_raw, prefix_id, prefixes = load_prefix(plan)
        R.update(collection=binding["collection"], source=source_id, helper=C["identity"](helper_raw),
                 plan=plan_id, prefix_receipt=prefix_id, prefix_terminal=prefix_status,
                 binding=C["identity"](bind_raw), resources=C["resource_state"](plan),
                 normal_H_status_authentication="ROOT must independently authenticate all raw statuses before dispatch")
        os.umask(0o077)
        OUT = TASK / ("assembly_" + binding["collection"] + "_02")
        OUT.mkdir(mode=0o700)
        CREATED = True
        (OUT/"objects").mkdir()
        for name, raw in (("source.original.py", source_raw), ("helper.original.py", helper_raw),
                          ("plan.reference.json", encode(dict(plan_id, path=str(TASK/"verify_01/plan.original.json")))),
                          ("prefix_receipt.original.json", prefix_raw),
                          ("binding.original.json", bind_raw),
                          ("prefix.status.original.json", binding["prefix_status_original"].encode())):
            save(name, raw)
        extents, tags, phases, missing = load_phases(plan, binding, prefix_raw)
        if binding["collection"] == "model":
            replacement = load_e052_recovery(plan, binding["recovery"], missing, extents, tags, phases)
            R["extent_replacements"] = [replacement]
        else:
            need(binding["recovery"] is None, "NO_MODEL_RECOVERY_FOR_EPIC")
            R["extent_replacements"] = []
        R["original_phase_failures_preserved"] = True
        R["producer_phases"], R["cross_phase_etags"] = phases, tags
        objects = [o for o in plan["objects"] if o["collection"] == binding["collection"]]
        expected_count, expected_bytes = (15, 1525810627) if binding["collection"] == "model" else (16, 1956384776)
        need(len(objects) == expected_count and sum(o["bytes"] for o in objects) == expected_bytes, "FULL_COLLECTION")
        for obj in objects:
            checkpoint()
            assemble_object(obj, plan, prefixes, extents, tags)
        for path, before in IMMUTABLE_METADATA:
            after, _ = C["read_small"](path, 262144)
            need(after == before, "SOURCE_METADATA_CHANGED")
        helper_after, _ = C["read_small"](HELPER, 32768)
        need(helper_after == helper_raw, "HELPER_CHANGED")
        R["source_metadata_unchanged"] = True
        R["resources_after"] = C["resource_state"](plan)
        need(R["resources_after"]["cgroup_membership"] == R["resources"]["cgroup_membership"], "CGROUP_CHANGED")
        need(len(R["objects"]) == expected_count and all(x["complete"] for x in R["objects"]), "ALL_OBJECTS")
        checkpoint()
        R.update(complete=True, full_model_verified=binding["collection"] == "model",
                 all_epic16_verified=binding["collection"] == "epic16", complete_object_bytes=expected_bytes)
        code = 0
    except BaseException as exc:
        R.update(complete=False, full_model_verified=False, all_epic16_verified=False, error=failure(exc))
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START, cpu_seconds=usage.ru_utime+usage.ru_stime,
                 maxrss_bytes=usage.ru_maxrss*1024, metadata_reserved_bytes_before_receipt=META_BYTES,
                 shared_checkpoint_seconds=840, outer_seconds_requested=900,
                 evidence=[dict(path=k, **v) for k, v in sorted(META_FILES.items())])
        raw = encode(R)
        need(len(raw) <= 262144, "FINAL_RECEIPT_BOUND")
        if CREATED:
            try:
                save("receipt.json", raw)
            except BaseException as exc:
                R.update(complete=False, full_model_verified=False, all_epic16_verified=False,
                         exit_code=1, publication_error=failure(exc))
                raw, code = encode(R), 1
                need(len(raw) <= 262144, "FAILED_RECEIPT_BOUND")
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
