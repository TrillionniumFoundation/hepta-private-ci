"""Fetch one official raw test archive; do not decode examples or run models."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import urllib.request

URL = "https://www.csie.ntu.edu.tw/~cjlin/libsvmtools/datasets/multiclass/usps.t.bz2"
EXPECTED_MD5 = "8ea070ee2aca1ac39742fdd1ef5ed118"
MAX_BYTES = 2 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect_not_in_single_request_contract")


def main():
    started = time.monotonic()
    output = Path(sys.argv[1])
    if not output.is_absolute() or output.exists() or output.is_symlink():
        raise ValueError("fresh_absolute_output")
    output.mkdir(mode=0o700)
    raw = output / "usps.t.bz2"
    result = dict(schema="hepta.usps.raw-fetch.v1", passed=False, url=URL,
                  http_attempts=0, rows_decoded=0, model_calls=0, bytes_written=0)
    sha, md5 = hashlib.sha256(), hashlib.md5(usedforsecurity=False)
    failure = None
    try:
        request = urllib.request.Request(URL, headers={"User-Agent": "Hepta-NDU-research"})
        result["http_attempts"] += 1
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            result.update(http_status=response.status, final_url=response.geturl())
            if response.status != 200 or response.geturl() != URL:
                raise ValueError("single_official_response")
            with raw.open("xb") as stream:
                os.fchmod(stream.fileno(), 0o600)
                while True:
                    if time.monotonic() - started >= 60:
                        raise TimeoutError("absolute_fetch_deadline")
                    block = response.read(65536)
                    if not block:
                        break
                    if result["bytes_written"] + len(block) > MAX_BYTES:
                        raise ValueError("raw_byte_limit")
                    stream.write(block)
                    sha.update(block)
                    md5.update(block)
                    result["bytes_written"] += len(block)
                stream.flush()
                os.fsync(stream.fileno())
        result.update(sha256=sha.hexdigest(), md5=md5.hexdigest())
        if result["bytes_written"] == 0 or md5.hexdigest() != EXPECTED_MD5:
            raise ValueError("official_published_checksum")
        saved = raw.read_bytes()
        if len(saved) != result["bytes_written"] or hashlib.sha256(saved).hexdigest() != sha.hexdigest():
            raise ValueError("full_raw_readback")
        result["passed"] = True
    except BaseException as error:
        failure = error
        result.update(error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc(), sha256_written=sha.hexdigest())
    result["elapsed_seconds"] = time.monotonic() - started
    with (output / "FETCH_RESULT.json").open("x", encoding="utf-8") as stream:
        os.fchmod(stream.fileno(), 0o600)
        json.dump(result, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(result, allow_nan=False, separators=(",", ":")), flush=True)
    return 0 if failure is None and result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
