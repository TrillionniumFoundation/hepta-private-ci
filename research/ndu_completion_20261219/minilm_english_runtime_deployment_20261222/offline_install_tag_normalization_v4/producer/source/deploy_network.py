"""Four original pending model objects; fixed 512KiB ranges for the one ONNX object."""
from hashlib import sha256
from pathlib import Path
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2")
CONFIRMED_MODEL_REDIRECT_HOST = "us.aws.cdn.hf.co"  # Actual one302 observation; only index22 gains this host.
SEGMENT_BYTES = 524288
SEGMENT_SECONDS = 60
ALLOW = {
    "wheel": {"files.pythonhosted.org"},
    "model": {"huggingface.co", "cdn-lfs.huggingface.co", "cas-bridge.xethub.hf.co"},
}

def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)

def parsed_url(url):
    need(type(url) is str and len(url.encode("utf-8")) <= 8192
         and not any(ord(c) < 32 or ord(c) == 127 for c in url), "bounded_https_url")
    p = urllib.parse.urlsplit(url)
    need(type(p.hostname) is str and p.hostname.isascii() and len(p.hostname) <= 253,
         "bounded_redirect_hostname")
    return p

def checked_url(url, kind, index):
    p = parsed_url(url)
    allowed = ALLOW[kind] | ({CONFIRMED_MODEL_REDIRECT_HOST}
                            if kind == "model" and index == 22 else set())
    need(p.scheme == "https" and p.hostname in allowed and p.port in (None, 443)
         and p.username is None and p.password is None and not p.fragment and "#" not in url,
         "fixed_https_origin")
    return p

def public_url(url):
    p = urllib.parse.urlsplit(url)
    return {"scheme": p.scheme, "host": p.hostname, "path": p.path,
            "query_sha256": sha256(p.query.encode()).hexdigest() if p.query else None}

class NoImplicitRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None

def main():
    need(len(sys.argv) == 3, "one_job_and_exact_sha")
    path = Path(sys.argv[1])
    need(path.is_absolute() and path.resolve(strict=True) == path
         and path.parent.name == "jobs" and path.parent.parent.parent == ROOT
         and path.parent.parent.name == "acquire_v3", "fixed_job_path")
    st = path.stat()
    need(path.is_file() and st.st_nlink == 1 and st.st_size <= 65536, "job_regular_cap")
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == sys.argv[2], "job_complete_hash")
    job = json.loads(raw)
    need(set(job) == {"schema", "kind", "index", "url", "output", "bytes", "sha256",
                     "byte_cap", "deadline", "socket_timeout"} and
         job["schema"] == "hepta.minilm.single-acquisition.v1", "fixed_job_schema")
    kind = job["kind"]
    need(type(job["index"]) is int and kind == "model" and 22 <= job["index"] < 26
         and type(CONFIRMED_MODEL_REDIRECT_HOST) is str and CONFIRMED_MODEL_REDIRECT_HOST,
         "four_original_model_objects_and_frozen_observed_host")
    target = Path(job["output"])
    relative = target.relative_to(ROOT)
    need(relative.parts[0] == "model_v2"
         and all(p not in ("", ".", "..") for p in relative.parts)
         and target.parent.resolve(strict=True) == target.parent
         and not target.exists() and not target.is_symlink(), "create_only_download_target")
    need(type(job["byte_cap"]) is int and 0 < job["byte_cap"] <= 32 << 20
         and type(job["socket_timeout"]) is int and 0 < job["socket_timeout"] <= 10
         and type(job["deadline"]) in (int, float)
         and type(job["bytes"]) is int and job["bytes"] == job["byte_cap"]
         and type(job["sha256"]) is str and len(job["sha256"]) == 64,
         "fixed_payload_length_hash_and_time")
    checked_url(job["url"], kind, job["index"])
    large = job["bytes"] > SEGMENT_BYTES
    spans = [(start, min(start + SEGMENT_BYTES, job["bytes"]) - 1)
             for start in range(0, job["bytes"], SEGMENT_BYTES)] if large else [(0, job["bytes"] - 1)]
    need(1 <= len(spans) <= 44, "fixed_maximum_range_count")
    record = {"schema": "hepta.minilm.remaining-acquisition-result.v2",
              "kind": kind, "index": job["index"], "url": public_url(job["url"]),
              "output": str(target), "started_ns": time.monotonic_ns(),
              "range_mode": large, "segment_bytes": SEGMENT_BYTES,
              "segments_expected": [{"index": i, "start": a, "end": b}
                                    for i, (a, b) in enumerate(spans)],
              "segments": [], "request_attempts": 0, "http_open_attempts": 0,
              "redirects_followed": 0, "redirect_columns":
                  ["status", "host", "path_sha256", "query_sha256", "closed"],
              "network_read_calls": 0, "completed_segments": 0,
              "bytes": 0, "received_bytes": 0, "sha256": None, "complete": False,
              "error": None, "cleanup_errors": [], "retries": 0,
              "https_chain_and_hostname_verified": False}
    digest = sha256()
    response = out = None
    first = None

    def open_response(row, deadline, range_header):
        url = job["url"]
        for hop in range(5):
            need(time.monotonic() < deadline, "segment_or_file_deadline")
            checked_url(url, kind, job["index"])
            headers = {"Accept-Encoding": "identity", "User-Agent": "hepta-fixed-minilm-inputs/2"}
            if range_header is not None:
                headers["Range"] = range_header
            request = urllib.request.Request(url, headers=headers)
            need(request.get_header("Range") == range_header, "Range_preserved_on_every_hop")
            record["http_open_attempts"] += 1
            need(record["http_open_attempts"] <= len(spans) * 5, "finite_http_open_ceiling")
            try:
                received = opener.open(request, timeout=min(job["socket_timeout"],
                                                            deadline - time.monotonic()))
            except urllib.error.HTTPError as error:
                received = error
            status = received.status
            if status not in (301, 302, 303, 307, 308):
                return received
            redirect_error = None
            item = [status, None, None, None, False]
            row["redirects"].append(item)
            try:
                need(hop < 4, "four_redirect_followups_per_request")
                locations = received.headers.get_all("Location", [])
                need(len(locations) == 1, "one_redirect_location")
                next_url = urllib.parse.urljoin(url, locations[0])
                parsed = parsed_url(next_url)
                item[1:4] = [parsed.hostname, sha256(parsed.path.encode()).hexdigest(),
                             sha256(parsed.query.encode()).hexdigest() if parsed.query else None]
                checked_url(next_url, kind, job["index"])
                record["redirects_followed"] += 1
            except BaseException as error:
                redirect_error = error
            finally:
                try:
                    received.close()
                    item[4] = True
                except BaseException as error:
                    record["cleanup_errors"].append({"role": "redirect_close", "type": type(error).__name__[:128]})
                    if redirect_error is None:
                        redirect_error = error
            if redirect_error is not None:
                raise redirect_error
            url = next_url
        raise RuntimeError("finite_redirect_loop")

    try:
        need(time.monotonic() < job["deadline"], "single_acquisition_deadline")
        context = ssl.create_default_context()
        need(context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED,
             "verified_default_https_context")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoImplicitRedirect(),
                                             urllib.request.HTTPSHandler(context=context))
        record["https_chain_and_hostname_verified"] = True
        out = target.open("xb")
        for index, (start, end) in enumerate(spans):
            need(record["bytes"] == start and time.monotonic() < job["deadline"],
                 "contiguous_prefix_before_request")
            deadline = min(job["deadline"], time.monotonic() + SEGMENT_SECONDS) if large else job["deadline"]
            range_header = "bytes=%d-%d" % (start, end) if large else None
            row = {"index": index, "start": start, "end": end,
                   "response_status": None, "declared_bytes": None, "content_range": None,
                   "bytes": 0, "received_bytes": 0, "sha256": None, "redirects": [],
                   "eof_observed": False, "response_closed": False,
                   "flushed_fsynced": False, "complete": False}
            record["segments"].append(row)
            record["request_attempts"] += 1
            segment_digest, response, segment_error = sha256(), None, None
            try:
                response = open_response(row, deadline, range_header)
                row["response_status"] = response.status
                need(response.status == (206 if large else 200), "exact_range_or_small_status")
                checked_url(response.url, kind, job["index"])
                encodings = response.headers.get_all("Content-Encoding", [])
                need(not encodings or encodings == ["identity"], "identity_encoding_only")
                lengths = response.headers.get_all("Content-Length", [])
                need(len(lengths) <= 1, "one_content_length")
                if lengths:
                    need(lengths[0].isdecimal() and int(lengths[0]) == end - start + 1,
                         "exact_segment_content_length")
                    row["declared_bytes"] = int(lengths[0])
                ranges = response.headers.get_all("Content-Range", [])
                if large:
                    expected_range = "bytes %d-%d/%d" % (start, end, job["bytes"])
                    need(ranges == [expected_range], "exact_frozen_total_content_range")
                    row["content_range"] = ranges[0]
                else:
                    need(not ranges, "small_whole_response_has_no_content_range")
                while True:
                    need(time.monotonic() < deadline, "segment_or_file_deadline")
                    need(record["network_read_calls"] < 512, "finite_network_read_calls_per_file")
                    record["network_read_calls"] += 1
                    chunk = response.read(min(65536, end - start + 1 - row["bytes"] + 1))
                    if not chunk:
                        row["eof_observed"] = True
                        break
                    record["received_bytes"] += len(chunk)
                    row["received_bytes"] += len(chunk)
                    need(len(chunk) <= end - start + 1 - row["bytes"], "segment_body_cap")
                    written = out.write(chunk)
                    need(type(written) is int and 0 <= written <= len(chunk), "write_count")
                    digest.update(chunk[:written])
                    segment_digest.update(chunk[:written])
                    record["bytes"] += written
                    row["bytes"] += written
                    need(written == len(chunk), "complete_segment_write")
                need(row["bytes"] == end - start + 1
                     and time.monotonic() < deadline, "exact_closed_segment_bytes")
                out.flush()
                os.fsync(out.fileno())
                row["flushed_fsynced"] = True
            except BaseException as error:
                segment_error = error
            finally:
                if response is not None:
                    try:
                        response.close()
                        row["response_closed"] = True
                    except BaseException as error:
                        record["cleanup_errors"].append({"role": "response_close", "type": type(error).__name__[:128]})
                        if segment_error is None:
                            segment_error = error
                    response = None
                row["sha256"] = segment_digest.hexdigest()
                row["complete"] = (segment_error is None and row["eof_observed"]
                                   and row["response_closed"] and row["flushed_fsynced"])
            if segment_error is not None:
                raise segment_error
            need(row["complete"], "complete_segment_before_next_request")
            record["completed_segments"] += 1
        record["sha256"] = digest.hexdigest()
        need(time.monotonic() < job["deadline"], "single_acquisition_deadline")
        need(record["request_attempts"] == record["completed_segments"] == len(spans)
             and record["bytes"] == record["received_bytes"] == job["bytes"]
             and record["sha256"] == job["sha256"], "whole_payload_exact_hash")
    except BaseException as error:
        first = error
        record["error"] = {"type": type(error).__name__[:128],
                           "rule": str(error)[:256] if type(error) is RuntimeError else None}
    finally:
        for stream in (out, response):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as error:
                    record["cleanup_errors"].append({"role": "final_close", "type": type(error).__name__[:128]})
        if out is not None:
            descriptor = None
            try:
                descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                os.fsync(descriptor)
            except BaseException as error:
                record["cleanup_errors"].append({"role": "directory_fsync", "type": type(error).__name__[:128]})
            finally:
                if descriptor is not None:
                    try:
                        os.close(descriptor)
                    except BaseException as error:
                        record["cleanup_errors"].append({"role": "directory_close", "type": type(error).__name__[:128]})
        record["sha256"] = digest.hexdigest()
        record["finished_ns"] = time.monotonic_ns()
        record["complete"] = first is None and not record["cleanup_errors"]
        encoded = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
        need(len(encoded.encode()) <= 65536, "bounded_complete_network_record")
        sys.stdout.write(encoded)
        sys.stdout.flush()
    return 0 if record["complete"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
