#!/usr/bin/env python3
"""Read-only verification of retained native bytes; does not execute Rust."""

import gzip
import hashlib
import json
import re
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    directory = Path(__file__).resolve().parent
    repository = directory.parents[1]
    manifest = json.loads((directory / "evidence-manifest.json").read_text())
    for name, expected in manifest["retained_files"].items():
        raw = (directory / name).read_bytes()
        assert len(raw) == expected["bytes"], name
        assert digest(raw) == expected["sha256"], name
    raw_inventory = gzip.decompress((directory / "source-manifest.json.gz").read_bytes())
    assert digest(raw_inventory) == manifest["original_inventory_sha256"]
    inventory = json.loads(raw_inventory)
    assert len(inventory) == 10483
    inputs = json.loads((directory / "input-manifest.json").read_text())
    for path in inputs["files"]:
        raw = (repository / path).read_bytes()
        assert digest(raw) == inventory[path]["sha256"], path
        assert len(raw) == inventory[path]["bytes"], path
    receipt = json.loads((directory / "receipt.json").read_text())
    assert receipt["exit_code"] == 0
    assert receipt["source_unchanged_during_test"]
    assert receipt["final_source_matches_tested"]
    assert receipt["final_source_delta"] == []
    assert not receipt["tests_after_final_fix_or_fmt"]
    assert not receipt["original_unknown_finish_redispatched"]
    assert all(row["exit_code"] == 0 for row in receipt["results"])
    log = (directory / "automation-package.stderr.log").read_text()
    assert "132 tests run: 132 passed, 0 skipped" in log
    assert "Summary [ 132.413s]" in log
    assert len(re.findall(r"^\s+PASS \[", log, re.MULTILINE)) == 132
    assert not re.search(r"^\s+(FLAKY|FAIL) \[", log, re.MULTILINE)
    print(json.dumps({
        "evidence_bytes_verified": True,
        "materialized_inventory_entries": len(inventory),
        "selected_source_files_verified": len(inputs["files"]),
        "original_native_result": "132 passed; 0 skipped",
        "native_test_reexecuted": False,
    }))


if __name__ == "__main__":
    main()
