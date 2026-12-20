"""Read retained Rust evidence; never execute tests, formatters, or collectors."""
import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path, PurePosixPath
import tarfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-archive", type=Path)
    args = parser.parse_args()
    receipt = json.loads((HERE / "ARCHIVE_REPACKING_RECEIPT.json").read_bytes())
    pin = receipt["published_repacked_archive"]
    packed = (HERE / pin["path"]).read_bytes()
    assert len(packed) == pin["bytes"] and sha(packed) == pin["sha256"]
    raw = lzma.decompress(packed)
    assert len(raw) == receipt["original_tar_stream"]["bytes"]
    assert sha(raw) == receipt["original_tar_stream"]["sha256"]
    original_verified = False
    if args.original_archive:
        original = args.original_archive.read_bytes()
        assert len(original) == receipt["original_archive"]["bytes"]
        assert sha(original) == receipt["original_archive"]["sha256"]
        assert lzma.decompress(original) == raw
        original_verified = True
    files, directories = {}, []
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for entry in archive.getmembers():
            path = PurePosixPath(entry.name)
            assert not path.is_absolute() and ".." not in path.parts
            if entry.isdir():
                directories.append(entry.name)
                continue
            assert entry.isfile() and not entry.issym() and not entry.islnk()
            assert entry.name not in files
            files[entry.name] = archive.extractfile(entry).read()
    manifest_raw = (HERE / "ARTIFACT_MANIFEST.json").read_bytes()
    assert files["ARTIFACT_MANIFEST.json"] == manifest_raw
    manifest = json.loads(manifest_raw)["files"]
    assert len(manifest) == 109 and len(files) == 110
    assert set(files) == {"ARTIFACT_MANIFEST.json"} | {"evidence/" + row["path"] for row in manifest}
    for row in manifest:
        data = files["evidence/" + row["path"]]
        assert len(data) == row["bytes"] and sha(data) == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == row["git_blob"]
    result = json.loads(files["evidence/GATES_RESULT.json"])
    assert result == json.loads((HERE / "GATES_RESULT.json").read_bytes())
    assert result["all_gates_succeeded"] and result["completed"]
    assert result["source_commit"] == "55b334debb0b877d5b29302c35862cdff85e6476"
    before = files["evidence/before/MANIFEST.json"]
    for stage in ("immediately_before_test", "after_test", "after_fix", "after_fmt"):
        assert files["evidence/" + stage + "/MANIFEST.json"] == before
        assert result[stage]["changed_paths"] == [] and result[stage]["git_status_bytes"] == 0
    assert [step["returncode"] for step in result["steps"]] == [0, 0, 0]
    junit = files["evidence/junit/local/junit.xml"]
    cases = list(ET.fromstring(junit).iter("testcase"))
    assert len(cases) == 50
    assert not any(child.tag in ("error", "failure", "skipped") for case in cases for child in case)
    required = result["required_tests_seen"]
    assert len(required) == 8 and all(required.values())
    assert all(sum(case.attrib["name"].endswith(name) for case in cases) == 1 for name in required)
    report = {"schema": "hepta.rust-gate-root-archive-reception.v1", "status": "PASS",
              "source_commit": result["source_commit"], "repacked_archive_sha256": sha(packed),
              "identical_uncompressed_tar_sha256": sha(raw), "original_archive_directly_verified": original_verified,
              "manifest_listed_evidence_files": 109, "archive_manifest_files": 1, "safe_directory_members": len(directories),
              "file_bytes_sha256_git_blob_all_match": True, "junit_sha256": sha(junit), "junit_testcase_count": 50,
              "failures_errors_skipped": 0, "required_tests_seen": required,
              "five_source_manifests_byte_identical": True, "source_manifest_sha256": sha(before),
              "new_test_executions": 0, "new_remote_collectors": 0,
              "scope": "Full original archive identity and original JUnit verification at source 55b334de; does not qualify every later branch head."}
    (HERE / "ROOT_ARCHIVE_RECEPTION.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
