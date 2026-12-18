"""One bounded anonymous full GET for each of sixteen frozen EPIC videos."""
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import ssl
import stat
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, HTTPSHandler

START = time.monotonic()
BASE = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-original-get-20261218-v1")
OUT = TASK / "get_01"
IDS = ("P03_26", "P26_30", "P28_23", "P32_07", "P02_13", "P11_21",
       "P04_26", "P07_18", "P06_02", "P09_01", "P14_03", "P08_25",
       "P15_11", "P16_02", "P12_05", "P22_105")
TOTAL, MAX_FILE, META_CAP = 1956384776, 341606802, 1048576
DEADLINE, CHUNK = START + 840, 65536
PINS = {
    "manifest": (37741, "da04c042773e088f0e6a4d17b158d497e5c135c6", "0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed"),
    "head_stdout": (14206, "f3424422d680a1f3ebd8c054366038ae1aeabc90", "a5380590eee0b2b6cca1d8cb990f883288f36ea98b9554434951b20025cb602c"),
    "head_reception": (5438, "7a45cf21fa5919420ea6b1d04a70689d65e67d90", "09530ffd1852b3125dc737a814683a91c7b3cdc06735a584a02d12803ed24427"),
}
CREATED, META_BYTES = False, 0
R = {"schema": "hepta.epic16.fixed-original-full-get.v1",
     "download_verified_all": False, "media_admitted": False,
     "media_format_decoded": False, "audio_track_observed": False,
     "science_executed": False, "encoder_executed": False,
     "readonly_lease_established": False, "accepted": False,
     "automatic_retries": 0, "range_requests": 0, "redirects_followed": 0,
     "worker_threads": 4, "shared_deadline_seconds": 840,
     "outer_timeout_seconds_requested": 900, "responses": []}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def checkpoint():
    need(time.monotonic() < DEADLINE, "SHARED_840_SECOND_DEADLINE")

def error_text(exc):
    return (type(exc).__name__ + ": " + str(exc)).encode("ascii", "backslashreplace").decode()[:512]

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def pairs(items):
    obj = {}
    for key, value in items:
        need(key not in obj, "DUPLICATE_JSON_KEY")
        obj[key] = value
    return obj

def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()

def read_regular(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        s = os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and 0 <= s.st_size <= limit, "REGULAR_INPUT_BOUND")
        raw = bytearray()
        while len(raw) <= limit:
            part = os.read(fd, min(CHUNK, limit + 1 - len(raw)))
            if not part:
                break
            raw.extend(part)
        after = os.fstat(fd)
        need(len(raw) == s.st_size and len(raw) <= limit and
             (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "INPUT_CHANGED_OR_OVERSIZE")
        return bytes(raw)
    finally:
        os.close(fd)

def metadata(name, raw, limit):
    global META_BYTES
    need(CREATED and len(raw) <= limit and META_BYTES + len(raw) <= META_CAP, "METADATA_CAP")
    with (OUT / name).open("xb") as f:
        need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    META_BYTES += len(raw)

def bounded_headers(source):
    keys = ("Content-Length", "Content-Type", "Content-Encoding", "Transfer-Encoding",
            "ETag", "Last-Modified", "Date", "Location", "Content-Range")
    h = {key: source.get_all(key, []) for key in keys}
    need(len(encode(h)) <= 2048, "SELECTED_HEADER_BOUND")
    return h

def public_url(value):
    need(type(value) is str and 0 < len(value) <= 1024 and
         not any(ord(c) < 33 or ord(c) == 127 for c in value), "PUBLIC_URL_TEXT")
    p = urlsplit(value)
    need(p.scheme == "https" and p.hostname == "data.bris.ac.uk" and
         p.port in (None, 443) and p.username is None and p.password is None and
         not p.query and not p.fragment, "FROZEN_PUBLIC_HTTPS_URL")
    return value

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def limits():
    need(platform.system() == "Linux" and platform.python_version() == "3.12.3" and
         sys.executable == BASE, "FROZEN_DESKTOP_PYTHON")
    chosen = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {chosen})
    need(os.sched_getaffinity(0) == {chosen}, "ONE_CPU_AFFINITY")
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    values = ((resource.RLIMIT_AS, 1073741824, 1073741824),
              (resource.RLIMIT_CPU, 840, 841),
              (resource.RLIMIT_FSIZE, MAX_FILE, MAX_FILE))
    for kind, soft, hard in values:
        old_soft, old_hard = resource.getrlimit(kind)
        need((old_soft == resource.RLIM_INFINITY or old_soft >= soft) and
             (old_hard == resource.RLIM_INFINITY or old_hard >= hard), "ANCESTOR_LIMIT_TOO_SMALL")
        resource.setrlimit(kind, (soft, hard))
    R["effective_process_limits"] = {
        "as_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "fsize_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0)}

def load_inputs():
    raw = sys.stdin.buffer.read(131073)
    need(len(raw) <= 131072, "STDIN_BOUND")
    pack = json.loads(raw, object_pairs_hook=pairs)
    need(set(pack) == {"schema", "inputs"} and
         pack["schema"] == "hepta.epic16.full-get-inputs.v1" and
         type(pack["inputs"]) is dict and set(pack["inputs"]) == set(PINS), "STDIN_SCHEMA")
    raws, values = {}, {}
    for key, (size, pin, sha) in PINS.items():
        need(type(pack["inputs"][key]) is str, "RAW_UTF8_INPUT")
        b = pack["inputs"][key].encode("utf-8")
        need(len(b) == size and git_blob(b) == pin and digest(b) == sha, "FROZEN_INPUT_IDENTITY")
        raws[key], values[key] = b, json.loads(b, object_pairs_hook=pairs)
    manifest, head, received = (values[k] for k in ("manifest", "head_stdout", "head_reception"))
    selected = manifest["selected"]
    need(manifest["schema"] == "epic-kitchens-natural-candidate16-metadata-v1" and
         type(selected) is list and len(selected) == 16 and
         tuple(x["id"] for x in selected) == IDS and
         [x["candidate_index"] for x in selected] == list(range(16)), "FIXED_SIXTEEN")
    need(head["schema"] == "hepta.epic16.original-video-head-metadata.v1" and
         head["metadata_gate_passed"] is True and head["exit_code"] == 0 and
         head["manifest"]["sha256"] == digest(raws["manifest"]) and
         head["total_advertised_bytes"] == TOTAL and len(head["responses"]) == 16, "HEAD_BINDING")
    need(received["manifest_git"] == PINS["manifest"][1] and
         received["source_git"] == "301729001af533e01b20c22d81bc5dd179b2dc70" and
         received["verification"]["exact_manifest_id_url_order"] is True, "HEAD_RECEPTION_BINDING")
    originals = [x for x in received["raw_objects"] if x["name"] == "STDOUT.original.json"]
    need(len(originals) == 1 and originals[0]["git"] == PINS["head_stdout"][1] and
         originals[0]["sha256"] == digest(raws["head_stdout"]), "HEAD_RAW_STDOUT")
    rows = []
    for i, (m, h) in enumerate(zip(selected, head["responses"])):
        u = public_url(m["original_url"])
        n = h["content_length_bytes"]
        md5 = m["publisher"]["md5"]
        need(h["candidate_index"] == i and h["id"] == m["id"] and h["status"] == 200 and
             h["original_url"] == h["final_url"] == u and h["redirects"] == [] and
             h["size_known"] is True and type(n) is int and 0 < n <= MAX_FILE and
             type(md5) is str and len(md5) == 32 and all(c in "0123456789abcdef" for c in md5),
             "HEAD_ROW_AND_PUBLISHER_BINDING")
        headers = h["headers"]
        need(headers["Content-Length"] == [str(n)] and
             headers["Content-Type"] == ["video/mp4"] and
             headers["Content-Encoding"] in ([], ["identity"]), "HEAD_REPRESENTATION")
        for key in ("ETag", "Last-Modified"):
            need(len(headers[key]) == 1 and 0 < len(headers[key][0]) <= 1024 and
                 "\r" not in headers[key][0] and "\n" not in headers[key][0], "HEAD_VALIDATOR")
        rows.append({"candidate_index": i, "id": m["id"], "original_url": u,
                     "expected_bytes": n, "publisher_md5": md5, "head_headers": headers})
    need(sum(x["expected_bytes"] for x in rows) == TOTAL and
         max(x["expected_bytes"] for x in rows) == MAX_FILE and
         len({x["original_url"] for x in rows}) == 16, "EXACT_BODY_BUDGET")
    R["inputs"] = {k: {"bytes": len(b), "sha256": digest(b), "git_blob": PINS[k][1]}
                   for k, b in raws.items()}
    R["prior_head_h_terminal"] = received["h_terminal"]
    return rows, raws

def rehash_file(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    sha, md5, count = hashlib.sha256(), hashlib.md5(usedforsecurity=False), 0
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected, "DISK_LENGTH")
        while True:
            checkpoint()
            b = os.read(fd, CHUNK)
            if not b:
                break
            count += len(b)
            need(count <= expected, "DISK_OVERRUN")
            sha.update(b)
            md5.update(b)
        after = os.fstat(fd)
        need(count == expected and
             (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "DISK_READBACK_CHANGED")
        return sha.hexdigest(), md5.hexdigest()
    finally:
        os.close(fd)

def fetch(item):
    begin = time.monotonic()
    row = dict(item, method="GET", open_attempts=0, attempted=False,
               status=None, final_url=None, response_headers=None,
               written_bytes=0, file_bytes=None, read_calls=0,
               complete_verified=False, disk_hash_verified=False,
               fsync_completed=False, file=None, error=None)
    partial = OUT / "media" / (item["id"] + ".MP4.partial")
    final = OUT / "media" / (item["id"] + ".MP4")
    sha, md5 = hashlib.sha256(), hashlib.md5(usedforsecurity=False)
    fd = None
    try:
        checkpoint()
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["file"] = "media/" + partial.name
        opener = build_opener(NoRedirect(),
                              HTTPSHandler(context=ssl.create_default_context()))
        headers = {"User-Agent": "hepta-epic16-fixed-full-get/1",
                   "Accept-Encoding": "identity", "Connection": "close",
                   "If-Match": item["head_headers"]["ETag"][0],
                   "If-Unmodified-Since": item["head_headers"]["Last-Modified"][0]}
        row["request_headers"] = headers
        checkpoint()
        row.update(attempted=True, open_attempts=1, started_unix_ms=time.time_ns() // 1000000)
        try:
            response = opener.open(Request(item["original_url"], method="GET", headers=headers),
                                   timeout=min(15, max(0.01, DEADLINE - time.monotonic())))
        except HTTPError as exc:
            try:
                row.update(status=exc.code, final_url=exc.geturl(),
                           response_headers=bounded_headers(exc.headers))
            finally:
                exc.close()
            raise
        with response:
            row.update(status=response.status, final_url=response.geturl(),
                       response_headers=bounded_headers(response.headers))
            h = row["response_headers"]
            need(row["status"] == 200 and row["final_url"] == item["original_url"], "NO_REDIRECT_HTTP200")
            need(h["Content-Length"] == [str(item["expected_bytes"])] and
                 h["Content-Encoding"] in ([], ["identity"]) and not h["Transfer-Encoding"] and
                 not h["Content-Range"], "FULL_IDENTITY_LENGTH")
            need(all(h[k] == item["head_headers"][k] for k in
                     ("ETag", "Last-Modified", "Content-Type")), "HEAD_REPRESENTATION_CHANGED")
            row["headers_match_frozen_head"] = True
            while True:
                checkpoint()
                want = min(CHUNK, item["expected_bytes"] - row["written_bytes"] + 1)
                row["read_calls"] += 1
                b = response.read1(want)
                if not b:
                    break
                need(row["written_bytes"] + len(b) <= item["expected_bytes"], "BODY_OVERRUN")
                view = memoryview(b)
                while view:
                    checkpoint()
                    n = os.write(fd, view)
                    need(n > 0, "MEDIA_SHORT_WRITE")
                    sha.update(view[:n])
                    md5.update(view[:n])
                    row["written_bytes"] += n
                    view = view[n:]
        need(row["written_bytes"] == item["expected_bytes"], "BODY_SHORT")
        need(md5.hexdigest() == item["publisher_md5"], "PUBLISHER_MD5_MISMATCH")
        os.fsync(fd)
        row["fsync_completed"] = True
        row["file_bytes"] = os.fstat(fd).st_size
        need(row["file_bytes"] == row["written_bytes"], "WRITTEN_FILE_LENGTH")
        os.close(fd)
        fd = None
        actual_sha, actual_md5 = rehash_file(partial, item["expected_bytes"])
        need(actual_sha == sha.hexdigest() and actual_md5 == md5.hexdigest(), "DISK_STREAM_HASH_MISMATCH")
        row.update(disk_hash_verified=True, observed_full_sha256=actual_sha, observed_full_md5=actual_md5)
        checkpoint()
        need(not os.path.lexists(final), "FINAL_PATH_ALREADY_EXISTS")
        os.rename(partial, final)
        row.update(file="media/" + final.name, file_bytes=final.stat().st_size, complete_verified=True)
    except BaseException as exc:
        row["error"] = error_text(exc)
    finally:
        if fd is not None:
            try:
                row["file_bytes"] = os.fstat(fd).st_size
                os.fsync(fd)
                row["fsync_completed"] = True
            except BaseException as exc:
                row["close_observation_error"] = error_text(exc)
            finally:
                try:
                    os.close(fd)
                except OSError as exc:
                    row["fd_close_error"] = error_text(exc)
        row["observed_written_prefix_sha256"] = sha.hexdigest()
        row["observed_written_prefix_md5"] = md5.hexdigest()
        row["elapsed_seconds"] = time.monotonic() - begin
        row["expected_sha256_known_before_get"] = False
    return row

def main():
    global CREATED
    code, source_raw = 1, None
    try:
        need(len(sys.argv) == 2 and len(sys.argv[1]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[1]), "SOURCE_HASH_ARGUMENT")
        limits()
        need(TASK.is_absolute() and TASK.resolve() == TASK and TASK.is_dir() and
             Path(__file__).absolute() == TASK / "fetch_epic16.py", "CANONICAL_TASK_SOURCE")
        source_raw = read_regular(Path(__file__), 32768)
        need(digest(source_raw) == sys.argv[1], "SOURCE_HASH")
        R["source_before"] = {"bytes": len(source_raw), "sha256": digest(source_raw),
                              "git_blob": git_blob(source_raw)}
        rows, raws = load_inputs()
        space = os.statvfs(TASK)
        free = space.f_bavail * space.f_frsize
        R["free_disk_bytes_before"] = free
        need(free >= TOTAL + META_CAP + 512 * space.f_frsize, "DISK_NOT_ENOUGH_FOR_ONE_COPY")
        checkpoint()
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = True
        (OUT / "media").mkdir()
        (OUT / "inputs").mkdir()
        (OUT / "records").mkdir()
        metadata("source.original.py", source_raw, 32768)
        for key, raw in raws.items():
            metadata("inputs/" + key + ".original.json", raw, 65536)
        metadata("launch_plan.json", encode({"source": R["source_before"], "inputs": R["inputs"],
                 "fixed_rows": rows, "total_body_bytes": TOTAL, "single_file_bytes": MAX_FILE,
                 "metadata_bytes_cap": META_CAP, "fresh_directory": str(OUT),
                 "one_GET_per_URL": True, "remaining_seconds": DEADLINE - time.monotonic()}), 32768)
        R["responses"] = [dict(x, attempted=False, open_attempts=0, complete_verified=False,
                               error="NOT_RETURNED") for x in rows]
        with cf.ThreadPoolExecutor(max_workers=4) as pool:
            jobs = {pool.submit(fetch, item): item["candidate_index"] for item in rows}
            for done in cf.as_completed(jobs):
                i = jobs[done]
                row = done.result()
                R["responses"][i] = row
                metadata("records/%02d.json" % i, encode(row), 16384)
        checkpoint()
        R["open_attempts"] = sum(x["open_attempts"] for x in R["responses"])
        R["observed_written_body_bytes"] = sum(x.get("written_bytes", 0) for x in R["responses"])
        R["download_verified_all"] = (
            len(R["responses"]) == 16 and
            all(x["complete_verified"] and x["disk_hash_verified"] and x["open_attempts"] == 1
                for x in R["responses"]) and R["observed_written_body_bytes"] == TOTAL)
        code = 0 if R["download_verified_all"] else 2
    except BaseException as exc:
        R["error"] = error_text(exc)
        R["download_verified_all"] = False
    finally:
        if source_raw is not None:
            try:
                after = read_regular(Path(__file__), 32768)
                R["source_after"] = {"bytes": len(after), "sha256": digest(after)}
                need(after == source_raw, "SOURCE_CHANGED")
                R["source_unchanged"] = True
            except BaseException as exc:
                R["source_unchanged"] = False
                R["source_after_error"] = error_text(exc)
                R["download_verified_all"], code = False, 1
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic() - START,
                 cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime,
                 cpu_seconds=usage.ru_utime + usage.ru_stime,
                 reported_process_peak_rss_bytes=usage.ru_maxrss * 1024,
                 metadata_bytes_before_receipt=META_BYTES,
                 output_body_bytes_bound=TOTAL, output_metadata_bytes_bound=META_CAP)
        data = encode(R)
        need(len(data) <= 131072, "FINAL_RECEIPT_BOUND")
        if CREATED:
            try:
                metadata("receipt.json", data, 131072)
            except BaseException as exc:
                R["receipt_publication_error"] = error_text(exc)
                R["download_verified_all"], R["exit_code"], code = False, 1, 1
                data = encode(R)
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
