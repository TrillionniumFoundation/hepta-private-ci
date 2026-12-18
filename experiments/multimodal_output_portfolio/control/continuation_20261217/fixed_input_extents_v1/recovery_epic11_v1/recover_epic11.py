"""One frozen recovery of five failed EPIC extents through twenty new 2 MiB ranges."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-epic11-subranges-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = TASK / "recovery_epic11_01"
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
FAILED_SHA = "d6d91f68c06937a68d6de0a350323e787df26477b86a53a734a3a17ab3089593"
IDS = ("e150", "e151", "e155", "e160", "e164")
OLD_BYTES = (7340032, 7340032, 2097152, 6291456, 4194304)
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.epic-subrange-recovery.v1", "recovery_id": "epic11_01",
     "complete": False, "original_phase_index": 11, "recovery_extent_ids": list(IDS),
     "parts": [], "extents": [], "heads": {}, "network_retries": 0, "automatic_next_stage": False,
     "old_partial_read": False, "old_partial_reused": False, "old_files_modified": False,
     "original_plan_unchanged": True, "additional_planned_body_bytes": 41943040,
     "new_payload_storage_bytes": 83886080, "full_model_verified": False,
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
    return {"schema": "hepta.fixed-inputs.epic11-subrange-plan.v1", "canonical_plan_sha256": PLAN_SHA,
        "failed_phase_index": 11, "failed_extent_ids": list(IDS), "max_subrange_bytes": 2097152,
        "max_concurrent_http_requests": 2, "total_get_requests": 20, "total_http_body_bytes": 41943040,
        "new_payload_storage_bytes": 83886080, "outer_seconds": 900, "checkpoint_seconds": 840,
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
             and b["schema"] == "hepta.fixed-inputs.epic11-subrange-binding.v1", "BINDING_SCHEMA")
        status_raw = b["failed_status_original"].encode()
        need(C["identity"](status_raw)["git_blob"] == "deb105cf73091792d23f392e0b9868203d676d6c", "FAILED_H_ORIGINAL")
        status = json.loads(status_raw)
        need(status["job_id"] == "1a28afc1ee8-774e-65b7" and status["state"] == "failed"
             and status["exit_code"] == 2 and status["timed_out"] is False and status["cancelled"] is False
             and status["output_complete"] is True and status["output_durable"] is True
             and status["terminal_publication_confirmed"] is True, "NORMAL_FAILED_TERMINAL")
        plan_path, prefix_path, failed_path = (TASK/"verify_01/plan.original.json",
            TASK/"verify_01/receipt.json", TASK/"phase_11_successor_01/receipt.json")
        plan_raw, _ = C["read_small"](plan_path, 262144)
        prefix_raw, _ = C["read_small"](prefix_path, 65536)
        failed_raw, _ = C["read_small"](failed_path, 65536)
        need(hashlib.sha256(plan_raw).hexdigest() == PLAN_SHA
             and hashlib.sha256(prefix_raw).hexdigest() == PREFIX_SHA, "FROZEN_INPUTS")
        plan, old = json.loads(plan_raw), json.loads(failed_raw)
        C["check_plan"](plan)
        need(C["identity"](failed_raw) == b["failed_receipt"] == {"bytes": 38843, "sha256": FAILED_SHA,
             "git_blob": "6db949f3e41393301a8749d7cae2425b139c2f29"}, "EXACT_FAILED_RECEIPT")
        need(old["schema"] == "hepta.fixed-inputs.extent-phase-successor.v1" and old["phase_index"] == 11
             and old["complete"] is False and old["exit_code"] == 2 and old["collection"] == "epic16"
             and old["source"]["sha256"] == "01494d10cf5fbf853172e788d409b272fb122c62696055879514956d5a8e5ae6"
             and old["source"]["git_blob"] == "9e8f39ef751f610713b86726eb16254982cfcb47"
             and old["producer"]["sha256"] == PRODUCER_SHA and old["producer"]["git_blob"] == PRODUCER_GIT
             and old["superseding_attempt_id"] == "phase11_successor_01"
             and old["original_job_id"] == "1a28ae04622-774e-650c"
             and old["original_historical_execution_outcome"] == "unknown" and old["original_cost"] is None
             and old["current_process_quiescence_verified"] is False and old["future_original_launch_fenced"] is True
             and old["original_request_replayed"] is False
             and old["plan"]["sha256"] == PLAN_SHA and old["prefix_receipt"]["sha256"] == PREFIX_SHA
             and [x["id"] for x in old["transfers"] if not x["complete"]] == list(IDS), "ONLY_FIVE_FROZEN_FAILURES")
        specs = [next(x for x in plan["extents"] if x["id"] == key) for key in IDS]
        expected = expected_plan(specs)
        need(encode(b["subrange_plan"]) == encode(expected), "EXACT_TWENTY_SUBRANGES")
        originals = [("source.original.py", source_raw), ("producer.original.py", producer_raw),
            ("helper.original.py", helper_raw), ("plan.original.json", plan_raw),
            ("prefix_receipt.original.json", prefix_raw), ("binding.original.json", raw),
            ("original_failed_receipt.json", failed_raw), ("original_failed_status.json", status_raw),
            ("subrange_plan.json", encode(expected))]
        unchanged = [(SOURCE, source_raw), (PRODUCER, producer_raw), (N["HELPER"], helper_raw),
                     (plan_path, plan_raw), (prefix_path, prefix_raw), (failed_path, failed_raw)]
        old_records = []
        for spec, count in zip(specs, OLD_BYTES):
            row = next(x for x in old["transfers"] if x["id"] == spec["id"])
            need(spec["collection"] == "epic16" and spec["method"] == "range_get" and spec["bytes"] == 8388608
                 and spec["last"]+1-spec["first"] == 8388608 and all(row[k] == spec[k] for k in spec)
                 and row["complete"] is False and row["written_bytes"] == count
                 and row["partial_identity_verified"] is False, "FAILED_CANONICAL_SPEC")
            path = TASK/"phase_11_successor_01/records"/(spec["id"]+".json")
            record_raw, _ = C["read_small"](path, 16384)
            without_identity = dict(row)
            del without_identity["record_original_identity"]
            need(C["identity"](record_raw) == row["record_original_identity"]
                 and json.loads(record_raw) == without_identity, "FAILED_RECORD_ORIGINAL")
            originals.append(("original_failed_records/"+spec["id"]+".json", record_raw))
            unchanged.append((path, record_raw))
            old_records.append({"id": spec["id"], "record": C["identity"](record_raw),
                "unread_partial_path": str(TASK/"phase_11_successor_01"/row["retained_path"]), "partial_bytes_not_reused": count})
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824+83886080,
             "EXTRA_RECOVERY_DISK")
        R.update(source=C["identity"](source_raw), producer=C["identity"](producer_raw), helper=C["identity"](helper_raw),
            plan=C["identity"](plan_raw), prefix_receipt=C["identity"](prefix_raw), binding=C["identity"](raw),
            subrange_plan=C["identity"](encode(expected)), original_failed_receipt=C["identity"](failed_raw),
            original_failed_status=C["identity"](status_raw), original_failed_job_id=status["job_id"],
            original_failed_records=old_records, original_failed_partial_bytes_not_reused=sum(OLD_BYTES),
            original_failed_attempt_id="phase11_successor_01", original_predecessor_historical_outcome="unknown",
            original_predecessor_cost=None, original_predecessor_current_quiescence_verified=False,
            resources=resources, max_network_threads=2, total_planned_get_requests=20,
            per_socket_timeout_max_seconds=20, normal_H_authentication="ROOT authenticated the fixed original failed status")
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = N["CREATED"] = True
        for name in ("parts", "part_records", "extents", "extent_records", "original_failed_records"):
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
        R["complete"] = len(R["extents"]) == 5 and all(x["complete"] for x in R["extents"])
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
