"""One official archive acquisition; never decode rows, train, or evaluate."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import urllib.request
import urllib.error

URL = "https://www.csie.ntu.edu.tw/~cjlin/libsvmtools/datasets/multiclass/usps.bz2"
EXPECTED_MD5 = "ec16c51db3855ca6c91edd34d0e9b197"
MAX_BYTES = 8 * 1024 * 1024
FETCH_SECONDS = 60
FINAL_SECONDS = 100


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code,
            "redirect_not_in_single_request_contract", headers, fp)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def bounded_read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 < before.st_size <= cap, "regular_single_link_bounded")
        chunks, count = [], 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - count))
            count += len(block)
            need(count <= cap, "bounded_read_bytes")
            if not block:
                break
            chunks.append(block)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, k) == getattr(after, k) for k in fields)
             and count == before.st_size, "read_identity_and_EOF")
        return b"".join(chunks)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("read close failure: " + repr(error))


def main():
    started = time.monotonic()
    need(len(sys.argv) == 2, "one_fresh_output_argument")
    output = Path(sys.argv[1])
    need(output.is_absolute() and not output.exists() and not output.is_symlink(),
         "fresh_absolute_output")
    source_path = Path(__file__).absolute()
    source = bounded_read(source_path, 32768)
    output.mkdir(mode=0o700)
    raw = output / "usps.bz2"
    result = dict(schema="ndu.usps-train.raw-acquisition.v1", passed=False,
        official_url=URL, expected_historical_md5=EXPECTED_MD5,
        source_sha256=hashlib.sha256(source).hexdigest(),
        expected_raw_sha256_before_first_acquisition=None,
        http_attempts=0, response_bytes_returned=0, raw_bytes_written=0,
        raw_EOF=False, raw_readback_complete=False, rows_decoded=0,
        model_calls=0, AD_calls=0, retry=False, first_error=None, cleanup_errors=[],
        historical_exposure_status="unverified", holdout_qualified=False,
        license_status="explicit_dataset_license_not_confirmed_in_read_primary_metadata")
    digest = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    response, fd = None, None

    def remember(phase, error):
        item = dict(phase=phase, type=type(error).__name__, message=str(error),
                    traceback=traceback.format_exc())
        if result["first_error"] is None:
            result["first_error"] = item
        else:
            result["cleanup_errors"].append(item)

    try:
        request = urllib.request.Request(URL, headers={
            "User-Agent": "Hepta-NDU-research", "Accept-Encoding": "identity"})
        result["http_attempts"] = 1
        response = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=15)
        result.update(http_status=response.status, final_url=response.geturl(),
                      content_length=response.headers.get("Content-Length"),
                      content_encoding=response.headers.get("Content-Encoding"))
        need(response.status == 200 and response.geturl() == URL,
             "one_exact_official_response")
        need(result["content_encoding"] in (None, "", "identity"), "identity_encoding")
        if result["content_length"] is not None:
            need(result["content_length"].isdigit()
                 and 0 < int(result["content_length"]) <= MAX_BYTES, "declared_length")
        fd = os.open(raw, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while True:
            need(time.monotonic() - started < FETCH_SECONDS, "fetch_deadline")
            block = response.read(min(65536, MAX_BYTES + 1 - result["response_bytes_returned"]))
            result["response_bytes_returned"] += len(block)
            need(result["response_bytes_returned"] <= MAX_BYTES, "raw_byte_cap")
            need(time.monotonic() - started < FETCH_SECONDS, "fetch_deadline_after_read")
            if not block:
                result["raw_EOF"] = True
                break
            at = 0
            while at < len(block):
                written = os.write(fd, block[at:])
                need(written > 0, "raw_write_progress")
                part = block[at:at + written]
                digest.update(part)
                md5.update(part)
                result["raw_bytes_written"] += written
                at += written
        need(result["raw_bytes_written"] > 0 and md5.hexdigest() == EXPECTED_MD5,
             "historical_distribution_checksum")
        if result["content_length"] is not None:
            need(result["raw_bytes_written"] == int(result["content_length"]),
                 "complete_declared_response")
    except BaseException as error:
        if response is None and isinstance(error, urllib.error.HTTPError):
            response = error
        remember("fetch", error)
    finally:
        if fd is not None:
            try:
                os.fsync(fd)
            except BaseException as error:
                remember("raw_fsync", error)
            try:
                os.close(fd)
            except BaseException as error:
                remember("raw_close", error)
        if response is not None:
            try:
                response.close()
            except BaseException as error:
                remember("response_close", error)
    result.update(raw_sha256=digest.hexdigest(), actual_md5=md5.hexdigest())
    if result["first_error"] is None:
        try:
            saved = bounded_read(raw, MAX_BYTES)
            need(len(saved) == result["raw_bytes_written"]
                 and hashlib.sha256(saved).hexdigest() == result["raw_sha256"],
                 "full_raw_readback")
            result["raw_readback_complete"] = True
            need(bounded_read(source_path, 32768) == source, "source_unchanged")
            need(time.monotonic() - started < FINAL_SECONDS, "final_deadline")
        except BaseException as error:
            remember("readback", error)
    result["passed"] = result["first_error"] is None and result["raw_readback_complete"]
    result["elapsed_before_result_seconds"] = time.monotonic() - started
    encoded = (json.dumps(result, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")) + "\n").encode()
    need(len(encoded) <= 65536, "result_byte_cap")
    with (output / "FETCH_RESULT.json").open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        need(stream.write(encoded) == len(encoded), "result_complete_write")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(dict(passed=result["passed"], raw_bytes=result["raw_bytes_written"],
                         raw_sha256=result["raw_sha256"], holdout_qualified=False)), flush=True)
    need(time.monotonic() - started < FINAL_SECONDS, "deadline_after_stdout")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
