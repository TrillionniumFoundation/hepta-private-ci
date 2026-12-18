"""Explicit bounded successor of unknown fragmented phase14; original history remains unknown."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-fragmented-phase14-successor-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = None
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
OLD_JOB = "1a28b244f05-774e-6662"
OLD_DIGEST = "50cdda22fd037cc4d471a98d32579e7537c576d90954d4c59dcc2b65002652e5"
HISTORY_PINS = {"original_start":{"bytes":1510,"sha256":"ade9d5304c23ddfb2b57a639d9864a8cd067d1c2ca837e0696519be5f52bf80d","git_blob":"c9493a571bfac3eb651877c52778437e0f8a7e04"},"retirement":{"bytes":1157,"sha256":"85383efd338c8c0ee082aca2b98d33f438429f60eb852666ef9e900e92d26420","git_blob":"9cf0b2a7c9e4b255f6a845a18b46e4026a4b4c62"},"service_status":{"bytes":1516,"sha256":"f97bf31e0c4f53fcb0ddede1553a4dd51d8cb663e1473320a10c6d37f0c9a80d","git_blob":"29e27c64492fed5120b70a169f14ea569caf47c4"},"old_output_observation":{"bytes":139,"sha256":"60931d286f3df74d9b16bde0d68601b30015de2d68e49c825e244bce48f1526e","git_blob":"1c89126c2e5c43dca6c3abad21bc8bf8ac0139df"},"old_job_directory_observation":{"bytes":267,"sha256":"54af3cd0c260c0372671a387cf6575781750c0065e65947c5ba6aae247c98d40","git_blob":"99065dcca013074cd3154ddcb93e576a09c9f41f"},"original_process":{"bytes":1014,"sha256":"107b9cb16f7112cd8a7d2f49ef1e581bda07027813b576c00aec7e19bfa40628","git_blob":"6983e2eda7182d099f04d8d28f327d3a7f40c3e1"},"original_binding":{"bytes":266,"sha256":"ad969631360646aa584b61c7475ceccb1bcc038d2c132547d23a8906b25475a4","git_blob":"c3a9acf7cde8b650310e85659f7f63c202b69815"}}
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.fragmented-phase-successor.v1", "complete": False,
     "superseding_attempt_id": "fragmented_phase_14_v1_successor_01",
     "original_job_id": OLD_JOB, "original_request_digest": OLD_DIGEST,
     "original_historical_execution_outcome": "unknown", "original_cost": None,
     "unknown_original_cost_not_counted_as_zero": True, "current_process_quiescence_verified": False,
     "original_request_replayed": False, "future_original_launch_fenced": True,
     "parts": [], "extents": [], "heads": {}, "network_retries": 0, "automatic_next_stage": False,
     "old_partial_read": False, "old_partial_reused": False, "old_files_modified": False,
     "original_plan_unchanged": True, "full_model_verified": False, "all_epic16_verified": False,
     "model_loaded": False, "encoder_accepted": False, "science_executed": False}

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def failure(exc):
    code = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    return {"type": type(exc).__name__, "code": code if re.fullmatch("[A-Z0-9_]+", code) else "OPERATION_FAILED",
            "errno": getattr(exc, "errno", None)}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False)+"\n").encode()

def frozen_producer():
    need(PRODUCER.resolve() == PRODUCER, "CANONICAL_PRODUCER")
    fd = os.open(PRODUCER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == 19194, "PRODUCER_FILE")
        raw = os.read(fd, 32769)
        after = os.fstat(fd)
        fp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)
        need(len(raw) == 19194 and hashlib.sha256(raw).hexdigest() == PRODUCER_SHA
             and fp(before) == fp(after) == fp(os.stat(PRODUCER, follow_symlinks=False)), "PRODUCER_ORIGINAL")
    finally:
        os.close(fd)
    namespace = {"__name__": "_frozen_extent_transport", "__file__": str(PRODUCER)}
    exec(compile(raw, str(PRODUCER), "exec"), namespace)
    namespace.update(START=START, DEADLINE=DEADLINE, TASK=TASK, OUT=OUT, R=R, CREATED=False,
                     META_BYTES=0, META_FILES={}, META_LOCK=threading.Lock())
    return namespace, raw


def transfer_part(spec):
    begin = time.monotonic()
    row = dict(spec, complete=False, attempted=False, request_attempts=0, responses=[],
               written_bytes=0, response_read_bytes=0, partial_identity_verified=False)
    partial, final = OUT/"parts"/(spec["id"]+".partial"), OUT/"parts"/(spec["id"]+".part")
    fd, h = None, hashlib.sha256()
    try:
        N["checkpoint"]()
        need(re.fullmatch(r"e[0-9]{3}_p[0-3]", spec["id"]) and 0 < spec["bytes"] <= 2097152
             and spec["last"]+1-spec["first"] == spec["bytes"], "BOUNDED_SUBRANGE")
        hs = N["request_headers"]()
        hs.update({"Range": "bytes=%d-%d" % (spec["first"], spec["last"]),
                   "If-Match": spec["etag"], "If-Unmodified-Since": spec["last_modified"]})
        row.update(request_headers=hs, attempted=True)
        with N["open_once"](spec["url"], "GET", hs, row, "epic16") as response:
            headers = row["responses"][-1]["headers"]
            need(response.status == 206 and headers["Content-Length"] == [str(spec["bytes"])]
                 and headers["Content-Range"] == ["bytes %d-%d/%d" % (
                     spec["first"], spec["last"], spec["total_bytes"])]
                 and headers["Content-Encoding"] in ([], ["identity"]) and not headers["Transfer-Encoding"]
                 and N["etag"](headers) == spec["etag"]
                 and headers["Last-Modified"] == [spec["last_modified"]], "EXACT_SUBRANGE_206")
            row["response_admitted"] = True
            fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            row["retained_path"] = partial.relative_to(OUT).as_posix()
            while True:
                N["checkpoint"]()
                block = response.read(min(1048576, spec["bytes"]+1-row["written_bytes"]))
                if not block:
                    break
                row["response_read_bytes"] += len(block)
                need(row["written_bytes"]+len(block) <= spec["bytes"], "BODY_LONG")
                view = memoryview(block)
                while view:
                    N["checkpoint"]()
                    count = os.write(fd, view)
                    need(count > 0, "SHORT_WRITE")
                    h.update(view[:count])
                    row["written_bytes"] += count
                    view = view[count:]
        need(row["written_bytes"] == spec["bytes"], "BODY_INCOMPLETE")
        os.fsync(fd)
        need(os.fstat(fd).st_size == spec["bytes"], "STREAM_SIZE")
        os.close(fd)
        fd = None
        need(not os.path.lexists(final), "FINAL_EXISTS")
        os.rename(partial, final)
        row["retained_path"] = final.relative_to(OUT).as_posix()
        final.chmod(0o444)
        observed = N["disk_hash"](final, spec["bytes"], C)
        need(observed["sha256"] == h.hexdigest(), "STREAM_DISK_SHA")
        row.update(complete=True, partial_identity_verified=True, disk_identity=observed)
    except BaseException as exc:
        row["error"] = failure(exc)
    finally:
        if fd is not None:
            try:
                row["file_bytes_on_close"] = os.fstat(fd).st_size
                os.fsync(fd)
            except BaseException as exc:
                row["close_error"] = failure(exc)
            finally:
                try:
                    os.close(fd)
                except OSError as exc:
                    row["fd_close_error"] = failure(exc)
        row.update(written_prefix_sha256=h.hexdigest(), elapsed_seconds=time.monotonic()-begin)
        try:
            raw = encode(row)
            N["save"]("part_records/"+spec["id"]+".json", raw)
            row["record_original_identity"] = C["identity"](raw)
        except BaseException as exc:
            row.update(complete=False, record_publication_error=failure(exc))
    return row

def assemble_extent(spec, rows):
    row = {"schema": "hepta.fixed-inputs.fragmented-extent.v2", "id": spec["id"], "canonical_spec": spec,
           "method": "disk_assembly_of_bounded_new_subranges", "complete": False, "written_bytes": 0,
           "partial_identity_verified": False, "ordered_parts": [], "network_requests_here": 0}
    partial, final = OUT/"extents"/(spec["id"]+".partial"), OUT/"extents"/(spec["id"]+".extent")
    fd, h = None, hashlib.sha256()
    try:
        need(0 < spec["bytes"] <= 8388608 and len(rows) == (spec["bytes"]+2097151)//2097152
             and all(p["complete"] for p in rows), "SUBRANGES_INCOMPLETE")
        cursor = spec["first"]
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["retained_path"] = partial.relative_to(OUT).as_posix()
        for index, part in enumerate(rows):
            N["checkpoint"]()
            need(part["part_index"] == index and part["parent_extent_id"] == spec["id"]
                 and part["first"] == cursor and part["bytes"] == min(2097152, spec["last"]+1-cursor)
                 and part["last"]+1 == cursor+part["bytes"], "ORDERED_COVERAGE")
            path = OUT/part["retained_path"]
            observed = N["disk_hash"](path, part["bytes"], C)
            need(observed == part["disk_identity"], "SUBRANGE_UNCHANGED")
            source_fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            ph, copied = hashlib.sha256(), 0
            try:
                before = os.fstat(source_fd)
                need(C["fingerprint"](before) == observed["stat"], "COPY_SOURCE_STAT")
                while copied < part["bytes"]:
                    N["checkpoint"]()
                    block = os.read(source_fd, min(1048576, part["bytes"]-copied))
                    need(bool(block), "SOURCE_SHORT")
                    ph.update(block)
                    copied += len(block)
                    view = memoryview(block)
                    while view:
                        count = os.write(fd, view)
                        need(count > 0, "ASSEMBLY_SHORT_WRITE")
                        h.update(view[:count])
                        row["written_bytes"] += count
                        view = view[count:]
                need(not os.read(source_fd, 1) and ph.hexdigest() == observed["sha256"]
                     and C["fingerprint"](os.fstat(source_fd)) == observed["stat"]
                     and C["fingerprint"](os.stat(path, follow_symlinks=False)) == observed["stat"],
                     "COPY_SOURCE_CHANGED")
            finally:
                os.close(source_fd)
            row["ordered_parts"].append({"part_id": part["id"], "first": part["first"], "last": part["last"],
                "source_path": str(path), "source_record_path": str(OUT/"part_records"/(part["id"]+".json")),
                "source_record_identity": part["record_original_identity"], "independent_input_disk_identity": observed})
            cursor = part["last"]+1
        need(cursor == spec["last"]+1 and row["written_bytes"] == spec["bytes"], "FULL_CANONICAL_EXTENT")
        os.fsync(fd)
        need(os.fstat(fd).st_size == spec["bytes"], "ASSEMBLY_SIZE")
        os.close(fd)
        fd = None
        need(not os.path.lexists(final), "ASSEMBLY_FINAL_EXISTS")
        os.rename(partial, final)
        row["retained_path"] = final.relative_to(OUT).as_posix()
        final.chmod(0o444)
        observed = N["disk_hash"](final, spec["bytes"], C)
        need(observed["sha256"] == h.hexdigest(), "ASSEMBLY_STREAM_DISK_SHA")
        row.update(complete=True, partial_identity_verified=True, disk_identity=observed,
                   no_publisher_extent_digest_claimed=True, full_video_publisher_md5_pending=True)
    except BaseException as exc:
        row["error"] = failure(exc)
    finally:
        if fd is not None:
            try:
                row["file_bytes_on_close"] = os.fstat(fd).st_size
                os.fsync(fd)
            except BaseException as exc:
                row["close_error"] = failure(exc)
            finally:
                try:
                    os.close(fd)
                except OSError as exc:
                    row["fd_close_error"] = failure(exc)
        row["written_prefix_sha256"] = h.hexdigest()
        try:
            raw = encode(row)
            N["save"]("extent_records/"+spec["id"]+".json", raw)
            row["record_original_identity"] = C["identity"](raw)
        except BaseException as exc:
            row.update(complete=False, record_publication_error=failure(exc))
    return row

def expected_plan(phase, specs):
    parts = []
    for e in specs:
        need(e["collection"] == "epic16" and e["method"] == "range_get"
             and 0 < e["bytes"] <= 8388608 and e["last"]+1-e["first"] == e["bytes"], "CANONICAL_EXTENT")
        for i in range((e["bytes"]+2097151)//2097152):
            first = e["first"]+i*2097152
            size = min(2097152, e["last"]+1-first)
            parts.append({"id": e["id"]+"_p"+str(i), "parent_extent_id": e["id"], "part_index": i,
                "first": first, "last": first+size-1, "bytes": size, "url": e["url"], "etag": e["etag"],
                "last_modified": e["last_modified"], "object_id": e["object_id"],
                "object_index": e["object_index"], "total_bytes": e["total_bytes"]})
    need(0 < len(parts) <= 64 and sum(p["bytes"] for p in parts) == phase["body_bytes"], "PARTS_BODY_BOUND")
    return {"schema": "hepta.fixed-inputs.fragmented-phase-plan.v1", "canonical_plan_sha256": PLAN_SHA,
        "phase_index": phase["phase_index"], "extent_ids": phase["extent_ids"], "max_subrange_bytes": 2097152,
        "max_concurrent_http_requests": 2, "total_get_requests": len(parts), "total_http_body_bytes": phase["body_bytes"],
        "new_payload_storage_bytes": 2*phase["body_bytes"], "outer_seconds": 900, "checkpoint_seconds": 840,
        "memory_bytes": 1073741824, "cpu_quota_percent": 100, "network_retries": 0,
        "automatic_next_task": False, "old_partials_reused": False, "parts": parts}

def verify_unknown_history(b):
    need(set(b["observations"]) == set(HISTORY_PINS), "EXACT_ORIGINAL_OBSERVATION_SET")
    bodies = {}
    for name, pin in HISTORY_PINS.items():
        body = b["observations"][name]
        need(type(body) is str and C["identity"](body.encode()) == pin, "ORIGINAL_OBSERVATION_IDENTITY")
        suffix = ".original.txt" if name in ("old_output_observation", "old_job_directory_observation") else ".original.json"
        bodies[name+suffix] = body.encode()
    original = json.loads(b["observations"]["original_process"])
    original_binding = json.loads(b["observations"]["original_binding"])
    old = json.loads(b["observations"]["original_start"])["job"]
    fence = json.loads(b["observations"]["retirement"])
    service = json.loads(b["observations"]["service_status"])["services"]
    need(original_binding == {"schema": "hepta.fixed-inputs.fragmented-phase-binding.v1", "phase_index": 14,
         "plan_sha256": PLAN_SHA, "prefix_receipt_sha256": PREFIX_SHA}
         and original["stdin"] == b["observations"]["original_binding"]
         and original["host"] == "desktop" and original["executable"] == sys.executable
         and original["cwd"] == str(TASK.parent) and original["timeout_seconds"] == 900
         and original["memory_max_bytes"] == 1073741824 and original["cpu_quota_percent"] == 100
         and original["args"] == ["-I", "-S", "-B", "-u",
             str(TASK.parent/"ndu-fixed-input-fragmented-phase-20261218-v1.py"),
             "e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1",
             HISTORY_PINS["original_binding"]["sha256"]], "EXACT_FROZEN_ORIGINAL_PROCESS")
    need(old["id"] == OLD_JOB and old["request_digest"] == OLD_DIGEST and old["launch_state"] == "launch_unknown"
         and old["args"] == original["args"] and old["executable"] == original["executable"]
         and old["idempotency_key"] == original["idempotency_key"], "EXACT_UNKNOWN_ORIGINAL_LAUNCH")
    need(fence["job_id"] == OLD_JOB and fence["request_digest"] == OLD_DIGEST
         and fence["state"] == "retired_unobserved" and fence["future_original_launch_fenced"] is True
         and fence["original_request_must_not_be_replayed"] is True and fence["retirement_publication_confirmed"] is True
         and fence["historical_execution_outcome"] == "unknown"
         and fence["current_process_quiescence_verified"] is False, "EXACT_FUTURE_LAUNCH_FENCE")
    need(len(service) == 1 and service[0]["name"] == "hepta-runtime-job-"+OLD_JOB
         and service[0]["resolution"] == "not_found" and service[0]["resolution_complete"] is True
         and len(service[0]["observations"]) == 2
         and {v["scope"] for v in service[0]["observations"]} == {"system", "user"}
         and all(v["observation_complete"] is True and v["properties"]["LoadState"] == "not-found"
                 and v["properties"]["ActiveState"] == "inactive" and v["properties"]["MainPID"] == "0"
                 for v in service[0]["observations"]), "LIMITED_ORIGINAL_UNIT_OBSERVATION")
    need(not os.path.lexists(TASK/"fragmented_phase_14_v1"), "UNKNOWN_ORIGINAL_OUTPUT_PRESENT")
    return bodies

def main():
    global N, C, CREATED, OUT
    code = 1
    try:
        need(len(sys.argv) == 3 and all(re.fullmatch("[0-9a-f]{64}", x) for x in sys.argv[1:]), "BOUND_ARGUMENTS")
        need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
             and sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python",
             "FROZEN_PYTHON")
        need(TASK.resolve() == TASK and Path(__file__).absolute() == SOURCE, "CANONICAL_SOURCE")
        N, producer_raw = frozen_producer()
        C, helper_raw = N["frozen_helper"]()
        source_raw, _ = C["read_small"](SOURCE, 65536)
        need(hashlib.sha256(source_raw).hexdigest() == sys.argv[1], "SOURCE_SHA")
        raw = sys.stdin.buffer.read(65537)
        need(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == sys.argv[2], "BINDING_SHA")
        b = json.loads(raw)
        need(set(b) == {"schema", "phase_index", "plan_sha256", "prefix_receipt_sha256", "observations"}
             and b["schema"] == "hepta.fixed-inputs.fragmented-phase-successor-binding.v1"
             and b["plan_sha256"] == PLAN_SHA and b["prefix_receipt_sha256"] == PREFIX_SHA
             and type(b["phase_index"]) is int and b["phase_index"] == 14, "BINDING_SCHEMA")
        history_originals = verify_unknown_history(b)
        phase_index = 14
        OUT = TASK/"fragmented_phase_14_v1_successor_01"
        N["OUT"] = OUT
        old_output = TASK/("phase_"+str(phase_index).zfill(2))
        need(not os.path.lexists(old_output), "ORIGINAL_PHASE_OUTPUT_EXISTS")
        plan_path, prefix_path = TASK/"verify_01/plan.original.json", TASK/"verify_01/receipt.json"
        plan_raw, _ = C["read_small"](plan_path, 262144)
        prefix_raw, _ = C["read_small"](prefix_path, 65536)
        need(hashlib.sha256(plan_raw).hexdigest() == PLAN_SHA
             and hashlib.sha256(prefix_raw).hexdigest() == PREFIX_SHA, "FROZEN_INPUTS")
        plan = json.loads(plan_raw)
        C["check_plan"](plan)
        phase = plan["phases"][phase_index-1]
        need(phase["phase_index"] == phase_index and phase["collection"] == "epic16"
             and phase["conditional_head_objects"] == [], "FROZEN_EPIC_PHASE")
        specs = [next(x for x in plan["extents"] if x["id"] == key) for key in phase["extent_ids"]]
        need(0 < len(specs) <= 16 and sum(x["bytes"] for x in specs) == phase["body_bytes"] <= 134217728,
             "PHASE_PAYLOAD_BOUND")
        verification = json.loads(prefix_raw)
        need(verification["schema"] == "hepta.fixed-inputs.prefix-verification.v1"
             and verification["exit_code"] == 0 and verification["prefixes_verified"] is True
             and verification["source_unchanged"] is True and verification["source"]["sha256"] == N["HELPER_SHA"]
             and verification["source"]["git_blob"] == N["HELPER_GIT"]
             and verification["plan"]["sha256"] == PLAN_SHA, "PREFIX_VERIFICATION_BINDING")
        observed = {x["id"]: x for x in verification["prefixes"]}
        need(len(observed) == len(verification["prefixes"]) == 10, "TEN_PREFIX_OBSERVATIONS")
        for p in plan["prefixes"]:
            row = observed[p["id"]]
            need(row["verified"] is True and row["source_path"] == p["source_path"] and
                 row["read_bytes"] == row["expected_bytes"] == p["bytes"] and
                 row["observed_read_sha256"] == p["expected_sha256"] and
                 (p["expected_md5"] is None or row["observed_read_md5"] == p["expected_md5"]),
                 "EXACT_PREFIX_OBSERVATIONS")
        selected = expected_plan(phase, specs)
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824
             +2*phase["body_bytes"], "EXTRA_FRAGMENTED_DISK")
        R.update(phase_index=phase_index, collection="epic16", source=C["identity"](source_raw),
            producer=C["identity"](producer_raw), helper=C["identity"](helper_raw), plan=C["identity"](plan_raw),
            prefix_receipt=C["identity"](prefix_raw), binding=C["identity"](raw),
            subrange_plan=C["identity"](encode(selected)), requested_extent_ids=phase["extent_ids"],
            requested_body_bytes=phase["body_bytes"], total_planned_get_requests=len(selected["parts"]),
            new_payload_storage_bytes=2*phase["body_bytes"], resources=resources, max_network_threads=2,
            per_socket_timeout_max_seconds=20, original_phase_output_absent_before_network=True,
            old_output_absence_is_not_historical_nonexecution=True, prefix_snapshot_is_not_immutable_lease=True,
            authoritative_prefix_H_terminal_is_ROOT_dispatch_prerequisite=True,
            only_this_bound_phase_executed=True, original_observations=HISTORY_PINS,
            original_fragmented_output_absent_before_network=True,
            original_observations_are_bounded_not_global_quiescence=True)
        originals = [("source.original.py", source_raw), ("producer.original.py", producer_raw),
            ("helper.original.py", helper_raw), ("plan.original.json", plan_raw),
            ("prefix_receipt.original.json", prefix_raw), ("binding.original.json", raw),
            ("selected_phase.json", encode(phase)), ("subrange_plan.json", encode(selected))]
        originals.extend(history_originals.items())
        unchanged = [(SOURCE, source_raw), (PRODUCER, producer_raw), (N["HELPER"], helper_raw),
                     (plan_path, plan_raw), (prefix_path, prefix_raw)]
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = N["CREATED"] = True
        for name in ("parts", "part_records", "extents", "extent_records"):
            (OUT/name).mkdir()
        for name, data in originals:
            N["save"](name, data)
        R["parts"] = [dict(p, complete=False, attempted=False, written_bytes=0, error={"code": "NOT_RETURNED"})
                      for p in selected["parts"]]
        positions = {p["id"]: i for i, p in enumerate(selected["parts"])}
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(transfer_part, p) for p in selected["parts"]]
            for future in cf.as_completed(pending):
                row = future.result()
                R["parts"][positions[row["id"]]] = row
        for spec in specs:
            rows = [p for p in R["parts"] if p["parent_extent_id"] == spec["id"]]
            R["extents"].append(assemble_extent(spec, rows))
        R["written_network_payload_bytes"] = sum(p["written_bytes"] for p in R["parts"])
        R["successful_subrange_ids"] = [p["id"] for p in R["parts"] if p["complete"]]
        R["successful_extent_ids"] = [p["id"] for p in R["extents"] if p["complete"]]
        for path, before in unchanged:
            after, _ = C["read_small"](path, 262144)
            need(after == before, "FROZEN_ORIGINAL_CHANGED")
        R["source_and_original_metadata_unchanged"] = True
        R["original_phase_output_absent_after_network"] = not os.path.lexists(old_output)
        need(R["original_phase_output_absent_after_network"], "ORIGINAL_PHASE_OUTPUT_APPEARED")
        R["original_fragmented_output_absent_after_network"] = not os.path.lexists(TASK/"fragmented_phase_14_v1")
        need(R["original_fragmented_output_absent_after_network"], "UNKNOWN_ORIGINAL_OUTPUT_APPEARED")
        R["resources_after"] = C["resource_state"](plan)
        need(R["resources_after"]["cgroup_membership"] == resources["cgroup_membership"], "CGROUP_CHANGED")
        N["checkpoint"]()
        R["complete"] = len(R["extents"]) == len(specs) and all(x["complete"] for x in R["extents"])
        code = 0 if R["complete"] else 2
    except BaseException as exc:
        R["complete"], R["error"], code = False, failure(exc), 1
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START,
            cpu_seconds=usage.ru_utime+usage.ru_stime, maxrss_bytes=usage.ru_maxrss*1024,
            metadata_reserved_bytes_before_receipt=N.get("META_BYTES", 0), outer_seconds_requested=900,
            shared_checkpoint_seconds=840, evidence=[dict(path=k, **v) for k, v in sorted(N.get("META_FILES", {}).items())])
        final = encode(R)
        need(len(final) <= 262144, "FINAL_RECEIPT_BOUND")
        if CREATED:
            try:
                N["save"]("receipt.json", final)
            except BaseException as exc:
                R.update(complete=False, exit_code=1, publication_error=failure(exc))
                final, code = encode(R), 1
                need(len(final) <= 262144, "FAILED_RECEIPT_BOUND")
        sys.stdout.buffer.write(final)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
