"""One fixed official-wheel byte acquisition, only after separate root authorization."""
import hashlib
import json
import os
from pathlib import Path
import ssl
import sys
import time
import traceback
import urllib.request

START = time.monotonic()
DEADLINE = START + 60
URL = "https://files.pythonhosted.org/packages/2e/24/d1558f3b68b1d26e706813b1d10aa1d785e4698c425af8db8edc3dced472/nvidia_cuda_runtime-13.0.96-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"
NAME = "nvidia_cuda_runtime-13.0.96-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"
EXPECTED = {"bytes": 2243632, "sha256": "7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548"}
OUTPUT = Path("/home/qian-qi/.cache/ndu-provider-cuda-byte-duplicate-source-282018167c22-v1/fixed_official_wheel_v1")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def clock():
    need(time.monotonic() < DEADLINE, "fixed_wheel_deadline")


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, url):
        raise ValueError("fixed_wheel_no_redirect_or_fallback")


def main():
    need(len(sys.argv) == 1 and sys.flags.isolated and sys.flags.no_site and
         sys.flags.dont_write_bytecode and not sys.flags.optimize, "fixed_acquisition_invocation")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    before = identity(Path(__file__))
    first, secondary, response, total, reads, headers = None, [], None, 0, 0, None
    body_hash, actual, attempts = hashlib.sha256(), None, 0
    try:
        clock()
        opener = urllib.request.build_opener(NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        request = urllib.request.Request(URL, headers={"Accept-Encoding": "identity",
                                                       "User-Agent": "hepta-fixed-source-bytes/1"})
        attempts = 1
        response = opener.open(request, timeout=min(30, DEADLINE - time.monotonic()))
        clock()
        need(response.status == 200 and response.geturl() == URL, "fixed_wheel_http_identity")
        headers = {"Content-Length": response.headers.get("Content-Length"),
                   "Content-Encoding": response.headers.get("Content-Encoding")}
        need(headers["Content-Length"] == str(EXPECTED["bytes"]) and
             headers["Content-Encoding"] in (None, "identity"), "fixed_wheel_http_extent")
        eof = False
        with (OUTPUT / NAME).open("xb") as handle:
            for _ in range(4096):
                clock()
                block = response.read(min(65536, EXPECTED["bytes"] + 1 - total))
                reads += 1
                clock()
                if not block:
                    eof = True
                    break
                total += len(block)
                need(total <= EXPECTED["bytes"], "fixed_wheel_wire_extent")
                handle.write(block)
                body_hash.update(block)
            handle.flush()
            os.fsync(handle.fileno())
        clock()
        need(eof and total == EXPECTED["bytes"], "fixed_wheel_complete_eof")
        actual = identity(OUTPUT / NAME)
        need(actual == EXPECTED and body_hash.hexdigest() == EXPECTED["sha256"],
             "fixed_whole_official_wheel_sha256")
    except BaseException as error:
        first = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        if response is not None:
            try:
                response.close()
            except BaseException as error:
                secondary.append({"phase": "response_close", "type": type(error).__name__, "message": str(error)})
        try:
            after = identity(Path(__file__))
            need(after == before, "acquisition_source_changed")
            clock()
        except BaseException as error:
            secondary.append({"phase": "final_identity_or_deadline", "type": type(error).__name__,
                              "message": str(error)})
            after = None
    result = {"schema": "hepta.cuda-copy.fixed-wheel-acquisition.v1",
        "passed": first is None and not secondary, "first_failure": first,
        "secondary_failures": secondary, "source_before": before, "source_after": after,
        "url": URL, "expected": EXPECTED, "actual": actual, "http_headers": headers,
        "http_attempts": attempts, "http_reads": reads, "body_bytes_received": total,
        "file": str(OUTPUT / NAME), "elapsed_before_result": time.monotonic() - START,
        "archive_installs": 0, "candidate_imports": 0, "qualification_calls": 0,
        "native_library_loads": 0, "model_calls": 0, "cloud_actions": 0}
    raw = (json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
    need(len(raw) <= 32768, "bounded_acquisition_result")
    with (OUTPUT / "RESULT.json").open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"passed": result["passed"], "bytes": total, "http_attempts": attempts},
                     sort_keys=True), flush=True)
    clock()
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
