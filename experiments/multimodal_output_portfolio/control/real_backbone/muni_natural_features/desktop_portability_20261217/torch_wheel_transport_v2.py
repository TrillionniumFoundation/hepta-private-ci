"""One supervised public-HTTP wheel continuation. No pip, Torch imports, or science."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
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
MIB = 1024 ** 2
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
NAME = "torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
URL = "https://download-r2.pytorch.org/whl/cpu/torch-2.14.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl"
PREFIX_BYTES = 140232704
PREFIX_SHA = "2721ddf3ca010325779111eaa78c625f05b44a654246a8448a75947d559ba7cd"
FINAL_BYTES = 196253677
FINAL_SHA = "5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f"
BLOCK = 64 * 1024
RANGE_BYTES = 2 * MIB
MAX_ATTEMPTS = 30


class Deadline(RuntimeError):
    pass


def check(deadline):
    if time.monotonic() >= deadline:
        raise Deadline("Worker duration expired")


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_nlink, stat.S_IMODE(info.st_mode), info.st_uid)


def ordinary(path, size):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_size != size or info.st_nlink != 1
            or info.st_uid != os.getuid() or path.resolve() != path):
        raise ValueError("Expected stable owned ordinary file: " + str(path))
    return signature(info)


def file_hash(path, size, expected, deadline):
    before = ordinary(path, size)
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as handle:
        if signature(os.fstat(handle.fileno())) != before:
            raise ValueError("File changed before reading")
        while True:
            check(deadline)
            block = handle.read(BLOCK)
            check(deadline)
            if not block:
                break
            count += len(block)
            if count > size:
                raise ValueError("File hash size bound")
            digest.update(block)
        if signature(os.fstat(handle.fileno())) != before:
            raise ValueError("File changed during reading")
    if ordinary(path, size) != before or count != size or digest.hexdigest() != expected:
        raise ValueError("Independent file hash")
    return {"path": str(path), "bytes": count, "sha256": digest.hexdigest()}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_range(start, end, row, deadline):
    opener = build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler())
    url = URL
    for hop in range(6):
        check(deadline)
        p = urlsplit(url)
        if (p.scheme != "https" or not p.hostname or p.username or p.password
                or p.port not in (None, 443)):
            raise ValueError("Public HTTPS without credentials required")
        request = Request(url, headers={"Range": "bytes=%d-%d" % (start, end),
                          "Accept-Encoding": "identity", "User-Agent": "Hepta-fixed-wheel/2"})
        row["http_requests_attempted"] = hop + 1
        try:
            return opener.open(request, timeout=min(30.0, deadline - time.monotonic()))
        except HTTPError as exc:
            if exc.code not in (301, 302, 303, 307, 308) or hop == 5:
                raise
            location = exc.headers.get("Location")
            exc.close()
            if not location:
                raise ValueError("Missing redirect location")
            url = urljoin(url, location)
            row["redirects"] = hop + 1
    raise RuntimeError("Redirect bound")


def transient(exc):
    if isinstance(exc, HTTPError):
        return exc.code in (500, 502, 503, 504)
    if isinstance(exc, URLError):
        return isinstance(exc.reason, (TimeoutError, ConnectionError))
    return isinstance(exc, (TimeoutError, ConnectionError, IncompleteRead))


def main(args):
    import math
    if (not math.isfinite(args.remaining_seconds) or not 0 < args.remaining_seconds <= 1740
            or args.parent_pid <= 1 or os.getppid() != args.parent_pid):
        raise ValueError("Parent identity and bounded remaining duration")
    deadline = START + args.remaining_seconds
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != args.parent_pid:
        raise RuntimeError("Linux parent-death guard")
    raw = (Path(__file__).parent / "preparation_runtime.py").read_bytes()
    if len(raw) > 32768 or hashlib.sha256(raw).hexdigest() != COMMON_SHA:
        raise ValueError("Frozen preparation runtime")
    R = types.ModuleType("preparation_runtime")
    exec(compile(raw, "preparation_runtime.py", "exec"), R.__dict__)
    own = globals().get("__admitted_raw__")
    if not isinstance(own, bytes) or R.read(__file__) != own:
        raise ValueError("Worker must be compiled from parent-admitted bytes")
    folder = R.directory(R.ROOT / "torch_wheel_recovery_v2")
    prefix = R.ROOT / "torch_wheel_recovery_v1" / (NAME + ".partial")
    partial, final = folder / (NAME + ".partial"), folder / NAME
    report = {"schema": "muni-desktop-torch-wheel-worker-v2", "complete": False,
              "source": R.identity(own), "runtime": R.identity(raw), "attempts": [],
              "original_prefix_unchanged": False, "transport_resumptions": 0,
              "parent_pid": args.parent_pid, "pid": os.getpid(), "pgrp": os.getpgrp(),
              "parent_death_signal": "SIGKILL", "remaining_seconds": args.remaining_seconds,
              "venv_creations": 0, "pip_invocations": 0, "model_forwards": 0, "errors": []}
    count, digest = 0, hashlib.sha256()
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.platform != "linux":
            raise RuntimeError("Linux isolated interpreter with optimize zero required")
        report["host"] = R.host(512 * MIB)
        before = ordinary(prefix, PREFIX_BYTES)
        with prefix.open("rb") as source, partial.open("xb", buffering=0) as output:
            if signature(os.fstat(source.fileno())) != before:
                raise ValueError("Prefix changed before copy")
            while count < PREFIX_BYTES:
                check(deadline)
                block = source.read(min(BLOCK, PREFIX_BYTES - count))
                check(deadline)
                if not block:
                    raise ValueError("Short original prefix")
                written = output.write(block)
                digest.update(block[:written])
                count += written
                if written != len(block):
                    raise OSError("Short prefix write")
            if (source.read(1) or digest.hexdigest() != PREFIX_SHA
                    or signature(os.fstat(source.fileno())) != before or ordinary(prefix, PREFIX_BYTES) != before):
                raise ValueError("Original prefix identity")
            report["copied_original_prefix"] = {"bytes": count, "sha256": digest.hexdigest()}
            etag_seen, first_etag = False, None
            while count < FINAL_BYTES:
                check(deadline)
                if len(report["attempts"]) >= MAX_ATTEMPTS:
                    raise RuntimeError("Thirty logical range attempts exhausted")
                start, end = count, min(count + RANGE_BYTES - 1, FINAL_BYTES - 1)
                row = {"offset": start, "requested_end": end, "complete": False, "redirects": 0}
                report["attempts"].append(row)
                try:
                    with open_range(start, end, row, deadline) as response:
                        check(deadline)
                        if (response.status != 206
                                or response.headers.get("Content-Encoding", "identity") not in ("", "identity")):
                            raise ValueError("Exact unencoded HTTP206 required")
                        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                        if not match or tuple(map(int, match.groups())) != (start, end, FINAL_BYTES):
                            raise ValueError("Fixed total and exact requested Content-Range")
                        length = response.headers.get("Content-Length", "")
                        if not length.isdigit() or int(length) != end - start + 1:
                            raise ValueError("Exact range Content-Length required")
                        etag = response.headers.get("ETag")
                        if etag_seen and etag != first_etag:
                            raise ValueError("Object ETag changed")
                        etag_seen, first_etag = True, etag
                        row.update(status=response.status, total_bytes=FINAL_BYTES, actual_end=end)
                        while count <= end:
                            check(deadline)
                            block = response.read(min(BLOCK, end + 1 - count))
                            check(deadline)
                            if not block:
                                raise ConnectionError("Premature range EOF")
                            if count + len(block) > end + 1:
                                raise ValueError("Range body exceeded declared extent")
                            written = output.write(block)
                            digest.update(block[:written])
                            count += written
                            if written != len(block):
                                raise OSError("Short wheel write")
                    row.update(complete=True, retained_bytes=count - start)
                except BaseException as exc:
                    row.update(error_type=type(exc).__name__, error=traceback.format_exc(),
                               retained_bytes=count - start)
                    if (not transient(exc) or report["transport_resumptions"] >= 3
                            or time.monotonic() >= deadline):
                        raise
                    report["transport_resumptions"] += 1
                print(json.dumps({"range_attempt": len(report["attempts"]),
                                  "complete": row["complete"], "retained_prefix_bytes": count,
                                  "total_bytes": FINAL_BYTES}), flush=True)
            if count != FINAL_BYTES or digest.hexdigest() != FINAL_SHA:
                raise ValueError("Complete fixed wheel streaming SHA256")
            check(deadline)
            os.fsync(output.fileno())
            check(deadline)
        os.link(partial, final)
        partial.unlink()
        report["complete_wheel"] = file_hash(final, FINAL_BYTES, FINAL_SHA, deadline)
        report["original_prefix"] = file_hash(prefix, PREFIX_BYTES, PREFIX_SHA, deadline)
        if ordinary(prefix, PREFIX_BYTES) != before:
            raise ValueError("Original prefix metadata changed")
        report["original_prefix_unchanged"] = True
        check(deadline)
        with zipfile.ZipFile(final) as archive:
            members = [x for x in archive.infolist() if x.filename.endswith(".dist-info/METADATA")]
            if (len(members) != 1 or members[0].file_size > 2 * MIB or members[0].flag_bits & 1
                    or members[0].compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise ValueError("One bounded actual wheel METADATA")
            metadata_raw = archive.read(members[0])
        check(deadline)
        metadata = BytesParser(policy=default).parsebytes(metadata_raw)
        if str(metadata["Name"]).lower() != "torch" or str(metadata["Version"]) != "2.14.1+cpu":
            raise ValueError("Actual fixed Torch METADATA")
        R.new_bytes(folder / "torch.METADATA", metadata_raw)
        if R.read(__file__) != own or R.read(Path(__file__).parent / "preparation_runtime.py") != raw:
            raise ValueError("Worker source changed")
        report.update(complete=True, wheel_metadata=R.identity(metadata_raw),
                      actual_requires_dist=metadata.get_all("Requires-Dist", []),
                      source_public_url=URL, original_lock_git_blob="289f1d16a94510d97255b08926dca12d01303c1f")
    except BaseException:
        report["errors"].append(traceback.format_exc())
    if partial.exists():
        report.update(partial_path=str(partial), partial_bytes=partial.lstat().st_size,
                      written_prefix_bytes=count, written_prefix_sha256=digest.hexdigest(),
                      partial_independently_rehashed=False)
    report.update(process_cpu_seconds=time.process_time(),
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                  elapsed_before_receipt_seconds=time.monotonic() - START)
    report["complete"] = report["complete"] and time.monotonic() <= deadline
    target = folder / "worker_receipt.json"
    data = R.json_bytes(report)
    R.new_bytes(target, data, cap=512 * 1024)
    print(json.dumps({"worker_complete": report["complete"], "receipt": str(target),
                      "identity": R.identity(data)}), flush=True)
    if time.monotonic() > deadline:
        report.update(complete=False, late_publication=True)
        data = R.json_bytes(report)
        if len(data) > 512 * 1024:
            raise RuntimeError("Failure worker receipt cap")
        target.write_bytes(data)
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--remaining-seconds", type=float, required=True)
    parser.add_argument("--parent-pid", type=int, required=True)
    raise SystemExit(main(parser.parse_args()))
