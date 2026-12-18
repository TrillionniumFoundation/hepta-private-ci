"""One explicitly selected fixed-input network phase; no automatic continuation."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
HELPER_SHA = "07ccb597c01a489e4e72a5563d0d46d37e6b302e620231c326bdcf3ce11031df"
HELPER_GIT = "fab5d10da45bc458e50031f3ff1cdae2b91c3bee"
HELPER = TASK / "verify_01/source.original.py"
OUT = None
CREATED = False
META_BYTES = 0
META_FILES = {}
META_LOCK = threading.Lock()
CHUNK = 1048576
R = {"schema": "hepta.fixed-inputs.extent-phase.v1", "complete": False, "transfers": [],
     "heads": {}, "network_retries": 0, "automatic_next_stage": False,
     "old_files_modified": False, "model_loaded": False, "encoder_accepted": False,
     "full_model_verified": False, "all_epic16_verified": False}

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
    with META_LOCK:
        need(CREATED and len(raw) <= 262144 and META_BYTES + len(raw) <= 1048576, "METADATA_BOUND")
        META_BYTES += len(raw)
        path = OUT / name
        tmp = path.with_name(path.name + ".preparing")
        with tmp.open("xb") as f:
            need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
            f.flush()
            os.fsync(f.fileno())
        os.rename(tmp, path)
        META_FILES[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def location(url, collection):
    p = urlsplit(url)
    hf = p.hostname == "huggingface.co" or (p.hostname or "").endswith((".huggingface.co", ".hf.co"))
    need(p.scheme == "https" and p.username is None and p.password is None and p.port in (None, 443)
         and not p.fragment and ((collection == "model" and hf) or
         (collection == "epic16" and p.hostname == "data.bris.ac.uk" and not p.query)), "NORMAL_PUBLIC_ORIGIN")
    return {"scheme": p.scheme, "host": p.hostname, "path": p.path, "signed_query_present": bool(p.query)}

def headers(source):
    keys = ("Content-Length", "Content-Range", "Content-Encoding", "Transfer-Encoding",
            "ETag", "Last-Modified", "Content-Type", "Accept-Ranges")
    out = {k: source.get_all(k, []) for k in keys}
    need(len(encode(out)) <= 4096, "SELECTED_HEADER_BOUND")
    return out

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, values, newurl):
        return None

def open_once(url, method, request_headers, row, collection):
    opener = build_opener(NoRedirect())
    limit = 4 if collection == "model" else 0
    for hop in range(limit + 1):
        checkpoint()
        public = location(url, collection)
        row["request_attempts"] += 1
        response = None
        try:
            response = opener.open(Request(url, method=method, headers=request_headers),
                                   timeout=min(20.0, max(0.001, DEADLINE-time.monotonic())))
        except HTTPError as exc:
            response = exc
        try:
            entry = {"status": response.status, "location": public, "headers": headers(response.headers)}
        except BaseException:
            response.close()
            raise
        row["responses"].append(entry)
        if response.status in (301, 302, 303, 307, 308):
            values = response.headers.get_all("Location", [])
            response.close()
            need(collection == "model" and hop < limit and len(values) == 1, "REDIRECT_REJECTED")
            url = urljoin(url, values[0])
            entry["redirect_target"] = location(url, collection)
            continue
        return response
    raise RuntimeError("REDIRECT_BOUND")

def etag(h):
    xs = h["ETag"]
    need(len(xs) == 1 and 2 <= len(xs[0]) <= 512 and xs[0][0] == xs[0][-1] == '"'
         and all(33 <= ord(c) <= 126 and c != '"' for c in xs[0][1:-1]), "STRONG_ETAG")
    return xs[0]

def request_headers():
    return {"Accept-Encoding": "identity", "Connection": "close", "User-Agent": "hepta-fixed-input-extents/1"}

def probe(obj):
    row = {"object_id": obj["id"], "method": "HEAD", "complete": False, "request_attempts": 0, "responses": []}
    R["heads"][obj["id"]] = row
    try:
        with open_once(obj["url"], "HEAD", request_headers(), row, "model") as response:
            h = row["responses"][-1]["headers"]
            need(response.status == 200 and h["Content-Length"] == [str(obj["bytes"])]
                 and h["Content-Encoding"] in ([], ["identity"]) and not h["Transfer-Encoding"]
                 and not h["Content-Range"], "FULL_OBJECT_HEAD")
            tag = etag(h)
            need(obj["etag"] is None or tag == obj["etag"], "FROZEN_ETAG_CHANGED")
            row.update(complete=True, etag=tag, total_bytes=obj["bytes"])
            return response.geturl(), tag
    except BaseException as exc:
        row["error"] = failure(exc)
        raise
    finally:
        save("head_" + str(obj["object_index"]).zfill(2) + ".json", encode(row))

def disk_hash(path, size, C):
    need(path.resolve() == path, "CANONICAL_EXTENT")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    sha, md5 = hashlib.sha256(), hashlib.md5()
    git = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
    total = 0
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size, "EXTENT_DISK_SIZE")
        while total <= size:
            checkpoint()
            part = os.read(fd, min(CHUNK, size + 1-total))
            if not part:
                break
            total += len(part)
            sha.update(part)
            md5.update(part)
            git.update(part)
        after = os.fstat(fd)
        need(total == size and C["fingerprint"](before) == C["fingerprint"](after)
             and C["fingerprint"](after) == C["fingerprint"](os.stat(path, follow_symlinks=False)),
             "EXTENT_DISK_CHANGED")
        return {"bytes": total, "sha256": sha.hexdigest(), "md5": md5.hexdigest(),
                "git_blob": git.hexdigest(), "stat": C["fingerprint"](after)}
    finally:
        os.close(fd)

def transfer(spec, obj, head_state, C):
    begin = time.monotonic()
    row = dict(spec, complete=False, attempted=False, request_attempts=0, responses=[],
               written_bytes=0, response_read_bytes=0, partial_identity_verified=False)
    partial, final = OUT/"extents"/(spec["id"]+".partial"), OUT/"extents"/(spec["id"]+".extent")
    fd, sha = None, hashlib.sha256()
    try:
        checkpoint()
        need(re.fullmatch(r"e[0-9]{3}", spec["id"]) is not None and spec["bytes"] <= 8388608, "EXTENT_ID_SIZE")
        hs = request_headers()
        url = spec["url"]
        if spec["method"] == "range_get":
            if spec["collection"] == "model":
                url, tag = head_state[spec["object_id"]]
            else:
                tag = spec["etag"]
                hs["If-Unmodified-Since"] = spec["last_modified"]
            hs.update({"Range": "bytes=%d-%d" % (spec["first"], spec["last"]), "If-Match": tag})
        else:
            need(spec["method"] == "full_get" and spec["collection"] == "model" and spec["first"] == 0
                 and spec["last"]+1 == obj["bytes"] == spec["bytes"], "SMALL_COMPLETE_GET")
        row["request_headers"], row["attempted"] = hs, True
        with open_once(url, "GET", hs, row, spec["collection"]) as response:
            h = row["responses"][-1]["headers"]
            need(h["Content-Length"] == [str(spec["bytes"])] and h["Content-Encoding"] in ([], ["identity"])
                 and not h["Transfer-Encoding"], "EXACT_IDENTITY_LENGTH")
            if spec["method"] == "range_get":
                need(response.status == 206 and h["Content-Range"] ==
                     ["bytes %d-%d/%d" % (spec["first"], spec["last"], obj["bytes"])]
                     and etag(h) == tag, "EXACT_206_RANGE_ETAG")
                if spec["collection"] == "epic16":
                    need(h["Last-Modified"] == [spec["last_modified"]], "EPIC_LAST_MODIFIED")
            else:
                need(response.status == 200 and not h["Content-Range"], "SMALL_FULL_200")
            row["response_admitted"] = True
            fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            row["retained_path"] = partial.relative_to(OUT).as_posix()
            while True:
                checkpoint()
                block = response.read(min(CHUNK, spec["bytes"]+1-row["written_bytes"]))
                if not block:
                    break
                row["response_read_bytes"] += len(block)
                need(row["written_bytes"] + len(block) <= spec["bytes"], "BODY_LONG")
                view = memoryview(block)
                while view:
                    checkpoint()
                    n = os.write(fd, view)
                    need(n > 0, "EXTENT_SHORT_WRITE")
                    sha.update(view[:n])
                    row["written_bytes"] += n
                    view = view[n:]
        need(row["written_bytes"] == spec["bytes"], "BODY_INCOMPLETE")
        os.fsync(fd)
        need(os.fstat(fd).st_size == spec["bytes"], "STREAM_FILE_SIZE")
        os.close(fd)
        fd = None
        need(not os.path.lexists(final), "FINAL_ALREADY_EXISTS")
        os.rename(partial, final)
        row["retained_path"] = final.relative_to(OUT).as_posix()
        final.chmod(0o444)
        observed = disk_hash(final, spec["bytes"], C)
        need(observed["sha256"] == sha.hexdigest(), "STREAM_DISK_HASH")
        if spec["method"] == "full_get":
            pin = obj["full_identity"]
            need((pin["kind"] == "sha256" and observed["sha256"] == pin["sha256"]) or
                 (pin["kind"] == "git_blob_sha1" and observed["git_blob"] == pin["git_blob"]),
                 "SMALL_FULL_ORIGINAL_IDENTITY")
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
        row.update(written_prefix_sha256=sha.hexdigest(), elapsed_seconds=time.monotonic()-begin)
        try:
            record_raw = encode(row)
            save("records/"+spec["id"]+".json", record_raw)
            row["record_original_identity"] = C["identity"](record_raw)
        except BaseException as exc:
            row.update(complete=False, record_publication_error=failure(exc))
    return row

def main():
    global OUT, CREATED
    code, source_raw, helper_raw, prefix_raw = 1, None, None, None
    try:
        need(len(sys.argv) == 5 and all(re.fullmatch("[0-9a-f]{64}", sys.argv[i]) for i in (1, 2, 4))
             and sys.argv[3].isdigit() and str(int(sys.argv[3])) == sys.argv[3], "BOUND_ARGUMENTS")
        need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
             and sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python",
             "FROZEN_PYTHON")
        need(TASK.resolve() == TASK and Path(__file__).absolute() == TASK/"transfer_phase.py", "CANONICAL_SOURCE")
        C, helper_raw = frozen_helper()
        source_raw, _ = C["read_small"](Path(__file__).absolute(), 32768)
        need(hashlib.sha256(source_raw).hexdigest() == sys.argv[1], "SOURCE_SHA")
        raw = sys.stdin.buffer.read(262145)
        need(len(raw) <= 262144 and hashlib.sha256(raw).hexdigest() == sys.argv[2], "PLAN_SHA")
        plan = json.loads(raw)
        C["check_plan"](plan)
        phase_index = int(sys.argv[3])
        need(1 <= phase_index <= 20, "PHASE_INDEX")
        phase = plan["phases"][phase_index-1]
        need(phase["phase_index"] == phase_index, "FROZEN_PHASE")
        by_id = {x["id"]: x for x in plan["extents"]}
        chosen = [by_id[k] for k in phase["extent_ids"]]
        need(0 < len(chosen) <= 16 and sum(x["bytes"] for x in chosen) == phase["body_bytes"] <= 134217728,
             "PHASE_PAYLOAD_BOUND")
        prefix_path = TASK/"verify_01/receipt.json"
        prefix_raw, prefix_stat = C["read_small"](prefix_path, 65536)
        need(hashlib.sha256(prefix_raw).hexdigest() == sys.argv[4], "ACTUAL_PREFIX_RECEIPT_SHA")
        verification = json.loads(prefix_raw)
        need(verification["schema"] == "hepta.fixed-inputs.prefix-verification.v1"
             and verification["exit_code"] == 0 and verification["prefixes_verified"] is True
             and verification["source_unchanged"] is True and verification["source"]["sha256"] == HELPER_SHA
             and verification["source"]["git_blob"] == HELPER_GIT
             and verification["plan"]["sha256"] == sys.argv[2], "PREFIX_VERIFICATION_BINDING")
        observed = {x["id"]: x for x in verification["prefixes"]}
        need(len(observed) == len(verification["prefixes"]) == 10, "TEN_PREFIX_OBSERVATIONS")
        for p in plan["prefixes"]:
            row = observed[p["id"]]
            need(row["verified"] is True and row["source_path"] == p["source_path"] and
                 row["read_bytes"] == row["expected_bytes"] == p["bytes"] and
                 row["observed_read_sha256"] == p["expected_sha256"] and
                 (p["expected_md5"] is None or row["observed_read_md5"] == p["expected_md5"]),
                 "EXACT_PREFIX_OBSERVATIONS")
        R.update(phase_index=phase_index, collection=phase["collection"], source=C["identity"](source_raw),
                 helper=C["identity"](helper_raw), plan=C["identity"](raw),
                 prefix_receipt=dict(C["identity"](prefix_raw), stat=prefix_stat),
                 prefix_snapshot_is_not_immutable_lease=True,
                 authoritative_prefix_H_terminal_is_ROOT_dispatch_prerequisite=True,
                 requested_extent_ids=phase["extent_ids"], requested_body_bytes=phase["body_bytes"],
                 resources=C["resource_state"](plan), max_network_threads=2)
        os.umask(0o077)
        OUT = TASK/("phase_" + str(phase_index).zfill(2))
        OUT.mkdir(mode=0o700)
        CREATED = True
        (OUT/"extents").mkdir()
        (OUT/"records").mkdir()
        for name, data in (("source.original.py", source_raw), ("helper.original.py", helper_raw),
                           ("plan.original.json", raw), ("prefix_receipt.original.json", prefix_raw),
                           ("selected_phase.json", encode(phase))):
            save(name, data)
        objects = {x["id"]: x for x in plan["objects"]}
        head_state = {key: probe(objects[key]) for key in phase["conditional_head_objects"]}
        R["transfers"] = [dict(x, complete=False, attempted=False, written_bytes=0,
                               error={"code": "NOT_RETURNED"}) for x in chosen]
        positions = {x["id"]: i for i, x in enumerate(chosen)}
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(transfer, spec, objects[spec["object_id"]], head_state, C) for spec in chosen]
            for future in cf.as_completed(jobs):
                row = future.result()
                R["transfers"][positions[row["id"]]] = row
        R["successful_extent_ids"] = [x["id"] for x in R["transfers"] if x["complete"]]
        R["written_payload_bytes"] = sum(x["written_bytes"] for x in R["transfers"])
        for path, before in ((Path(__file__).absolute(), source_raw), (HELPER, helper_raw),
                             (prefix_path, prefix_raw)):
            after, _ = C["read_small"](path, 65536)
            need(after == before, "FROZEN_INPUT_CHANGED")
        R["source_helper_prefix_receipt_unchanged"] = True
        R["resources_after"] = C["resource_state"](plan)
        need(R["resources_after"]["cgroup_membership"] == R["resources"]["cgroup_membership"], "CGROUP_CHANGED")
        checkpoint()
        R["complete"] = len(R["transfers"]) == len(chosen) and all(x["complete"] for x in R["transfers"])
        code = 0 if R["complete"] else 2
    except BaseException as exc:
        R["complete"], R["error"], code = False, failure(exc), 1
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START,
                 cpu_seconds=usage.ru_utime+usage.ru_stime, maxrss_bytes=usage.ru_maxrss*1024,
                 metadata_reserved_bytes_before_receipt=META_BYTES, outer_seconds_requested=900,
                 shared_checkpoint_seconds=840,
                 evidence=[dict(path=k, **v) for k, v in sorted(META_FILES.items())])
        raw = encode(R)
        need(len(raw) <= 262144, "FINAL_RECEIPT_BOUND")
        if CREATED:
            try:
                save("receipt.json", raw)
            except BaseException as exc:
                R.update(complete=False, exit_code=1, publication_error=failure(exc))
                raw, code = encode(R), 1
                need(len(raw) <= 262144, "FAILED_RECEIPT_BOUND")
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
