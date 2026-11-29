"""Verify complete archived raw bytes without executing an encoder or model."""
import hashlib
import json
import tarfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    manifest_raw = (ROOT / "RAW_EVIDENCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    index = json.loads((ROOT / "BUNDLE_INDEX.json").read_bytes())
    if sha(manifest_raw) != index["raw_manifest_sha256"]:
        raise ValueError("raw manifest bytes changed")
    expected = {item["path"]: item for item in manifest["files"]}
    if len(expected) != len(manifest["files"]):
        raise ValueError("duplicate raw manifest path")
    seen = set()
    for bundle in index["bundles"]:
        payload = (ROOT / bundle["path"]).read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(payload)).encode() + b"\0" + payload).hexdigest()
        if len(payload) != bundle["bytes"] or len(payload) > 512000 or sha(payload) != bundle["sha256"] or git_blob != bundle["git_blob"]:
            raise ValueError("archive bytes or repository file limit mismatch")
        with tarfile.open(ROOT / bundle["path"], "r:xz") as archive:
            members = archive.getmembers()
            if [member.name for member in members] != bundle["member_paths"]:
                raise ValueError("archive member order or coverage changed")
            for member in members:
                path = PurePosixPath(member.name)
                if path.is_absolute() or ".." in path.parts or not member.isfile():
                    raise ValueError("unexpected raw member type or path")
                if member.name in seen or member.name not in expected:
                    raise ValueError("duplicate or extra raw member")
                reference = expected[member.name]
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError("raw member has no file bytes")
                raw = stream.read()
                blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                if member.size != reference["bytes"] or len(raw) != reference["bytes"] or sha(raw) != reference["sha256"] or blob != reference["git_blob"]:
                    raise ValueError("raw byte mismatch: " + member.name)
                seen.add(member.name)
    if seen != set(expected) or len(seen) != manifest["raw_files"] or sum(item["bytes"] for item in expected.values()) != manifest["raw_bytes"]:
        raise ValueError("incomplete raw evidence")
    copies = {
        "RESULTS_SUMMARY.json": "results/ANALYSIS.json",
        "INDEPENDENT_VERIFICATION.json": "results/independent-review/verification.json",
    }
    for plain, archived in copies.items():
        raw = (ROOT / plain).read_bytes()
        if sha(raw) != expected[archived]["sha256"] or len(raw) != expected[archived]["bytes"]:
            raise ValueError("readable copy differs from archived evidence")
    print(json.dumps({
        "verified": True, "raw_files": len(seen), "raw_bytes": manifest["raw_bytes"],
        "binary_archives": len(index["bundles"]), "raw_manifest_sha256": sha(manifest_raw),
        "scope": "archive identity and coverage only; no model or performance rerun",
    }, sort_keys=True))


if __name__ == "__main__":
    main()
