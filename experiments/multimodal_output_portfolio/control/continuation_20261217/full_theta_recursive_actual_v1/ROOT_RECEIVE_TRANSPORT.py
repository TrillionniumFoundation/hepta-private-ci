"""Receive the one completed experiment's original bytes; no model execution."""
import base64
import hashlib
import json
import pathlib
import tarfile

ROOT = pathlib.Path(__file__).resolve().parent
EXPECTED_BYTES = 13399588
EXPECTED_SHA = "2c8c16abf1dd30549d33c1f3194bd5f43a4b32434d493673f9e444a3c1a01a95"
MANIFEST_SHA = "fe18c36851b20d97e39b3662a9e3ee6ce4934997bd5fb07470cb5bcc78a607ce"
checks = 0


def need(value, message):
    global checks
    checks += 1
    if not value:
        raise AssertionError(message)


def unwrap(value):
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    return json.loads("\n".join(x["text"] for x in value["content"] if x["type"] == "text"))


first = json.loads((ROOT / "transport_chunks/0000.json").read_text())
archive = ROOT / "actual_originals.tar.xz"
offset = 0
digest = hashlib.sha256()
with archive.open("xb") as output:
    for i in range(205):
        row = json.loads((ROOT / "transport_chunks" / f"{i:04d}.json").read_text())
        need(row["version"] == first["version"], f"chunk {i} version")
        need(row["path"] == first["path"] and row["size"] == EXPECTED_BYTES, f"chunk {i} source")
        need(row["offset"] == offset, f"chunk {i} offset")
        raw = base64.b64decode(row["data_base64"], validate=True)
        need(hashlib.sha256(raw).hexdigest() == row["chunk_sha256"], f"chunk {i} hash")
        need(len(raw) == min(65536, EXPECTED_BYTES - offset), f"chunk {i} length")
        offset += len(raw)
        need(row["next_offset"] == offset and row["eof"] == (i == 204), f"chunk {i} cursor")
        output.write(raw)
        digest.update(raw)
need(offset == EXPECTED_BYTES and digest.hexdigest() == EXPECTED_SHA, "whole original archive")
read = unwrap(json.loads((ROOT / "ROOT_INITIAL_FILE_READS.json").read_text()))
mf = next(x for x in read["files"] if x["path"].endswith("/ARTIFACT_MANIFEST.json"))
manifest_raw = mf["text"].encode()
need(len(manifest_raw) == 14295 and hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA, "normal original manifest")
manifest = json.loads(manifest_raw)
entries = manifest["files"] + [{"name": "ARTIFACT_MANIFEST.json", "bytes": 14295, "sha256": MANIFEST_SHA}]
need(len(entries) == 111 and len({x["name"] for x in entries}) == 111, "original unique names")
need(sum(x["bytes"] for x in entries) == 119505796, "original total bytes")
expected = {x["name"]: x for x in entries}
out = ROOT / "actual_one"
out.mkdir(mode=0o700)
seen = set()
with tarfile.open(archive, mode="r|xz") as tf:
    for member in tf:
        name = member.name
        path = pathlib.PurePosixPath(name)
        need(member.isfile() and not path.is_absolute() and ".." not in path.parts, "regular relative member")
        need(name in expected and name not in seen, "member identity and uniqueness")
        pin = expected[name]
        need(member.size == pin["bytes"] and member.size <= 8388608, "bounded original member")
        raw = tf.extractfile(member).read()
        need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "original member full hash")
        dest = out / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(raw)
        seen.add(name)
need(seen == set(expected), "all 111 original files")
need({p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} == seen, "no extra files")
report = {"schema": "root-full-theta-original-byte-reception.v1", "normal": True,
          "checks": checks, "chunks": 205, "original_files": 111,
          "original_bytes": 119505796, "archive_bytes": EXPECTED_BYTES,
          "archive_sha256": EXPECTED_SHA, "manifest_sha256": MANIFEST_SHA,
          "every_original_fully_received_and_hash_verified": True,
          "model_imported_or_executed": False, "scientific_semantics_verified": False,
          "quality_gates_passed_claimed": False,
          "one_read_transport_error_preserved": "transport_chunks/READ_ERROR_0019.json"}
(ROOT / "ROOT_BYTE_RECEPTION.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, sort_keys=True))
