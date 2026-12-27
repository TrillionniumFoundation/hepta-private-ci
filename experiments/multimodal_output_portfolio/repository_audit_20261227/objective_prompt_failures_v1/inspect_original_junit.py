"""Source-only bounded reader for the already completed C8 gate, never a test runner.

This file has only been AST-parsed in this review. It must not be described as
having read the offline original JUnit until a separately authorized invocation
actually returns. It reads one exact historical file; no Git/network/subprocess.
"""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import os
import xml.etree.ElementTree as ET

EXPECTED_BYTES = 137949
EXPECTED_SHA256 = "a27bfd8c98aeab7b561c8e62cdbefd589758a14e26097b2d4bb2580b102a2924"
EXPECTED_COUNTS = {"SUN_LEN": 30, "MISSING_CODEX": 3, "INVALID_ADMISSION": 1, "ZERO_MOCK_REQUEST": 1}


def signature(text):
    if "SUN_LEN" in text:
        return "SUN_LEN"
    if "Cargo binary was not found" in text and "codex" in text:
        return "MISSING_CODEX"
    if 'InvalidSnapshot("admission")' in text:
        return "INVALID_ADMISSION"
    if "Number of matched incoming requests: 0" in text:
        return "ZERO_MOCK_REQUEST"
    return "UNCLASSIFIED"


def create(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise RuntimeError("Independent reader output readback mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--junit", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    # The size bound is checked before reading, with a bounded recheck afterwards.
    if not args.junit.is_file() or args.junit.stat().st_size != EXPECTED_BYTES:
        raise RuntimeError("Exact C8 JUnit length required")
    with args.junit.open("rb") as stream:
        raw = stream.read(EXPECTED_BYTES + 1)
    if len(raw) != EXPECTED_BYTES or hashlib.sha256(raw).hexdigest() != EXPECTED_SHA256:
        raise RuntimeError("Exact C8 JUnit bytes required")
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise RuntimeError("DTD/entity input outside this saved-JUnit reader")
    args.output.mkdir(parents=False, exist_ok=False)
    create(args.output / "test.junit.original.xml", raw)
    root = ET.fromstring(raw)
    records = []
    for case in root.iter("testcase"):
        failures = case.findall("failure") + case.findall("error")
        text = "\n".join((node.text or "") for node in failures + case.findall("system-out") + case.findall("system-err"))
        records.append({"classname": case.get("classname"), "name": case.get("name"),
            "attributes": dict(case.attrib), "failure_nodes": len(failures),
            "skipped_nodes": len(case.findall("skipped")), "saved_text": text,
            "observed_signature": signature(text) if failures else None})
    failed = [x for x in records if x["failure_nodes"]]
    counts = dict(collections.Counter(x["observed_signature"] for x in failed))
    skipped = sum(x["skipped_nodes"] > 0 for x in records)
    report = {"schema": "ndu.objective.exact-original-junit-readback.v1",
        "original_bytes": EXPECTED_BYTES, "original_sha256": EXPECTED_SHA256,
        "testcases": len(records), "failed": len(failed), "skipped": skipped,
        "passed_cases": sum(not x["failure_nodes"] and not x["skipped_nodes"] for x in records),
        "signature_counts": counts, "cases": records,
        "matches_published_observations": len(records) == 331 and len(failed) == 35 and skipped == 0 and counts == EXPECTED_COUNTS,
        "signature_classification_is_not_root_cause_proof": True,
        "new_tests_or_candidate_calls": 0}
    data = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    create(args.output / "READBACK.json", data)
    print(json.dumps({k: report[k] for k in ("schema", "testcases", "failed", "skipped", "signature_counts", "matches_published_observations", "new_tests_or_candidate_calls")}))
    return 0 if report["matches_published_observations"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
