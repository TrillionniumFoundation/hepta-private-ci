"""Fresh fixed public assets via bounded HTTP byte ranges; no model imports."""
import concurrent.futures as cf
import hashlib, json, os, platform, resource, shutil, stat, sys, threading, time
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
ENV_ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6")
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-assets-range-20261218-v1")
OUT, MODEL = TASK / "run_01", TASK / "run_01/model"
REV = "f9972ac22e696a105c482202646979e33e4b5a1e"
API_SHA = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
ENV_SHA = "1d3881510a5f3113eaed3280119a72d89d095781d4c1aee8e45d3c9d0e87dc26"
LOCK_SHA = "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
ENV_SOURCE = "88b338fcbbafac6da47e5dc65f03169f3998ba09c8dda8578da6631d9dea1f7e"
WEIGHT_SHA = "197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79"
TOTAL, WEIGHT_BYTES, PART, CHUNK = 1525810627, 1488915288, 128 * 1024**2, 1024**2
START, META_BYTES, CREATED = time.monotonic(), 0, False
DEADLINE = START + 840
ABORT, META_LOCK = threading.Event(), threading.Lock()
R = {"schema": "hepta.encoder.fixed-public-assets-range.v1", "revision": REV,
     "assets_verified": False, "model_loaded": False, "encoder_accepted": False,
     "old_partial_reused": False, "old_small_files_reused": False, "range_retries": 0,
     "max_network_threads": 3, "max_range_bytes": PART, "shared_deadline_seconds": 840,
     "outer_timeout_seconds_requested": 900, "transfers": [], "assets": []}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def checkpoint():
    need(time.monotonic() < DEADLINE, "SHARED_DEADLINE")
    need(not ABORT.is_set(), "OTHER_TRANSFER_FAILED")

def error(exc):
    out = {"type": type(exc).__name__}
    if isinstance(exc, RuntimeError):
        out["code"] = str(exc)[:256]
    elif isinstance(exc, HTTPError):
        out["http_status"] = exc.code
    elif isinstance(exc, URLError):
        out["reason_type"] = type(exc.reason).__name__
        if isinstance(getattr(exc.reason, "errno", None), int):
            out["errno"] = exc.reason.errno
    elif isinstance(getattr(exc, "errno", None), int):
        out["errno"] = exc.errno
    return out

def stamp(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def identify(path, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), "REGULAR_FILE")
        if expected is not None:
            need(before.st_size == expected, "FILE_SIZE")
        sha = hashlib.sha256()
        git = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
        count = 0
        while True:
            checkpoint()
            b = os.read(fd, CHUNK)
            if not b:
                break
            count += len(b)
            need(count <= before.st_size, "GROWING_FILE")
            sha.update(b); git.update(b)
        after = os.fstat(fd)
        need(stamp(before) == stamp(after) and count == before.st_size, "FILE_CHANGED")
        return {"bytes": count, "sha256": sha.hexdigest(), "git": git.hexdigest(),
                "stat": list(stamp(after))}
    finally:
        os.close(fd)

def read_small(path, size):
    need(not path.is_symlink() and path.stat().st_size <= size, "SMALL_INPUT")
    before = identify(path)
    raw = path.read_bytes()
    need(len(raw) == before["bytes"] and hashlib.sha256(raw).hexdigest() == before["sha256"],
         "SMALL_INPUT_CHANGED")
    return raw, before

def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode()

def save(name, raw):
    global META_BYTES
    with META_LOCK:
        need(CREATED and len(raw) <= 262144 and META_BYTES + len(raw) <= 1048576, "METADATA_CAP")
        META_BYTES += len(raw)
        path = OUT / name
        tmp = path.with_name(path.name + ".preparing")
        with tmp.open("xb") as f:
            need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
            f.flush(); os.fsync(f.fileno())
        os.rename(tmp, path)

def public_url(url):
    p = urlsplit(url)
    need(p.scheme == "https" and p.username is None and p.password is None and not p.fragment
         and p.port in (None, 443) and (p.hostname == "huggingface.co" or
         (p.hostname or "").endswith((".huggingface.co", ".hf.co"))), "PUBLIC_HF_URL")
    return {"scheme": p.scheme, "host": p.hostname, "path": p.path, "signed_query_present": bool(p.query)}

def selected_headers(headers):
    keys = ("Content-Length", "Content-Range", "Content-Encoding", "Transfer-Encoding",
            "Content-Type", "ETag", "Last-Modified", "Accept-Ranges")
    out = {key: headers.get_all(key, []) for key in keys}
    need(len(encode(out)) <= 4096, "RESPONSE_HEADER_BOUND")
    return out

def strong_etag(headers):
    tags = headers["ETag"]
    need(len(tags) == 1 and 2 <= len(tags[0]) <= 512 and tags[0].startswith('"')
         and tags[0].endswith('"') and all(33 <= ord(c) <= 126 and c != '"' for c in tags[0][1:-1]),
         "STRONG_ETAG_REQUIRED")
    return tags[0]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def open_public(url, method, headers, record):
    opener = build_opener(NoRedirect())
    for hop in range(5):
        checkpoint()
        public_url(url)
        record["request_attempts"] += 1
        try:
            response = opener.open(Request(url, method=method, headers=headers),
                                   timeout=min(20, max(0.01, DEADLINE-time.monotonic())))
        except HTTPError as exc:
            try:
                observed = {"status": exc.code, "location": public_url(exc.geturl()),
                            "headers": selected_headers(exc.headers)}
                record["responses"].append(observed)
                if exc.code not in (301, 302, 303, 307, 308):
                    raise
                locations = exc.headers.get_all("Location", [])
                need(hop < 4 and len(locations) == 1 and len(locations[0]) <= 16384, "REDIRECT_BOUND")
                newurl = urljoin(url, locations[0])
                observed["redirect_target"] = public_url(newurl)
                url = newurl
            finally:
                exc.close()
            continue
        try:
            record["responses"].append({"status": response.status,
                "location": public_url(response.geturl()), "headers": selected_headers(response.headers)})
            return response
        except BaseException:
            response.close()
            raise
    raise RuntimeError("REDIRECT_EXHAUSTED")

def origin(name):
    return "https://huggingface.co/google/embeddinggemma-2/resolve/" + REV + "/" + quote(name, safe="/")

def resource_state():
    membership = Path("/proc/self/cgroup").read_text()
    entries = [v.split(":", 2)[2] for v in membership.splitlines() if v.startswith("0::")]
    mounts = [v.split() for v in Path("/proc/self/mountinfo").read_text().splitlines() if " - cgroup2 " in v]
    need(len(entries) == 1 and any(v[3:5] == ["/", "/sys/fs/cgroup"] for v in mounts), "CGROUP_LAYOUT")
    leaf = Path("/sys/fs/cgroup") / entries[0].lstrip("/")
    need(leaf.resolve().is_relative_to(Path("/sys/fs/cgroup")), "CGROUP_PATH")
    mem, cpu = (leaf/"memory.max").read_text().strip(), (leaf/"cpu.max").read_text().strip()
    q, period = cpu.split()
    need(mem == str(1024**3) and q != "max" and int(q) == int(period), "ONE_GIB_ONE_CPU")
    limits = {str(k): resource.getrlimit(k) for k in (resource.RLIMIT_AS, resource.RLIMIT_CPU, resource.RLIMIT_FSIZE)}
    fsize = resource.getrlimit(resource.RLIMIT_FSIZE)
    need(fsize[0] == resource.RLIM_INFINITY or fsize[0] >= WEIGHT_BYTES, "FULL_FINAL_FILE_LIMIT")
    free = shutil.disk_usage(TASK).free
    need(free >= TOTAL + WEIGHT_BYTES + 8 * 1024**3, "DISK_FOR_PARTS_PLUS_FULL_MODEL")
    need(membership == Path("/proc/self/cgroup").read_text(), "CGROUP_CHANGED")
    return {"cgroup_membership": membership, "memory_max": mem, "cpu_max": cpu,
            "rlimits_unchanged": limits, "free_disk_before": free, "disk_reserved": False}

def headers_for():
    return {"User-Agent": "hepta-fixed-public-model-range/1", "Accept-Encoding": "identity", "Connection": "close"}

def probe_weight():
    record = {"kind": "weight_head", "method": "HEAD", "request_attempts": 0, "responses": [], "complete": False}
    R["weight_head"] = record
    try:
        with open_public(origin("model.safetensors"), "HEAD", headers_for(), record) as response:
            h = record["responses"][-1]["headers"]
            need(response.status == 200 and h["Content-Length"] == [str(WEIGHT_BYTES)]
                 and h["Content-Encoding"] in ([], ["identity"]) and not h["Transfer-Encoding"]
                 and not h["Content-Range"], "FULL_WEIGHT_HEAD")
            tag = strong_etag(h)
            record.update(complete=True, etag=tag, total_bytes=WEIGHT_BYTES)
            return tag, response.geturl()
    except BaseException as exc:
        record["error"] = error(exc)
        raise
    finally:
        save("weight_head.json", encode(record))

def transfer(spec, etag, weight_url):
    begin = time.monotonic()
    row = dict(spec, complete=False, request_attempts=0, responses=[], written_bytes=0,
               partial_identity_verified=False, segment_expected_hash_known=False)
    final = OUT / spec["destination"]
    partial = final.with_name(final.name + ".partial")
    sha, fd = hashlib.sha256(), None
    try:
        checkpoint()
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["retained_path"] = partial.relative_to(OUT).as_posix()
        headers = headers_for()
        if spec["kind"] == "range":
            headers.update(Range="bytes=%d-%d" % (spec["first"], spec["last"]), **{"If-Match": etag})
        row["request_headers"] = headers
        url = weight_url if spec["kind"] == "range" else origin(spec["file"])
        with open_public(url, "GET", headers, row) as response:
            h = row["responses"][-1]["headers"]
            need(h["Content-Length"] == [str(spec["expected_bytes"])] and
                 h["Content-Encoding"] in ([], ["identity"]) and not h["Transfer-Encoding"], "EXACT_IDENTITY_LENGTH")
            if spec["kind"] == "range":
                need(response.status == 206 and h["Content-Range"] ==
                     ["bytes %d-%d/%d" % (spec["first"], spec["last"], WEIGHT_BYTES)]
                     and strong_etag(h) == etag, "EXACT_RANGE_ETAG")
            else:
                need(response.status == 200 and not h["Content-Range"], "FULL_SMALL_ASSET")
            row["response_admitted"] = True
            while True:
                checkpoint()
                b = response.read1(min(CHUNK, spec["expected_bytes"]-row["written_bytes"]+1))
                if not b:
                    break
                need(row["written_bytes"] + len(b) <= spec["expected_bytes"], "BODY_OVERRUN")
                view = memoryview(b)
                while view:
                    checkpoint()
                    n = os.write(fd, view)
                    need(n > 0, "SHORT_WRITE")
                    sha.update(view[:n]); row["written_bytes"] += n
                    view = view[n:]
        need(row["written_bytes"] == spec["expected_bytes"], "BODY_INCOMPLETE")
        os.fsync(fd)
        row["file_bytes_on_close"] = os.fstat(fd).st_size
        os.close(fd); fd = None
        disk = identify(partial, spec["expected_bytes"])
        need(disk["sha256"] == sha.hexdigest(), "SEGMENT_DISK_STREAM_MISMATCH")
        if spec["kind"] == "small":
            pin = spec["asset"]
            need(disk["sha256"] == pin["lfs"]["sha256"] if "lfs" in pin else disk["git"] == pin["blobId"],
                 "SMALL_ASSET_FINAL_HASH")
        checkpoint()
        need(not os.path.lexists(final), "FINAL_EXISTS")
        os.rename(partial, final); row["retained_path"] = final.relative_to(OUT).as_posix(); final.chmod(0o444)
        row.update(complete=True, retained_path=final.relative_to(OUT).as_posix(),
                   disk_identity=disk, partial_identity_verified=True)
    except BaseException as exc:
        row["error"] = error(exc)
        ABORT.set()
    finally:
        if fd is not None:
            try:
                row["file_bytes_on_close"] = os.fstat(fd).st_size
                os.fsync(fd)
            except BaseException as exc:
                row["close_error"] = error(exc)
            finally:
                try:
                    os.close(fd)
                except OSError as exc:
                    row["fd_close_error"] = error(exc)
        row.update(written_prefix_sha256=sha.hexdigest(), elapsed_seconds=time.monotonic()-begin)
        try:
            save("records/%02d.json" % spec["index"], encode(row))
        except BaseException as exc:
            row.update(complete=False, record_publication_error=error(exc))
            ABORT.set()
    return row

def assemble(parts):
    target = MODEL / "model.safetensors"
    partial = target.with_name(target.name + ".partial")
    total, sha, fd = 0, hashlib.sha256(), None
    record = {"complete": False, "retained_path": partial.relative_to(OUT).as_posix(),
              "partial_identity_verified": False}
    R["assembly"] = record
    try:
        checkpoint()
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        for row in parts:
            need(row["complete"] and row["first"] == total, "CONTIGUOUS_VERIFIED_PARTS")
            path = OUT / row["retained_path"]
            src = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                before = os.fstat(src); part_sha, count = hashlib.sha256(), 0
                need(stat.S_ISREG(before.st_mode) and before.st_size == row["expected_bytes"], "PART_TYPE_SIZE")
                while True:
                    checkpoint()
                    b = os.read(src, CHUNK)
                    if not b:
                        break
                    count += len(b)
                    need(count <= row["expected_bytes"] and total + len(b) <= WEIGHT_BYTES, "ASSEMBLY_OVERRUN")
                    part_sha.update(b)
                    view = memoryview(b)
                    while view:
                        checkpoint()
                        n = os.write(fd, view); need(n > 0, "ASSEMBLY_SHORT_WRITE")
                        sha.update(view[:n]); total += n; view = view[n:]
                need(stamp(before) == stamp(os.fstat(src)) and count == row["expected_bytes"]
                     and part_sha.hexdigest() == row["disk_identity"]["sha256"], "PART_CHANGED_DURING_ASSEMBLY")
            finally:
                os.close(src)
        need(total == WEIGHT_BYTES and sha.hexdigest() == WEIGHT_SHA, "ASSEMBLED_LFS_HASH")
        os.fsync(fd); os.close(fd); fd = None
        actual = identify(partial, WEIGHT_BYTES)
        need(actual["sha256"] == WEIGHT_SHA, "FINAL_DISK_LFS_HASH")
        checkpoint()
        need(not os.path.lexists(target), "WEIGHT_FINAL_EXISTS")
        os.rename(partial, target); record["retained_path"] = target.relative_to(OUT).as_posix(); target.chmod(0o444)
        record.update(complete=True, retained_path=target.relative_to(OUT).as_posix(),
                      partial_identity_verified=True, disk_identity=actual)
        return actual
    except BaseException as exc:
        record["error"] = error(exc)
        raise
    finally:
        if fd is not None:
            try:
                record["file_bytes_on_close"] = os.fstat(fd).st_size
                os.fsync(fd)
            except BaseException as exc:
                record["close_error"] = error(exc)
            finally:
                os.close(fd)
        record.update(written_bytes=total, written_prefix_sha256=sha.hexdigest())
        save("assembly.json", encode(record))

def main():
    global CREATED
    need(len(sys.argv) == 2 and len(sys.argv[1]) == 64 and
         all(c in "0123456789abcdef" for c in sys.argv[1]), "SOURCE_HASH_ARGUMENT")
    need(platform.system() == "Linux" and platform.python_version() == "3.12.3"
         and sys.executable == BASE, "FIXED_BASE")
    need(TASK.is_dir() and TASK.resolve() == TASK and ENV_ROOT.resolve() == ENV_ROOT
         and Path(__file__).absolute() == TASK/"download_assets_range.py", "CANONICAL_PATHS")
    source_raw, source_pin = read_small(Path(__file__), 32768)
    need(source_pin["sha256"] == sys.argv[1], "SOURCE_HASH")
    R["source"] = source_pin
    env_path, lock_path = ENV_ROOT/"evidence/environment_receipt.json", ENV_ROOT/"evidence/runtime_lock.json"
    env_raw, env_pin = read_small(env_path, 32768)
    lock_raw, lock_pin = read_small(lock_path, 65536)
    need(env_pin["sha256"] == ENV_SHA and lock_pin["sha256"] == LOCK_SHA, "ACTUAL_V6_PREDECESSORS")
    env = json.loads(env_raw)
    need(env["schema"] == "hepta.encoder.desktop-environment-preparation.v6" and
         env["task_root"] == str(ENV_ROOT) and env["environment_prepared"] is True and
         env["unsafe_child_group"] is False and env["source"]["sha256"] == ENV_SOURCE and
         len(env["commands"]) == 6 and all(x["returncode"] == 0 and x["group_absent"] is True
         and not x["timeout"] for x in env["commands"]), "ENVIRONMENT_SUCCEEDED")
    raw = sys.stdin.buffer.read(6685)
    need(len(raw) == 6684 and hashlib.sha256(raw).hexdigest() == API_SHA, "FIXED_API_BYTES")
    api = json.loads(raw)
    rows = api["siblings"]
    need(api["sha"] == REV and api["private"] is False and api["gated"] is False and len(rows) == 15
         and len({x["rfilename"] for x in rows}) == 15 and sum(x["size"] for x in rows) == TOTAL,
         "FIXED_FIFTEEN_ASSETS")
    for x in rows:
        p = PurePosixPath(x["rfilename"])
        need(not p.is_absolute() and ".." not in p.parts and str(p) == x["rfilename"]
             and type(x["size"]) is int and 0 < x["size"] <= WEIGHT_BYTES, "ASSET_PATH_SIZE")
    weight = [x for x in rows if x["rfilename"] == "model.safetensors"]
    need(len(weight) == 1 and weight[0]["size"] == WEIGHT_BYTES and
         weight[0]["lfs"]["sha256"] == WEIGHT_SHA, "FIXED_LFS_WEIGHT")
    R["environment_receipt"], R["runtime_lock"] = env_pin, lock_pin
    R["resources"] = resource_state()
    checkpoint()
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    CREATED = True
    for path in (MODEL, OUT/"parts", OUT/"records"):
        path.mkdir(mode=0o700)
    for x in rows:
        MODEL.joinpath(*PurePosixPath(x["rfilename"]).parts).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name, b in (("source.original.py", source_raw), ("model_api.original.json", raw),
                    ("environment_receipt.original.json", env_raw), ("runtime_lock.original.json", lock_raw)):
        save(name, b)
    plan = []
    for first in range(0, WEIGHT_BYTES, PART):
        last = min(WEIGHT_BYTES, first+PART)-1
        plan.append({"index": len(plan), "kind": "range", "file": "model.safetensors",
                     "first": first, "last": last, "expected_bytes": last-first+1,
                     "destination": "parts/model.%02d.part" % len(plan)})
    need(len(plan) == 12 and sum(x["expected_bytes"] for x in plan) == WEIGHT_BYTES, "TWELVE_EXACT_PARTS")
    for x in rows:
        if x["rfilename"] != "model.safetensors":
            plan.append({"index": len(plan), "kind": "small", "file": x["rfilename"],
                         "expected_bytes": x["size"], "destination": "model/"+x["rfilename"], "asset": x})
    need(len(plan) == 26 and max(x["expected_bytes"] for x in plan) <= PART, "BOUNDED_TRANSFER_PLAN")
    save("transfer_plan.json", encode({"logical_gets": plan, "one_weight_head": True,
         "maximum_network_threads": 3, "full_model_bytes": TOTAL, "retained_parts_bytes": WEIGHT_BYTES,
         "range_reuse": [], "legacy_partial_reuse": False, "remaining_seconds": DEADLINE-time.monotonic()}))
    etag, weight_url = probe_weight()
    R["transfers"] = [dict(x, complete=False, request_attempts=0, error={"code": "NOT_RETURNED"}) for x in plan]
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(transfer, x, etag, weight_url): x["index"] for x in plan}
        for done in cf.as_completed(futures):
            R["transfers"][futures[done]] = done.result()
    need(all(x["complete"] for x in R["transfers"]), "TRANSFER_SET_INCOMPLETE")
    part_rows = sorted((x for x in R["transfers"] if x["kind"] == "range"), key=lambda x: x["first"])
    full = assemble(part_rows)
    small = {x["file"]: x["disk_identity"] for x in R["transfers"] if x["kind"] == "small"}
    for x in rows:
        actual = full if x["rfilename"] == "model.safetensors" else small[x["rfilename"]]
        need(actual["bytes"] == x["size"] and (actual["sha256"] == x["lfs"]["sha256"]
             if "lfs" in x else actual["git"] == x["blobId"]), "FINAL_ASSET_IDENTITY")
        R["assets"].append({"file": x["rfilename"], "bytes": actual["bytes"], "sha256": actual["sha256"],
                            "git": actual["git"], "complete": True,
                            "expected_identity_kind": "lfs_sha256" if "lfs" in x else "git_blob"})
    need(read_small(env_path, 32768)[0] == env_raw and read_small(lock_path, 65536)[0] == lock_raw
         and read_small(Path(__file__), 32768)[0] == source_raw, "SOURCE_OR_ENVIRONMENT_CHANGED")
    need(len(R["assets"]) == 15 and sum(x["bytes"] for x in R["assets"]) == TOTAL, "FULL_MODEL_CLOSURE")
    checkpoint()
    save("asset_manifest.json", encode(R["assets"]))
    R.update(assets_verified=True, model_dir=str(MODEL), model_api=str(OUT/"model_api.original.json"),
             total_bytes=TOTAL, retained_parts_bytes=WEIGHT_BYTES, full_weights_local_sha_verified=True,
             read_only_mode="owned files chmod0444; no immutable provider lease", source_and_environment_unchanged=True)

if __name__ == "__main__":
    code = 1
    try:
        main()
        code = 0
    except BaseException as exc:
        ABORT.set()
        R.update(assets_verified=False, error=error(exc))
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START,
                 usage={"cpu_seconds": usage.ru_utime+usage.ru_stime, "maxrss_bytes": usage.ru_maxrss*1024},
                 metadata_reserved_bytes_before_receipt=META_BYTES)
        raw = encode(R)
        if CREATED:
            try:
                save("asset_receipt.json", raw)
            except BaseException as exc:
                R.update(assets_verified=False, publication_error=error(exc), exit_code=1)
                code, raw = 1, encode(R)
        need(len(raw) <= 262144, "FINAL_STDOUT_BOUND")
        sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
    sys.exit(code)
