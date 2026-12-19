"""Recover only e302 after the known failed phase20/subphase2 successor."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-epic20-2-mib-recovery-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = None
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
PARENTS = {"subphase20_2":{"root":"fragmented_phase_20_subphase_02_mib_v1_successor_01","job_id":"1a28bdd9009-774e-6b9f","schema":"hepta.fixed-inputs.mib-subphase-successor.v1","source":{"bytes":28745,"git_blob":"f0798063fa0a6439dbc2180097223ae6e1873f9e","sha256":"0693c2623fd5f8e521fa25a37059e0cc2c01d2eba5022822d68cbbc30f2bedd5"},"receipt":{"bytes":126495,"sha256":"4476563b30e2db80fcaaddfd4d39395c1f71e50318c485a723042aa86aab63c8","git_blob":"f08cca4de37be21c9d7943efa92b2240b8e263f3"},"status":{"bytes":732,"sha256":"c78f859ae547ceaefaa6bcbc25b5f247b04d2019905927ff6cddc79cd4edc373","git_blob":"a25b895cfcc3486c2e920319864c2d6aaebbc279"},"failed_ids":["e302"],"failed_part_ids":["e302_q2"],"failed_part_bytes":[736987],"written_body_bytes":40788489,"phase_index":20,"subphase_index":2,"canonical_ids":["e301","e302","e303","e304","e305"],"successful_ids":["e301","e303","e304","e305"],"unknown_history":{"old_job_directory_observation":{"bytes":267,"git_blob":"d3cfe7dc89331a4f5406c21d2dc75a10e9679b03","sha256":"5ed3c386ca54f056d3f8d78121783ac254dae011e3345f31698edef00d9ce403"},"old_output_observation":{"bytes":155,"git_blob":"dca77230e75c24e7b411d76b2c4adeb366ab47a6","sha256":"d5541ef03f2ee4c74b8a223479f1a10b7be02bd44e13697afb1b31f052495dde"},"original_binding":{"bytes":285,"git_blob":"182fd9db4618288915fb82a45ab10b2e8771bc4b","sha256":"357eef3ec76b086266769804e87842ab92949bdef9b261e9933c8decb1292ce3"},"original_process":{"bytes":1024,"git_blob":"94a91a4a93d7554b0e5c4091b86c4f20c514030f","sha256":"3a30b6fc7ce1dfb96b00482bcabdd19b68ddb54911c6c56dd856a1079463265b"},"original_reconciliation":{"bytes":1474,"git_blob":"f4de320ab5952f0031c8caeb23370415a59f86e8","sha256":"83e44cf9fee6e0aee83aac134c0bf9a8abf527eed9ed7928e0b694f6d098317e"},"original_start":{"bytes":1498,"git_blob":"c9137fb684e59899e08375070f6ecbfb52da3093","sha256":"051f2cd34fe30c8195c3cbdbc58b5debb665b2b77e96e1c8ccd205c1f14e933b"},"retirement":{"bytes":1157,"git_blob":"75c9e9587c042e10e1f3ef7b71723224de428784","sha256":"3a2c81add849502f086558a19c049739b4e0149ad537f302fbfe95db7eabe70e"},"service_status":{"bytes":1524,"git_blob":"778fb2e94c599176f95b958b4b4428d17966f875","sha256":"f35851978c0aaa338a9e699d844c74c3591921dd69e6f66cd8c8737d31d9c43d"}}}}
REPAIRS = {"epic20_subphase2_01":{"phase_index":20,"ids":["e302"],"parents":["subphase20_2"],"output":"recovery_epic20_subphase02_mib_01","body_bytes":8388608,"requests":8}}
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.mib-canonical-recovery.v1", "complete": False, "parts": [], "extents": [],
     "heads": {}, "network_retries": 0, "automatic_next_stage": False,
     "recovery_attempt_supersession": None,
     "old_payload_read": False, "old_payload_reused": False, "old_files_modified": False,
     "original_plan_unchanged": True, "all_epic16_verified": False, "model_loaded": False,
     "encoder_accepted": False, "science_executed": False}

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

def expected_plan(repair_id, cfg, specs):
    parts = []
    for e in specs:
        need(e["collection"] == "epic16" and e["method"] == "range_get"
             and 0 < e["bytes"] <= 8388608 and e["last"]+1-e["first"] == e["bytes"], "CANONICAL_INPUT")
        for i in range((e["bytes"]+1048575)//1048576):
            first = e["first"]+i*1048576
            size = min(1048576, e["last"]+1-first)
            parts.append({"id": e["id"]+"_q"+str(i), "parent_extent_id": e["id"], "part_index": i,
                "first": first, "last": first+size-1, "bytes": size, "url": e["url"], "etag": e["etag"],
                "last_modified": e["last_modified"], "object_id": e["object_id"],
                "object_index": e["object_index"], "total_bytes": e["total_bytes"]})
    body = sum(e["bytes"] for e in specs)
    need(len(parts) == cfg["requests"] <= 40 and body == cfg["body_bytes"] <= 41943040, "EXACT_NEW_WORK")
    return {"schema": "hepta.fixed-inputs.mib-recovery-plan.v1", "repair_id": repair_id,
        "canonical_plan_sha256": PLAN_SHA, "original_phase_index": cfg["phase_index"],
        "canonical_ids": cfg["ids"], "max_subrange_bytes": 1048576, "max_concurrent_http_requests": 2,
        "total_get_requests": len(parts), "total_http_body_bytes": body, "new_payload_storage_bytes": 2*body,
        "outer_seconds": 900, "checkpoint_seconds": 840, "memory_bytes": 1073741824,
        "cpu_quota_percent": 100, "network_retries": 0, "automatic_next_task": False,
        "old_payload_reused": False, "parts": parts}

def parent_originals(key, status_text, specs, originals, unchanged):
    rule, root = PARENTS[key], TASK/PARENTS[key]["root"]
    status_raw = status_text.encode()
    need(C["identity"](status_raw) == rule["status"], "EXACT_PARENT_H_ORIGINAL")
    status = json.loads(status_raw)
    need(status["job_id"] == rule["job_id"] and status["state"] == "failed" and status["exit_code"] == 2
         and status["timed_out"] is False and status["cancelled"] is False
         and status["output_complete"] is True and status["output_durable"] is True
         and status["terminal_publication_confirmed"] is True, "FAILED_PARENT_TERMINAL")
    raw, _ = C["read_small"](root/"receipt.json", 262144)
    need(C["identity"](raw) == rule["receipt"], "FULL_FROZEN_PARENT_RECEIPT")
    need(status["log_bytes"]["stdout"]["seen"] == status["log_bytes"]["stdout"]["stored"] == len(raw)
         and status["log_bytes"]["stderr"]["seen"] == status["log_bytes"]["stderr"]["stored"] == 0, "PARENT_LOG_LENGTH")
    old = json.loads(raw)
    legacy = key == "phase11"
    rows_key = "transfers" if legacy else "extents"
    unchanged_key = "source_helper_prefix_receipt_unchanged" if legacy else "source_and_original_metadata_unchanged"
    written_key = "written_payload_bytes" if legacy else "written_network_payload_bytes"
    need(old["schema"] == rule["schema"] and old["source"] == rule["source"]
         and old["complete"] is False and old["exit_code"] == 2
         and old["producer"]["sha256"] == PRODUCER_SHA and old["producer"]["git_blob"] == PRODUCER_GIT
         and old["plan"]["sha256"] == PLAN_SHA and old["prefix_receipt"]["sha256"] == PREFIX_SHA
         and old[unchanged_key] is True
         and [v["id"] for v in old[rows_key] if not v["complete"]] == rule["failed_ids"]
         and old[written_key] == rule["written_body_bytes"], "FIXED_PARENT_FAILURE_SET")
    if key == "subphase20_2":
        need(old["phase_index"] == 20 and old["subphase_index"] == 2
             and old["subphase_count_for_original_phase"] == 2
             and old["requested_extent_ids"] == rule["canonical_ids"]
             and old["successful_extent_ids"] == rule["successful_ids"]
             and len(old["extents"]) == 5 and len(old["parts"]) == 40
             and sum(v["complete"] is True for v in old["parts"]) == 39,
             "EXACT_FAILED_SUBPHASE_SUCCESSOR")
    if legacy:
        need([v["written_bytes"] for v in old["transfers"] if not v["complete"]] == rule["failed_transfer_bytes"],
             "FIXED_LEGACY_FAILURE_BYTES")
    else:
        need([v["id"] for v in old["parts"] if not v["complete"]] == rule["failed_part_ids"]
             and [v["written_bytes"] for v in old["parts"] if not v["complete"]] == rule["failed_part_bytes"],
             "FIXED_FRAGMENT_FAILURE_SET")
    evidence = {v["path"]: v for v in old["evidence"]}
    need(len(evidence) == len(old["evidence"]), "UNIQUE_PARENT_METADATA")
    originals.extend([("parents/"+key+"/receipt.original.json", raw),
                      ("parents/"+key+"/status.original.json", status_raw)])
    unchanged.append((root/"receipt.json", raw))
    def take(name, expected, cap=65536):
        path = root/name
        body, _ = C["read_small"](path, cap)
        identity = C["identity"](body)
        need(identity == expected and all(identity[k] == evidence[name][k] for k in ("bytes", "sha256")),
             "PARENT_METADATA_IDENTITY")
        originals.append(("parents/"+key+"/"+name, body))
        unchanged.append((path, body))
        return body
    take("source.original.py", rule["source"])
    records, parts = [], []
    for spec in specs:
        row = next(v for v in old[rows_key] if v["id"] == spec["id"])
        if legacy:
            need(all(row[k] == v for k, v in spec.items()) and row["complete"] is False
                 and row["retained_path"] == "extents/"+spec["id"]+".partial"
                 and row["partial_identity_verified"] is False, "FROZEN_LEGACY_FAILED_ROW")
            body = take("records/"+spec["id"]+".json", row["record_original_identity"], 16384)
            expected = dict(row)
            del expected["record_original_identity"]
            need(json.loads(body) == expected, "ORIGINAL_LEGACY_ROW")
            records.append({"id": spec["id"], "record": C["identity"](body),
                "reported_written_bytes": row["written_bytes"], "payload_read_or_reused": False})
            continue
        need(row["canonical_spec"] == spec and row["complete"] is False and row["written_bytes"] == 0
             and row["ordered_parts"] == [] and "retained_path" not in row
             and row["partial_identity_verified"] is False, "NO_FAILED_CANONICAL_PAYLOAD")
        body = take("extent_records/"+spec["id"]+".json", row["record_original_identity"], 16384)
        expected = dict(row)
        del expected["record_original_identity"]
        need(json.loads(body) == expected, "ORIGINAL_CANONICAL_ROW")
        records.append({"id": spec["id"], "record": C["identity"](body), "payload_path": None, "written_bytes": 0})
        rows = [v for v in old["parts"] if v["parent_extent_id"] == spec["id"]]
        old_part_bytes = 1048576 if key == "subphase20_2" else 2097152
        old_part_label = "_q" if key == "subphase20_2" else "_p"
        need(len(rows) == (spec["bytes"]+old_part_bytes-1)//old_part_bytes, "ALL_OLD_PARENT_PARTS")
        for i, row in enumerate(rows):
            first = spec["first"]+i*old_part_bytes
            size = min(old_part_bytes, spec["last"]+1-first)
            need(row["id"] == spec["id"]+old_part_label+str(i) and row["part_index"] == i
                 and row["first"] == first and row["last"] == first+size-1 and row["bytes"] == size,
                 "ORIGINAL_PARENT_RANGE")
            body = take("part_records/"+row["id"]+".json", row["record_original_identity"], 16384)
            expected = dict(row)
            del expected["record_original_identity"]
            need(json.loads(body) == expected, "ORIGINAL_PARENT_PART_ROW")
            parts.append({"id": row["id"], "record": C["identity"](body), "complete": row["complete"],
                "reported_written_bytes": row["written_bytes"], "payload_read_or_reused": False})
    unknown = None
    if key in ("phase11", "phase14", "subphase20_2"):
        need(old["original_historical_execution_outcome"] == "unknown" and old["original_cost"] is None
             and old["current_process_quiescence_verified"] is False and old["future_original_launch_fenced"] is True
             and old["original_request_replayed"] is False, "OLD_UNKNOWN_HISTORY_PRESERVED")
        unknown = {k: old[k] for k in ("original_job_id", "original_request_digest",
            "original_historical_execution_outcome", "original_cost", "current_process_quiescence_verified",
            "future_original_launch_fenced", "original_request_replayed", "original_observations")}
        if key == "subphase20_2":
            need(old["original_job_id"] == "1a28bcea57c-774e-6ac3"
                 and old["original_request_digest"] == "151e3f8e180aa6ea366b3bb79ad7df24828843206ea7fc4bb248f50c9ef633a0"
                 and old["original_business_effects_reverted"] is False
                 and old["unknown_original_cost_not_counted_as_zero"] is True
                 and old["original_observations"] == rule["unknown_history"],
                 "EXACT_PARENT_UNKNOWN_HISTORY")
            for name, pin in rule["unknown_history"].items():
                suffix = ".original.txt" if name in ("old_output_observation", "old_job_directory_observation") else ".original.json"
                take(name+suffix, pin)
            unknown.update(original_business_effects_reverted=False,
                unknown_original_cost_not_counted_as_zero=True,
                history_originals_copied=True, history_is_bounded_not_global_quiescence=True)
    if key == "recovery15":
        need(old["original_failed_receipt"] == PARENTS["phase15"]["receipt"]
             and old["original_failed_status"] == PARENTS["phase15"]["status"]
             and old["original_failed_job_id"] == PARENTS["phase15"]["job_id"]
             and old["original_complete_subrange_payloads_read"] is False
             and old["original_complete_subrange_payloads_reused"] is False, "TWO_DISTINCT_FAILED_PARENTS")
    return {"key": key, "path": str(root), "job_id": rule["job_id"], "status": rule["status"],
        "receipt": rule["receipt"], "source": rule["source"], "state": "failed", "exit_code": 2,
        "canonical_records": records, "parent_part_records": parts, "legacy_unknown": unknown,
        "reported_written_network_bytes": old[written_key],
        "reported_elapsed_seconds": old["elapsed_seconds"], "reported_cpu_seconds": old["cpu_seconds"],
        "old_payload_read_or_reused": False, "old_failed_receipt_rewritten": False}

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
        need(set(b) == {"schema", "repair_id", "parent_status_originals", "subrange_plan", "observations"}
             and b["schema"] == "hepta.fixed-inputs.mib-canonical-recovery-binding.v1"
             and type(b["repair_id"]) is str and b["repair_id"] in REPAIRS, "BINDING_SCHEMA")
        cfg = REPAIRS[b["repair_id"]]
        need(type(b["observations"]) is dict and b["observations"] == {}, "NO_NEW_UNKNOWN_ATTEMPT_OBSERVATIONS")
        need(type(b["parent_status_originals"]) is dict and set(b["parent_status_originals"]) == set(cfg["parents"]),
             "EXACT_PARENT_SET")
        OUT = TASK/cfg["output"]
        N["OUT"] = OUT
        plan_path, prefix_path = TASK/"verify_01/plan.original.json", TASK/"verify_01/receipt.json"
        plan_raw, _ = C["read_small"](plan_path, 262144)
        prefix_raw, _ = C["read_small"](prefix_path, 65536)
        need(hashlib.sha256(plan_raw).hexdigest() == PLAN_SHA
             and hashlib.sha256(prefix_raw).hexdigest() == PREFIX_SHA, "FROZEN_INPUTS")
        plan = json.loads(plan_raw)
        C["check_plan"](plan)
        specs = [next(e for e in plan["extents"] if e["id"] == key) for key in cfg["ids"]]
        expected = expected_plan(b["repair_id"], cfg, specs)
        need(encode(b["subrange_plan"]) == encode(expected), "EXACT_ONE_MIB_PLAN")
        originals = [("source.original.py", source_raw), ("producer.original.py", producer_raw),
            ("helper.original.py", helper_raw), ("plan.original.json", plan_raw),
            ("prefix_receipt.original.json", prefix_raw), ("binding.original.json", raw),
            ("subrange_plan.json", encode(expected))]
        unchanged = [(SOURCE, source_raw), (PRODUCER, producer_raw), (N["HELPER"], helper_raw),
                     (plan_path, plan_raw), (prefix_path, prefix_raw)]
        parents = [parent_originals(key, b["parent_status_originals"][key], specs, originals, unchanged)
                   for key in cfg["parents"]]
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824+2*cfg["body_bytes"],
             "EXTRA_RECOVERY_DISK")
        R.update(repair_id=b["repair_id"], original_phase_index=cfg["phase_index"], original_subphase_index=2,
            recovery_extent_ids=cfg["ids"],
            source=C["identity"](source_raw), producer=C["identity"](producer_raw), helper=C["identity"](helper_raw),
            plan=C["identity"](plan_raw), prefix_receipt=C["identity"](prefix_raw), binding=C["identity"](raw),
            subrange_plan=C["identity"](encode(expected)), parents=parents, resources=resources,
            max_subrange_bytes=1048576, max_network_threads=2, total_planned_get_requests=cfg["requests"],
            additional_planned_body_bytes=cfg["body_bytes"], new_payload_storage_bytes=2*cfg["body_bytes"],
            per_socket_timeout_max_seconds=20, normal_H_authentication="ROOT authenticated each fixed original failed status")
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = N["CREATED"] = True
        for name in ("parts", "part_records", "extents", "extent_records", "parents"):
            (OUT/name).mkdir()
        for name, data in originals:
            (OUT/name).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            N["save"](name, data)
        selected = expected["parts"]
        R["parts"] = [dict(p, complete=False, attempted=False, written_bytes=0, error={"code": "NOT_RETURNED"}) for p in selected]
        positions = {p["id"]: i for i, p in enumerate(selected)}
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(transfer_part, p) for p in selected]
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
        R["resources_after"] = C["resource_state"](plan)
        need(R["resources_after"]["cgroup_membership"] == resources["cgroup_membership"], "CGROUP_CHANGED")
        N["checkpoint"]()
        R["complete"] = len(R["extents"]) == len(cfg["ids"]) and all(x["complete"] for x in R["extents"])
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
