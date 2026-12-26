"""Twenty-four fixed, disjoint ORT ranges; one attempt each, no automatic replay."""
from hashlib import sha256
from pathlib import Path
import json
import os
import ssl
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v3")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "run_v1"
FILENAME = "onnxruntime-1.24.1-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
FULL = {"bytes": 17097531, "sha256": "557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13"}
PREFIX = {"bytes": 4980736, "sha256": "d8a12c6efe22f07437964a2383e9f2ed9d3e548bed24b6ed105911c105824e3c"}
COPIED = ROOT / "wheelhouse_v1" / (FILENAME + ".prefix")
TARGET = ROOT / "wheelhouse_v1" / FILENAME


def need(ok, name):
    if not ok:
        raise RuntimeError(name)


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def read_fixed(path, cap, deadline):
    need(time.monotonic() < deadline and path.resolve(strict=True) == path, "fixed_read_path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "fixed_read_regular_cap")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "fixed_read_open")
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             "fixed_read_complete")
    need(stamp(path.lstat()) == stamp(before) and time.monotonic() < deadline, "fixed_read_after")
    return raw, {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}, stamp(before)


def url_gate(url):
    value = urllib.parse.urlsplit(url)
    need(value.scheme == "https" and value.hostname == "files.pythonhosted.org"
         and value.port in (None, 443) and value.username is None and value.password is None
         and not value.query and not value.fragment
         and value.path.rsplit("/", 1)[-1] == FILENAME, "exact_original_public_file_url")


SEGMENT_BYTES = 524288
SEGMENT_COUNT = 24
SEGMENT_SECONDS = 60


def fixed_segments():
    rows = [{"index": i, "start": start, "end": min(start + SEGMENT_BYTES, FULL["bytes"]) - 1}
            for i, start in enumerate(range(PREFIX["bytes"], FULL["bytes"], SEGMENT_BYTES))]
    need(len(rows) == SEGMENT_COUNT and rows[0]["start"] == PREFIX["bytes"]
         and rows[-1]["end"] + 1 == FULL["bytes"], "fixed_disjoint_range_cover")
    return rows


def main():
    began = time.monotonic()
    need(len(sys.argv) == 3 and sys.argv[1] == str(OUTPUT / "JOB.json"), "one_fixed_job")
    raw, job_pin, _ = read_fixed(Path(sys.argv[1]), 65536, began + 15)
    need(job_pin["sha256"] == sys.argv[2], "exact_job_hash")
    job = json.loads(raw)
    segments = fixed_segments()
    need(job["schema"] == "hepta.minilm.ort-segmented-job.v1"
         and job["full"] == FULL and job["prefix"] == PREFIX
         and job["copied_prefix"] == str(COPIED) and job["output"] == str(TARGET)
         and job["segments"] == segments and job["segment_seconds"] == SEGMENT_SECONDS
         and type(job["deadline"]) in (int, float)
         and began < job["deadline"] <= began + 901, "fixed_job_contract")
    deadline = job["deadline"]
    sources = {}
    total = 0
    need(type(job["sources"]) is dict and len(job["sources"]) == 8, "exact_eight_sources")
    for name, expected in sorted(job["sources"].items()):
        need(name and "/" not in name and "\\" not in name and name not in (".", ".."), "source_name")
        source_raw, actual, meta = read_fixed(SOURCE / name, 1 << 20, deadline)
        total += len(source_raw)
        need(total <= 2 << 20 and actual == expected, "source_complete_pin")
        sources[name] = {"pin": actual, "metadata": meta}
    url_gate(job["url"])
    prefix, prefix_pin, prefix_meta = read_fixed(COPIED, PREFIX["bytes"], deadline)
    need(prefix_pin == PREFIX and prefix_meta == job["copied_prefix_metadata"], "copied_prefix_exact")
    need(TARGET.parent.resolve(strict=True) == TARGET.parent
         and not TARGET.exists() and not TARGET.is_symlink(), "create_only_new_wheel")
    record = {"schema": "hepta.minilm.ort-segmented-response.v1", "complete": False,
        "job_pin": job_pin, "url": job["url"], "segments_expected": segments, "segments": [],
        "started_ns": time.monotonic_ns(), "source_before": sources, "source_after": None,
        "request_attempts": 0, "completed_segments": 0,
        "network_bytes": 0, "network_read_calls": 0,
        "copied_prefix": {"pin": prefix_pin, "metadata": prefix_meta},
        "seed_bytes": 0, "written_bytes": 0, "written_sha256": None,
        "output": str(TARGET), "error": None, "cleanup_errors": [],
        "default_https_verified": False, "redirects_followed": 0, "retries": 0,
        "numeric_forwards": 0, "installation_attempts": 0}
    stream = None
    output_hash = sha256()
    first = None

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, fp, code, message, headers, newurl):
            record["redirect_rejected"] = {"status": code,
                "location_sha256": sha256(newurl.encode()).hexdigest()}
            raise RuntimeError("single_segment_redirect_rejected")

    def check(segment_deadline=None):
        need(time.monotonic() < deadline, "segmented_total_deadline")
        need(segment_deadline is None or time.monotonic() < segment_deadline,
             "fixed_segment_deadline")

    def write(data, row=None, digest=None):
        need(len(data) <= FULL["bytes"] - record["written_bytes"], "exact_output_byte_cap")
        count = stream.write(data)
        need(type(count) is int and 0 <= count <= len(data), "bounded_write_count")
        output_hash.update(data[:count])
        record["written_bytes"] += count
        if row is not None:
            row["written_bytes"] += count
            digest.update(data[:count])
        need(count == len(data), "complete_output_write")

    try:
        check()
        context = ssl.create_default_context()
        need(context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED, "verified_https")
        record["TLS"] = {"openssl": ssl.OPENSSL_VERSION, "cert_store": context.cert_store_stats(),
                         "trust_store_frozen": False}
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                             urllib.request.HTTPSHandler(context=context))
        stream = os.fdopen(os.open(TARGET, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600),
                           "wb", buffering=0)
        write(prefix)
        record["seed_bytes"] = PREFIX["bytes"]
        for segment in segments:
            check()
            need(record["written_bytes"] == segment["start"], "sequential_exact_range_start")
            expected_network = segment["end"] - segment["start"] + 1
            segment_deadline = min(deadline, time.monotonic() + SEGMENT_SECONDS)
            row = {**segment, "range": "bytes=%d-%d" % (segment["start"], segment["end"]),
                "expected_network_bytes": expected_network, "deadline": segment_deadline,
                "request_attempted": False, "response_status": None, "response_headers": None,
                "network_bytes": 0, "network_read_calls": 0, "written_bytes": 0,
                "written_sha256": None, "eof_observed": False, "response_closed": False,
                "error": None, "complete": False, "started_ns": time.monotonic_ns()}
            record["segments"].append(row)
            response = None
            segment_error = None
            digest = sha256()
            try:
                request = urllib.request.Request(job["url"], headers={
                    "Range": row["range"], "Accept-Encoding": "identity",
                    "User-Agent": "hepta-fixed-minilm-ort-segments/1"})
                check(segment_deadline)
                record["request_attempts"] += 1
                row["request_attempted"] = True
                need(record["request_attempts"] <= SEGMENT_COUNT, "fixed_request_ceiling")
                response = opener.open(request, timeout=min(10, segment_deadline - time.monotonic()))
                check(segment_deadline)
                need(response.url == job["url"], "same_original_response_url")
                row["response_status"] = response.status
                headers = {name: response.headers.get_all(name, [])
                    for name in ("Content-Length", "Content-Range", "Content-Encoding", "ETag", "Last-Modified")}
                need(len(json.dumps(headers, sort_keys=True, separators=(",", ":")).encode()) <= 512,
                     "bounded_segment_header_record")
                row["response_headers"] = headers
                need(response.status == 206, "only_exact_partial_response")
                enc = response.headers.get_all("Content-Encoding", [])
                need(enc in ([], ["identity"]), "identity_response_encoding")
                ranges = response.headers.get_all("Content-Range", [])
                need(ranges == ["bytes %d-%d/%d" % (segment["start"], segment["end"], FULL["bytes"])],
                     "exact_segment_content_range")
                lengths = response.headers.get_all("Content-Length", [])
                need(not lengths or (len(lengths) == 1 and lengths[0].isdecimal()
                     and int(lengths[0]) == expected_network), "exact_segment_length_if_declared")
                record["default_https_verified"] = True
                while True:
                    check(segment_deadline)
                    remaining = expected_network - row["network_bytes"]
                    record["network_read_calls"] += 1
                    row["network_read_calls"] += 1
                    need(record["network_read_calls"] <= 512, "network_read_call_cap")
                    chunk = response.read(min(65536, remaining + 1))
                    record["network_bytes"] += len(chunk)
                    row["network_bytes"] += len(chunk)
                    need(row["network_bytes"] <= expected_network, "exact_segment_body_cap")
                    if not chunk:
                        row["eof_observed"] = True
                        break
                    write(chunk, row, digest)
                need(row["network_bytes"] == row["written_bytes"] == expected_network
                     and record["written_bytes"] == segment["end"] + 1, "complete_segment_length")
                check(segment_deadline)
            except BaseException as exc:
                segment_error = exc
                if isinstance(exc, urllib.error.HTTPError):
                    response = exc
                row["error"] = {"type": type(exc).__name__,
                    "rule": str(exc) if type(exc) is RuntimeError else None,
                    "http_status": getattr(exc, "code", None)}
                raise
            finally:
                if response is not None:
                    try:
                        response.close()
                        row["response_closed"] = True
                    except BaseException as exc:
                        record["cleanup_errors"].append({"phase": "segment_response_close",
                            "index": segment["index"], "type": type(exc).__name__})
                        if segment_error is None:
                            segment_error = exc
                            row["error"] = {"type": type(exc).__name__, "rule": "response_close",
                                            "http_status": None}
                row["written_sha256"] = digest.hexdigest()
                row["finished_ns"] = time.monotonic_ns()
                row["complete"] = segment_error is None and row["eof_observed"] and row["response_closed"]
            if segment_error is not None:
                raise segment_error
            need(row["complete"] and not record["cleanup_errors"], "closed_complete_segment")
            record["completed_segments"] += 1
        need(record["request_attempts"] == record["completed_segments"] == SEGMENT_COUNT
             and record["network_bytes"] == FULL["bytes"] - PREFIX["bytes"]
             and record["written_bytes"] == FULL["bytes"]
             and output_hash.hexdigest() == FULL["sha256"], "complete_wheel_length_sha")
        check()
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        first = exc
        record["error"] = {"type": type(exc).__name__,
            "rule": str(exc) if type(exc) is RuntimeError else None,
            "http_status": getattr(exc, "code", None)}
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
                record["cleanup_errors"].append({"phase": "output_close", "type": type(exc).__name__})
            descriptor = None
            try:
                descriptor = os.open(TARGET.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                os.fsync(descriptor)
            except BaseException as exc:
                record["cleanup_errors"].append({"phase": "directory_fsync", "type": type(exc).__name__})
            finally:
                if descriptor is not None:
                    try:
                        os.close(descriptor)
                    except BaseException as exc:
                        record["cleanup_errors"].append({"phase": "directory_close", "type": type(exc).__name__})
        try:
            after = {}
            for name, before in sorted(sources.items()):
                _, pin, meta = read_fixed(SOURCE / name, 1 << 20, deadline)
                after[name] = {"pin": pin, "metadata": meta}
                need(after[name] == before, "source_after_exact")
            record["source_after"] = after
            _, pin, meta = read_fixed(COPIED, PREFIX["bytes"], deadline)
            need(pin == PREFIX and meta == prefix_meta, "copied_prefix_after_exact")
        except BaseException as exc:
            record["cleanup_errors"].append({"phase": "after", "type": type(exc).__name__})
        record["written_sha256"] = output_hash.hexdigest()
        record["finished_ns"] = time.monotonic_ns()
        record["complete"] = first is None and not record["cleanup_errors"]
        sys.stdout.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0 if record["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
