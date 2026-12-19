"""One explicit e224 recovery from a failed fragmented phase; four entirely new 2 MiB ranges."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-epic15-subranges-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = TASK / "recovery_epic15_01"
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
IDS = ("e224",)
OLD_BYTES = (0,)
ORIGINAL_RECORD_PINS = {"e224":{"bytes":858,"sha256":"ad8881f1ee5696ad1e01de7731b3ee22a36f142c1fe077f24229e1832e1695da","git_blob":"f7385eaec2aef0a3a9c104f1a54f318e1979be11"},"e224_p0":{"bytes":1759,"sha256":"fd74c8aece443320264e40f63d9b002c5c12f5fb50e74251e9aac9386cf60fa8","git_blob":"80f5f1426a572da800882f8029c37f02045e4294"},"e224_p1":{"bytes":998,"sha256":"21cfbfdc6160df5caefc57e6a1e502a0d9ef8ba406b6ed752d7ec05a567285f2","git_blob":"0febfef72248b31095e4640b8d5ef3fa4b4c6010"},"e224_p2":{"bytes":1759,"sha256":"4f4d0c815700fc5fe2c835dbd6b0f77750d18b5d3b2e95e036514f6b8f2e71f1","git_blob":"bc63088a41b5a41b25d9c7c064fc94f51a5eb556"},"e224_p3":{"bytes":1760,"sha256":"7816612b0b1eae696a95c937dcae3f31b4d3f5e6d563aa9df3f297a2071ef213","git_blob":"5e648a2cd2666e29aff92be2827a889306dad52a"}}
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.epic-subrange-recovery.v1", "recovery_id": "epic15_01",
     "complete": False, "original_phase_index": 15, "recovery_extent_ids": list(IDS),
     "parts": [], "extents": [], "heads": {}, "network_retries": 0, "automatic_next_stage": False,
     "old_partial_read": False, "old_partial_reused": False, "old_files_modified": False,
     "original_plan_unchanged": True, "additional_planned_body_bytes": 8388608,
     "new_payload_storage_bytes": 16777216,
     "original_complete_subrange_payloads_read": False, "original_complete_subrange_payloads_reused": False,
     "original_complete_subrange_bytes_not_reused": 6291456, "full_model_verified": False,
     "all_epic16_verified": False, "model_loaded": False, "encoder_accepted": False, "science_executed": False}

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
        need(re.fullmatch(r"e[0-9]{3}_p[0-3]", spec["id"]) and spec["bytes"] == 2097152, "FIXED_SUBRANGE")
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
    row = {"schema": "hepta.fixed-inputs.fragmented-extent.v1", "id": spec["id"], "canonical_spec": spec,
           "method": "disk_assembly_of_four_new_subranges", "complete": False, "written_bytes": 0,
           "partial_identity_verified": False, "ordered_parts": [], "network_requests_here": 0}
    partial, final = OUT/"extents"/(spec["id"]+".partial"), OUT/"extents"/(spec["id"]+".extent")
    fd, h = None, hashlib.sha256()
    try:
        need(len(rows) == 4 and all(p["complete"] for p in rows), "SUBRANGES_INCOMPLETE")
        cursor = spec["first"]
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["retained_path"] = partial.relative_to(OUT).as_posix()
        for index, part in enumerate(rows):
            N["checkpoint"]()
            need(part["part_index"] == index and part["parent_extent_id"] == spec["id"]
                 and part["first"] == cursor and part["last"]+1 == cursor+2097152, "ORDERED_COVERAGE")
            path = OUT/part["retained_path"]
            observed = N["disk_hash"](path, 2097152, C)
            need(observed == part["disk_identity"], "SUBRANGE_UNCHANGED")
            source_fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            ph, copied = hashlib.sha256(), 0
            try:
                before = os.fstat(source_fd)
                need(C["fingerprint"](before) == observed["stat"], "COPY_SOURCE_STAT")
                while copied < 2097152:
                    N["checkpoint"]()
                    block = os.read(source_fd, min(1048576, 2097152-copied))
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
        need(cursor == spec["last"]+1 and row["written_bytes"] == spec["bytes"] == 8388608, "FULL_CANONICAL_EXTENT")
        os.fsync(fd)
        need(os.fstat(fd).st_size == 8388608, "ASSEMBLY_SIZE")
        os.close(fd)
        fd = None
        need(not os.path.lexists(final), "ASSEMBLY_FINAL_EXISTS")
        os.rename(partial, final)
        row["retained_path"] = final.relative_to(OUT).as_posix()
        final.chmod(0o444)
        observed = N["disk_hash"](final, 8388608, C)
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

def expected_plan(specs):
    parts = []
    for e in specs:
        for i in range(4):
            first = e["first"]+i*2097152
            parts.append({"id": e["id"]+"_p"+str(i), "parent_extent_id": e["id"], "part_index": i,
                "first": first, "last": first+2097151, "bytes": 2097152, "url": e["url"], "etag": e["etag"],
                "last_modified": e["last_modified"], "object_id": e["object_id"],
                "object_index": e["object_index"], "total_bytes": e["total_bytes"]})
    return {"schema": "hepta.fixed-inputs.epic15-subrange-plan.v1", "canonical_plan_sha256": PLAN_SHA,
        "failed_phase_index": 15, "failed_extent_ids": list(IDS), "max_subrange_bytes": 2097152,
        "max_concurrent_http_requests": 2, "total_get_requests": 4, "total_http_body_bytes": 8388608,
        "new_payload_storage_bytes": 16777216, "outer_seconds": 900, "checkpoint_seconds": 840,
        "memory_bytes": 1073741824, "cpu_quota_percent": 100, "network_retries": 0,
        "automatic_next_task": False, "old_partials_reused": False, "parts": parts}

def main():
    global N, C, CREATED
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
        need(set(b) == {"schema", "failed_status_original", "failed_receipt", "subrange_plan"}
             and b["schema"] == "hepta.fixed-inputs.epic15-subrange-binding.v1", "BINDING_SCHEMA")
        status_raw = b["failed_status_original"].encode()
        need(C["identity"](status_raw)["git_blob"] == "6d047a396a0e5917904fbfd1cb50dd877bcf5d25", "FAILED_H_ORIGINAL")
        status = json.loads(status_raw)
        need(status["job_id"] == "1a28b2b59b1-774e-6687" and status["state"] == "failed"
             and status["exit_code"] == 2 and status["timed_out"] is False and status["cancelled"] is False
             and status["output_complete"] is True and status["output_durable"] is True
             and status["terminal_publication_confirmed"] is True, "NORMAL_FAILED_TERMINAL")
        plan_path, prefix_path, failed_path = (TASK/"verify_01/plan.original.json",
            TASK/"verify_01/receipt.json", TASK/"fragmented_phase_15_v1/receipt.json")
        plan_raw, _ = C["read_small"](plan_path, 262144)
        prefix_raw, _ = C["read_small"](prefix_path, 65536)
        failed_raw, _ = C["read_small"](failed_path, 262144)
        need(hashlib.sha256(plan_raw).hexdigest() == PLAN_SHA
             and hashlib.sha256(prefix_raw).hexdigest() == PREFIX_SHA, "FROZEN_INPUTS")
        plan, old = json.loads(plan_raw), json.loads(failed_raw)
        C["check_plan"](plan)
        pin = b["failed_receipt"]
        need(type(pin) is dict and set(pin) == {"bytes", "sha256", "git_blob"} and type(pin["bytes"]) is int
             and pin["bytes"] == 204693 and type(pin["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", pin["sha256"])
             and type(pin["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}", pin["git_blob"])
             and C["identity"](failed_raw) == pin, "EXTERNALLY_FROZEN_FULL_FAILED_RECEIPT")
        need(status["log_bytes"]["stdout"]["seen"] == status["log_bytes"]["stdout"]["stored"] == len(failed_raw)
             and status["log_bytes"]["stderr"]["seen"] == status["log_bytes"]["stderr"]["stored"] == 0,
             "COMPLETE_FAILED_LOG_LENGTH")
        phase = plan["phases"][14]
        old_ids = phase["extent_ids"]
        old_part_ids = [key+"_p"+str(i) for key in old_ids for i in range(
            (next(x for x in plan["extents"] if x["id"] == key)["bytes"]+2097151)//2097152)]
        need(old["schema"] == "hepta.fixed-inputs.fragmented-phase.v1" and old["phase_index"] == 15
             and old["complete"] is False and old["exit_code"] == 2 and old["collection"] == "epic16"
             and old["source"] == {"bytes": 21004, "sha256": "e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1",
                 "git_blob": "630996a99244305fe210ffe8b5208ba0437436b9"}
             and old["producer"]["sha256"] == PRODUCER_SHA and old["producer"]["git_blob"] == PRODUCER_GIT
             and old["plan"]["sha256"] == PLAN_SHA and old["prefix_receipt"]["sha256"] == PREFIX_SHA
             and old["requested_extent_ids"] == old_ids and [x["id"] for x in old["extents"]] == old_ids
             and [x["id"] for x in old["extents"] if not x["complete"]] == list(IDS)
             and old["successful_extent_ids"] == [x for x in old_ids if x not in IDS]
             and [x["id"] for x in old["parts"]] == old_part_ids
             and [x["id"] for x in old["parts"] if not x["complete"]] == ["e224_p1"]
             and old["successful_subrange_ids"] == [x for x in old_part_ids if x != "e224_p1"]
             and old["total_planned_get_requests"] == len(old_part_ids) == 62
             and old["requested_body_bytes"] == phase["body_bytes"]
             and old["written_network_payload_bytes"] == phase["body_bytes"]-2097152,
             "ONLY_ONE_CANONICAL_AND_ONE_SUBRANGE_FAILURE_BEFORE_ANY_GET")
        specs = [next(x for x in plan["extents"] if x["id"] == key) for key in IDS]
        expected = expected_plan(specs)
        need(encode(b["subrange_plan"]) == encode(expected), "EXACT_FOUR_SUBRANGES")
        originals = [("source.original.py", source_raw), ("producer.original.py", producer_raw),
            ("helper.original.py", helper_raw), ("plan.original.json", plan_raw),
            ("prefix_receipt.original.json", prefix_raw), ("binding.original.json", raw),
            ("original_failed_receipt.json", failed_raw), ("original_failed_status.json", status_raw),
            ("subrange_plan.json", encode(expected))]
        unchanged = [(SOURCE, source_raw), (PRODUCER, producer_raw), (N["HELPER"], helper_raw),
                     (plan_path, plan_raw), (prefix_path, prefix_raw), (failed_path, failed_raw)]
        old_records, original_parts = [], []
        for spec, count in zip(specs, OLD_BYTES):
            row = next(x for x in old["extents"] if x["id"] == spec["id"])
            need(spec["collection"] == "epic16" and spec["method"] == "range_get" and spec["bytes"] == 8388608
                 and spec["last"]+1-spec["first"] == 8388608 and row["canonical_spec"] == spec
                 and row["complete"] is False and row["written_bytes"] == count == 0
                 and row["error"] == {"code": "SUBRANGES_INCOMPLETE", "errno": None, "type": "RuntimeError"}
                 and row["ordered_parts"] == [] and "retained_path" not in row, "FAILED_FRAGMENTED_CANONICAL")
            path = TASK/"fragmented_phase_15_v1/extent_records"/(spec["id"]+".json")
            record_raw, _ = C["read_small"](path, 16384)
            without_identity = dict(row)
            del without_identity["record_original_identity"]
            need(C["identity"](record_raw) == row["record_original_identity"] == ORIGINAL_RECORD_PINS[spec["id"]]
                 and json.loads(record_raw) == without_identity, "ACTUAL_FAILED_CANONICAL_RECORD")
            originals.append(("original_failed_records/"+spec["id"]+".json", record_raw))
            unchanged.append((path, record_raw))
            old_records.append({"id": spec["id"], "record": C["identity"](record_raw),
                "unread_partial_path": None, "partial_bytes_not_reused": 0})
        for i in range(4):
            key = "e224_p"+str(i)
            row = next(x for x in old["parts"] if x["id"] == key)
            path = TASK/"fragmented_phase_15_v1/part_records"/(key+".json")
            body, _ = C["read_small"](path, 16384)
            without_identity = dict(row)
            del without_identity["record_original_identity"]
            need(C["identity"](body) == row["record_original_identity"] == ORIGINAL_RECORD_PINS[key]
                 and json.loads(body) == without_identity and row["bytes"] == 2097152
                 and row["parent_extent_id"] == "e224" and row["part_index"] == i, "ACTUAL_PARENT_PART_METADATA")
            if i == 1:
                need(row["complete"] is False and row["written_bytes"] == row["response_read_bytes"] == 0
                     and row["responses"] == [] and row["request_attempts"] == 1
                     and row["error"]["type"] == "RemoteDisconnected", "EXACT_ZERO_BYTE_DISCONNECT")
            else:
                need(row["complete"] is True and row["partial_identity_verified"] is True
                     and row["written_bytes"] == row["response_read_bytes"] == 2097152, "COMPLETE_OLD_PART_NOT_REUSED")
            originals.append(("original_parent_part_records/"+key+".json", body))
            unchanged.append((path, body))
            original_parts.append({"part_id": key, "record": C["identity"](body),
                "payload_read_or_reused": False, "old_written_bytes": row["written_bytes"]})
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824+16777216,
             "EXTRA_RECOVERY_DISK")
        R.update(source=C["identity"](source_raw), producer=C["identity"](producer_raw), helper=C["identity"](helper_raw),
            plan=C["identity"](plan_raw), prefix_receipt=C["identity"](prefix_raw), binding=C["identity"](raw),
            subrange_plan=C["identity"](encode(expected)), original_failed_receipt=C["identity"](failed_raw),
            original_failed_status=C["identity"](status_raw), original_failed_job_id=status["job_id"],
            original_failed_records=old_records, original_failed_partial_bytes_not_reused=sum(OLD_BYTES),
            original_parent_part_records=original_parts, old_failed_canonical_payload_path=None,
            resources=resources, max_network_threads=2, total_planned_get_requests=4,
            per_socket_timeout_max_seconds=20, normal_H_authentication="ROOT authenticated the fixed original failed status")
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = N["CREATED"] = True
        for name in ("parts", "part_records", "extents", "extent_records", "original_failed_records", "original_parent_part_records"):
            (OUT/name).mkdir()
        for name, data in originals:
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
        R["complete"] = len(R["extents"]) == 1 and all(x["complete"] for x in R["extents"])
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
