#!/usr/bin/env python3
"""Check archived evidence consistency. Does not execute Rust or any service."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import xml.etree.ElementTree as ET


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def junit(data):
    cases = ET.fromstring(data).findall(".//testcase")
    failed = [c.attrib["name"] for c in cases
              if c.find("failure") is not None or c.find("error") is not None]
    return len(cases), failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    archive = root / "EVIDENCE_ARCHIVE_V1.tar.gz"
    require(sha(archive.read_bytes()) ==
            "aa1ed21187484a3e4b8ef49bfd237c5de2f0924dfc31ddf9d1ac6bcf8b94e35b",
            "archive digest")
    raw = {}
    with tarfile.open(archive) as stream:
        for member in stream.getmembers():
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute()
                    and ".." not in path.parts and member.name not in raw,
                    "archive member")
            raw[member.name] = stream.extractfile(member).read()
    manifest = json.loads(raw["EVIDENCE_MANIFEST_V1.json"])
    require(len(raw) == 95 and len(manifest["files"]) == 94, "archive count")
    require(set(raw) == {r["path"] for r in manifest["files"]}
            | {"EVIDENCE_MANIFEST_V1.json"}, "archive inventory")
    for row in manifest["files"]:
        data = raw[row["path"]]
        require(len(data) == row["bytes"] and sha(data) == row["sha256"],
                "archive file: " + row["path"])
    build = json.loads(raw["evidence/build-v4/RESULT.json"])
    service = json.loads(raw["evidence/service-v1/RESULT.json"])
    require(build["passed"] is True and build["tests_passed"] is True
            and build["test_cases"] == 279 and build["failed_cases"] == [],
            "build result")
    require(all(c["exit_code"] == 0 for c in build["commands"]), "build exits")
    require(service["passed"] is True and service["test_exit_code"] == 0
            and service["automatic_retries"] == 0
            and service["new_native_calls"] == 4
            and service["historical_observations"] == 4
            and service["post_release_rejections"] == 1
            and service["unknown_native_invocation"] is False
            and service["journal_after_phases"] == ["complete"], "service result")
    require(build["service_qualification_sha256"] ==
            sha(raw["evidence/service-v1/RESULT.json"]), "build/service binding")
    require(service["protocol_sha256"] == sha(raw["QUALIFICATION_PROTOCOL_V1.json"])
            == sha((root / "QUALIFICATION_PROTOCOL_V1.json").read_bytes()),
            "protocol binding")
    require(json.loads(raw["evidence/service-v1/JOURNAL_BEFORE.json"]) == [],
            "fresh request")
    require(junit(raw["evidence/build-v4/TESTS.xml"]) == (279, []), "library JUnit")
    require(junit(raw["evidence/service-v1/JUNIT.xml"]) == (1, []), "service JUnit")
    old_count, old_failures = junit(raw["evidence/build-v3/ALIAS_NEGATIVE_OLD_CODE.xml"])
    require(old_count == 1 and len(old_failures) == 1
            and old_failures[0].endswith("duplicate_file_description_does_not_create_two_fence_owners"),
            "preserved alias negative control")
    old_count, old_failures = junit(raw["evidence/build-v4/BEFORE_TYPED_RESPONSE_FIX.xml"])
    require(old_count == 279 and len(old_failures) == 1
            and old_failures[0].endswith("observation_binding_rejects_wrong_values_order_generation_and_unknown_termination"),
            "preserved typed response failure")
    final = json.loads((root / "FINAL_SOURCE_MANIFEST.json").read_text())
    actual = json.loads(raw["evidence/build-v4/FORMATTED_SOURCE.json"])
    select = lambda rows: {r["path"]: (r["bytes"], r["sha256"]) for r in rows}
    require(len(final) == 10 and select(final) == select(actual)
            == select(service["source_inputs"]), "source pins")
    if args.repository:
        for row in final:
            data = (args.repository / row["path"]).read_bytes()
            require((len(data), sha(data)) == (row["bytes"], row["sha256"]),
                    "installed source: " + row["path"])
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            require(blob == row["git_blob_sha"], "source Git blob")
    terminal = json.loads((root / "transport_receipts/build-v4-terminal.json").read_text())
    require(terminal["state"] == "succeeded" and terminal["exit_code"] == 0
            and terminal["output_complete"] is True
            and terminal["output_durable"] is True
            and terminal["timed_out"] is False, "terminal receipt")
    print(json.dumps({"passed": True, "scope": "archived evidence consistency only",
                      "archive_files_checked": 94, "source_pins": len(final),
                      "installed_source_checked": args.repository is not None,
                      "executed_rust_or_service": False}, sort_keys=True))


if __name__ == "__main__":
    main()
