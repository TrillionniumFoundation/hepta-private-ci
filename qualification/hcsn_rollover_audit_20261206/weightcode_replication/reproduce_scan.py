"""Bounded independent replay of the published WeightCode SCAN program.

The upstream algorithm, parameters, program, split and forward pass are unchanged.
This wrapper pins provenance, caps downloads, times stages and saves a receipt.
Linux is required by the upstream resource-limited program launcher.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import urllib.request

COMMIT = "297c24db4b63c09a78d3552ac5f90865eaf95c9a"
SOURCE_TREE_SHA256 = "28cb387e20695adb89f74aae073499dac27c69bff87e7d2d7f8684330664126f"
FORWARD_SHA256 = "ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0"
PROGRAM_SHA256 = "b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320"
MAX_FILE_BYTES = 20 * 1024**2
MAX_DOWNLOAD_BYTES = 100 * 1024**2
MAX_WALL_SECONDS = 900


def source_digest(root):
    digest = hashlib.sha256()
    count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        count += 1
    return digest.hexdigest(), count


class BoundedDownloads:
    """Hash-checked public downloads with per-file and aggregate byte caps."""

    def __init__(self, root):
        self.root = root
        self.records = []
        self.network_bytes = 0

    def __call__(self, url, dest, expected_sha256):
        began = time.perf_counter()
        if not url.startswith(("https://huggingface.co/", "https://raw.githubusercontent.com/")):
            raise ValueError("unexpected public artifact origin")
        dest = Path(dest)
        relative = dest.resolve().relative_to(self.root.resolve()).as_posix()
        cached = dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == expected_sha256
        if cached:
            size = dest.stat().st_size
            if size > MAX_FILE_BYTES:
                raise ValueError("cached artifact exceeds per-file budget")
        else:
            data = bytearray()
            request = urllib.request.Request(url, headers={"User-Agent": "hepta-weightcode-replication"})
            with urllib.request.urlopen(request, timeout=30) as response:
                while block := response.read(1024**2):
                    data.extend(block)
                    self.network_bytes += len(block)
                    if len(data) > MAX_FILE_BYTES or self.network_bytes > MAX_DOWNLOAD_BYTES:
                        raise ValueError("artifact download budget exceeded")
            if hashlib.sha256(data).hexdigest() != expected_sha256:
                raise ValueError("downloaded artifact hash differs from pinned manifest")
            dest.parent.mkdir(parents=True, exist_ok=True)
            partial = dest.with_name(dest.name + ".hepta-part")
            partial.write_bytes(data)
            partial.replace(dest)
            size = len(data)
        self.records.append({"url": url, "path": relative, "bytes": size,
                             "sha256": expected_sha256, "cached": cached,
                             "seconds": time.perf_counter() - began})
        return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    args.source = args.source.resolve()
    args.work_dir = args.work_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if sys.version_info < (3, 12) or sys.platform != "linux":
        raise RuntimeError("upstream example requires Python >=3.12 on Linux")
    # Set thread limits before importing NumPy; the published child launcher receives the same limit.
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "2"
    began = time.perf_counter()
    events = []
    downloads = BoundedDownloads(args.work_dir)
    receipt = {"status": "running", "source_commit": COMMIT,
               "python": sys.version, "platform": platform.platform(), "threads": 2,
               "budget": {"wall_seconds": MAX_WALL_SECONDS, "file_bytes": MAX_FILE_BYTES,
                          "download_bytes": MAX_DOWNLOAD_BYTES, "program_memory_bytes": 2 * 1024**3},
               "paid_api_calls": 0, "language_model_calls": 0,
               "algorithm_modified": False, "evaluation_batch_size": 128}
    log_file = args.output_dir / "reproduction.log"

    def log(message):
        event = {"seconds": time.perf_counter() - began, "message": message}
        events.append(event)
        with log_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")
        print(message, flush=True)

    def timeout_handler(signum, frame):
        raise TimeoutError("bounded replication exceeded 900 seconds")

    log_file.write_text("", encoding="utf-8")
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(MAX_WALL_SECONDS)
    exit_code = 0
    try:
        tree_sha, files = source_digest(args.source)
        if tree_sha != SOURCE_TREE_SHA256:
            raise ValueError("source tree differs from independently reviewed pinned archive")
        receipt.update(source_tree_sha256=tree_sha, source_files=files)
        sys.path.insert(0, str(args.source))
        import numpy as np
        from weightcode.examples import fetch, scan
        from weightcode.sandbox.program import UnisolatedRunner
        receipt["numpy"] = np.__version__
        receipt["hf_revision"] = fetch.HF_REVISION
        fetch.download = downloads
        download_began = time.perf_counter()
        fetch.hf_files([f"weights/instances/{scan.INSTANCE_ID}/", *scan.SESSION_PREFIXES],
                       args.work_dir / "downloads" / "hf")
        fetch.checked_files({path: scan.SCAN_RAW_URL.format(commit=scan.S.SCAN_COMMIT, path=path)
                             for path in scan.S.RAW_SHA256}, scan.S.RAW_SHA256,
                            args.work_dir / "downloads" / "scan")
        receipt["download_prepare_seconds"] = time.perf_counter() - download_began
        hf = args.work_dir / "downloads" / "hf"
        forward = hf / "weights" / "instances" / scan.INSTANCE_ID / "forward.py"
        program = hf / "records" / "sessions" / scan.SESSION_ID / "final" / "centroid_meanrow_floor.py"
        for path, expected in ((forward, FORWARD_SHA256), (program, PROGRAM_SHA256)):
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("reviewed executable artifact identity mismatch")
        receipt["reviewed_executables"] = {"forward_sha256": FORWARD_SHA256,
                                            "program_sha256": PROGRAM_SHA256}
        if args.prepare_only:
            receipt["status"] = "prepared_only"
        else:
            runner = UnisolatedRunner(python=Path(sys.executable), memory_bytes=2 * 1024**3, threads=2)
            replay_began = time.perf_counter()
            summary = scan.run(args.work_dir, runner, batch_size=128, log=log)
            receipt["official_run_seconds"] = time.perf_counter() - replay_began
            receipt["result"] = summary
            receipt["status"] = "passed" if summary["matches_paper"] else "failed"
            exit_code = 0 if summary["matches_paper"] else 1
            (args.output_dir / "official_result.json").write_text(json.dumps(summary, indent=2) + "\n")
    except Exception as error:
        exit_code = 1
        receipt["status"] = "failed"
        receipt["error"] = type(error).__name__ + ": " + str(error)
        log(traceback.format_exc())
    finally:
        signal.alarm(0)
        receipt.update(elapsed_seconds=time.perf_counter() - began, stage_events=events,
                       download_records=downloads.records, network_bytes=downloads.network_bytes,
                       parent_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        (args.output_dir / "replication_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
