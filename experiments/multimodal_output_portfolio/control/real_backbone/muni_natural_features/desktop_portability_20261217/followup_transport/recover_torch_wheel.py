"""Resume one observed raw Torch wheel prefix into a new file; no venv/pip/science."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback
import types
from email.parser import BytesParser
from email.policy import default
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener
import zipfile

START = time.monotonic()
DEADLINE = START + 1800
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
FAILURE_SHA = "3079f23761b67bae0fc37cd74d19b62b6a8cab824686e93c3133135a1b6299b8"
PREFIX_BYTES = 67880960
PREFIX_SHA = "70faaf543f0e33da8107eb4242fd179e4faf0f7be2bd8f5ee167ca1542485133"
FINAL_SHA = "5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f"
NAME = "torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
URL = "https://download-r2.pytorch.org/whl/cpu/torch-2.14.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl"
MIB = 1024 ** 2
MAX_BYTES = 256 * MIB
RANGE_BYTES = 2 * MIB


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def https(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Public HTTPS without userinfo only")


def open_range(start, end, row):
    opener = build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler())
    url = URL
    for hop in range(6):
        https(url)
        remaining = DEADLINE - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Transport deadline before request")
        request = Request(url, headers={"Range": "bytes=%d-%d" % (start, end),
                                       "Accept-Encoding": "identity", "User-Agent": "Hepta-fixed-wheel/1"})
        row["http_requests_attempted"] = hop + 1
        try:
            return opener.open(request, timeout=min(30.0, remaining))
        except HTTPError as exc:
            if exc.code not in (301, 302, 303, 307, 308) or hop == 5:
                raise
            location = exc.headers.get("Location")
            exc.close()
            if not location:
                raise ValueError("Missing redirect location")
            url = urljoin(url, location)
            row["redirects"] = hop + 1
    raise RuntimeError("Redirect count")


def transient(exc):
    if isinstance(exc, HTTPError):
        return exc.code in (500, 502, 503, 504)
    if isinstance(exc, URLError):
        return isinstance(exc.reason, (TimeoutError, ConnectionError))
    return isinstance(exc, (TimeoutError, ConnectionError, IncompleteRead))


def main():
    raw = (Path(__file__).resolve().parent / "preparation_runtime.py").read_bytes()
    if len(raw) > 32768 or hashlib.sha256(raw).hexdigest() != COMMON_SHA:
        raise ValueError("Frozen preparation runtime")
    R = types.ModuleType("preparation_runtime")
    exec(compile(raw, "preparation_runtime.py", "exec"), R.__dict__)
    own = R.read(__file__)
    R.directory(R.ROOT)
    folder = R.ROOT / "torch_wheel_recovery_v1"
    folder.mkdir(mode=0o700)
    partial = folder / (NAME + ".partial")
    final = folder / NAME
    prefix = R.ROOT / "dependencies_plan/tmp/pip-unpack-7y59y0wq" / NAME
    report = {"schema": "muni-desktop-fixed-torch-wheel-resume-v1", "complete": False,
              "source": R.identity(own), "runtime": R.identity(raw), "attempts": [],
              "original_job_id": "1a28643a517-774e-35d2", "original_prefix_unchanged": False,
              "venv_creations": 0, "pip_invocations": 0, "model_forwards": 0,
              "expected_complete_sha256": FINAL_SHA, "whole_seconds": 1800,
              "max_logical_range_attempts": 132, "max_transport_resumptions": 3, "errors": []}
    count = 0
    digest = hashlib.sha256()
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.platform != "linux":
            raise RuntimeError("Linux -I, optimize0")
        report["host"] = R.host(512 * MIB)
        soft, _ = resource.getrlimit(resource.RLIMIT_FSIZE)
        if soft != resource.RLIM_INFINITY and soft < MAX_BYTES:
            raise RuntimeError("Normal file-size limit cannot admit this intact wheel")
        failure_raw = R.read(R.ROOT / "dependencies_plan/receipt.json", FAILURE_SHA)
        failure = json.loads(failure_raw)
        if len(failure_raw) != 3479 or failure["complete"] is not False:
            raise ValueError("Exact terminal failed preparation receipt")
        if not all(row.get("group_absent") for row in failure["commands"]):
            raise ValueError("Original command groups not known absent")
        free = os.statvfs(R.ROOT)
        if free.f_bavail * free.f_frsize < MAX_BYTES + 3 * MIB:
            raise RuntimeError("Insufficient actual free space for independent recovery output")
        info = prefix.lstat()
        signature = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        if not stat.S_ISREG(info.st_mode) or info.st_size != PREFIX_BYTES or prefix.resolve() != prefix:
            raise ValueError("Observed ordinary raw prefix")
        report["original_failure"] = R.identity(failure_raw)
        with prefix.open("rb") as source, partial.open("xb", buffering=0) as output:
            while True:
                if time.monotonic() >= DEADLINE:
                    raise TimeoutError("Prefix copy deadline")
                block = source.read(MIB)
                if not block:
                    break
                written = output.write(block)
                if written:
                    digest.update(block[:written])
                    count += written
                if written != len(block) or count > PREFIX_BYTES:
                    raise OSError("Prefix copy bound or short write")
            if count != PREFIX_BYTES or digest.hexdigest() != PREFIX_SHA:
                raise ValueError("Original raw prefix SHA256")
            report["original_prefix"] = {"path": str(prefix), "bytes": count, "sha256": digest.hexdigest()}
            total = None
            first_etag = None
            resumptions = 0
            while total is None or count < total:
                if time.monotonic() >= DEADLINE or len(report["attempts"]) >= 132:
                    raise TimeoutError("Fixed range-attempt or whole-time budget")
                start = count
                end = min(start + RANGE_BYTES - 1, (total or MAX_BYTES) - 1)
                row = {"offset": start, "requested_end": end, "complete": False, "redirects": 0}
                report["attempts"].append(row)
                try:
                    with open_range(start, end, row) as response:
                        if response.status != 206 or response.headers.get("Content-Encoding", "identity") not in ("", "identity"):
                            raise ValueError("Exact unencoded range206 required; no full-response fallback")
                        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                        if not match:
                            raise ValueError("Content-Range identity")
                        first, last, size = map(int, match.groups())
                        if first != start or not start < size <= MAX_BYTES or last != min(end, size - 1):
                            raise ValueError("Response does not match requested range")
                        if total is not None and size != total:
                            raise ValueError("Object total changed")
                        total = size
                        etag = response.headers.get("ETag")
                        if first_etag is None:
                            first_etag = etag
                        elif etag != first_etag:
                            raise ValueError("Object ETag changed")
                        length = response.headers.get("Content-Length")
                        if length is not None and (not length.isdigit() or int(length) != last - first + 1):
                            raise ValueError("Range Content-Length")
                        row.update(status=response.status, actual_end=last, total_bytes=total)
                        while True:
                            if time.monotonic() >= DEADLINE:
                                raise TimeoutError("Range body deadline")
                            block = response.read(min(MIB, last + 2 - count))
                            if not block:
                                break
                            if count + len(block) > last + 1:
                                raise ValueError("Range response body exceeds its declared extent")
                            written = output.write(block)
                            if written:
                                digest.update(block[:written])
                                count += written
                            if written != len(block):
                                raise OSError("Short wheel output write")
                        if count != last + 1:
                            raise ConnectionError("Premature range EOF")
                    row.update(complete=True, retained_bytes=count - start)
                except BaseException as exc:
                    row.update(error_type=type(exc).__name__, error=traceback.format_exc(),
                               retained_bytes=count - start)
                    if not transient(exc) or resumptions >= 3 or time.monotonic() >= DEADLINE:
                        raise
                    resumptions += 1
                    time.sleep(min(1.0, max(0.0, DEADLINE - time.monotonic())))
                report["transport_resumptions"] = resumptions
                print(json.dumps({"range_attempt": len(report["attempts"]),
                                  "complete": row["complete"], "retained_prefix_bytes": count,
                                  "total_bytes": total}), flush=True)
            if digest.hexdigest() != FINAL_SHA or count != total:
                raise ValueError("Complete official wheel SHA256")
            os.fsync(output.fileno())
        os.link(partial, final)
        partial.unlink()
        for checked_path, expected_count, expected_sha in ((prefix, PREFIX_BYTES, PREFIX_SHA),
                                                          (final, count, FINAL_SHA)):
            observed_hash, observed_count = hashlib.sha256(), 0
            with checked_path.open("rb") as handle:
                for block in iter(lambda: handle.read(MIB), b""):
                    if time.monotonic() >= DEADLINE:
                        raise TimeoutError("Post-transfer independent file hash deadline")
                    observed_hash.update(block)
                    observed_count += len(block)
            if observed_count != expected_count or observed_hash.hexdigest() != expected_sha:
                raise ValueError("Final saved/original file identity")
        after = prefix.lstat()
        if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) != signature:
            raise ValueError("Original partial changed")
        if R.read(R.ROOT / "dependencies_plan/receipt.json", FAILURE_SHA) != failure_raw:
            raise ValueError("Original failed receipt changed")
        with zipfile.ZipFile(final) as archive:
            members = [x for x in archive.infolist() if x.filename.endswith(".dist-info/METADATA")]
            if len(members) != 1 or members[0].file_size > 2 * MIB or members[0].flag_bits & 1:
                raise ValueError("One bounded real wheel METADATA")
            metadata_raw = archive.read(members[0])
        metadata = BytesParser(policy=default).parsebytes(metadata_raw)
        if str(metadata["Name"]).lower() != "torch" or str(metadata["Version"]) != "2.14.1+cpu":
            raise ValueError("Actual fixed Torch wheel METADATA")
        R.new_bytes(folder / "torch.METADATA", metadata_raw)
        if R.read(__file__) != own:
            raise ValueError("Recovery source changed")
        report.update(complete=True, original_prefix_unchanged=True,
                      complete_wheel={"path": str(final), "bytes": count, "sha256": FINAL_SHA},
                      wheel_metadata=R.identity(metadata_raw),
                      actual_requires_dist=metadata.get_all("Requires-Dist", []),
                      source_public_url=URL, original_lock_git_blob="289f1d16a94510d97255b08926dca12d01303c1f")
    except BaseException:
        report["errors"].append(traceback.format_exc())
    if partial.exists():
        report["partial_path"] = str(partial)
        report["partial_bytes"] = partial.lstat().st_size
        report["confirmed_written_prefix_bytes"] = count
        report["confirmed_written_prefix_sha256"] = digest.hexdigest()
        report["partial_independently_rehashed"] = False
    report["process_cpu_seconds"] = time.process_time()
    report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    report["elapsed_before_receipt_seconds"] = time.monotonic() - START
    report["complete"] = report["complete"] and time.monotonic() <= DEADLINE
    data = R.json_bytes(report)
    target = folder / "receipt.json"
    R.new_bytes(target, data, cap=512 * 1024)
    print(json.dumps({"complete": report["complete"], "receipt": str(target),
                      "identity": R.identity(data)}), flush=True)
    if time.monotonic() > DEADLINE:
        report.update(complete=False, late_publication=True)
        data = R.json_bytes(report)
        if len(data) > 512 * 1024:
            raise RuntimeError("Failure receipt cap")
        target.write_bytes(data)
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
