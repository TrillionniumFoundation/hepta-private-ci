"""Draft: one bounded public checkpoint acquisition, no model or package imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

URL = "https://huggingface.co/EleutherAI/pythia-14m/resolve/f1545025bb394553a7f4e547db0874886f05ef9c/model.safetensors"
EXPECTED_BYTES = 28143920
EXPECTED_SHA = "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
MAX_REDIRECTS = 4
BLOCK_BYTES = 1 << 20
SOCKET_TIMEOUT = 15
WALL_SECONDS = 60


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def allowed_url(url):
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    require(parts.scheme == "https" and parts.port in (None, 443)
            and parts.username is None and parts.password is None and not parts.fragment,
            "public_fetch_https_only")
    require(host in ("huggingface.co", "hf.co") or host.endswith(".huggingface.co")
            or host.endswith(".hf.co"), "public_fetch_redirect_host_not_admitted")
    return parts


class NoAutomaticRedirects(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, request, response, code, message, headers):
        # Do not call the default handler: it drains a redirect body without
        # an application byte bound. The outer loop closes it without reading.
        raise urllib.error.HTTPError(request.full_url, code,
            "public_fetch_manual_redirect", headers, response)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def open_final_response(opener, record, started):
    url = URL
    while True:
        require(time.monotonic() - started < WALL_SECONDS, "public_fetch_wall_deadline")
        allowed_url(url)
        request = urllib.request.Request(url, method="GET", headers={
            "Accept": "application/octet-stream", "Accept-Encoding": "identity",
            "User-Agent": "HeptaRuntime-public-checkpoint-bound-v1"})
        record["http_open_attempted"] += 1
        require(record["http_open_attempted"] <= MAX_REDIRECTS + 1, "public_fetch_http_open_limit")
        try:
            response = opener.open(request, timeout=SOCKET_TIMEOUT)
        except urllib.error.HTTPError as error:
            record["http_response_headers_observed"] += 1
            try:
                record["last_http_status"] = error.code
                require(error.code in (301, 302, 303, 307, 308), "public_fetch_http_error")
                record["redirects_attempted"] += 1
                require(record["redirects_attempted"] <= MAX_REDIRECTS, "public_fetch_redirect_limit")
                locations = error.headers.get_all("Location", [])
                require(len(locations) == 1 and 0 < len(locations[0]) <= 4096,
                        "public_fetch_location_header")
                next_url = urllib.parse.urljoin(url, locations[0])
                parts = allowed_url(next_url)
                record["redirects"].append({"status": error.code, "host": parts.hostname,
                    "path_sha256": hashlib.sha256(parts.path.encode()).hexdigest(),
                    "query_recorded": False, "body_application_bytes_read": 0})
                record["redirects_admitted"] += 1
                url = next_url
            finally:
                # No redirect or error body is drained. HTTP/TLS/header bytes
                # already buffered by the library are outside measured body bytes.
                error.close()
        else:
            record["http_response_headers_observed"] += 1
            record["last_http_status"] = response.status
            return response


def append_event(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open('ab') as stream:
        stream.write(raw)
        stream.flush()


def acquire(directory, out):
    started, cpu = time.monotonic(), time.process_time()
    directory, out = Path(directory), Path(out)
    record = {"schema": "hepta.greedy-model.public-checkpoint-fetch.v1",
        "status": "not_started", "canonical_public_url": URL,
        "expected": {"bytes": EXPECTED_BYTES, "sha256": EXPECTED_SHA},
        "acquisition_attempted": 0, "http_open_attempted": 0,
        "http_response_headers_observed": 0, "redirects_attempted": 0,
        "redirects_admitted": 0, "redirects": [], "read_attempted": 0,
        "read_completed": 0, "final_body_application_bytes_read": 0, "disk_bytes_written": 0,
        "redirect_body_application_bytes_read": 0, "wire_bytes_including_headers_tls": None,
        "body_byte_scope": "Only returned final-response read buffers. Intermediate bodies are closed without read; transport buffering/header/TLS/DNS bytes are unmeasured.",
        "write_attempted": 0, "write_completed": 0,
        "disk_bytes_scope": "Bytes reported by completed write calls; an interrupted failing write may have an unreported tail.",
        "checkpoint_committed": False, "checkpoint_rehash_verified": False,
        "automatic_retry": False, "resume_or_range_requests": False,
        "model_or_tokenizer_imports": 0, "model_instances": 0, "forwards": 0,
        "package_installations": 0, "old_fetch_state": "UNKNOWN unchanged",
        "possible_duplicate_cost_relative_to_old_unknown_fetch": True,
        "cost_scope": "One independent acquisition attempt; HTTP redirects separately counted. No model work; parent must retain complete wait4 cost and unknown terminal cases.",
        "errors": []}
    source_before = identity(Path(__file__).read_bytes())
    partial, final = directory / "model.safetensors.part", directory / "model.safetensors"
    events = out / "FETCH_EVENTS.jsonl"
    digest = hashlib.sha256()
    try:
        require(directory.is_dir() and out.is_dir(), "public_fetch_owned_directories_required")
        for root in (directory, out):
            require(root.is_absolute() and root.resolve() == root and not root.is_symlink(),
                    "public_fetch_path_identity")
        require(not partial.exists() and not final.exists() and not events.exists(), "public_fetch_create_only")
        require(not partial.is_symlink() and not final.is_symlink(), "public_fetch_no_symlink")
        record["acquisition_attempted"] = 1
        append_event(events, {"event": "acquisition_started", "attempt": 1,
                             "expected_bytes": EXPECTED_BYTES, "expected_sha256": EXPECTED_SHA})
        allowed_url(URL)
        opener = urllib.request.build_opener(NoAutomaticRedirects(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        # The provider's normal proxy/network configuration is inherited. No
        # token, cookie, explicit Authorization header, or alternate source is supplied.
        with open_final_response(opener, record, started) as response:
            parts = allowed_url(response.geturl())
            record["final_host"] = parts.hostname
            record["http_status"] = response.status
            require(response.status == 200, "public_fetch_http_not_200")
            require(response.headers.get("Content-Encoding", "identity").lower() == "identity",
                    "public_fetch_content_encoding")
            declared_length = response.headers.get("Content-Length")
            record["content_length"] = declared_length
            if declared_length is not None:
                require(declared_length.isdecimal() and int(declared_length) == EXPECTED_BYTES,
                        "public_fetch_content_length")
            fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                while True:
                    require(time.monotonic() - started < WALL_SECONDS, "public_fetch_wall_deadline")
                    record["read_attempted"] += 1
                    block = response.read(min(BLOCK_BYTES, EXPECTED_BYTES - record["final_body_application_bytes_read"] + 1))
                    record["read_completed"] += 1
                    record["final_body_application_bytes_read"] += len(block)
                    require(record["final_body_application_bytes_read"] <= EXPECTED_BYTES, "public_fetch_body_too_large")
                    if not block:
                        break
                    record["write_attempted"] += 1
                    written = stream.write(block)
                    record["write_completed"] += 1
                    record["disk_bytes_written"] += written
                    digest.update(block[:written])
                    require(written == len(block), "public_fetch_short_write")
                    stream.flush()
                    append_event(events, {"event": "chunk_written", "final_body_application_bytes": record["final_body_application_bytes_read"],
                        "disk_bytes": record["disk_bytes_written"], "elapsed_seconds": time.monotonic() - started})
                stream.flush()
                os.fsync(stream.fileno())
        require(record["final_body_application_bytes_read"] == record["disk_bytes_written"] == EXPECTED_BYTES,
                "public_fetch_incomplete_body")
        record["downloaded_sha256"] = digest.hexdigest()
        require(record["downloaded_sha256"] == EXPECTED_SHA, "public_fetch_sha_mismatch")
        # Hard-link plus unlink provides create-only final publication. An
        # existing final path is never overwritten, and the result must end single-link.
        os.link(partial, final, follow_symlinks=False)
        partial.unlink()
        require(final.stat().st_nlink == 1, "public_fetch_final_single_link")
        record["checkpoint_committed"] = True
        check = hashlib.sha256()
        count = 0
        with final.open('rb') as stream:
            while True:
                block = stream.read(BLOCK_BYTES)
                if not block:
                    break
                count += len(block)
                require(count <= EXPECTED_BYTES, "public_fetch_rehash_cap")
                check.update(block)
        record["rehash_bytes_read"] = count
        record["checkpoint_rehash_verified"] = count == EXPECTED_BYTES and check.hexdigest() == EXPECTED_SHA
        require(record["checkpoint_rehash_verified"], "public_fetch_rehash_identity")
        record["status"] = "completed_fixed_public_checkpoint_acquisition"
    except BaseException as error:
        record["status"] = "failed"
        code = str(error) if isinstance(error, ValueError) and str(error).startswith('public_fetch_') else "see_private_terminal_stderr"
        record["errors"].append({"type": type(error).__name__, "code": code,
            "http_status": error.code if isinstance(error, urllib.error.HTTPError) else None})
    finally:
        record["completed_write_prefix_sha256"] = digest.hexdigest()
        record["source_before"] = source_before
        try:
            record["source_after"] = identity(Path(__file__).read_bytes())
            record["source_unchanged"] = record["source_after"] == source_before
            if not record["source_unchanged"]:
                record["status"] = "failed"
        except BaseException as error:
            record["source_unchanged"] = False
            record["status"] = "failed"
            record["errors"].append({"type": type(error).__name__, "code": "source_after_read_failed"})
        record["self_observed_cost_before_receipt"] = {"wall_seconds": time.monotonic() - started,
            "cpu_seconds": time.process_time() - cpu, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        raw = (json.dumps(record, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        try:
            with (out / "FETCH_RESULT.json").open('xb') as stream:
                stream.write(raw)
        except BaseException as error:
            record["receipt_write_error"] = type(error).__name__
            record["status"] = "failed"
            raw = (json.dumps(record, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
        print(raw.decode(), end='', flush=True)
    return 0 if record["status"] == "completed_fixed_public_checkpoint_acquisition" else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    raise SystemExit(acquire(args.cache, args.out))
