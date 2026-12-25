"""Offline checks for bounded RECORD extraction and full repeat-stream identity."""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import time
import zipfile

p = argparse.ArgumentParser()
p.add_argument("--source", required=True)
p.add_argument("--output", required=True)
args = p.parse_args()
source = Path(args.source).read_bytes()
spec = importlib.util.spec_from_file_location("record_window_candidate", args.source)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
out = Path(args.output)
out.mkdir(parents=True, exist_ok=False)
cases = []
name = "demo-1.0.dist-info/RECORD"
record = b"demo/data.txt,sha256=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA,3\ndemo-1.0.dist-info/RECORD,,\n"

def wheel(first=False, method=zipfile.ZIP_STORED, duplicate=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        if first:
            z.writestr(name, record, compress_type=method)
        z.writestr("demo/filler.bin", b"x" * (m.TAIL + 1024), compress_type=zipfile.ZIP_STORED)
        if not first:
            z.writestr(name, record, compress_type=method)
        if duplicate:
            z.writestr("other-1.0.dist-info/RECORD", b"a,,\n")
    return stream.getvalue()

def verify(blob, reader=True):
    calls = []
    def window(offset, length):
        calls.append([offset, length])
        return blob[offset:offset + length]
    assert m.extract_record(blob[-m.TAIL:], len(blob), window if reader else None) == (name, record)
    return calls

def case(label, call, rejection=None):
    try:
        value = call()
        assert rejection is None, "expected rejection: " + str(rejection)
        cases.append({"name": label, "passed": True, "result": value})
    except Exception as error:
        cases.append({"name": label, "passed": rejection is not None and str(error) == rejection,
                      "expected": rejection, "actual_type": type(error).__name__, "actual": str(error)})

def alter(blob, field_offset, fmt, value, local=False):
    data = bytearray(blob)
    end = data.rfind(b"PK\x05\x06")
    cd = struct.unpack_from("<L", data, end + 16)[0]
    while cd < end:
        fields = struct.unpack_from("<4s6H3L5H2L", data, cd)
        found = data[cd + 46:cd + 46 + fields[10]].decode()
        if found == name:
            struct.pack_into(fmt, data, (fields[16] if local else cd) + field_offset, value)
            return bytes(data)
        cd += 46 + fields[10] + fields[11] + fields[12]
    raise AssertionError("fixture RECORD missing")

late, early = wheel(), wheel(True)
case("stored_tail_no_second_stream", lambda: verify(late, False))
case("deflated_tail", lambda: verify(wheel(False, zipfile.ZIP_DEFLATED), False))
case("stored_before_tail", lambda: verify(early))
case("deflated_before_tail", lambda: verify(wheel(True, zipfile.ZIP_DEFLATED)))
case("missing_reader_rejected", lambda: verify(early, False), "official_record_tail_bound")
case("short_window_rejected", lambda: m.extract_record(early[-m.TAIL:], len(early), lambda o, n: early[o:o+n-1]), "official_record_window_exact_bytes")
case("mutable_window_rejected", lambda: m.extract_record(early[-m.TAIL:], len(early), lambda o, n: bytearray(early[o:o+n])), "official_record_window_exact_bytes")
case("crc_mismatch_rejected", lambda: verify(alter(late, 16, "<L", 0)), "official_record_length_crc")
case("encrypted_entry_rejected", lambda: verify(alter(late, 8, "<H", 1)), "official_cd_entry_bounds")
case("expansion_cap_preserved", lambda: verify(alter(late, 24, "<L", m.RECORD_CAP + 1)), "official_record_extent_bound")
case("compressed_cap_preserved", lambda: verify(alter(late, 20, "<L", m.TAIL + 1)), "official_record_extent_bound")
case("local_header_rejected", lambda: verify(alter(late, 0, "<4s", b"FAIL", True)), "official_record_local_header")
case("body_extent_rejected", lambda: verify(alter(late, 28, "<H", 65535, True)), "official_record_body_extent")
case("multiple_records_rejected", lambda: verify(wheel(duplicate=True)), "one_official_record")
case("truncated_eocd_rejected", lambda: verify(late[:-1]), "official_zip_eocd")
bad_method = alter(alter(late, 10, "<H", 99), 8, "<H", 99, True)
case("compression_rejected", lambda: verify(bad_method), "official_record_deflate_only")

class Response:
    status = 200
    def __init__(self, body, size):
        self.body, self.closed = io.BytesIO(body), False
        self.headers = {"Content-Length": str(size)}
    def geturl(self):
        return "https://files.pythonhosted.org/fixed.whl"
    def read(self, n):
        return self.body.read(n)
    def close(self):
        self.closed = True

class Opener:
    def __init__(self, response):
        self.response = response
    def open(self, request, timeout):
        return self.response

def repeat(actual=b"abcdefgh", expected=b"abcdefgh", declared=8, offset=2, length=3, cap=None):
    events = []
    obj = m.OfficialWheels(out / ("http_" + str(len(cases))), time.monotonic() + 10, events.append)
    response = Response(actual, declared)
    obj.opener = Opener(response)
    selected = {"url": response.geturl(), "size": 8, "sha256": hashlib.sha256(expected).hexdigest()}
    previous = m.TOTAL_CAP
    try:
        if cap is not None:
            m.TOTAL_CAP = cap
        value = obj._verified_window(selected, 8, offset, length)
        assert value == expected[offset:offset+length]
        assert len(obj.requests) == 1 and obj.requests[0]["body_bytes"] == len(actual)
        assert obj.wire_bytes == len(actual) and events[0]["event"] == "official_record_window_verified"
        return {"retained": len(value), "wire_bytes": obj.wire_bytes, "requests": len(obj.requests)}
    finally:
        m.TOTAL_CAP = previous
        assert response.closed or not obj.requests

case("whole_stream_verified_and_counted", repeat)
case("mutation_outside_window_rejected", lambda: repeat(expected=b"abcdefgX"), "official_repeat_complete_wheel_sha256")
case("repeat_length_rejected", lambda: repeat(declared=9), "official_repeat_wheel_same_length")
case("repeat_truncation_rejected", lambda: repeat(actual=b"abc"), "official_truncated_body")
case("repeat_extra_body_rejected", lambda: repeat(actual=b"abcdefghi"), "official_extra_body")
case("total_wire_cap_preserved", lambda: repeat(cap=7), "official_total_wire_cap")
case("negative_offset_rejected", lambda: repeat(offset=-1), "official_record_window_bound")
case("bool_offset_rejected", lambda: repeat(offset=True), "official_record_window_bound")
case("oversized_window_rejected", lambda: repeat(length=m.TAIL + 2 * 65535 + 31), "official_record_window_bound")
assert Path(args.source).read_bytes() == source
result = {"schema": "hepta.official-record-window.offline-qualification.v1", "cases": cases,
          "passed": all(x["passed"] for x in cases), "source_sha256": hashlib.sha256(source).hexdigest(),
          "network_requests": 0, "model_calls": 0, "source_unchanged": True}
(out / "RESULT.json").write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
print(json.dumps({"passed": result["passed"], "cases": len(cases), "failures": [x for x in cases if not x["passed"]]}))
raise SystemExit(0 if result["passed"] else 1)
