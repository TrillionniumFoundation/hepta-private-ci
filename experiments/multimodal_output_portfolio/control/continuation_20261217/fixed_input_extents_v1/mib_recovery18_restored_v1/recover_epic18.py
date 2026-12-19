"""One explicit phase18 post-restoration attempt; preserve failed and unknown histories."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-mib-recovery18-restored-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = None
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
PARENTS = {"phase14":{"root":"fragmented_phase_14_v1_successor_01","job_id":"1a28b7d412d-774e-6815","schema":"hepta.fixed-inputs.fragmented-phase-successor.v1","source":{"bytes":26373,"git_blob":"43708f82f2a1efabc8c51e860ad08ed1dea3d0fe","sha256":"6395f45ffe59da6d78162d20d04c41f62519e188224f5c7b8e5589790c9f0b44"},"receipt":{"bytes":209300,"sha256":"8dea509a73bbc4029696e5f01a6855e0ef55df008d6af298a93505e25c0c7660","git_blob":"13e12c27769794be8da3b87a91f30119f0e1af70"},"status":{"bytes":732,"sha256":"4297b90e0b4638866a581fa2fcb97174ba95873d7f4c4c7bdd517ead032518fd","git_blob":"3da6af34e54648899fbfd12676fd8b6f1b1879f9"},"failed_ids":["e200","e201"],"failed_part_ids":["e200_p2","e201_p2"],"failed_part_bytes":[1048576,1556191],"written_body_bytes":130531039},"phase15":{"root":"fragmented_phase_15_v1","job_id":"1a28b2b59b1-774e-6687","schema":"hepta.fixed-inputs.fragmented-phase.v1","source":{"bytes":21004,"git_blob":"630996a99244305fe210ffe8b5208ba0437436b9","sha256":"e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1"},"receipt":{"bytes":204693,"sha256":"77ea9f9a6d5bddb191558b27c54c39a12d1fb14a8a46c59698123541f438eec6","git_blob":"21b0371f7d991d7a0499868dcfc412d3fa37b6d2"},"status":{"bytes":732,"sha256":"cc927afeb5237899a87ad987ccc292d61bafae5bf112681e0e745b4c7f66941f","git_blob":"6d047a396a0e5917904fbfd1cb50dd877bcf5d25"},"failed_ids":["e224"],"failed_part_ids":["e224_p1"],"failed_part_bytes":[0],"written_body_bytes":127241073},"recovery15":{"root":"recovery_epic15_01","job_id":"1a28b831068-774e-6844","schema":"hepta.fixed-inputs.epic-subrange-recovery.v1","source":{"bytes":25638,"git_blob":"bc8b79af30fd5d7dabfb4dfc3235d10939535b02","sha256":"3358c1b6304cafe1005d902bdb8a2fa8685f9740f951b7f06963a51480b22ad1"},"receipt":{"bytes":16099,"sha256":"4260478694b4bdd63f35c327a5ba96c5eef1fd5d63b9aa568b8f4282241b336b","git_blob":"0de2126077814c2a552f72fd703565c2e50e7aae"},"status":{"bytes":730,"sha256":"9ca13311ff851d7800c5fd454da6e23c1a1881bc789f9e321cb14c7b4f18b170","git_blob":"2fa6b3e15b2a8f711e6816faf4bce3b05b2329e0"},"failed_ids":["e224"],"failed_part_ids":["e224_p1"],"failed_part_bytes":[1048576],"written_body_bytes":7340032},"phase11":{"root":"phase_11_successor_01","job_id":"1a28afc1ee8-774e-65b7","schema":"hepta.fixed-inputs.extent-phase-successor.v1","source":{"bytes":13702,"git_blob":"9e8f39ef751f610713b86726eb16254982cfcb47","sha256":"01494d10cf5fbf853172e788d409b272fb122c62696055879514956d5a8e5ae6"},"receipt":{"bytes":38843,"sha256":"d6d91f68c06937a68d6de0a350323e787df26477b86a53a734a3a17ab3089593","git_blob":"6db949f3e41393301a8749d7cae2425b139c2f29"},"status":{"bytes":730,"sha256":"689daccb1e44dae0c118c59efb2e72328f405806ea593d05fbdf26dde99ca2aa","git_blob":"deb105cf73091792d23f392e0b9868203d676d6c"},"failed_ids":["e150","e151","e155","e160","e164"],"failed_transfer_bytes":[7340032,7340032,2097152,6291456,4194304],"written_body_bytes":108031390},"phase17":{"root":"fragmented_phase_17_v1","job_id":"1a28b860446-774e-685e","schema":"hepta.fixed-inputs.fragmented-phase.v1","source":{"bytes":21004,"git_blob":"630996a99244305fe210ffe8b5208ba0437436b9","sha256":"e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1"},"receipt":{"bytes":203619,"sha256":"5105b313ce8af43553bd3a004e70d985eb4bdd42e713a441a843a13fccb894cf","git_blob":"e372d60345a5b093936f159a109ebe793e7a6bfa"},"status":{"bytes":732,"sha256":"c6116a69fe0b9a32ccfcd6e601237f0f75e0e87d762515c8add8f491c2294eef","git_blob":"ee4bad1a9a2b3fa7b5383b1ceb88677af402d823"},"failed_ids":["e248","e252","e260"],"failed_part_ids":["e248_p0","e248_p2","e252_p1","e260_p1"],"failed_part_bytes":[1048576,1965788,1048576,1048576],"written_body_bytes":130940636},"phase18":{"root":"fragmented_phase_18_v1","job_id":"1a28b906e1f-774e-68bf","schema":"hepta.fixed-inputs.fragmented-phase.v1","source":{"bytes":21004,"git_blob":"630996a99244305fe210ffe8b5208ba0437436b9","sha256":"e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1"},"receipt":{"bytes":208871,"sha256":"57f14af2fbc66c11ca6fcfb6be536b59ac9a169ece4b434ade3f359988cad900","git_blob":"5d9e303876d3f864f27e0175152282d307445f8f"},"status":{"bytes":732,"sha256":"f70a164ee4b6e05468216aac9d3e55b5111d4d8f279471bcef3a6420933cbb04","git_blob":"b16d4bbaefc3d54f9c171c333cb63a57d7e8f567"},"failed_ids":["e266"],"failed_part_ids":["e266_p0","e266_p1","e266_p2","e266_p3"],"failed_part_bytes":[0,0,0,0],"written_body_bytes":125829120}}
REPAIRS = {"epic18_01":{"phase_index":18,"ids":["e266"],"parents":["phase18"],"output":"recovery_epic18_mib_03","body_bytes":8388608,"requests":8}}
OLD_JOB = "1a28bd288f9-774e-6b14"
OLD_DIGEST = "ccb51784461bdd076b29b925b276608a61629ad627f3310a2fbed9959f08c869"
HISTORY_PINS = {"original_start":{"bytes":1505,"sha256":"491832104a1f1ccd5445f509cc6375f2fff80636796a3a97c7892d43110655ce","git_blob":"b064ed6c6355a505b8c094ae9041d495f37e0af0"},"original_reconciliation":{"bytes":1481,"sha256":"7901400426e71fd941a6e648dc6ac9dd44d9366fea7b7c1aba04e0b7d223c819","git_blob":"987f221ef575ef3ca70336e020072adbce54aeb3"},"retirement":{"bytes":1157,"sha256":"674d906c2b473739050b9015797817977ab89df0ce99703db30a0dd2508fa518","git_blob":"8d3dacc713348d0bd63ac2c188af8bb9119111b4"},"service_status":{"bytes":1524,"sha256":"e734c97ab74532ad8810b2f86c06fd36970f491d2720b78e24278368b6ebffc3","git_blob":"e4c6c4e7b7d6d09495013573b72f549f94733eb0"},"old_output_observation":{"bytes":139,"sha256":"fa9b959e0cbeb50aba3455e012d4b04edf65c9613279b88aa44d4bf2216a2dd1","git_blob":"645b3803ff5d4c0e993bce960387382faaacd536"},"old_status_transport_error":{"bytes":56,"sha256":"530b92eb33c2169bee59c37b3ee3fe3037e81ac2781fab94049342c95c63542e","git_blob":"4e82569ce66203a3929e21953af65f56befb9994"},"initial_retirement_unknown":{"bytes":398,"sha256":"c6062b169bb0b9c357d4e4d378e2eb1a79dee73f472adc283d40ee3bc72f542a","git_blob":"e839c603239984728a265692611a870db4ca21f3"},"original_process":{"bytes":7013,"sha256":"4550fcded72cb2c589df69789a9812a72b900ca5bad1ea821849482f586dcb97","git_blob":"b2bf62a04af03c8c50de61397000e9c2b35827e8"},"original_binding":{"bytes":5602,"sha256":"3f0cccfc18e45d37246a908f6e209ac1f33c091f7f5e2dee22849da48bdc8ca4","git_blob":"7cb0c73a88cc533139a56c3c0d3a9f9c55d94497"},"previous_exec_status":{"git_blob":"a416547354cc6ea662114015d30472580b2eb022","bytes":485,"sha256":"87f275457bf608c58063d8711150ad02198875ac09502b88bdcff211d5c21499"},"previous_empty_logs":{"git_blob":"80561f3488f813248765e0008fa87f680e9bccc4","bytes":317,"sha256":"d47151aacb2e8260b35ca74284406df60f85666e267dbd5c48f28dc94c5857cd"},"restoration_status":{"git_blob":"751cdc29ba6bbfa288e261fb7fa9fdd8007d9c70","bytes":731,"sha256":"0bb2849acbc2a89a32e941b820b2c00b936db7ac6f0739fa6f5280efcc5607e7"},"restoration_receipt":{"git_blob":"6e4bf47815409865e7436530ca3845861cc11a0a","bytes":4958,"sha256":"b3a69819e5ec57c59102ef633f6aeadc8dceaefbb5fbf6cfc1eae469a999e8d0"}}
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.mib-recovery-successor.v1", "complete": False, "parts": [], "extents": [],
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
        need(len(rows) == (spec["bytes"]+2097151)//2097152, "ALL_OLD_PARENT_PARTS")
        for i, row in enumerate(rows):
            first = spec["first"]+i*2097152
            size = min(2097152, spec["last"]+1-first)
            need(row["id"] == spec["id"]+"_p"+str(i) and row["part_index"] == i
                 and row["first"] == first and row["last"] == first+size-1 and row["bytes"] == size,
                 "ORIGINAL_PARENT_RANGE")
            body = take("part_records/"+row["id"]+".json", row["record_original_identity"], 16384)
            expected = dict(row)
            del expected["record_original_identity"]
            need(json.loads(body) == expected, "ORIGINAL_PARENT_PART_ROW")
            parts.append({"id": row["id"], "record": C["identity"](body), "complete": row["complete"],
                "reported_written_bytes": row["written_bytes"], "payload_read_or_reused": False})
    unknown = None
    if key in ("phase11", "phase14"):
        need(old["original_historical_execution_outcome"] == "unknown" and old["original_cost"] is None
             and old["current_process_quiescence_verified"] is False and old["future_original_launch_fenced"] is True
             and old["original_request_replayed"] is False, "OLD_UNKNOWN_HISTORY_PRESERVED")
        unknown = {k: old[k] for k in ("original_job_id", "original_request_digest",
            "original_historical_execution_outcome", "original_cost", "current_process_quiescence_verified",
            "future_original_launch_fenced", "original_request_replayed", "original_observations")}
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

def verify_unknown_recovery(b):
    need(set(b["observations"]) == set(HISTORY_PINS), "EXACT_UNKNOWN_RECOVERY_OBSERVATIONS")
    bodies = {}
    for name, pin in HISTORY_PINS.items():
        body = b["observations"][name]
        need(type(body) is str and C["identity"](body.encode()) == pin, "UNKNOWN_RECOVERY_ORIGINAL_IDENTITY")
        suffix = ".original.txt" if name in ("old_output_observation", "old_status_transport_error") else ".original.json"
        bodies[name+suffix] = body.encode()
    original = json.loads(b["observations"]["original_process"])
    original_binding = json.loads(b["observations"]["original_binding"])
    old = json.loads(b["observations"]["original_start"])["job"]
    again = json.loads(b["observations"]["original_reconciliation"])
    fence = json.loads(b["observations"]["retirement"])
    uncertain_fence = json.loads(b["observations"]["initial_retirement_unknown"])
    service = json.loads(b["observations"]["service_status"])["services"]
    need(set(original_binding) == {"schema", "repair_id", "parent_status_originals", "subrange_plan", "observations"}
         and original_binding["schema"] == "hepta.fixed-inputs.mib-recovery-binding.v1"
         and original_binding["repair_id"] == b["repair_id"] == "epic18_01"
         and original_binding["parent_status_originals"] == b["parent_status_originals"]
         and original_binding["observations"] == {}
         and original_binding["subrange_plan"] == b["subrange_plan"]
         and original_binding["subrange_plan"]["max_subrange_bytes"] == 1048576
         and original_binding["subrange_plan"]["total_get_requests"] == 8
         and original_binding["subrange_plan"]["total_http_body_bytes"] == 8388608
         and original["stdin"] == b["observations"]["original_binding"]
         and original["host"] == "desktop" and original["executable"] == sys.executable
         and original["cwd"] == str(TASK.parent) and original["timeout_seconds"] == 900
         and original["memory_max_bytes"] == 1073741824 and original["cpu_quota_percent"] == 100
         and original["nice"] == 5
         and original["env"] == {"PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
         and original["args"] == ["-I", "-S", "-B", "-u",
             str(TASK.parent/"ndu-fixed-input-mib-recovery-20261218-v2.py"),
             "a8992a5bd85d717ec23ef23c5e4b99cedf3eb4d5cd681935f7f7ce85d3f9e743",
             HISTORY_PINS["original_binding"]["sha256"]], "EXACT_UNKNOWN_RECOVERY_PROCESS")
    need(old["id"] == OLD_JOB and old["request_digest"] == OLD_DIGEST and old["launch_state"] == "launch_unknown"
         and old["args"] == original["args"] and old["executable"] == original["executable"]
         and old["idempotency_key"] == original["idempotency_key"], "EXACT_UNKNOWN_RECOVERY_LAUNCH")
    need(again["job"] == old and again["reused"] is True and again["retried_launch"] is False
         and again["status"]["job_id"] == OLD_JOB and again["status"]["state"] == "status_unavailable"
         and again["status"]["outcome"] == "unknown" and again["status"]["status_authoritative"] is False
         and again["status"]["automatic_retry"] is False, "ORIGINAL_RECONCILIATION_NOT_RELAUNCH")
    need(fence["job_id"] == OLD_JOB and fence["request_digest"] == OLD_DIGEST
         and fence["state"] == "retired_unobserved" and fence["future_original_launch_fenced"] is True
         and fence["original_request_must_not_be_replayed"] is True and fence["retirement_publication_confirmed"] is True
         and fence["historical_execution_outcome"] == "unknown"
         and fence["current_process_quiescence_verified"] is False
         and fence["business_effects_reverted"] is False, "EXACT_RECOVERY_FUTURE_FENCE")
    need(uncertain_fence["job_id"] == OLD_JOB and uncertain_fence["state"] == "retirement_unknown"
         and uncertain_fence["future_original_launch_fenced"] is None
         and uncertain_fence["historical_execution_outcome"] == "unknown"
         and uncertain_fence["outcome"] == "unknown" and uncertain_fence["status_authoritative"] is False
         and uncertain_fence["automatic_retry"] is False
         and uncertain_fence["original_request_must_not_be_replayed"] is True,
         "EARLIER_UNCONFIRMED_RETIREMENT_PRESERVED")
    need(b["observations"]["old_status_transport_error"] ==
         "direct SSH original deadline expired; no automatic retry", "TRANSPORT_ERROR_NOT_JOB_ABSENCE")
    need(len(service) == 1 and service[0]["name"] == "hepta-runtime-job-"+OLD_JOB+".service"
         and service[0]["resolution"] == "not_found" and service[0]["resolution_complete"] is True
         and len(service[0]["observations"]) == 2
         and {v["scope"] for v in service[0]["observations"]} == {"system", "user"}
         and all(v["observation_complete"] is True and v["properties"]["LoadState"] == "not-found"
                 and v["properties"]["ActiveState"] == "inactive" and v["properties"]["MainPID"] == "0"
                 for v in service[0]["observations"]), "LIMITED_RECOVERY_UNIT_OBSERVATION")
    need(not os.path.lexists(TASK/"recovery_epic18_mib_01"), "UNKNOWN_RECOVERY_OUTPUT_PRESENT")
    previous = json.loads(b["observations"]["previous_exec_status"])
    empty = json.loads(b["observations"]["previous_empty_logs"])
    restore_status = json.loads(b["observations"]["restoration_status"])
    restored = json.loads(b["observations"]["restoration_receipt"])
    python = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
    need(previous["job_id"] == "1a28becff0a-774e-6cbb" and previous["state"] == "failed"
         and previous["exit_code"] == 127 and previous["terminal_publication_confirmed"] is True
         and previous["automatic_retry"] is False and previous["cancelled"] is False
         and previous["timed_out"] is False and previous["launch_error"] ==
         "[Errno 2] No such file or directory: '"+python+"'", "KNOWN_PREEXEC_FAILURE")
    need(empty["job_id"] == previous["job_id"] and empty["audit_recorded"] is True
         and all(empty[k] == {"bytes_hex":"","eof":True,"next_offset":0,"offset":0,"size":0,"text":""}
                 for k in ("stdout","stderr")), "ORIGINAL_EMPTY_CHILD_LOGS")
    need(restore_status["job_id"] == "1a28bf97aa8-774e-6d61" and restore_status["state"] == "succeeded"
         and restore_status["exit_code"] == 0 and restore_status["timed_out"] is False
         and restore_status["cancelled"] is False and restore_status["terminal_publication_confirmed"] is True
         and restore_status["output_complete"] is True and restore_status["output_durable"] is True
         and restore_status["log_bytes"]["stdout"]["seen"] == restore_status["log_bytes"]["stdout"]["stored"]
             == len(b["observations"]["restoration_receipt"].encode())
         and restore_status["log_bytes"]["stderr"]["seen"] == restore_status["log_bytes"]["stderr"]["stored"] == 0,
         "NORMAL_STDLIB_RESTORATION_TERMINAL")
    need(restored["schema"] == "hepta.fixed-transport-stdlib-restore.v1" and restored["complete"] is True
         and restored["target"] == str(Path(python).parent.parent) and restored["target_claimed"] is True
         and restored["builder_arguments"] == {"clear":False,"symlinks":False,"system_site_packages":False,
              "upgrade":False,"upgrade_deps":False,"with_pip":False}
         and restored["previous_environment_restored"] is False and restored["science_environment_restored"] is False
         and restored["model_modules_loaded"] == [] and restored["network_requested"] is False
         and restored["pip_requested"] is False and restored["limits_changed"] is False
         and restored["interpreter_spawn_verified"] is False and restored["group_absent_verified"] is False,
         "EXACT_STDLIB_ONLY_ENVIRONMENT")
    copies = {r["path"]:r for r in restored["files"]}
    need(all(copies[str(Path(python).parent/name)]["bytes"] == 8014048
             and copies[str(Path(python).parent/name)]["sha256"] ==
             "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
             for name in ("python","python3","python3.12")), "COPIED_FIXED_INTERPRETER_IDENTITIES")
    need(not os.path.lexists(TASK/"recovery_epic18_mib_02"), "FAILED_PREEXEC_OUTPUT_PRESENT")
    R["recovery_attempt_supersession"]["known_preexec_failure"] = {
        "job_id":previous["job_id"],"exit_code":127,"launch_error":previous["launch_error"],
        "status":HISTORY_PINS["previous_exec_status"],"empty_logs":HISTORY_PINS["previous_empty_logs"],
        "original_request_replayed":False,"previous_output_absent_at_metadata_validation":True,
        "application_payload_executed":False,"supervisor_resource_cost":None}
    R["recovery_attempt_supersession"]["transport_environment_recreation"] = {
        "job_id":restore_status["job_id"],"status":HISTORY_PINS["restoration_status"],
        "receipt":HISTORY_PINS["restoration_receipt"],"fixed_python_path":python,
        "new_standard_library_environment_only":True,"science_environment_restored":False,
        "lifetime_immutable_lease_established":False}
    R["recovery_attempt_supersession"].update(history_verified=True, future_original_launch_fenced=True,
        original_output_absent_before_network=True, original_observations=HISTORY_PINS,
        observations_are_bounded_not_global_quiescence=True,
        original_status_was_transport_error=True, business_effects_reverted=False)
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
        need(set(b) == {"schema", "repair_id", "parent_status_originals", "subrange_plan", "observations"}
             and b["schema"] == "hepta.fixed-inputs.mib-recovery-successor-binding.v1"
             and type(b["repair_id"]) is str and b["repair_id"] in REPAIRS, "BINDING_SCHEMA")
        cfg = REPAIRS[b["repair_id"]]
        need(type(b["observations"]) is dict and
             set(b["observations"]) == (set(HISTORY_PINS) if b["repair_id"] == "epic18_01" else set()),
             "EXACT_HISTORY_CASE")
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
        if b["repair_id"] == "epic18_01":
            R["recovery_attempt_supersession"] = {"attempt_id": cfg["output"], "original_job_id": OLD_JOB,
                "original_request_digest": OLD_DIGEST, "historical_execution_outcome": "unknown", "original_cost": None,
                "current_process_quiescence_verified": False, "original_request_replayed": False,
                "future_original_launch_fenced": False, "history_verified": False,
                "original_output_absent_before_network": None, "original_output_absent_after_network": None}
            history = verify_unknown_recovery(b)
            originals.extend(("recovery_attempt_history/"+k, v) for k, v in history.items())
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824+2*cfg["body_bytes"],
             "EXTRA_RECOVERY_DISK")
        R.update(repair_id=b["repair_id"], original_phase_index=cfg["phase_index"], recovery_extent_ids=cfg["ids"],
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
        if b["repair_id"] == "epic18_01":
            need(not os.path.lexists(TASK/"recovery_epic18_mib_01"), "UNKNOWN_RECOVERY_OUTPUT_APPEARED")
            R["recovery_attempt_supersession"]["original_output_absent_after_network"] = True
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
