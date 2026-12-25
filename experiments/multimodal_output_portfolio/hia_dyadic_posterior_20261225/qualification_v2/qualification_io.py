"""Bounded strict JSON and durable create-only qualification records."""
import hashlib
import json
import os
import re
from pathlib import Path


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def reject_constant(value):
    raise ValueError("nonstandard JSON constant: " + value)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def parse_json(raw, limit=16 * 1024 * 1024):
    if len(raw) > limit:
        raise ValueError("input exceeds explicit byte limit")
    return json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_pairs)


def read_json(path, limit=16 * 1024 * 1024):
    return parse_json(Path(path).read_bytes(), limit)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")


def create_bytes(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def create_json(path, value):
    create_bytes(path, json_bytes(value))


def checked_file(root, record):
    name = record["path"]
    if not isinstance(name, str) or name.startswith("/") or ".." in Path(name).parts:
        raise ValueError("manifest path must be a confined relative path")
    path = Path(root) / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("manifest payload is not a regular nonsymlink file")
    raw = path.read_bytes()
    if len(raw) != record["bytes"] or sha256(raw) != record["sha256"]:
        raise ValueError("manifest payload identity changed: " + name)
    return raw


def admit_source(source, publication, expected_manifest):
    source = Path(source)
    raw = (source / "SOURCE_MANIFEST.json").read_bytes()
    if sha256(raw) != expected_manifest:
        raise ValueError("source manifest differs from published handoff")
    manifest, receipt = parse_json(raw), read_json(publication)
    if receipt.get("publication_verified") is not True:
        raise ValueError("publication has not been verified")
    if not re.fullmatch("[0-9a-f]{40}", receipt.get("commit", "")):
        raise ValueError("missing immutable published source commit")
    if receipt.get("repository") != "TrillionniumFoundation/hepta-private-ci":
        raise ValueError("publication repository mismatch")
    if receipt.get("source_manifest_sha256") != expected_manifest:
        raise ValueError("publication binds a different source manifest")
    for record in manifest["files"]:
        checked_file(source, record)
    return manifest, receipt


def artifact_ref(value):
    if type(value) is not dict or set(value) != {"id", "sha256", "uri"}:
        raise ValueError("copy an exact returned artifact reference")
    if not re.fullmatch("[0-9a-f]{64}", value["sha256"]):
        raise ValueError("invalid artifact digest spelling")
    if not re.fullmatch("a-[0-9a-f]{32}", value["id"]) or not value["uri"].startswith("hia://"):
        raise ValueError("invalid returned artifact reference spelling")
    return dict(value)


def admit_prepared(root):
    root = Path(root)
    manifest = read_json(root / "PREPARED_MANIFEST.json")
    for record in manifest["files"]:
        checked_file(root, record)
    preparation = read_json(root / "PREPARATION.json")
    if preparation.get("status") != "passed" or (root / "PREPARATION_FAILED.json").exists():
        raise ValueError("preparation did not finish successfully")
    admit_source(root / "source_snapshot", root / "PUBLICATION_RECEIPT.json",
                 preparation["source_manifest_sha256"])
    return preparation
