#!/usr/bin/env python3
"""One bounded, content-only ARC snapshot preparation. No Parquet decoding."""
import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

REVISION = "210d026faf9955653af8916fad021475a3f00453"
DATASET = "allenai/ai2_arc"
ROOT = Path("/home/qq/.local/share/hepta-research/released-reader-opus-mem-assoc2-cd3d-20261129-v1/data_preparation_v1")
KEY = "released-reader-opus-mem-assoc2-arc-data-v1-20261129-cd3d"
PYTHON = "/usr/bin/python3.14"
PYTHON_BYTES = 7477160
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
SUBSETS = ("ARC-Easy", "ARC-Challenge")
SPLITS = ("validation", "test")
MIB = 1024 * 1024
META_CAP = 256 * 1024
FILE_CAP = 2 * MIB
TRANSFER_CAP = 2 * META_CAP + 4 * FILE_CAP
WORKER_WALL = 110.0
OUTER_WALL = 120.0
REAP_WALL = 3.0
SOCKET_TIMEOUT = 12.0

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()

def compact(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        raise
    sync_dir(path.parent)
    return {"bytes": len(data), "sha256": hash_bytes(data)}

def read_regular(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "ORDINARY_SINGLE_LINK_FILE_REQUIRED")
        require(a.st_size <= maximum, "FILE_BOUND_EXCEEDED")
        data = f.read(maximum + 1)
        b = os.fstat(f.fileno())
    require(len(data) == a.st_size and (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns) ==
            (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns), "FILE_CHANGED_DURING_READ")
    return data

def python_identity():
    path = Path(sys.executable).resolve(strict=True)
    require(str(path) == PYTHON, "PYTHON_PATH_MISMATCH")
    a = path.stat()
    require(not a.st_mode & (stat.S_ISUID | stat.S_ISGID), "PRIVILEGED_PYTHON_REJECTED")
    try:
        os.getxattr(path, "security.capability")
    except OSError as exc:
        require(exc.errno == errno.ENODATA, "PYTHON_CAPABILITY_UNVERIFIED")
    else:
        raise ValueError("PYTHON_CAPABILITY_REJECTED")
    data = read_regular(path, PYTHON_BYTES)
    require(len(data) == PYTHON_BYTES and hash_bytes(data) == PYTHON_SHA, "PYTHON_IDENTITY_MISMATCH")
    return {"path": str(path), "bytes": len(data), "sha256": hash_bytes(data), "version": sys.version}

def set_limit(which, soft, hard):
    prior = resource.getrlimit(which)[1]
    require(prior == resource.RLIM_INFINITY or prior >= hard, "INHERITED_HARD_LIMIT_TOO_SMALL")
    resource.setrlimit(which, (soft, hard))

def source_identity(expected):
    source_path = Path(__file__).resolve(strict=True)
    data = read_regular(source_path, 64 * 1024)
    require(len(expected) == 64 and hash_bytes(data) == expected, "SOURCE_SHA_MISMATCH")
    return {"path": str(source_path), "bytes": len(data), "sha256": expected}

def safe_url(url):
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))

def allowed_url(url):
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    require(parts.scheme == "https" and not parts.username and not parts.password and
            parts.port in (None, 443) and not parts.fragment, "HTTPS_OFFICIAL_URL_REQUIRED")
    require(host == "huggingface.co" or host.endswith(".huggingface.co") or
            host == "hf.co" or host.endswith(".hf.co"), "OFFICIAL_REDIRECT_HOST_REQUIRED")

class FixedRedirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 4
    max_repeats = 1
    def __init__(self):
        super().__init__()
        self.chain = []
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed_url(newurl)
        require(len(self.chain) < 4, "REDIRECT_BOUND_EXCEEDED")
        self.chain.append({"code": code, "url": safe_url(newurl), "url_sha256": hash_bytes(newurl.encode())})
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def unique_pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "DUPLICATE_METADATA_KEY")
        result[key] = value
    return result

class Downloader:
    def __init__(self, root):
        self.root = root
        self.started = time.monotonic()
        self.requests = 0
        self.transfer_bytes = 0
        self.receipts = []
    def get(self, url, path, cap, expected_bytes=None, expected_sha=None):
        require(self.requests < 6, "HTTP_REQUEST_BUDGET")
        allowed_url(url)
        self.requests += 1
        index = self.requests
        request_name = "request_%02d" % index
        write_new(self.root / "network" / (request_name + "_INTENT.json"), compact({
            "schema": "official-hf-full-content-request-v1", "index": index,
            "method": "GET", "url": url, "attempt": 1, "retry": False,
            "cap_bytes": cap, "expected_bytes": expected_bytes, "expected_sha256": expected_sha,
            "range_request": False, "authorization_header": False}))
        redirects = FixedRedirects()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), redirects)
        req = urllib.request.Request(url, headers={"Accept-Encoding": "identity",
                "User-Agent": "Hepta-WSP-Official-Content-Preparation/1"})
        t0 = time.monotonic()
        partial = path.with_name(path.name + ".PARTIAL")
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        digest = hashlib.sha256()
        count = 0
        headers = {}
        try:
            with os.fdopen(fd, "wb") as f, opener.open(req, timeout=SOCKET_TIMEOUT) as response:
                require(response.status == 200, "FULL_HTTP_200_REQUIRED")
                allowed_url(response.url)
                require(response.headers.get("Content-Encoding", "identity") == "identity",
                        "ENCODED_CONTENT_REJECTED")
                length = response.headers.get("Content-Length")
                if length is not None:
                    require(length.isdecimal() and int(length) <= cap, "HTTP_LENGTH_BOUND")
                    if expected_bytes is not None:
                        require(int(length) == expected_bytes, "HTTP_LENGTH_MISMATCH")
                headers = {name: response.headers.get(name) for name in
                           ("Content-Length", "Content-Type", "ETag", "X-Repo-Commit")}
                while True:
                    require(time.monotonic() - self.started < WORKER_WALL, "WORKER_WALL_EXCEEDED")
                    chunk = response.read(min(65536, cap - count + 1))
                    if not chunk:
                        break
                    count += len(chunk)
                    self.transfer_bytes += len(chunk)
                    require(count <= cap and self.transfer_bytes <= TRANSFER_CAP, "TRANSFER_BYTE_BUDGET")
                    digest.update(chunk)
                    f.write(chunk)
                f.flush()
                os.fsync(f.fileno())
                if length is not None:
                    require(count == int(length), "TRUNCATED_HTTP_CONTENT")
            actual_sha = digest.hexdigest()
            require(expected_bytes is None or count == expected_bytes, "CONTENT_SIZE_MISMATCH")
            require(expected_sha is None or actual_sha == expected_sha, "LFS_SHA256_MISMATCH")
            data = read_regular(partial, cap)
            require(len(data) == count and hash_bytes(data) == actual_sha, "READBACK_MISMATCH")
            os.link(partial, path, follow_symlinks=False)
            os.unlink(partial)
            sync_dir(path.parent)
            receipt = {"schema": "official-hf-full-content-response-v1", "index": index,
                       "status": "PASS", "method": "GET", "url": url, "redirects": redirects.chain,
                       "response_headers": headers, "bytes": count, "sha256": actual_sha,
                       "path": str(path.relative_to(self.root)), "wall_seconds": time.monotonic() - t0,
                       "retry_count": 0, "full_readback_verified": True}
            write_new(self.root / "network" / (request_name + "_RESULT.json"), compact(receipt))
            self.receipts.append(receipt)
            return data, receipt
        except BaseException as exc:
            reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            receipt = {"schema": "official-hf-full-content-response-v1", "index": index,
                       "status": "FAIL", "reason": reason, "http_status": getattr(exc, "code", None),
                       "bytes_received": count, "partial_retained": partial.exists(),
                       "redirects": redirects.chain, "wall_seconds": time.monotonic() - t0,
                       "retry_count": 0}
            write_new(self.root / "network" / (request_name + "_RESULT.json"), compact(receipt))
            self.receipts.append(receipt)
            raise

def alarm_failure(signum, frame):
    raise TimeoutError("WORKER_ALARM")

def worker(args):
    t0 = time.monotonic()
    source = source_identity(args.source_sha256)
    python = python_identity()
    require(Path(args.out) == ROOT and ROOT.is_dir(), "FIXED_OUTPUT_ROOT_REQUIRED")
    signal.signal(signal.SIGALRM, alarm_failure)
    signal.setitimer(signal.ITIMER_REAL, WORKER_WALL)
    downloader = Downloader(ROOT)
    inputs = []
    result = {"schema": "released-reader-arc-data-preparation-v1", "task_key": KEY,
              "dataset": DATASET, "revision": REVISION, "source": source, "python": python,
              "parquet_decodes": 0, "model_imports": 0, "model_forward_calls": 0,
              "question_or_label_inspection": False, "inference_authorized": False}
    try:
        for subset in SUBSETS:
            raw, record = downloader.get(
                "https://huggingface.co/api/datasets/" + DATASET + "/tree/" + REVISION + "/" + subset,
                ROOT / "metadata" / (subset + ".json"), META_CAP)
            listing = json.loads(raw, object_pairs_hook=unique_pairs)
            require(isinstance(listing, list), "TREE_LIST_REQUIRED")
            for split in SPLITS:
                relative = subset + "/" + split + "-00000-of-00001.parquet"
                selected = [x for x in listing if isinstance(x, dict) and x.get("path") == relative]
                require(len(selected) == 1, "EXACT_DATASET_PATH_REQUIRED")
                item = selected[0]
                lfs = item.get("lfs")
                require(item.get("type") == "file" and isinstance(lfs, dict), "LFS_FILE_METADATA_REQUIRED")
                size, oid = lfs.get("size"), lfs.get("oid")
                require(type(size) is int and 0 < size <= FILE_CAP and item.get("size") == size,
                        "LFS_SIZE_BOUND")
                require(isinstance(oid, str) and len(oid) == 64 and
                        all(c in "0123456789abcdef" for c in oid), "LFS_SHA256_REQUIRED")
                inputs.append({"path": relative, "bytes": size, "sha256": oid,
                               "git_blob_oid": item.get("oid"),
                               "metadata_sha256": record["sha256"]})
        require(len(inputs) == 4 and len({x["path"] for x in inputs}) == 4, "FOUR_FIXED_FILES_REQUIRED")
        write_new(ROOT / "metadata" / "FIXED_INPUT_PINS.json", compact({
            "dataset": DATASET, "revision": REVISION, "files": inputs,
            "frozen_before_payload_download": True, "parquet_decodes": 0}))
        snapshot = ROOT / "HF_HOME" / "hub" / "datasets--allenai--ai2_arc" / "snapshots" / REVISION
        snapshot.mkdir(parents=True, mode=0o700)
        for subset in SUBSETS:
            (snapshot / subset).mkdir(mode=0o700)
        for item in inputs:
            downloader.get("https://huggingface.co/datasets/" + DATASET + "/resolve/" +
                           REVISION + "/" + item["path"], snapshot / item["path"],
                           FILE_CAP, item["bytes"], item["sha256"])
        result.update(status="PASS", passed=True, files=inputs, hf_home=str(ROOT / "HF_HOME"),
                      complete_snapshot_directories=1, source_data_revision_is_author_historical_pin=False)
        return_code = 0
    except BaseException as exc:
        result.update(status="FAIL", passed=False, reason=str(exc) if isinstance(exc, ValueError)
                      else type(exc).__name__, files=inputs)
        return_code = 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result.update(top_level_http_attempts=downloader.requests, transfer_bytes=downloader.transfer_bytes,
                      request_results=downloader.receipts, retry_count=0,
                      elapsed_wall_seconds_before_result=time.monotonic() - t0,
                      cpu_self_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime +
                                       resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                      max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write_new(ROOT / "RESULT.json", compact(result))
    print(json.dumps({"status": result["status"], "top_level_http_attempts": downloader.requests,
                      "transfer_bytes": downloader.transfer_bytes, "parquet_decodes": 0}))
    return return_code

def child_limits(parent_pid):
    if os.getppid() != parent_pid:
        os._exit(125)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent_pid:
        os._exit(125)
    set_limit(resource.RLIMIT_AS, 128 * MIB, 128 * MIB)
    set_limit(resource.RLIMIT_CPU, 10, 10)
    set_limit(resource.RLIMIT_FSIZE, 4 * MIB, 4 * MIB)
    set_limit(resource.RLIMIT_NOFILE, 64, 64)

def supervise(args):
    began = time.monotonic()
    source = source_identity(args.source_sha256)
    python = python_identity()
    require(Path(args.out) == ROOT, "FIXED_OUTPUT_ROOT_REQUIRED")
    require(ROOT.parent.is_dir(), "PREPARED_PARENT_DIRECTORY_REQUIRED")
    set_limit(resource.RLIMIT_AS, 256 * MIB, 256 * MIB)
    set_limit(resource.RLIMIT_CPU, 15, 15)
    set_limit(resource.RLIMIT_FSIZE, 16 * MIB, 16 * MIB)
    set_limit(resource.RLIMIT_NOFILE, 128, 128)
    ROOT.mkdir(mode=0o700)
    sync_dir(ROOT.parent)
    for name in ("network", "metadata"):
        (ROOT / name).mkdir(mode=0o700)
    write_new(ROOT / "CONTROL_INTENT.json", compact({
        "schema": "released-reader-arc-data-preparation-intent-v1", "task_key": KEY,
        "source": source, "python": python, "worker_dispatches_max": 1,
        "top_level_http_attempts_max": 6, "worker_wall_seconds": WORKER_WALL,
        "complete_child_wall_seconds_max": OUTER_WALL, "reap_seconds_max": REAP_WALL,
        "parquet_decodes": 0, "model_forward_calls": 0, "retry_count": 0}))
    argv = [str(Path(sys.executable).resolve()), "-I", "-B", source["path"], "fetch",
            "--out", str(ROOT), "--source-sha256", source["sha256"]]
    write_new(ROOT / "LAUNCH_INTENT.json", compact({"argv": argv, "task_key": KEY, "attempt": 1}))
    start = time.monotonic()
    proc = None
    status = None
    usage = None
    terminated = False
    reaped = False
    error = None
    try:
        with open(ROOT / "WORKER.stdout", "xb") as out, open(ROOT / "WORKER.stderr", "xb") as err:
            require(time.monotonic() - began < OUTER_WALL, "OUTER_WALL_BEFORE_DISPATCH")
            parent_pid = os.getpid()
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                start_new_session=True, preexec_fn=lambda: child_limits(parent_pid))
            while True:
                pid, status_now, usage_now = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    status, usage, reaped = status_now, usage_now, True
                    break
                if time.monotonic() - began >= OUTER_WALL:
                    terminated = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    deadline = time.monotonic() + REAP_WALL
                    while time.monotonic() < deadline:
                        pid, status_now, usage_now = os.wait4(proc.pid, os.WNOHANG)
                        if pid:
                            status, usage, reaped = status_now, usage_now, True
                            break
                        time.sleep(0.01)
                    break
                time.sleep(0.01)
            if reaped:
                proc.returncode = os.waitstatus_to_exitcode(status)
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    except BaseException as exc:
        error = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        if proc is not None and not reaped:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
                terminated = True
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + REAP_WALL
            while time.monotonic() < deadline:
                pid, status_now, usage_now = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    status, usage, reaped = status_now, usage_now, True
                    proc.returncode = os.waitstatus_to_exitcode(status)
                    break
                time.sleep(0.01)
    wall = time.monotonic() - began
    cpu = None if usage is None else usage.ru_utime + usage.ru_stime
    result_data = read_regular(ROOT / "RESULT.json", 256 * 1024) if (ROOT / "RESULT.json").exists() else None
    result = json.loads(result_data) if result_data is not None else None
    passed = (error is None and reaped and proc.returncode == 0 and not terminated and
              wall <= OUTER_WALL and cpu <= 10 and usage.ru_maxrss <= 128 * 1024 and
              isinstance(result, dict) and result.get("status") == "PASS" and result.get("passed") is True)
    process = {"schema": "released-reader-arc-data-preparation-process-v1", "task_key": KEY,
               "status": "PASS" if passed else ("UNKNOWN" if proc is not None and not reaped else "FAIL"),
               "passed": passed, "argv": argv, "worker_launched": proc is not None,
               "reaped": reaped, "returncode": proc.returncode if reaped else None,
               "terminated": terminated, "error": error, "complete_child_and_setup_wall_seconds": wall,
               "child_cpu_seconds": cpu, "child_peak_rss_kib": usage.ru_maxrss if usage is not None else None,
               "result_sha256": hash_bytes(result_data) if result_data is not None else None,
               "source": source, "python": python, "retry_count": 0,
               "supervisor_terminal_wall_excludes_process_receipt_publication": True}
    for name in ("WORKER.stdout", "WORKER.stderr"):
        data = read_regular(ROOT / name, 4 * MIB)
        process[name] = {"bytes": len(data), "sha256": hash_bytes(data)}
    write_new(ROOT / "PROCESS.json", compact(process))
    print(json.dumps({"status": process["status"], "reaped": reaped,
                      "result": str(ROOT / "RESULT.json"), "process": str(ROOT / "PROCESS.json")}))
    return 0 if passed else 1

def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=("supervise", "fetch"))
    parser.add_argument("--out", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    return supervise(args) if args.mode == "supervise" else worker(args)

if __name__ == "__main__":
    raise SystemExit(main())
