#!/usr/bin/env python3
"""Continue one verified partial with bounded HTTP ranges, without model execution."""
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import traceback
import urllib.request

TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-cloud-v2-20261214-v1/muni-checkpoint-root-20261214-v1")
PART = TASK / "cache/muni_poe.pth.restore_20261217_v1.partial"
WEIGHT = TASK / "cache/muni_poe.pth"
OUT = TASK / "restoration_20261217_v6"
ORIGINAL_FAILURE = TASK / "restoration_20261217_v5/restoration.json"
FAILURE_BYTES = 33073
FAILURE_SHA = "d67da8fa6bd81def5f45bac69c241a1197c1b3ac7a642a24e8315ba28ed607c9"
PREFIX_BYTES = 1021601959
PREFIX_SHA = "a6fef2689e9c6e853462d54433c661b5f34d8bc779033558babf5acdd9365076"
SIZE = 1315848919
SHA = "067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
ETAG = '"748aa96b2173625f1bd02a301f089a2877162e3356f41ae7874f56733be86512"'
URL = "https://huggingface.co/32V/MUNI/resolve/052aabbb6f07673a671edae187280a4196fb5917/muni_poe.pth"
CHUNK_BYTES = 2 * 1024**2
MAX_RESUMPTIONS = 8
MAX_REQUESTS = (SIZE - PREFIX_BYTES + CHUNK_BYTES - 1) // CHUNK_BYTES + MAX_RESUMPTIONS
SOURCE_SECONDS = 3600
SEGMENT_SECONDS = 600
READ_BYTES = 64 * 1024
SOCKET_SECONDS = 90


class TransferDeadline(RuntimeError):
    """Declared total/range deadline, never eligible for reconnection."""


class ShortRange(ConnectionError):
    """A validated range ended before its declared byte count."""


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024**2):
            h.update(block)
    return h.hexdigest()


def timeout(_signum, _frame):
    raise TransferDeadline("Frozen source or individual range deadline")


def main():
    started = time.perf_counter()
    OUT.mkdir(exist_ok=False)
    report = {
        "schema": "muni-explicit-range-recovery-v6", "complete": False,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_sha256": file_hash(Path(__file__)), "original_failure_sha256": FAILURE_SHA,
        "original_failure_bytes": FAILURE_BYTES,
        "expected_bytes": SIZE, "expected_sha256": SHA, "prefix_bytes": PREFIX_BYTES,
        "prefix_sha256": PREFIX_SHA, "canonical_url": URL, "range_bytes_cap": CHUNK_BYTES,
        "source_seconds_cap": SOURCE_SECONDS, "segment_seconds_cap": SEGMENT_SECONDS,
        "automatic_retries": MAX_RESUMPTIONS, "automatic_resumptions_used": 0,
        "retry_scope": "Transport reset, socket timeout or early EOF only; resume fsynced exact offset",
        "read_bytes_cap": READ_BYTES, "socket_timeout_seconds": SOCKET_SECONDS,
        "max_http_requests": MAX_REQUESTS, "requests": [], "new_download_bytes": 0,
        "model_loaded": False, "inventory_reexecuted": False, "neural_forward_calls": 0,
        "training_steps": 0, "cloud_input_split": False, "resource_limits_modified": False,
        "file_size_rlimit": list(resource.getrlimit(resource.RLIMIT_FSIZE)), "failures": [],
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(SOURCE_SECONDS)
    count, h, handle = PREFIX_BYTES, hashlib.sha256(), None
    try:
        with ORIGINAL_FAILURE.open("rb") as stream:
            failure_raw = stream.read(FAILURE_BYTES + 1)
        if (len(failure_raw) != FAILURE_BYTES
                or hashlib.sha256(failure_raw).hexdigest() != FAILURE_SHA):
            raise AssertionError("Original authoritative failed-transfer receipt identity")
        old = json.loads(failure_raw)
        if (old["schema"] != "muni-explicit-range-recovery-v5"
                or old["complete"] is not False or old["current_prefix_bytes"] != PREFIX_BYTES
                or old["current_prefix_sha256"] != PREFIX_SHA
                or old["expected_bytes"] != SIZE or old["expected_sha256"] != SHA):
            raise AssertionError("Original transfer outcome differs")
        if WEIGHT.exists() or WEIGHT.is_symlink():
            raise FileExistsError("Final asset appeared; reconcile without replacement")
        limit = resource.getrlimit(resource.RLIMIT_FSIZE)[0]
        if limit != resource.RLIM_INFINITY and limit < SIZE:
            raise RuntimeError("Current file-size limit cannot admit the unchanged asset")
        info = os.statvfs(PART.parent)
        report["available_bytes_before"] = info.f_bavail * info.f_frsize
        if report["available_bytes_before"] < SIZE - PREFIX_BYTES + 1024**3:
            raise RuntimeError("Insufficient current space for remaining bytes and reserve")
        fd = os.open(PART, os.O_RDWR | os.O_NOFOLLOW)
        handle = os.fdopen(fd, "r+b")
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        original_stat = os.fstat(handle.fileno())
        if not stat.S_ISREG(original_stat.st_mode) or original_stat.st_nlink != 1 or original_stat.st_size != PREFIX_BYTES:
            raise AssertionError("Prefix regular-file identity or size changed")
        while block := handle.read(1024**2):
            h.update(block)
        if h.hexdigest() != PREFIX_SHA:
            raise AssertionError("Independently rehashed prefix differs")
        report["prefix_rehash_verified"] = True
        report["current_prefix_bytes"] = count
        report["current_prefix_sha256"] = h.hexdigest()
        print(json.dumps({"phase": "prefix_verified", "bytes": count,
                          "sha256": h.hexdigest()}), flush=True)
        while count < SIZE:
            if len(report["requests"]) >= MAX_REQUESTS:
                raise RuntimeError("Frozen total request limit")
            remaining_seconds = SOURCE_SECONDS - (time.perf_counter() - started)
            if remaining_seconds <= 0:
                raise TransferDeadline("Frozen total transfer deadline")
            signal.setitimer(signal.ITIMER_REAL, min(SEGMENT_SECONDS, remaining_seconds))
            begin, end = count, min(SIZE, count + CHUNK_BYTES) - 1
            request = urllib.request.Request(URL, headers={
                "Range": f"bytes={begin}-{end}", "If-Range": ETAG,
                "Accept-Encoding": "identity",
            })
            row = {"begin": begin, "end": end, "received_bytes": 0, "written_bytes": 0,
                   "complete": False, "attempts": 1}
            report["requests"].append(row)
            tick = time.perf_counter()
            try:
                row["phase"] = "open_response"
                with urllib.request.urlopen(request, timeout=SOCKET_SECONDS) as response:
                    row["status"] = response.status
                    row["headers"] = {k: response.headers.get(k) for k in
                                      ("Content-Length", "Content-Range", "ETag",
                                       "Content-Encoding", "Transfer-Encoding")}
                    wanted = end - begin + 1
                    if response.status != 206 or response.headers.get("Content-Range") != f"bytes {begin}-{end}/{SIZE}":
                        raise AssertionError("Exact HTTP 206 range identity required")
                    if response.headers.get("Content-Length") != str(wanted) or response.headers.get("ETag") != ETAG:
                        raise AssertionError("Pinned ETag or range length differs")
                    if (response.headers.get("Content-Encoding", "identity") != "identity"
                            or response.headers.get("Transfer-Encoding") is not None):
                        raise AssertionError("Unencoded, non-chunked byte range required")
                    received = 0
                    row["phase"] = "read_response"
                    while block := response.read1(min(READ_BYTES, wanted - received + 1)):
                        received += len(block)
                        row["received_bytes"] = received
                        if received > wanted:
                            raise AssertionError("Range response exceeds declared segment")
                        row["phase"] = "write_partial"
                        if handle.write(block) != len(block):
                            raise OSError("Partial file write did not accept the full block")
                        h.update(block)
                        count += len(block)
                        row["written_bytes"] += len(block)
                        report["new_download_bytes"] = count - PREFIX_BYTES
                        report["current_prefix_bytes"] = count
                        report["current_prefix_sha256"] = h.hexdigest()
                        row["phase"] = "read_response"
                    if received != wanted:
                        raise ShortRange("Validated range ended before its declared length")
            except (ConnectionResetError, TimeoutError, ShortRange):
                if row["phase"] not in ("open_response", "read_response"):
                    raise
                row["interruption"] = traceback.format_exc()
                row["elapsed_seconds"] = time.perf_counter() - tick
                handle.flush()
                os.fsync(handle.fileno())
                observed = os.fstat(handle.fileno())
                named = PART.lstat()
                if (observed.st_size != count
                        or (named.st_dev, named.st_ino) !=
                        (original_stat.st_dev, original_stat.st_ino)):
                    raise AssertionError("Partial identity changed before bounded continuation")
                row["resulting_prefix_bytes"] = count
                row["resulting_prefix_sha256"] = h.hexdigest()
                if report["automatic_resumptions_used"] >= MAX_RESUMPTIONS:
                    raise
                report["automatic_resumptions_used"] += 1
                row["resumption_index"] = report["automatic_resumptions_used"]
                print(json.dumps({"phase": "range_interrupted_retained", **row}), flush=True)
                continue
            handle.flush()
            os.fsync(handle.fileno())
            row.update(complete=True, elapsed_seconds=time.perf_counter()-tick,
                       resulting_prefix_bytes=count, resulting_prefix_sha256=h.hexdigest())
            print(json.dumps({"phase": "range_complete", **row}), flush=True)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, SOURCE_SECONDS-(time.perf_counter()-started)))
        if count != SIZE or h.hexdigest() != SHA:
            raise AssertionError("Final complete asset SHA256 differs")
        current = PART.lstat()
        if (current.st_dev, current.st_ino) != (original_stat.st_dev, original_stat.st_ino):
            raise AssertionError("Named partial was replaced during transfer")
        handle.flush()
        os.fsync(handle.fileno())
        os.link(PART, WEIGHT, follow_symlinks=False)
        PART.unlink()
        directory_fd = os.open(WEIGHT.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        report["asset"] = {"path": str(WEIGHT), "bytes": SIZE, "sha256": SHA}
        report["complete"] = True
    except Exception:
        report["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        if handle is not None:
            try:
                handle.close()
            except Exception:
                report["complete"] = False
                report["failures"].append(traceback.format_exc())
    report["elapsed_seconds"] = time.perf_counter() - started
    report["process_cpu_seconds"] = time.process_time()
    report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    report["file_size_rlimit_after"] = list(resource.getrlimit(resource.RLIMIT_FSIZE))
    if report["elapsed_seconds"] > SOURCE_SECONDS or report["file_size_rlimit_after"] != report["file_size_rlimit"]:
        report["complete"] = False
        report["failures"].append("Frozen total deadline or unchanged-limit contract failed")
    (OUT / "restoration.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, allow_nan=False), flush=True)
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    raise SystemExit(main())

