#!/usr/bin/env python3
"""Verify the sealed Circuit evidence, without Rust commands or archive extraction."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
import xml.etree.ElementTree as ET


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    here = Path(__file__).resolve().parent
    spec = json.loads((here / "native-evidence-manifest.json").read_text())
    data = (here / spec["archive"]).read_bytes()
    assert len(data) == spec["bytes"] and sha256(data) == spec["sha256"]
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
        members = archive.getmembers()
        names = [entry.name for entry in members]
        assert len(names) == len(set(names)) == spec["members"]
        assert all(entry.isfile() for entry in members)
        index_bytes = archive.extractfile("MEMBERS.json").read()
        assert sha256(index_bytes) == spec["members_manifest_sha256"]
        index = json.loads(index_bytes)
        assert set(names) == set(index["members"]) | {"MEMBERS.json"}
        for name, expected in index["members"].items():
            body = archive.extractfile(name).read()
            assert len(body) == expected["bytes"]
            assert sha256(body) == expected["sha256"]
        final = json.loads(archive.extractfile("evidence/final.json").read())
        test = json.loads(archive.extractfile("evidence/test.json").read())
        summary = json.loads(archive.extractfile("evidence/test-summary.json").read())
        assert final["final_source_tree"] == spec["qualified_input_tree"]
        assert final["final_source_identical_to_tested"]
        assert not final["tests_rerun_after_fix_fmt"]
        assert test["exit_code"] == 0 and test["source_unchanged"]
        for path, expected in final["source_files"].items():
            assert sha256(archive.extractfile("final-source/" + path).read()) == expected
            assert test["candidate_before"][path]["sha256"] == expected
            assert test["candidate_after"][path]["sha256"] == expected
        junit = archive.extractfile("evidence/test.junit.xml").read()
        assert sha256(junit) == summary["junit_sha256"]
        cases = ET.fromstring(junit).findall(".//testcase")
        assert len(cases) == spec["testcases"] == 21
        assert sorted(row.attrib["name"] for row in cases) == summary["expected_test_names"]
        assert not any(row.find(tag) is not None for row in cases for tag in ("failure", "error", "skipped"))
        assert summary["retries"] == 0
    print(json.dumps({
        "archive_sha256": spec["sha256"],
        "members_verified": len(members),
        "exact_passing_test_names": len(cases),
        "source_files_identical_to_tested": len(final["source_files"]),
        "qualified_input_tree": final["final_source_tree"],
        "native_tests_executed_by_this_verifier": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
