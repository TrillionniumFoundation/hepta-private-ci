#!/usr/bin/env python3
"""Restore one missing revision-pinned public asset; never load model tensors."""
import datetime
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

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-cloud-v2-20261214-v1")
TASK = ROOT / "muni-checkpoint-root-20261214-v1"
CACHE = TASK / "cache"
OUT = TASK / "restoration_20261217_v1"
WEIGHT = CACHE / "muni_poe.pth"
PART = CACHE / "muni_poe.pth.restore_20261217_v1.partial"
SIZE = 1315848919
SHA = "067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
URL = "https://huggingface.co/32V/MUNI/resolve/052aabbb6f07673a671edae187280a4196fb5917/muni_poe.pth"
ANCHORS = {
    "PROTOCOL.md": "36918f30b43cf5fa7e3d0f425576a9ffd0b1f0824806451ba7b0c0b10a95912b",
    "actual_v2/checkpoint_receipt.json": "353e374c770391b62c6628a5c6123b3403b14c874fa543f2d9dc4cc51aacc03a",
    "actual_v2/summary.json": "a4077cbeb51224a73163bb983cdb70c8054823f85c0e1bdc367779c82a74cc71",
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def deadline(_signum, _frame):
    raise TimeoutError("Frozen 600-second restoration source deadline")


def main():
    started = time.perf_counter()
    OUT.mkdir(exist_ok=False)
    record = {
        "schema": "muni-missing-checkpoint-restoration-v1",
        "complete": False,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_sha256": digest(Path(__file__)),
        "url": URL,
        "expected_bytes": SIZE,
        "expected_sha256": SHA,
        "destination": str(WEIGHT),
        "partial_path": str(PART),
        "new_download_bytes": 0,
        "inventory_reexecuted": False,
        "model_loaded": False,
        "neural_forward_calls": 0,
        "training_steps": 0,
        "automatic_retries": 0,
        "source_seconds_cap": 600,
        "resource_limits_modified": False,
        "file_size_rlimit": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "failures": [],
    }
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(600)
    try:
        for relative, expected in ANCHORS.items():
            if digest(TASK / relative) != expected:
                raise AssertionError("Original source receipt identity: " + relative)
        original = json.loads((TASK / "actual_v2/summary.json").read_text())
        if not original["complete"] or original["expected_sha256"] != SHA:
            raise AssertionError("Original completed inventory prerequisite")
        if not CACHE.is_dir() or CACHE.is_symlink():
            raise ValueError("Original regular task cache required")
        limit = resource.getrlimit(resource.RLIMIT_FSIZE)[0]
        if limit != resource.RLIM_INFINITY and limit < SIZE:
            raise ValueError("Current file-size contract rejects this fixed asset")
        info = os.statvfs(CACHE)
        record["available_bytes_before"] = info.f_bavail * info.f_frsize
        if WEIGHT.exists() or WEIGHT.is_symlink():
            info = WEIGHT.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size != SIZE or digest(WEIGHT) != SHA:
                raise ValueError("Existing named asset differs; preserve without replacement")
            record["cache_hit"] = True
        else:
            record["cache_hit"] = False
            if any(CACHE.iterdir()):
                raise ValueError("Original cache no longer empty; reconcile before download")
            if record["available_bytes_before"] < SIZE + 1024**3:
                raise RuntimeError("Available filesystem space below asset plus 1-GiB reserve")
            h = hashlib.sha256()
            count = 0
            progress = 256 * 1024**2
            with PART.open("xb") as target:
                os.chmod(PART, 0o600)
                with urllib.request.urlopen(URL, timeout=30) as response:
                    record["http_status"] = response.status
                    record["response_headers"] = {key: response.headers.get(key) for key in
                                                  ("Content-Length", "Content-Type", "ETag", "Last-Modified")}
                    length = response.headers.get("Content-Length")
                    if response.status != 200 or (length is not None and int(length) != SIZE):
                        raise ValueError("Unexpected response status or length")
                    while block := response.read(min(1024 * 1024, SIZE - count + 1)):
                        count += len(block)
                        if count > SIZE:
                            raise ValueError("Oversize response; preserve partial")
                        target.write(block)
                        h.update(block)
                        record["new_download_bytes"] = count
                        record["download_prefix_sha256"] = h.hexdigest()
                        if count >= progress:
                            print(json.dumps({"phase": "download", "bytes": count, "expected": SIZE}), flush=True)
                            progress += 256 * 1024**2
                target.flush()
                os.fsync(target.fileno())
            if count != SIZE or h.hexdigest() != SHA:
                raise ValueError("Whole asset byte or SHA256 mismatch")
            # link is atomic and refuses a concurrently created destination.
            os.link(PART, WEIGHT, follow_symlinks=False)
            PART.unlink()
            directory_fd = os.open(CACHE, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        record["complete"] = True
        record["asset"] = {"path": str(WEIGHT), "bytes": SIZE, "sha256": SHA}
    except Exception:
        record["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
    record["elapsed_seconds"] = time.perf_counter() - started
    record["process_cpu_seconds"] = time.process_time()
    record["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    record["file_size_rlimit_after"] = list(resource.getrlimit(resource.RLIMIT_FSIZE))
    if record["elapsed_seconds"] > 600 or record["file_size_rlimit_after"] != record["file_size_rlimit"]:
        record["complete"] = False
        record["failures"].append("Source deadline or unchanged-resource contract failed")
    result = OUT / "restoration.json"
    result.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(json.dumps(record, allow_nan=False), flush=True)
    return 0 if record["complete"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
