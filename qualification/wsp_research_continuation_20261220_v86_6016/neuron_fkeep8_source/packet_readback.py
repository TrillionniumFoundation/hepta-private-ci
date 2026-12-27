"""After-only bounded original packet decoder. Never executes numerical code."""
from pathlib import Path
import base64
import hashlib
import json
import struct

HEADER = struct.Struct("<8sIIQ32s8s")

def need(ok, message):
    if not ok: raise ValueError(message)

def pin(raw): return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def complete(directory):
    directory = Path(directory)
    result_raw = (directory/"RESULT.json").read_bytes()
    index_raw = (directory/"EVIDENCE_INDEX.json").read_bytes()
    need(len(result_raw) <= 131072 and len(index_raw) <= 2 << 20, "bounded original controls")
    result, index = json.loads(result_raw), json.loads(index_raw)
    need(result["completed"] and result["all_output_bytes_read_back"] and result["runtime_after_verified"]
         and result["index"] == pin(index_raw) and index["part_count"] == 28
         and index["all_part_prefix_bytes_read_back"] and not index["poisoned"], "complete admitted original science")
    parts = []
    for number, item in enumerate(index["parts"]):
        need(item["name"] == "EVIDENCE_PART_%02d.bin" % number and item["readback_complete"], "fixed original part identity")
        raw = (directory/item["name"]).read_bytes()
        need(len(raw) <= 3932160 and pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "whole collected part")
        parts.append(raw)
    stream = b"".join(parts)
    need(len(parts) == 28 and len(stream) <= (24 << 20)+4608*(HEADER.size+120)
         and len(stream) == index["stream_actual_prefix_bytes"]
         and hashlib.sha256(stream).hexdigest() == index["stream_actual_prefix_sha256"], "whole original frame stream")
    output, offset = {}, 0
    need(index["completed_records"] == index["record_attempts"] == len(index["records"]) <= 4608, "all original frames")
    for ordinal, item in enumerate(index["records"]):
        need(offset+HEADER.size <= len(stream) and item["offset"] == offset and item["completed"], "complete indexed header")
        magic, number, nlen, size, digest, reserved = HEADER.unpack_from(stream, offset)
        offset += HEADER.size
        need(magic == b"HTAPF002" and number == ordinal and reserved == b"\0"*8
             and 0 < nlen <= 120 and size <= 2 << 20 and offset+nlen+size <= len(stream), "bounded original frame header")
        name = stream[offset:offset+nlen].decode("ascii"); offset += nlen
        body = stream[offset:offset+size]; offset += size
        need(name == item["name"] and name not in output and len(body) == item["bytes"]
             and hashlib.sha256(body).digest() == digest and digest.hex() == item["sha256"], "all frame payload bytes")
        obj = json.loads(body)
        if isinstance(obj, dict) and obj.get("schema") == "exact-raw-bytes-base64-v1":
            raw = base64.b64decode(obj["base64"], validate=True)
            need(obj["raw"] == {"name": name, **pin(raw), "complete": True} and len(raw) <= 1 << 20,
                 "exact reversible original raw bytes")
            output[name] = raw
        else: output[name] = body
    need(offset == len(stream), "no omitted or appended stream bytes")
    return output, result_raw, index_raw
