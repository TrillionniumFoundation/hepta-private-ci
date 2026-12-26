"""One fixed ORT wheel response: exact 206 suffix or explicit complete 200."""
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

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v2")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "run_v1"
FILENAME = "onnxruntime-1.24.1-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
FULL = {"bytes": 17097531, "sha256": "557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13"}
PREFIX = {"bytes": 1572864, "sha256": "af7b18139927f60e85df864632b27b73b5543438adf9d2ec4f8d671c93698805"}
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


def main():
    began = time.monotonic()
    need(len(sys.argv) == 3 and sys.argv[1] == str(OUTPUT / "JOB.json"), "one_fixed_job")
    raw, job_pin, _ = read_fixed(Path(sys.argv[1]), 65536, began + 15)
    need(job_pin["sha256"] == sys.argv[2], "exact_job_hash")
    job = json.loads(raw)
    need(job["schema"] == "hepta.minilm.ort-resume-job.v1"
         and job["full"] == FULL and job["prefix"] == PREFIX
         and job["copied_prefix"] == str(COPIED) and job["output"] == str(TARGET)
         and type(job["deadline"]) in (int, float)
         and began < job["deadline"] <= began + 901, "fixed_job_contract")
    deadline = job["deadline"]
    sources = {}
    total = 0
    need(type(job["sources"]) is dict and 1 <= len(job["sources"]) <= 8, "bounded_sources")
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
    record = {"schema": "hepta.minilm.ort-resume-response.v1", "complete": False,
        "job_pin": job_pin, "url": job["url"], "range": "bytes=1572864-",
        "started_ns": time.monotonic_ns(), "source_before": sources, "source_after": None,
        "request_attempts": 0, "response_status": None, "response_headers": None,
        "mode": None, "network_bytes": 0, "network_read_calls": 0,
        "copied_prefix": {"pin": prefix_pin, "metadata": prefix_meta},
        "seed_bytes": 0, "written_bytes": 0, "written_sha256": None,
        "output": str(TARGET), "error": None, "cleanup_errors": [],
        "default_https_verified": False, "redirects_followed": 0, "retries": 0,
        "numeric_forwards": 0, "installation_attempts": 0}
    response = stream = None
    output_hash = sha256()
    first = None

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, fp, code, message, headers, newurl):
            record["redirect_rejected"] = {"status": code,
                "location_sha256": sha256(newurl.encode()).hexdigest()}
            raise RuntimeError("single_request_redirect_rejected")

    def check():
        need(time.monotonic() < deadline, "single_response_deadline")

    def write(data):
        need(len(data) <= FULL["bytes"] - record["written_bytes"], "exact_output_byte_cap")
        count = stream.write(data)
        need(type(count) is int and 0 <= count <= len(data), "bounded_write_count")
        output_hash.update(data[:count])
        record["written_bytes"] += count
        need(count == len(data), "complete_output_write")

    try:
        check()
        context = ssl.create_default_context()
        need(context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED, "verified_https")
        record["TLS"] = {"openssl": ssl.OPENSSL_VERSION, "cert_store": context.cert_store_stats(),
                         "trust_store_frozen": False}
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                             urllib.request.HTTPSHandler(context=context))
        request = urllib.request.Request(job["url"], headers={
            "Range": record["range"], "Accept-Encoding": "identity",
            "User-Agent": "hepta-fixed-minilm-ort-resume/1"})
        record["request_attempts"] = 1
        response = opener.open(request, timeout=min(10, deadline - time.monotonic()))
        check()
        need(response.url == job["url"], "same_original_response_url")
        status = response.status
        record["response_status"] = status
        record["response_headers"] = {name: response.headers.get_all(name, [])
            for name in ("Content-Length", "Content-Range", "Content-Encoding", "ETag", "Last-Modified")}
        enc = response.headers.get_all("Content-Encoding", [])
        need(enc in ([], ["identity"]), "identity_response_encoding")
        ranges = response.headers.get_all("Content-Range", [])
        lengths = response.headers.get_all("Content-Length", [])
        if status == 206:
            need(ranges == ["bytes 1572864-17097530/17097531"], "exact_suffix_content_range")
            expected_network = FULL["bytes"] - PREFIX["bytes"]
            record["mode"] = "206_append_verified_prefix"
        elif status == 200:
            need(not ranges, "whole_response_has_no_content_range")
            expected_network = FULL["bytes"]
            record["mode"] = "200_fresh_full_response_prefix_copy_retained"
        else:
            raise RuntimeError("only_exact_206_or_complete_200")
        need(not lengths or (len(lengths) == 1 and lengths[0].isdecimal()
             and int(lengths[0]) == expected_network), "exact_response_length_if_declared")
        record["expected_network_bytes"] = expected_network
        record["default_https_verified"] = True
        stream = os.fdopen(os.open(TARGET, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600),
                           "wb", buffering=0)
        if status == 206:
            write(prefix)
            record["seed_bytes"] = PREFIX["bytes"]
        while True:
            check()
            remaining = expected_network - record["network_bytes"]
            record["network_read_calls"] += 1
            need(record["network_read_calls"] <= 512, "network_read_call_cap")
            chunk = response.read(min(65536, remaining + 1))
            record["network_bytes"] += len(chunk)
            need(record["network_bytes"] <= expected_network, "exact_network_byte_cap")
            if not chunk:
                break
            write(chunk)
        need(record["network_bytes"] == expected_network
             and record["written_bytes"] == FULL["bytes"]
             and output_hash.hexdigest() == FULL["sha256"], "complete_wheel_length_sha")
        check()
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        first = exc
        if isinstance(exc, urllib.error.HTTPError):
            response = exc
        record["error"] = {"type": type(exc).__name__,
            "rule": str(exc) if type(exc) is RuntimeError else None,
            "http_status": getattr(exc, "code", None)}
    finally:
        for value in (stream, response):
            if value is not None:
                try:
                    value.close()
                except BaseException as exc:
                    record["cleanup_errors"].append({"phase": "close", "type": type(exc).__name__})
        if stream is not None:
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
