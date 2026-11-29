"""Read-only verification of all archived raw evidence; no model execution."""
import hashlib
import io
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    index = json.loads((ROOT / "BUNDLE_INDEX.json").read_bytes())
    raw_manifest = (ROOT / index["global_manifest_path"]).read_bytes()
    if sha(raw_manifest) != index["global_manifest_sha256"]:
        raise ValueError("global manifest digest mismatch")
    manifest = json.loads(raw_manifest)
    expected = {item["path"]: item for item in manifest["files"]}
    if len(expected) != index["raw_file_count"]:
        raise ValueError("raw identity count mismatch")
    seen = {}
    for bundle in index["bundles"]:
        raw = (ROOT / bundle["path"]).read_bytes()
        git = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if len(raw) != bundle["bytes"] or len(raw) > 512000 or sha(raw) != bundle["sha256"] or git != bundle["git_blob"]:
            raise ValueError("binary bundle integrity mismatch: " + bundle["path"])
        group_seen, part = set(), None
        manifest_name = "evidence-manifests/" + bundle["group"] + ".json"
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as stream:
            for member in stream.getmembers():
                if not member.isfile():
                    raise ValueError("non-file member")
                data = stream.extractfile(member).read()
                if member.name == manifest_name:
                    if part is not None:
                        raise ValueError("duplicate part manifest")
                    part = json.loads(data)
                elif member.name == index["global_manifest_path"]:
                    if bundle["group"] != "process-records" or data != raw_manifest:
                        raise ValueError("unexpected global manifest member")
                elif member.name in expected:
                    wanted = expected[member.name]
                    if member.name in seen or len(data) != wanted["bytes"] or sha(data) != wanted["sha256"]:
                        raise ValueError("duplicate or changed raw member: " + member.name)
                    seen[member.name] = len(data)
                    group_seen.add(member.name)
                else:
                    raise ValueError("unexpected archive member: " + member.name)
        if part is None or part["group"] != bundle["group"] or part["global_manifest_sha256"] != index["global_manifest_sha256"]:
            raise ValueError("part manifest scope mismatch")
        declared = {entry["path"]: entry for entry in part["files"]}
        if set(declared) != group_seen or len(group_seen) != bundle["files"]:
            raise ValueError("part coverage mismatch")
        if any(entry != expected[path] for path, entry in declared.items()):
            raise ValueError("part manifest differs from global manifest")
    if set(seen) != set(expected) or sum(seen.values()) != index["raw_uncompressed_bytes"]:
        raise ValueError("incomplete raw evidence")
    print(json.dumps({
        "verified": True, "binary_archives": len(index["bundles"]),
        "raw_files": len(seen), "raw_bytes": sum(seen.values()),
        "global_manifest_sha256": sha(raw_manifest),
        "scope": "byte integrity and complete coverage; no rerun or PoUW authenticity claim",
    }, sort_keys=True))


if __name__ == "__main__":
    main()
