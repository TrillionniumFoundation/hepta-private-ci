"""Lossless bounded semantic shards; the one-MiB control limit stays unchanged."""
import hashlib
import json
import os
from pathlib import Path
import stat

from .native_renewal import durable_json, require

CONTROL_BYTES = 1024*1024
SHARD_BYTES = 128*1024
TOTAL_BYTES = 32*1024*1024
MAX_ENTRIES = 2048
LOGICAL_SCHEMA = "hepta.hcsn.state-router.semantic-trace.v1"
INDEX_SCHEMA = "hepta.hcsn.state-router.semantic-shards.v1"
SHARD_SCHEMA = "hepta.hcsn.state-router.semantic-shard.v1"
EXCLUDED = ["fresh owner label", "host/process/path", "all measured timing intervals"]


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def identity(status):
    return status.st_dev, status.st_ino, status.st_nlink, status.st_size, status.st_mtime_ns


def _read(path, limit, expected_bytes=None, expected_sha=None):
    require(type(limit) is int and 0 < limit <= CONTROL_BYTES, "semantic read bound")
    if expected_bytes is not None:
        require(type(expected_bytes) is int and 0 < expected_bytes <= limit, "semantic frozen byte bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= limit,
                "semantic file size or identity")
        require(expected_bytes is None or before.st_size == expected_bytes, "semantic frozen file size")
        raw = handle.read(before.st_size+1)
        after = os.fstat(handle.fileno())
        current = path.stat(follow_symlinks=False)
        require(identity(before) == identity(after) == identity(current), "semantic path changed during read")
    require(len(raw) == before.st_size and
            (expected_sha is None or hashlib.sha256(raw).hexdigest() == expected_sha), "semantic bytes differ")
    value = json.loads(raw)
    require(encoded(value) == raw, "semantic noncanonical JSON")
    return value, raw, identity(before)


def _payload(payload):
    require(type(payload) is dict and set(payload) == {"schema","entries","excluded_metadata","raw_metadata_retained"}
            and payload["schema"] == LOGICAL_SCHEMA and list(payload["excluded_metadata"]) == EXCLUDED
            and payload["raw_metadata_retained"] is True, "semantic logical header")
    entries = payload["entries"]
    require(type(entries) is list and 1 <= len(entries) <= MAX_ENTRIES, "semantic entry count")
    raws, total = [], 0
    for entry in entries:
        require(type(entry) is dict and set(entry) == {"kind","data"} and type(entry["kind"]) is str
                and 0 < len(entry["kind"]) <= 64, "semantic entry shape")
        raw = encoded(entry)[:-1]
        total += len(raw)+1
        require(len(raw) <= SHARD_BYTES-256 and total <= TOTAL_BYTES-CONTROL_BYTES,
                "semantic entry or total data bound")
        raws.append(raw)
    return raws


def _unchanged(seen):
    for path, expected in seen:
        require(identity(path.stat(follow_symlinks=False)) == expected,
                "semantic file changed before complete readback")


def read_trace(path):
    """Return the complete old logical object, whether stored directly or as shards."""
    path = Path(path)
    index, index_raw, index_identity = _read(path, CONTROL_BYTES)
    seen = [(path, index_identity)]
    require(type(index) is dict, "semantic control object")
    if index.get("schema") == LOGICAL_SCHEMA:
        _payload(index)
        _unchanged(seen)
        return index, index_raw
    require(type(index) is dict and set(index) == {"schema","logical_schema","entries","excluded_metadata",
            "raw_metadata_retained","shards","shard_bytes","canonical_logical_bytes","canonical_logical_sha256"}
            and index.get("schema") == INDEX_SCHEMA and index.get("logical_schema") == LOGICAL_SCHEMA
            and index.get("excluded_metadata") == EXCLUDED and index.get("raw_metadata_retained") is True,
            "semantic shard index header")
    require(type(index.get("entries")) is int and 1 <= index["entries"] <= MAX_ENTRIES
            and type(index.get("shards")) is list and 1 <= len(index["shards"]) <= MAX_ENTRIES,
            "semantic index count bound")
    require(type(index.get("canonical_logical_bytes")) is int
            and 0 < index["canonical_logical_bytes"] <= TOTAL_BYTES, "semantic logical size bound")
    require(type(index["shard_bytes"]) is int and 0 < index["shard_bytes"] <= TOTAL_BYTES,
            "semantic total shard bytes")
    require(type(index["canonical_logical_sha256"]) is str and len(index["canonical_logical_sha256"]) == 64
            and all(c in "0123456789abcdef" for c in index["canonical_logical_sha256"]),
            "semantic logical digest")
    entries, total = [], 0
    for ordinal, item in enumerate(index["shards"]):
        require(type(item) is dict and set(item) == {"path","bytes","sha256","first_entry","entries"}
                and item["path"] == f"SEMANTIC.{ordinal:04d}.json"
                and type(item["first_entry"]) is int and item["first_entry"] == len(entries)
                and type(item["entries"]) is int and 1 <= item["entries"] <= MAX_ENTRIES-len(entries),
                "semantic shard path or sequence")
        require(type(item["bytes"]) is int and 0 < item["bytes"] <= SHARD_BYTES
                and total+item["bytes"] <= TOTAL_BYTES, "semantic frozen cumulative byte bound")
        require(type(item["sha256"]) is str and len(item["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in item["sha256"]), "semantic shard digest")
        part_path = path.parent/item["path"]
        part, raw, version = _read(part_path, SHARD_BYTES, item["bytes"], item["sha256"])
        seen.append((part_path, version))
        require(type(part) is dict and set(part) == {"schema","ordinal","first_entry","entries"}
                and part["schema"] == SHARD_SCHEMA and type(part["ordinal"]) is int
                and part["ordinal"] == ordinal and type(part["first_entry"]) is int
                and part["first_entry"] == len(entries)
                and type(part["entries"]) is list and len(part["entries"]) == item["entries"],
                "semantic shard body")
        entries.extend(part["entries"])
        total += len(raw)
    require(len(entries) == index["entries"] and total == index["shard_bytes"], "semantic complete counts")
    payload = dict(schema=LOGICAL_SCHEMA, entries=entries, excluded_metadata=EXCLUDED, raw_metadata_retained=True)
    _payload(payload)
    body = encoded(payload)
    require(len(body) == index["canonical_logical_bytes"] and
            hashlib.sha256(body).hexdigest() == index["canonical_logical_sha256"], "semantic logical value binding")
    _unchanged(seen)
    return payload, index_raw


def write_trace(directory, payload):
    """Create bounded data shards first, then the bounded index; no overwrite/retry."""
    directory = Path(directory)
    require(not os.path.lexists(directory/"SEMANTIC.json")
            and not tuple(directory.glob("SEMANTIC.*.json")), "semantic destination already has a prefix")
    entry_raws = _payload(payload)
    body = encoded(payload)
    require(len(body) <= TOTAL_BYTES, "semantic logical data bound")
    canonical = json.loads(body)
    shards, total, first = [], 0, 0

    def publish(entries):
        nonlocal total, first
        ordinal = len(shards)
        part = dict(schema=SHARD_SCHEMA, ordinal=ordinal, first_entry=first, entries=entries)
        raw = encoded(part)
        require(len(raw) <= SHARD_BYTES and total+len(raw) <= TOTAL_BYTES, "semantic shard publication bound")
        name = f"SEMANTIC.{ordinal:04d}.json"
        durable_json(directory/name, part)
        shards.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                           first_entry=first, entries=len(entries)))
        first += len(entries)
        total += len(raw)

    chunk, chunk_size = [], 0
    for entry, entry_raw in zip(payload["entries"], entry_raws):
        empty_size = len(encoded(dict(schema=SHARD_SCHEMA, ordinal=len(shards), first_entry=first, entries=[])))
        projected = empty_size+chunk_size+len(entry_raw)+len(chunk)
        if chunk and projected > SHARD_BYTES:
            publish(chunk)
            chunk, chunk_size = [], 0
        chunk.append(entry)
        chunk_size += len(entry_raw)
    if chunk:
        publish(chunk)
    index = dict(schema=INDEX_SCHEMA, logical_schema=LOGICAL_SCHEMA, entries=len(canonical["entries"]),
        excluded_metadata=EXCLUDED, raw_metadata_retained=True, shards=shards, shard_bytes=total,
        canonical_logical_bytes=len(body), canonical_logical_sha256=hashlib.sha256(body).hexdigest())
    path = directory/"SEMANTIC.json"
    durable_json(path, index)
    returned, index_raw = read_trace(path)
    require(returned == canonical, "full semantic object readback differs")
    return dict(path=path.name, entries=len(canonical["entries"]), bytes=len(index_raw),
        sha256=hashlib.sha256(index_raw).hexdigest(), format="bounded-shards-v1",
        canonical_logical_bytes=len(body), canonical_logical_sha256=hashlib.sha256(body).hexdigest(),
        shard_count=len(shards), shard_bytes=total, maximum_shard_bytes=SHARD_BYTES,
        control_limit=CONTROL_BYTES, total_data_limit=TOTAL_BYTES)
