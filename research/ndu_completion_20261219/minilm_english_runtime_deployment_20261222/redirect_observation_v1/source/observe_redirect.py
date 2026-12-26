"""One fixed HTTPS GET; observe its 302 target metadata without following it."""
from hashlib import sha256
from pathlib import Path
import http.client
import json
import os
import ssl
import stat
import sys
import time
import urllib.parse

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-redirect-observation-282018167c22-v1")
SOURCE = ROOT / "source_v1/observe_redirect.py"
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
URL = ("https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/"
       "1110a243fdf4706b3f48f1d95db1a4f5529b4d41/onnx/model_quint8_avx2.onnx")
RANGE = "bytes=0-524287"
OLD_HOSTS = {"huggingface.co", "cdn-lfs.huggingface.co", "cas-bridge.xethub.hf.co"}
START = time.monotonic()
WORK, FINAL = START + 35, START + 50
IO = {"read_bytes": 0, "read_calls": 0}
CLEANUP = []

class Rejected(Exception):
    pass

def need(value, rule):
    if not value:
        raise Rejected(rule)

def tick(deadline):
    need(time.monotonic() < deadline, "cooperative_deadline")

def signature(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

def read_identity(path, deadline, cap, single=True):
    tick(deadline)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and (not single or before.st_nlink == 1)
         and 0 <= before.st_size <= cap, "ordinary_bounded_input")
    descriptor, stream, primary = None, None, None
    digest, total = sha256(), 0
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        stream = os.fdopen(descriptor, "rb")
        descriptor = None
        need(signature(os.fstat(stream.fileno())) == signature(before), "opened_input_identity")
        while True:
            tick(deadline)
            amount = min(1048576, before.st_size - total + 1)
            need(0 < amount <= (32 << 20) - IO["read_bytes"]
                 and IO["read_calls"] < 256, "input_read_budget")
            IO["read_calls"] += 1
            data = stream.read(amount)
            IO["read_bytes"] += len(data)
            need(total + len(data) <= before.st_size, "input_no_growth")
            if not data:
                break
            total += len(data)
            digest.update(data)
        need(total == before.st_size
             and signature(os.fstat(stream.fileno())) == signature(before), "complete_input_identity")
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            if stream is not None:
                stream.close()
            elif descriptor is not None:
                os.close(descriptor)
        except BaseException as error:
            CLEANUP.append({"role": "input_close", "type": type(error).__name__[:128]})
            if primary is None:
                raise Rejected("input_close_failure") from None
    need(signature(path.lstat()) == signature(before), "input_path_identity")
    return {"pin": {"bytes": total, "sha256": digest.hexdigest()}, "metadata": signature(before)}

def project_location(value):
    # No raw Location, signed URL, userinfo, path, query, fragment or headers are emitted.
    need(type(value) is str and 0 < len(value.encode("utf-8")) <= 8192
         and not any(ord(c) < 32 or ord(c) == 127 for c in value), "bounded_location")
    absolute = urllib.parse.urljoin(URL, value)
    need(len(absolute.encode("utf-8")) <= 8192, "bounded_resolved_location")
    parsed = urllib.parse.urlsplit(absolute)
    host = parsed.hostname
    need(type(host) is str and 0 < len(host) <= 253
         and host.isascii() and 0 < len(parsed.scheme) <= 16, "bounded_ascii_hostname")
    port = parsed.port
    query = parsed.query.encode("utf-8")
    userinfo = "@" in parsed.netloc
    out = {"scheme": parsed.scheme, "hostname": host, "port": port,
           "effective_port": 443 if parsed.scheme == "https" and port is None else port,
           "userinfo_present": userinfo, "username_present": parsed.username is not None,
           "password_present": parsed.password is not None,
           "fragment_present": bool(parsed.fragment),
           "fragment_delimiter_present": "#" in absolute,
           "fragment_sha256": sha256(parsed.fragment.encode()).hexdigest() if parsed.fragment else None,
           "path_sha256": sha256(parsed.path.encode()).hexdigest(),
           "query_sha256": sha256(query).hexdigest() if query else None,
           "location_bytes": len(value.encode("utf-8")), "location_sha256": sha256(value.encode()).hexdigest(),
           "relative_location": not bool(urllib.parse.urlsplit(value).scheme),
           "legacy_origin_gate_pass": (parsed.scheme == "https" and host in OLD_HOSTS
                                      and port in (None, 443) and not userinfo and not parsed.fragment),
           "download_authorized": False}
    return out

def main():
    record = {"schema": "hepta.minilm.fixed-redirect-observation.v1", "complete": False,
              "fixed_url": URL, "request_method": "GET", "range": RANGE,
              "request_attempts": 0, "redirect_followups": 0, "response_status": None,
              "status_line_attempts": 0, "connection_closed": False,
              "parser_limits_restored": False,
              "location_count": None, "location": None, "body_read_calls": 0,
              "application_body_bytes": 0, "physical_network_bytes": None,
              "response_closed": False, "default_https_verified": False,
              "inputs_before": {}, "inputs_after": {}, "first_error": None,
              "cleanup_errors": [], "file_writes": 0, "installations": 0,
              "numeric_forwards": 0, "retries": 0, "download_authorized": False}
    response, connection, parser_before = None, None, None
    inputs = {}
    def failure(error, role):
        item = {"role": role, "type": type(error).__name__[:128],
                "rule": str(error) if type(error) is Rejected else None}
        if record["first_error"] is None:
            record["first_error"] = item
        else:
            record["cleanup_errors"].append(item)
    try:
        need(len(sys.argv) == 3 and sys.argv[1] == "--source-sha256"
             and len(sys.argv[2]) == 64 and all(c in "0123456789abcdef" for c in sys.argv[2]),
             "exact_source_argument")
        need(sys.executable == str(PYTHON) and Path(__file__).absolute() == SOURCE
             and sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 14)
             and sys.flags.isolated == sys.flags.no_site == 1 and sys.dont_write_bytecode,
             "fixed_isolated_cpython314")
        inputs[str(SOURCE)] = (SOURCE, 65536, True)
        inputs[str(PYTHON)] = (PYTHON, 16 << 20, False)
        for module in (http.client, urllib.parse, ssl):
            path = Path(module.__file__)
            need(path.is_absolute() and Path("/usr/lib/python3.14") in path.parents,
                 "loaded_stdlib_source_scope")
            inputs[str(path)] = (path, 1 << 20, False)
        need(len(inputs) == 5, "five_distinct_observed_inputs")
        for name, args in inputs.items():
            record["inputs_before"][name] = read_identity(args[0], WORK, args[1], args[2])
        need(record["inputs_before"][str(SOURCE)]["pin"]["sha256"] == sys.argv[2]
             and record["inputs_before"][str(PYTHON)]["pin"] == PYTHON_PIN,
             "complete_source_and_interpreter_pins")
        context = ssl.create_default_context()
        need(context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED, "verified_default_TLS")
        record["default_https_verified"] = True
        parser_before = (http.client._MAXLINE, http.client._MAXHEADERS)
        need(parser_before == (65536, 100), "original_cpython_header_limits")
        # Process-local bounded parser settings; no installed file or service is changed.
        http.client._MAXLINE, http.client._MAXHEADERS = 16384, 64
        record["header_parser_limits"] = {"line_bytes": 16384, "headers": 64,
                                         "status_lines": 1}
        class OneResponse(http.client.HTTPResponse):
            def _read_status(self):
                record["status_line_attempts"] += 1
                need(record["status_line_attempts"] == 1, "one_status_line_no_interim_loop")
                return super()._read_status()
        parsed = urllib.parse.urlsplit(URL)
        need(parsed.scheme == "https" and parsed.hostname == "huggingface.co"
             and parsed.port is None and not parsed.query and not parsed.fragment
             and parsed.username is parsed.password is None, "fixed_unsigned_original_URL")
        connection = http.client.HTTPSConnection("huggingface.co", port=443, timeout=10,
                                                 context=context)
        connection.response_class = OneResponse
        tick(WORK)
        record["request_attempts"] = 1
        connection.request("GET", parsed.path, headers={"Host": "huggingface.co",
            "Accept-Encoding": "identity", "User-Agent": "hepta-fixed-minilm-inputs/2",
            "Range": RANGE, "Connection": "close"})
        tick(WORK)
        response = connection.getresponse()
        record["response_status"] = response.status
        tick(WORK)
        need(response.status == 302, "single_original_302_response")
        locations = response.headers.get_all("Location", [])
        record["location_count"] = len(locations)
        need(len(locations) == 1, "one_location_only")
        record["location"] = project_location(locations[0])
    except BaseException as error:
        failure(error, "observe")
    finally:
        if response is not None:
            try:
                response.close()
                record["response_closed"] = True
            except BaseException as error:
                failure(error, "response_close")
        if connection is not None:
            try:
                connection.close()
                record["connection_closed"] = True
            except BaseException as error:
                failure(error, "connection_close")
        if parser_before is not None:
            http.client._MAXLINE, http.client._MAXHEADERS = parser_before
            record["parser_limits_restored"] = ((http.client._MAXLINE, http.client._MAXHEADERS)
                                                == parser_before)
        for name, args in inputs.items():
            try:
                actual = read_identity(args[0], FINAL, args[1], args[2])
                record["inputs_after"][name] = actual
                need(actual == record["inputs_before"].get(name), "unchanged_input_after")
            except BaseException as error:
                failure(error, "input_after")
        record["cleanup_errors"].extend(CLEANUP)
        record["IO"] = dict(IO)
        record["elapsed_ns"] = int((time.monotonic() - START) * 1000000000)
        record["complete"] = bool(record["first_error"] is None and not record["cleanup_errors"]
            and record["request_attempts"] == 1 and record["response_status"] == 302
            and record["location_count"] == 1 and record["location"] is not None
            and record["response_closed"] and record["connection_closed"]
            and record["parser_limits_restored"]
            and record["inputs_before"] == record["inputs_after"])
        encoded = (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        need(len(encoded) <= 16384, "bounded_redacted_result")
        sys.stdout.buffer.write(encoded)
        sys.stdout.buffer.flush()
    return 0 if record["complete"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
