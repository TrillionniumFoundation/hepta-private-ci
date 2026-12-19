"""One explicit successor of unknown phase20/subphase2; fixed 40 GETs and preserved unknown history."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-mib-subphase20-2-successor-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = None
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
SUBPHASES = {(19, 1): (8, 64782738, 62), (19, 2): (8, 67108864, 64),
             (20, 1): (8, 67108864, 64), (20, 2): (5, 41100078, 40)}
OLD_JOB = "1a28bcea57c-774e-6ac3"
OLD_DIGEST = "151e3f8e180aa6ea366b3bb79ad7df24828843206ea7fc4bb248f50c9ef633a0"
OLD_OUTPUT = TASK/"fragmented_phase_20_subphase_02_mib_v1"
HISTORY_PINS = {"original_start":{"bytes":1498,"sha256":"051f2cd34fe30c8195c3cbdbc58b5debb665b2b77e96e1c8ccd205c1f14e933b","git_blob":"c9137fb684e59899e08375070f6ecbfb52da3093"},"original_reconciliation":{"bytes":1474,"sha256":"83e44cf9fee6e0aee83aac134c0bf9a8abf527eed9ed7928e0b694f6d098317e","git_blob":"f4de320ab5952f0031c8caeb23370415a59f86e8"},"retirement":{"bytes":1157,"sha256":"3a2c81add849502f086558a19c049739b4e0149ad537f302fbfe95db7eabe70e","git_blob":"75c9e9587c042e10e1f3ef7b71723224de428784"},"service_status":{"bytes":1524,"sha256":"f35851978c0aaa338a9e699d844c74c3591921dd69e6f66cd8c8737d31d9c43d","git_blob":"778fb2e94c599176f95b958b4b4428d17966f875"},"old_output_observation":{"bytes":155,"sha256":"d5541ef03f2ee4c74b8a223479f1a10b7be02bd44e13697afb1b31f052495dde","git_blob":"dca77230e75c24e7b411d76b2c4adeb366ab47a6"},"old_job_directory_observation":{"bytes":267,"sha256":"5ed3c386ca54f056d3f8d78121783ac254dae011e3345f31698edef00d9ce403","git_blob":"d3cfe7dc89331a4f5406c21d2dc75a10e9679b03"},"original_process":{"bytes":1024,"sha256":"3a30b6fc7ce1dfb96b00482bcabdd19b68ddb54911c6c56dd856a1079463265b","git_blob":"94a91a4a93d7554b0e5c4091b86c4f20c514030f"},"original_binding":{"bytes":285,"sha256":"357eef3ec76b086266769804e87842ab92949bdef9b261e9933c8decb1292ce3","git_blob":"182fd9db4618288915fb82a45ab10b2e8771bc4b"}}
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.mib-subphase-successor.v1", "complete": False,
     "superseding_attempt_id": "fragmented_phase_20_subphase_02_mib_v1_successor_01",
     "original_job_id": OLD_JOB, "original_request_digest": OLD_DIGEST,
     "original_historical_execution_outcome": "unknown", "original_cost": None,
     "unknown_original_cost_not_counted_as_zero": True, "current_process_quiescence_verified": False,
     "original_request_replayed": False, "future_original_launch_fenced": True,
     "original_business_effects_reverted": False,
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
        need(re.fullmatch(r"e[0-9]{3}_q[0-7]", spec["id"]) and type(spec["bytes"]) is int and 0 < spec["bytes"] <= 1048576, "FIXED_SUBRANGE")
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
    row = {"schema": "hepta.fixed-inputs.fragmented-extent.v3", "id": spec["id"], "canonical_spec": spec,
           "method": "disk_assembly_of_new_mib_subranges", "complete": False, "written_bytes": 0,
           "partial_identity_verified": False, "ordered_parts": [], "network_requests_here": 0}
    partial, final = OUT/"extents"/(spec["id"]+".partial"), OUT/"extents"/(spec["id"]+".extent")
    fd, h = None, hashlib.sha256()
    try:
        need(len(rows) == (spec["bytes"]+1048575)//1048576 and all(p["complete"] for p in rows), "SUBRANGES_INCOMPLETE")
        cursor = spec["first"]
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["retained_path"] = partial.relative_to(OUT).as_posix()
        for index, part in enumerate(rows):
            N["checkpoint"]()
            need(part["part_index"] == index and part["parent_extent_id"] == spec["id"]
                 and part["first"] == cursor and part["last"]+1 == cursor+part["bytes"]
                 and 0 < part["bytes"] <= 1048576, "ORDERED_COVERAGE")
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
        need(cursor == spec["last"]+1 and row["written_bytes"] == spec["bytes"] and 0 < spec["bytes"] <= 8388608, "FULL_CANONICAL_EXTENT")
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

def expected_plan(phase, specs, subphase_index, original_ids):
    parts = []
    for e in specs:
        need(e["collection"] == "epic16" and e["method"] == "range_get"
             and 0 < e["bytes"] <= 8388608 and e["last"]+1-e["first"] == e["bytes"], "CANONICAL_EXTENT")
        for i in range((e["bytes"]+1048575)//1048576):
            first = e["first"]+i*1048576
            size = min(1048576, e["last"]+1-first)
            parts.append({"id": e["id"]+"_q"+str(i), "parent_extent_id": e["id"], "part_index": i,
                "first": first, "last": first+size-1, "bytes": size, "url": e["url"], "etag": e["etag"],
                "last_modified": e["last_modified"], "object_id": e["object_id"],
                "object_index": e["object_index"], "total_bytes": e["total_bytes"]})
    frozen = SUBPHASES[(phase["phase_index"], subphase_index)]
    need((len(specs), sum(p["bytes"] for p in parts), len(parts)) == frozen
         and len(specs) <= 8 and len(parts) <= 64 and phase["body_bytes"] == frozen[1], "FIXED_SUBPHASE_WORK")
    return {"schema": "hepta.fixed-inputs.mib-subphase-plan.v1", "canonical_plan_sha256": PLAN_SHA,
        "phase_index": phase["phase_index"], "subphase_index": subphase_index,
        "original_phase_extent_ids": original_ids, "extent_ids": phase["extent_ids"], "max_subrange_bytes": 1048576,
        "max_canonical_per_subphase": 8, "max_concurrent_http_requests": 2, "total_get_requests": len(parts),
        "total_http_body_bytes": phase["body_bytes"], "new_payload_storage_bytes": 2*phase["body_bytes"],
        "outer_seconds": 900, "checkpoint_seconds": 840, "memory_bytes": 1073741824, "cpu_quota_percent": 100,
        "network_retries": 0, "automatic_next_task": False, "old_partials_reused": False, "parts": parts}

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
    reconciled = json.loads(b["observations"]["original_reconciliation"])
    fence = json.loads(b["observations"]["retirement"])
    service = json.loads(b["observations"]["service_status"])["services"]
    need(original_binding == {"schema":"hepta.fixed-inputs.mib-subphase-binding.v1","phase_index":20,
         "subphase_index":2,"plan_sha256":PLAN_SHA,"prefix_receipt_sha256":PREFIX_SHA}
         and original["stdin"] == b["observations"]["original_binding"]
         and original["host"] == "desktop" and original["executable"] == sys.executable
         and original["cwd"] == str(TASK.parent) and original["timeout_seconds"] == 900
         and original["memory_max_bytes"] == 1073741824 and original["cpu_quota_percent"] == 100
         and original["nice"] == 5 and original["env"] == {"PYTHONUNBUFFERED":"1","PYTHONDONTWRITEBYTECODE":"1"}
         and original["args"] == ["-I","-S","-B","-u",
             str(TASK.parent/"ndu-fixed-input-mib-subphase-20261218-v1.py"),
             "663a81c365ff24c030e9d46a9d026f6d306873af7c632d8278324b7fb43962f8",
             HISTORY_PINS["original_binding"]["sha256"]], "EXACT_FROZEN_ORIGINAL_PROCESS")
    need(old["id"] == OLD_JOB and old["request_digest"] == OLD_DIGEST and old["launch_state"] == "launch_unknown"
         and old["args"] == original["args"] and old["executable"] == original["executable"]
         and old["idempotency_key"] == original["idempotency_key"], "EXACT_UNKNOWN_ORIGINAL_LAUNCH")
    need(reconciled["audit_recorded"] is True and reconciled["reused"] is True
         and reconciled["retried_launch"] is False and reconciled["launch"] is None
         and reconciled["job"] == old and reconciled["status"]["job_id"] == OLD_JOB
         and reconciled["status"]["state"] == "status_unavailable"
         and reconciled["status"]["status_authoritative"] is False, "ORIGINAL_RECONCILIATION_NOT_NEW_LAUNCH")
    need(fence["job_id"] == OLD_JOB and fence["request_digest"] == OLD_DIGEST
         and fence["state"] == "retired_unobserved" and fence["future_original_launch_fenced"] is True
         and fence["original_request_must_not_be_replayed"] is True and fence["retirement_publication_confirmed"] is True
         and fence["historical_execution_outcome"] == "unknown"
         and fence["current_process_quiescence_verified"] is False
         and fence["business_effects_reverted"] is False, "EXACT_FUTURE_LAUNCH_FENCE")
    need(len(service) == 1 and service[0]["name"] == "hepta-runtime-job-"+OLD_JOB+".service"
         and service[0]["resolution"] == "not_found" and service[0]["resolution_complete"] is True
         and len(service[0]["observations"]) == 2
         and {v["scope"] for v in service[0]["observations"]} == {"system","user"}
         and all(v["observation_complete"] is True and v["properties"]["LoadState"] == "not-found"
                 and v["properties"]["ActiveState"] == "inactive" and v["properties"]["MainPID"] == "0"
                 for v in service[0]["observations"]), "LIMITED_ORIGINAL_UNIT_OBSERVATION")
    need(not os.path.lexists(OLD_OUTPUT), "UNKNOWN_ORIGINAL_OUTPUT_PRESENT")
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
        need(set(b) == {"schema", "phase_index", "subphase_index", "plan_sha256", "prefix_receipt_sha256", "observations"}
             and b["schema"] == "hepta.fixed-inputs.mib-subphase-successor-binding.v1"
             and b["plan_sha256"] == PLAN_SHA and b["prefix_receipt_sha256"] == PREFIX_SHA
             and type(b["phase_index"]) is int and type(b["subphase_index"]) is int
             and (b["phase_index"], b["subphase_index"]) == (20,2), "BINDING_SCHEMA")
        history_originals = verify_unknown_history(b)
        phase_index, subphase_index = b["phase_index"], b["subphase_index"]
        OUT = TASK/"fragmented_phase_20_subphase_02_mib_v1_successor_01"
        N["OUT"] = OUT
        old_output = TASK/("phase_"+str(phase_index).zfill(2))
        old_fragmented = TASK/("fragmented_phase_%02d_v1" % phase_index)
        need(not os.path.lexists(old_output) and not os.path.lexists(old_fragmented), "OLD_PHASE_OUTPUT_EXISTS")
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
        whole_phase = phase
        ids = whole_phase["extent_ids"][(subphase_index-1)*8:subphase_index*8]
        specs = [next(x for x in plan["extents"] if x["id"] == key) for key in ids]
        phase = {"phase_index": phase_index, "subphase_index": subphase_index, "extent_ids": ids,
                 "extent_count": len(ids), "body_bytes": sum(x["bytes"] for x in specs)}
        need((len(specs), phase["body_bytes"]) == SUBPHASES[(phase_index, subphase_index)][:2]
             and phase["body_bytes"] <= 67108864, "SUBPHASE_PAYLOAD_BOUND")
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
        selected = expected_plan(phase, specs, subphase_index, whole_phase["extent_ids"])
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824
             +2*phase["body_bytes"], "EXTRA_FRAGMENTED_DISK")
        R.update(phase_index=phase_index, subphase_index=subphase_index, subphase_count_for_original_phase=2,
            original_phase_extent_ids=whole_phase["extent_ids"], complete_original_phase_here=False,
            collection="epic16", source=C["identity"](source_raw),
            producer=C["identity"](producer_raw), helper=C["identity"](helper_raw), plan=C["identity"](plan_raw),
            prefix_receipt=C["identity"](prefix_raw), binding=C["identity"](raw),
            subrange_plan=C["identity"](encode(selected)), requested_extent_ids=phase["extent_ids"],
            requested_body_bytes=phase["body_bytes"], total_planned_get_requests=len(selected["parts"]),
            new_payload_storage_bytes=2*phase["body_bytes"], resources=resources, max_network_threads=2,
            per_socket_timeout_max_seconds=20, original_phase_output_absent_before_network=True,
            previous_fragmented_output_absent_before_network=True,
            old_output_absence_is_not_historical_nonexecution=True, prefix_snapshot_is_not_immutable_lease=True,
            authoritative_prefix_H_terminal_is_ROOT_dispatch_prerequisite=True,
            only_this_bound_subphase_executed=True, original_observations=HISTORY_PINS,
            original_subphase_output_absent_before_network=True,
            original_observations_are_bounded_not_global_quiescence=True)
        originals = [("source.original.py", source_raw), ("producer.original.py", producer_raw),
            ("helper.original.py", helper_raw), ("plan.original.json", plan_raw),
            ("prefix_receipt.original.json", prefix_raw), ("binding.original.json", raw),
            ("selected_phase.json", encode(whole_phase)), ("selected_subphase.json", encode(phase)),
            ("subrange_plan.json", encode(selected))]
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
        R["previous_fragmented_output_absent_after_network"] = not os.path.lexists(old_fragmented)
        need(R["original_phase_output_absent_after_network"] and R["previous_fragmented_output_absent_after_network"],
             "OLD_PHASE_OUTPUT_APPEARED")
        R["original_subphase_output_absent_after_network"] = not os.path.lexists(OLD_OUTPUT)
        need(R["original_subphase_output_absent_after_network"], "UNKNOWN_ORIGINAL_OUTPUT_APPEARED")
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
