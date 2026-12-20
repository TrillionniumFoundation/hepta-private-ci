"""Read fixed archived evidence; never import its model or worker modules."""

import hashlib
import io
import json
import lzma
from pathlib import PurePosixPath
import zipfile


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read_archive(directory, item, limits, tick):
    path = directory / item["name"]
    need(path.stat().st_size == item["bytes"] <= limits["maximum_xz_bytes_each"], "XZ size pin")
    raw = path.read_bytes()
    need(digest(raw) == item["sha256"], "XZ SHA256 pin")
    git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    need(git_blob == item["git_blob"], "XZ Git blob pin")
    tick()
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ,
                                  memlimit=limits["lzma_memory_limit_bytes"])
    body = decoder.decompress(raw, max_length=limits["maximum_zip_bytes_each"] + 1)
    need(decoder.eof and not decoder.unused_data, "complete single bounded XZ stream")
    need(len(body) == item["zip_bytes"] <= limits["maximum_zip_bytes_each"]
         and digest(body) == item["zip_sha256"], "uncompressed ZIP identity")
    tick()
    values = {}
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        entries = archive.infolist()
        need(len(entries) == item["members"] and
             sum(e.file_size for e in entries) == item["member_bytes"], "complete member inventory")
        for entry in entries:
            relative = PurePosixPath(entry.filename)
            need(not entry.is_dir() and not relative.is_absolute() and ".." not in relative.parts
                 and "\\" not in entry.filename and entry.filename not in values, "unique plain member")
            need(0 <= entry.file_size <= limits["maximum_member_bytes_each"], "bounded member")
            value = archive.read(entry)
            need(len(value) == entry.file_size, "complete member bytes")
            values[entry.filename] = value
            if len(values) % 8 == 0:
                tick()
    manifest_raw = values["ARTIFACT_MANIFEST.json"]
    need(digest(manifest_raw) == item["manifest_sha256"], "manifest byte pin")
    manifest = json.loads(manifest_raw)
    need(manifest["schema"] == item["manifest_schema"]
         and manifest["complete"] is item["manifest_complete"]
         and manifest["manifest_excludes_itself"] is True, "original manifest status preserved")
    rows = manifest["files"]
    names = [row["name"] for row in rows]
    need(len(set(names)) == len(names) and set(names) | {"ARTIFACT_MANIFEST.json"} == set(values)
         and "ARTIFACT_MANIFEST.json" not in names, "manifest exactly covers original members")
    for row in rows:
        value = values[row["name"]]
        need(len(value) == row["bytes"] and digest(value) == row["sha256"], "member original hash")
    return values


def bind_accepted_model(packs, contract):
    original = packs["originals_59_failed_prefix.zip.xz"]
    recovery = packs["originals_44_recovery.zip.xz"]
    need(recovery["failed_manifest.original.json"] == original["ARTIFACT_MANIFEST.json"],
         "recovery names the exact preserved failed prefix")
    proposed, retained = original["checkpoints/proposed.f32le"], recovery["checkpoints/retained.f32le"]
    need(len(proposed) == len(retained) == 3308492 and proposed == retained
         and digest(retained) == contract["accepted_checkpoint_sha256"], "complete current checkpoint")
    decision = json.loads(recovery["decision.json"])
    models = json.loads(recovery["functional_models.json"])
    need(decision["decision"] == "COMMIT" and decision["committed"] is True
         and decision["candidate"] == decision["retained"] == models["candidate"] == models["retained"],
         "same recorded accepted functional model")
    identity = dict(models["retained"])
    declared = identity.pop("identity_sha256")
    need(declared == contract["accepted_functional_sha256"] == digest(canonical(identity))
         and identity["checkpoint_sha256"] == digest(retained), "canonical functional identity")
    need(identity["schema"] == "neural-media-functional-model.v1"
         and identity["route"] == "text-initial-memory-v1"
         and identity["tree_entrypoint"] == "build_tree_text_memory", "current functional route")
    source_names = (("legacy_model.py", "model_source_sha256"),
                    ("codec.py", "codec_source_sha256"), ("tree.py", "tree_route_source_sha256"))
    for filename, key in source_names:
        need(digest(recovery["source_originals/" + filename]) == identity[key], "actual source identity")
    need(identity["tree_route_source_sha256"] == contract["source_tree_sha256"], "same reviewed allocator")
    model_lines = recovery["source_originals/legacy_model.py"].splitlines(keepends=True)
    need(digest(b"".join(model_lines[86:90])) == contract["source_policy_excerpt_sha256"],
         "same reviewed bounded-logit actor function")
    return recovery["source_originals/tree.py"], models["retained"]
