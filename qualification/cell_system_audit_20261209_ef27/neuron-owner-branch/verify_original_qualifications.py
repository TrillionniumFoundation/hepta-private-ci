#!/usr/bin/env python3
"""Verify existing original archives and read historical JUnit; never run tests."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "EC884_ORIGINALS" / "qualification"
SPECS = [
    ("neuron_owner_ready_20261208", "EVIDENCE_MANIFEST.json", "evidence.tar.gz"),
    ("direct_neuron_delivery_20261209", "ORIGINALS_MANIFEST.json", "ORIGINALS.tar.gz"),
    ("preapproved_neuron_delivery_20261209", "ORIGINALS_MANIFEST.json", "evidence/originals.tar.xz"),
]

output = {"scope": "Read-only independent hash/member/JUnit examination of existing committed historical evidence, not a new test run", "qualifications": []}
for name, manifest_name, archive_name in SPECS:
    directory = BASE / name
    manifest = json.loads((directory / manifest_name).read_text())
    archive = directory / archive_name
    archive_bytes = archive.read_bytes()
    actual_sha = hashlib.sha256(archive_bytes).hexdigest()
    expected_sha = manifest.get("archive_sha256", manifest.get("archive", {}).get("sha256"))
    expected_bytes = manifest.get("archive_bytes", manifest.get("archive_size", manifest.get("archive", {}).get("bytes")))
    assert actual_sha == expected_sha and len(archive_bytes) == expected_bytes
    expected = {item["path"]: item for item in manifest["members"]}
    assert len(expected) == len(manifest["members"])
    verified = {}
    with tarfile.open(archive, "r:*") as tar:
        for member in tar.getmembers():
            path = PurePosixPath(member.name)
            assert not path.is_absolute() and ".." not in path.parts and member.isfile()
            assert member.name not in verified and member.name in expected
            assert 0 <= member.size <= 32 * 1024 * 1024
            data = tar.extractfile(member).read()
            item = expected[member.name]
            assert len(data) == item.get("bytes", item.get("size"))
            assert hashlib.sha256(data).hexdigest() == item["sha256"]
            verified[member.name] = data
    assert set(verified) == set(expected)
    result = {"name": name, "archive_path": str(archive), "archive_sha256": actual_sha,
              "archive_bytes": len(archive_bytes), "members_verified": len(verified),
              "uncompressed_bytes": sum(len(d) for d in verified.values()), "junit": [], "log_markers": []}
    for relative, data in verified.items():
        destination = ROOT / "VERIFIED_ORIGINALS" / name / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            assert destination.read_bytes() == data
        else:
            destination.write_bytes(data)
        if relative.endswith(".xml"):
            parsed = ET.fromstring(data)
            tests = []
            for case in parsed.iter("testcase"):
                status = "failed" if case.find("failure") is not None else "error" if case.find("error") is not None else "skipped" if case.find("skipped") is not None else "passed"
                tests.append({"name": case.get("name"), "classname": case.get("classname"), "seconds": case.get("time"), "status": status})
            result["junit"].append({"path": relative, "sha256": hashlib.sha256(data).hexdigest(),
                                    "attributes": parsed.attrib, "testcases": tests,
                                    "counts": {status: sum(t["status"] == status for t in tests) for status in ("passed", "failed", "error", "skipped")}})
        if relative.endswith((".stdout", ".stderr", ".stdout.log", ".stderr.log", ".log")) or Path(relative).name in ("stdout", "stderr"):
            text = data.decode("utf-8", errors="replace")
            markers = [line for line in text.splitlines() if any(s in line for s in ("Summary [", "error[E", "C5B_", "C5_DIRECT", "C5C_", "NEURON_READY", "panicked at", "    FAIL ["))]
            if markers:
                result["log_markers"].append({"path": relative, "sha256": hashlib.sha256(data).hexdigest(), "markers": markers})
    output["qualifications"].append(result)
(ROOT / "HISTORICAL_QUALIFICATION_VERIFICATION.json").write_text(json.dumps(output, indent=2) + "\n")
print(json.dumps({"qualifications": [{"name": q["name"], "archive_sha256": q["archive_sha256"], "members": q["members_verified"], "junit": [{"path": j["path"], "sha256": j["sha256"], "counts": j["counts"]} for j in q["junit"]]} for q in output["qualifications"]], "result_sha256": hashlib.sha256((ROOT / "HISTORICAL_QUALIFICATION_VERIFICATION.json").read_bytes()).hexdigest()}, indent=2))
