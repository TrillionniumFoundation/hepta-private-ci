"""Assemble already-read pinned Q2 bytes and verify raw ZIP data only."""
import base64
import hashlib
import io
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path("/tmp/hepta_ndu_20261217")
INDEX = ROOT / "Q2_XZ_TRANSFER_INDEX.json"
CHUNKS = ROOT / "q2_xz_chunks"
XZ = ROOT / "q2_fixed_feedback_head_originals_148.received.zip.xz"
ZIP = ROOT / "q2_fixed_feedback_head_originals_148.received.zip"
REPORT = ROOT / "Q2_XZ_ASSEMBLY_AND_ZIP_CRC.json"

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def bounded(path, cap):
    need(path.is_file() and not path.is_symlink(), "regular local data path")
    data = path.read_bytes()
    need(len(data) <= cap, "bounded local data")
    return data

def save_exact(path, raw):
    if path.exists():
        need(bounded(path, len(raw)) == raw, "existing data output must be identical")
    else:
        with path.open("xb") as stream:
            need(stream.write(raw) == len(raw), "complete local write")
            stream.flush()
            os.fsync(stream.fileno())

idx = json.loads(bounded(INDEX, 1 << 20))
h = idx["handoff"]
need(h["size"] == 10622648 and h["chunks"] == 163 and h["chunk_bytes"] == 65535,
     "fixed exact reception size and schedule")
rows = {r["index"]: r for r in idx["records"]}
need(len(rows) == len(idx["records"]) == 163 and set(rows) == set(range(163)),
     "all unique exact chunk indices")
parts, observed = [], []
for i in range(163):
    record = rows[i]
    encoded = bounded(CHUNKS / f"{i:04d}.b64", 90000).rstrip(b"\n")
    need(b"\r" not in encoded and b"\n" not in encoded, "canonical one-line base64 data")
    raw = base64.b64decode(encoded, validate=True)
    need(base64.b64encode(raw) == encoded, "canonical base64 encoding")
    native = json.loads(bounded(CHUNKS / f"{i:04d}.native.json", 200000))
    need(native.get("isError") is False, "successful native read result")
    obj = native.get("structuredContent")
    if obj is None:
        texts = [x["text"] for x in native["content"] if x["type"] == "text"]
        need(len(texts) == 1, "one full native JSON text")
        obj = json.loads(texts[0])
    offset, size = i*65535, min(65535, h["size"]-i*65535)
    sha = hashlib.sha256(raw).hexdigest()
    need(obj["data_base64"].encode("ascii") == encoded, "native bytes preserved")
    need(obj["path"] == h["path"] and obj["version"] == h["version"]
         and obj["size"] == h["size"] and obj["offset"] == offset
         and obj["next_offset"] == offset+size
         and obj["eof"] is (i == 162) and len(raw) == size
         and obj["chunk_sha256"] == sha, "exact pinned chunk identity")
    need(record == {"index": i, "offset": offset, "bytes": size,
         "chunk_sha256": sha, "version": h["version"],
         "next_offset": offset+size, "eof": i == 162}, "index agrees with original read")
    parts.append(raw)
    observed.append(record)
xz = b"".join(parts)
need(identity(xz) == {"bytes": h["size"], "sha256": h["sha256"], "git_blob": h["git_blob"]},
     "complete XZ byte/SHA/Git identity")
save_exact(XZ, xz)
dec = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
rawzip = dec.decompress(xz, max_length=48398875)
need(len(rawzip) == 48398874 and dec.eof and not dec.unused_data,
     "single complete bounded XZ stream with no trailing bytes")
need(hashlib.sha256(rawzip).hexdigest() == h["raw_zip"]["sha256"],
     "complete raw ZIP SHA")
save_exact(ZIP, rawzip)
members, manifests, seen = [], {}, set()
with zipfile.ZipFile(io.BytesIO(rawzip), "r") as z:
    infos = z.infolist()
    need(len(infos) == 148, "exact original member count")
    need(sum(x.file_size for x in infos) == 48375228, "exact expanded bytes")
    for info in infos:
        name = info.filename
        path = PurePosixPath(name)
        need(name and name not in seen and str(path) == name and not path.is_absolute()
             and ".." not in path.parts and "." not in path.parts
             and "\\" not in name and "\0" not in name and not info.is_dir(),
             "canonical unique relative file namespace")
        seen.add(name)
        need(not info.flag_bits & 1 and 0 <= info.file_size <= 4 << 20
             and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG),
             "bounded regular unencrypted member")
        body = z.read(info)
        need(len(body) == info.file_size, "full CRC-verified member")
        members.append({"name": name, **identity(body), "zip_crc32": f"{info.CRC:08x}"})
        if name.endswith("ARTIFACT_MANIFEST.json"):
            manifests[name] = json.loads(body)
report = {
    "schema": "hepta.q2.normal-read-xz-reception.v1",
    "exact_remote_path": h["path"], "exact_remote_version": h["version"],
    "complete_chunks": 163, "native_read_error_records": len(idx["errors"]),
    "native_errors_preserved_in": str(INDEX), "new_remote_jobs_or_science": False,
    "xz": {"path": str(XZ), **identity(xz)},
    "raw_zip": {"path": str(ZIP), **identity(rawzip)},
    "lzma_memory_limit_bytes": 64 << 20, "single_stream_no_trailing": True,
    "members": members, "member_count": len(members), "expanded_bytes": 48375228,
    "all_member_crc_complete": True, "manifest_names": sorted(manifests),
    "manifests_fully_parsed": True, "manifest_crosscheck_complete": False,
    "candidate_source_imported_or_executed": False,
    "codec_or_interval_recomputed": False
}
save_exact(REPORT, (json.dumps(report, indent=2, sort_keys=True)+"\n").encode())
print(json.dumps({"xz": identity(xz), "zip": identity(rawzip), "members": len(members),
 "expanded_bytes": 48375228, "report": str(REPORT),
 "manifests": {n: {"keys": list(v), "schema": v.get("schema"),
                   "files_type": type(v.get("files")).__name__,
                   "files_count": len(v.get("files", []))}
               for n, v in manifests.items()}}, sort_keys=True))

