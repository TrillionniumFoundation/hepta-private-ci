#!/usr/bin/env python3
"""Verify saved bytes, without compiling, running tests, or extracting the archive."""

import hashlib
import io
import json
from pathlib import Path
import tarfile


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    here = Path(__file__).resolve().parent
    manifest = json.loads((here / "native-evidence-manifest.json").read_text())
    pieces = []
    for entry in manifest["parts"]:
        path = Path(entry["path"])
        assert not path.is_absolute() and ".." not in path.parts
        data = (here / path).read_bytes()
        assert len(data) == entry["bytes"]
        assert sha256(data) == entry["sha256"]
        pieces.append(data)
    archive = b"".join(pieces)
    assert len(archive) == manifest["archive_bytes"]
    assert sha256(archive) == manifest["archive_sha256"]
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:xz") as tar:
        members = tar.getmembers()
        names = [entry.name for entry in members]
        assert len(names) == len(set(names)) == manifest["member_count"]
        assert all(entry.isfile() for entry in members)
        index_bytes = tar.extractfile("MEMBERS.json").read()
        assert sha256(index_bytes) == manifest["members_manifest_sha256"]
        index = json.loads(index_bytes)
        assert set(names) == set(index["members"]) | {"MEMBERS.json"}
        for name, expected in index["members"].items():
            data = tar.extractfile(name).read()
            assert len(data) == expected["bytes"]
            assert sha256(data) == expected["sha256"]
        final = json.loads(tar.extractfile("evidence/final.json").read())
        test = json.loads(tar.extractfile("evidence/test.json").read())
        assert final["final_source_identical_to_tested"]
        assert not final["tests_rerun_after_fix_fmt"]
        for path, expected in final["source_files"].items():
            assert sha256(tar.extractfile("final-source/" + path).read()) == expected
            assert test["candidate_before"][path]["sha256"] == expected
            assert test["candidate_after"][path]["sha256"] == expected
    print(json.dumps({
        "archive_sha256": manifest["archive_sha256"],
        "archive_members_verified": len(members),
        "source_files_identical_to_passed_test": len(final["source_files"]),
        "qualified_input_tree": final["final_source_tree"],
        "native_tests_executed_by_this_verifier": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
