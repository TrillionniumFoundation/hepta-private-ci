"""Fixed v4 independent-record wire format. No model or QP implementation."""
import hashlib
import json
import re
import struct

MAGIC=b"GTQPF4\r\n"
HEADER=struct.Struct("<8sB3xIQQQ32s32s")
METADATA_CAP=2048
RAW_RECORD_CAP=64<<20
PHYSICAL_ROLE_CAP=256<<20
PHYSICAL_CHANNEL_CAP=64<<20
LOGICAL_ROLE_CAP=1<<30
LOGICAL_CHANNEL_CAP=64<<20
FRAME_COUNT_CAP=1<<20
CHANNEL_COUNT_CAP=33
FRAME_CAP=HEADER.size+METADATA_CAP+RAW_RECORD_CAP
WIRE_SCHEMA="hepta.qp-record-frame.v4"


def positive_limit(value,maximum,allow_zero=False):
    if type(value) is not int or value<0 or (value==0 and not allow_zero) or value>maximum:
        raise ValueError("A fixed bounded integer limit is required")
    return value


def channel_name(value):
    if type(value) is not str or re.fullmatch("[a-z0-9_-]{1,128}",value) is None:
        raise ValueError("Fixed safe channel name required")
    return value


def artifact_name(value):
    if (type(value) is not str or not value or len(value)>256 or "\\" in value
            or value.startswith("/") or any(ord(c)<32 for c in value)
            or any(p in ("",".","..") for p in value.split("/"))
            or value in ("journal.jsonl","records.hqf")):
        raise ValueError("Safe distinct logical artifact name required")
    return value


def metadata_bytes(value):
    if type(value) is not dict or set(value)!={"channel","kind","name","record_index","event_sequence"}:
        raise ValueError("Exact frame metadata fields required")
    channel_name(value["channel"])
    for key in ("record_index","event_sequence"):
        if type(value[key]) is not int or not 0<=value[key]<FRAME_COUNT_CAP:
            raise ValueError("Bounded local record/event sequence required")
    if value["kind"]=="event":
        if value["name"]!="journal.jsonl":
            raise ValueError("An event belongs to the logical journal")
    elif value["kind"]=="artifact":
        artifact_name(value["name"])
    else:
        raise ValueError("Unknown frame kind")
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,
                    separators=(",",":"))+"\n").encode("utf-8")
    if len(raw)>METADATA_CAP:
        raise ValueError("Frame metadata cap")
    return raw


def digest(raw):
    return hashlib.sha256(raw).digest()


def environment_identity():
    import sys
    import zlib
    from pathlib import Path
    path=Path(zlib.__file__).resolve()
    return {"wire_schema":WIRE_SCHEMA,"python":sys.version,
        "zlib_version":zlib.ZLIB_VERSION,"zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
        "zlib_extension_path":str(path),"zlib_extension_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "zlib_level":1,"zlib_wbits":15,"cross_record_dictionary":False,
        "raw_fallback_if_compressed_not_smaller":True}
