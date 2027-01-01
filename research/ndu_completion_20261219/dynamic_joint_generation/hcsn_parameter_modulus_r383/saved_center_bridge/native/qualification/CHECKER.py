"""Finite independent gzip/JSON byte checks for the saved-center journal codec."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback
import types
import zlib
from fractions import Fraction as Q

for key, limits in (("CPU", (60, 65)), ("AS", (536870912, 536870912)),
                    ("FSIZE", (4194304, 4194304)), ("NOFILE", (64, 64)), ("CORE", (0, 0))):
    resource.setrlimit(getattr(resource, "RLIMIT_"+key), limits)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.umask(0o077)
begun = time.monotonic()
root = Path("/tmp/ndu-r385-stored-gzip-crosscheck-282018-v1")
root.mkdir(mode=0o700, exist_ok=False)
pin = lambda raw: dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
incoming = sys.stdin.buffer.read(65537)
if len(incoming) > 65536:
    raise ValueError("bounded source-only input")
spec = json.loads(incoming)
source = sys.orig_argv[-1].encode()
if pin(source) != spec["checker_pin"]:
    raise ValueError("checker pin")
def save(name, raw):
    if len(raw) > 4194304:
        raise ValueError("bounded retained output")
    fd = os.open(root/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("no write progress")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if (root/name).read_bytes() != raw:
        raise ValueError("full retained output equality")
    return pin(raw)
def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
save("CHECKER.py", source)
for name, row in spec["modules"].items():
    raw = row["text"].encode()
    if pin(raw) != {k:row[k] for k in ("bytes", "sha256")}:
        raise ValueError("fixed module pin")
    save(name+".py", raw)
binary = Path(sys.executable).resolve()
interpreter = pin(binary.read_bytes())
trace = dict(schema="hepta.stored-gzip-crosscheck.trace.v1", cases=[], first_error=None)
result = dict(schema="hepta.stored-gzip-crosscheck.result.v1", status="STARTED",
              checker=pin(source), module_pins={k:{x:v[x] for x in ("bytes","sha256")}
                                              for k,v in spec["modules"].items()},
              interpreter_path=str(binary), interpreter_before=interpreter,
              started=0, completed=0, passed=0, planned=14,
              actual_model_calls=0, actual_private_input_reads=0, actual_provider_calls=0,
              scope="finite codec boundary checks; no source-model trajectory execution")
def require(value, message):
    if not value:
        raise AssertionError(message)
def wire_bytes(row):
    parts = []
    for part in row["parts"]:
        path = root/part["name"]
        first = path.stat()
        raw = path.read_bytes()
        last = path.stat()
        require((first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
                (last.st_dev, last.st_ino, last.st_size, last.st_mtime_ns, last.st_ctime_ns),
                "segment stable during independent readback")
        require(pin(raw) == dict(bytes=part["bytes"], sha256=part["sha256"]) and
                len(raw) <= 4194304 and part["status"] == "COMPLETE" and
                part["file_synced"] and part["directory_synced"], "complete segment byte identity")
        parts.append(raw)
    return b"".join(parts)
def check_complete(row, raw):
    wire = wire_bytes(row)
    require(gzip.decompress(wire) == raw, "stdlib gzip recovers every source byte")
    require(pin(wire) == dict(bytes=row["physical_bytes"],sha256=row["physical_sha256"]) and
            pin(raw) == dict(bytes=row["logical_bytes"],sha256=row["logical_sha256"]),
            "independent complete wire and logical identities")
    require(wire[:10] == bytes.fromhex("1f8b08000000000000ff"), "fixed gzip header")
    offset, decoded, blocks = 10, bytearray(), 0
    while True:
        head = wire[offset]
        length, inverse = struct.unpack("<HH", wire[offset+1:offset+5])
        require(head in (0,1) and length ^ inverse == 65535, "stored-block header/complement")
        offset += 5
        decoded.extend(wire[offset:offset+length])
        offset += length
        blocks += 1
        if head:
            require(length == 0, "final empty stored block")
            break
        require(length > 0, "nonfinal nonempty block")
    crc, size = struct.unpack("<II", wire[offset:offset+8])
    require(offset+8 == len(wire) and bytes(decoded) == raw and
            crc == zlib.crc32(raw) & 0xffffffff and size == len(raw) & 0xffffffff,
            "independent stored-block parse and trailer")
    data_blocks = (len(raw)+65534)//65535
    require(blocks == data_blocks+1 == row["complete_stored_blocks"] and
            len(wire) == len(raw)+5*data_blocks+23, "exact codec overhead")
    require(len(row["parts"]) == (len(wire)+4194303)//4194304, "exact physical split count")
    return dict(logical=pin(raw), physical=pin(wire), parts=len(row["parts"]),
                independent_gzip_equal=True, independent_block_parse_equal=True)
def start_case(name):
    row = dict(name=name,status="STARTED",stream={})
    trace["cases"].append(row)
    result["started"] += 1
    return row
def passed(row, status="PASS"):
    row["status"] = status
    result["completed"] += 1
    result["passed"] += 1
try:
    for name in ("bridge_native_io", "bridge_native_stream"):
        module = types.ModuleType(name)
        module.__file__ = str(root/(name+".py"))
        sys.modules[name] = module
        exec(compile(spec["modules"][name]["text"],module.__file__,"exec"),module.__dict__)
    codec = sys.modules["bridge_native_stream"]
    budget = codec.Budget()
    boundary = 4194304-5*64-23
    lengths = (0,1,65534,65535,65536,131070,131071,boundary-1,boundary,boundary+1)
    pattern = bytes(range(256))
    for index, length in enumerate(lengths):
        row = start_case("bytes_%02d" % index)
        raw = (pattern*((length+255)//256))[:length]
        sink = codec.StoredGzip(root,"BYTES_%02d" % index,budget,row["stream"])
        sink.start()
        sink.feed(b"")
        offset, calls = 0, 0
        chunks = (1,17,65534,65535,65536)
        while offset < length:
            size = min(chunks[calls % len(chunks)], length-offset)
            sink.feed(raw[offset:offset+size]); offset += size; calls += 1
        sink.finish()
        row.update(length=length,feed_calls=calls,**check_complete(row["stream"],raw))
        passed(row)
    for index, length in enumerate((5,70000)):
        row = start_case("intentional_prefix_%d" % index)
        raw = (pattern*((length+255)//256))[:length]
        sink = codec.StoredGzip(root,"PREFIX_%d" % index,budget,row["stream"])
        sink.start(); sink.feed(raw); sink.fail(ValueError("intentional finite prefix check"))
        wire = wire_bytes(row["stream"])
        require(row["stream"]["status"] == "FAILED" and
                row["stream"]["logical_bytes_accepted"] == length and
                row["stream"]["physical_bytes_written"] == len(wire) and
                row["stream"]["physical_prefix_sha256"] == pin(wire)["sha256"] and
                row["stream"]["logical_prefix_sha256"] == pin(raw)["sha256"] and
                row["stream"]["pending_buffer_bytes_not_a_written_offset"] == length % 65535,
                "failed prefix separates accepted and physically written bytes")
        try:
            gzip.decompress(wire)
        except (EOFError, OSError, zlib.error) as error:
            row["independent_decode_refusal"] = type(error).__name__
        else:
            raise AssertionError("incomplete gzip accepted as complete")
        row.update(logical_prefix=pin(raw),physical_prefix=pin(wire))
        passed(row,"EXPECTED_INCOMPLETE_PREFIX")
    row = start_case("exact_json_tree")
    value = dict(rational=Q(-7,13),raw=b"\x00\xff",large=-(1<<90),unicode="轨迹",
                 nested=(None,True,3,[Q(0),b""]))
    expected = dict(rational=dict(denominator_hex="0xd",numerator_hex="-0x7"),
                    raw=dict(bytes_hex="00ff"),large=dict(integer_hex=hex(-(1<<90))),
                    unicode="轨迹",
                    nested=[None,True,3,[dict(denominator_hex="0x1",numerator_hex="0x0"),
                                        dict(bytes_hex="")]])
    codec.retain_stream(root,"EXACT_JSON",value,budget,row["stream"])
    raw = (json.dumps(expected,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode("ascii")
    row.update(**check_complete(row["stream"],raw))
    passed(row)
    row = start_case("unsupported_float")
    try:
        codec.retain_stream(root,"BAD_FLOAT",[1,float("nan")],budget,row["stream"])
    except TypeError as error:
        require(row["stream"]["status"] == "FAILED" and "logical_bytes" not in row["stream"],
                "unsupported object never claims complete artifact")
        row["expected_error"] = type(error).__name__
    else:
        raise AssertionError("unsupported float accepted")
    wire = wire_bytes(row["stream"])
    require(row["stream"]["physical_prefix_sha256"] == pin(wire)["sha256"],"partial error prefix hash")
    passed(row,"EXPECTED_TYPE_REFUSAL")
    result["budget"] = budget.report()
    require(result["started"] == result["completed"] == result["passed"] == 14,
            "all fixed finite cases")
    require(budget.streams == 14 and "torch" not in sys.modules and "numpy" not in sys.modules,
            "codec only")
    result["status"] = "PASS"
except BaseException as error:
    result["status"] = "FAILED"
    trace["first_error"] = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
finally:
    result["source_after"] = {name:pin((root/(name+".py")).read_bytes()) for name in spec["modules"]}
    result["interpreter_after"] = pin(binary.read_bytes())
    if result["source_after"] != result["module_pins"] or result["interpreter_after"] != interpreter:
        result["status"] = "FAILED"
        result["identity_error"] = "source or interpreter changed"
    result["elapsed_seconds"] = time.monotonic()-begun
    result["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["first_error"] = trace["first_error"]
    result["trace"] = save("TRACE.json",encode(trace))
    result_pin = save("RESULT.json",encode(result))
    fd = os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(dict(status=result["status"],directory=str(root),result=result_pin,
                          trace=result["trace"],passed=result["passed"],
                          first_error=trace["first_error"]),sort_keys=True),flush=True)
raise SystemExit(0 if result["status"] == "PASS" else 1)
