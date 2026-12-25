"""Lossless online records indexed by frozen policy slot, independent of offline I/O."""
import gzip
import io
import json

from freeze_decisions import need, sha
from .artifact_io import MAX_DECODED, MAX_PARTS, PART_BYTES, original_path, same_identity, unique_object


def load_online_record(root, entry, manifest_files):
    index, slot, action = entry["packet_index"], entry["slot"], entry["action"]
    need(type(index) is int and 64 <= index <= 95 and type(slot) is int and 0 <= slot < 96, "online input and slot domains")
    need(slot // 3 == index - 64 and action in ("initial", "refine")
         and entry["experimental_split"] == "sealed_test", "online packet-slot split binding")
    ordinal = 2*slot + (action == "refine")
    need(type(entry["record_ordinal"]) is int and entry["record_ordinal"] == ordinal, "online observed branch ordinal")
    artifact = entry["record_artifact"]
    need(artifact["schema"] == "hepta.ndu.gzip-json-record-parts.v1" and artifact["compression"] == "gzip", "online lossless record schema")
    parts = artifact["parts"]
    need(1 <= len(parts) <= MAX_PARTS, "bounded online record parts")
    buffers = []
    for offset, part in enumerate(parts):
        name = f"RECORD_{ordinal:03d}.json.gz.part{offset:03d}"
        need(part["name"] == name and name in manifest_files and type(part["bytes"]) is int
             and 0 < part["bytes"] <= PART_BYTES, "ordered online parts")
        path = original_path(root, name)
        need(path.stat().st_size == part["bytes"], "online part length before read")
        raw = path.read_bytes()
        observed = {"bytes": len(raw), "sha256": sha(raw)}
        same_identity(observed, part, "online part")
        same_identity(observed, manifest_files[name], "online part versus originals")
        buffers.append(raw)
    compressed = b"".join(buffers)
    need(len(compressed) == artifact["compressed_bytes"] and sha(compressed) == artifact["compressed_sha256"], "complete online compressed record")
    limit = artifact["decoded_bytes"]
    need(type(limit) is int and 0 < limit <= MAX_DECODED, "bounded online decoded record")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as handle:
        decoded = handle.read(limit + 1)
    need(len(decoded) == limit and sha(decoded) == artifact["decoded_sha256"], "complete online decoded record")
    def invalid_constant(value):
        raise ValueError("non-JSON online constant " + value)
    row = json.loads(decoded, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    roles = ("packet_index", "experimental_split", "action", "slot", "policy", "record_ordinal")
    need(type(row) is dict and all(row[key] == entry[key] for key in roles), "online record/index role binding")
    return row
