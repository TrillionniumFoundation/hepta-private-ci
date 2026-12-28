"""Bounded saved-byte operations; no service or scientific execution."""
from pathlib import Path
import hashlib
import json
import os
import re

MAX_DOCUMENT = 8 << 20

def require(ok, message):
    if type(ok) is not bool or not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf8")

def parse(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_DOCUMENT, "bounded complete JSON bytes")
    def unique(items):
        out = {}
        for key, value in items:
            if key in out: raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    def bad(value): raise ValueError("nonfinite JSON: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)

def same(left, right):
    return json_bytes(left) == json_bytes(right)

def read(path, wanted=None, cap=MAX_DOCUMENT):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink(), "explicit regular original")
    before = p.stat()
    require(before.st_size <= cap, "saved original byte cap")
    raw = p.read_bytes(); after = p.stat()
    require((before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            and len(raw) == before.st_size, "unchanged complete original")
    if wanted is not None:
        require(pin(raw) == {k: wanted[k] for k in ("bytes", "sha256")}, "original bytes/SHA")
    return raw

def write_new(path, raw):
    p = Path(path); require(type(raw) is bytes, "write bytes")
    with p.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(p.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try: os.fsync(fd)
    finally: os.close(fd)
    require(p.read_bytes() == raw, "new file full readback")
    return pin(raw)

def service(raw):
    """Unwrap original text transport, never reserialize artifact content."""
    value = parse(raw)
    if type(value) is dict and "content" in value and "contract_version" not in value:
        blocks = value["content"]
        require(type(blocks) is list and value.get("isError") is not True, "text transport")
        texts = [x["text"] for x in blocks if type(x) is dict and x.get("type") == "text"]
        require(bool(texts) and all(type(x) is str for x in texts), "original text body")
        value = parse("\n".join(texts).encode("utf8"))
    require(type(value) is dict, "official object")
    return value

def artifact_ref(value):
    if type(value) is not dict or set(value) != {"id", "sha256", "uri"}: return False
    return (type(value["id"]) is str and value["id"].startswith("a-")
        and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None
        and type(value["uri"]) is str and value["uri"].startswith("hia://artifacts/"))

def refs(value, pointer=""):
    out = []
    if artifact_ref(value): out.append({"pointer": pointer, "ref": value})
    elif type(value) is dict:
        for key, item in value.items():
            out.extend(refs(item, pointer + "/" + key.replace("~", "~0").replace("/", "~1")))
    elif type(value) is list:
        for i, item in enumerate(value): out.extend(refs(item, pointer + "/" + str(i)))
    return out
