#!/usr/bin/env python3
"""Verify preserved CellSplit test records and source bindings without rerunning Rust."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import xml.etree.ElementTree as ET


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def contents(data):
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive.getmembers():
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts:
                raise ValueError("unsafe archive path")
            if member.isdir():
                continue
            if not member.isfile() or member.name in result:
                raise ValueError("nonregular or duplicate archive member")
            result[member.name] = archive.extractfile(member).read()
    return result


def main():
    if not __debug__:
        raise SystemExit("Run verification without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    root = args.inputs
    delivery = json.loads((root / "DELIVERY.json").read_text())
    raw = (root / "EVIDENCE.tar.gz").read_bytes()
    assert len(raw) == delivery["archive_size"]
    assert sha(raw) == delivery["archive_sha256"]
    assert git_blob(raw) == delivery["archive_git_blob"]
    archive = contents(raw)
    final = json.loads(archive["RESULT.json"])
    assert final == delivery["result"]
    assert final["base_sha"] == "2d35216390028404551d187fd53b89ab310ff681"
    assert final["source_refs"] == ""
    assert final["post_maintenance_tests_run"] is False
    reports = {}
    for stage, expected_exit in (("red", 100), ("green", 0)):
        result = json.loads(archive[f"evidence/{stage}/result.json"])
        invocation = json.loads(archive[f"evidence/{stage}/invocation.json"])
        source = contents(archive[f"evidence/{stage}/source.tar.gz"])
        assert result == final[stage]
        assert result["exit_code"] == expected_exit
        assert result["source_sha256"] == invocation["source_sha256"]
        assert set(source) == set(result["source_sha256"])
        for name, expected in result["source_sha256"].items():
            assert sha(source[name]) == expected
        junit = archive[f"evidence/{stage}/junit.xml"]
        assert sha(junit) == result["junit_sha256"]
        tree = ET.fromstring(junit)
        cases = tree.findall(".//testcase")
        errors = [c.attrib["name"] for c in cases if c.find("error") is not None]
        failures = [c.attrib["name"] for c in cases if c.find("failure") is not None]
        if stage == "red":
            assert len(cases) == 5 and len(failures) == 5 and not errors
            assert all("::lock_tests::split_alias_" in name for name in failures)
            original = source["codex-rs/hepta-agentd/src/cell_split_owner.rs"]
            assert git_blob(original) == "60e66fe5b1ecbbd8e2b63f137fa645f56c17771f"
        else:
            assert len(cases) == 296 and not failures and not errors
            assert sum("::lock_tests::" in c.attrib["name"] for c in cases) == 8
        reports[stage] = {"executed": len(cases), "failures": len(failures),
                          "errors": len(errors), "junit_sha256": sha(junit)}
    expected_before = final["green"]["source_sha256"]
    for stage in ("fix", "fmt"):
        invocation = json.loads(archive[f"evidence/{stage}/invocation.json"])
        result = json.loads(archive[f"evidence/{stage}/result.json"])
        assert invocation["source_sha256_before"] == expected_before
        assert result["exit_code"] == 0
        expected_before = result["source_sha256_after"]
    assert expected_before == final["source_sha256"]
    for name, expected in final["source_sha256"].items():
        data = archive[f"source/{name}"]
        assert sha(data) == expected
        assert git_blob(data) == final["git_blobs"][name]
        supplied = root / "source" / name
        if supplied.exists():
            assert supplied.read_bytes() == data
    retired = json.loads(archive["evidence/FINALIZE_UNKNOWN_RETIREMENT_RECEIPT.json"])
    assert retired["job_id"] == "1a2b7715c25-d253-3d8b6"
    assert retired["request_digest"] == "2e3c75513ed593fdf0d380abb9e5591db3619c8d08ea4d71b41fba5bc137943d"
    assert retired["future_original_launch_fenced"] is True
    assert retired["historical_execution_outcome"] == "unknown"
    assert retired["current_process_quiescence_verified"] is False
    result = {"status": "verified_record_bindings", "tests": reports,
              "prior_finalize_history": "unknown",
              "rust_reexecuted": False,
              "scope": "archive identities, source/phase bindings, and recorded JUnit counts only"}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
