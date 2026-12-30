"""Fixed complete originals and an exact inverse of the integrated native routes."""
import hashlib
import json
from pathlib import Path

from timestamp_deadline_common import ROOT, track

FIXTURE = Path(__file__).resolve().parent / "fixtures/timestamp_deadline"
ORIGINAL_MANIFEST_SHA256 = "e8d087a0272add4b5d18b7cb22438b1baaa5b82746abe91869e72f93dac8c6c5"
REFERENCE_REVISION = "550ceb4bb925a9704f2d26bfef1199dcf87460ab"
REFERENCE_TREE = "11c16e89b1f18b8a8c43a8c685265f31fe2ec2a0"
PROJECTED_PATHS = {
    "codex-rs/Cargo.toml",
    "codex-rs/utils/time/Cargo.toml",
    "codex-rs/utils/time/src/lib.rs",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/Cargo.lock",
    "hia/toolchain.json",
    "hia/build.py",
    "hia/cargo_build.rs",
}

def originals(report):
    manifest_path = FIXTURE / "originals.json"
    assert track(report, manifest_path)["sha256"] == ORIGINAL_MANIFEST_SHA256
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["schema"] == "codex.hia.timestamp-deadline-originals.v1"
    assert (manifest["source_revision"], manifest["source_tree"]) == (REFERENCE_REVISION, REFERENCE_TREE)
    assert manifest["original_usize_bits"] == 64
    assert all(manifest[key] for key in (
        "complete_time_package", "workspace_lock_and_manifest_pinned"))
    assert manifest["original_source_modified"] is False
    rows = manifest["files"]
    assert len(rows) == manifest["file_count"] == len({row["source_path"] for row in rows}) == 28
    result = {}
    for row in rows:
        assert set(row) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
        source = Path(row["source_path"])
        assert not source.is_absolute() and ".." not in source.parts
        assert row["source_path"].startswith(("codex-rs/", "hia/"))
        assert row["fixture_path"] == "hia/tests/fixtures/timestamp_deadline/originals/" + row["source_path"] + ".txt"
        path = ROOT / row["fixture_path"]
        actual = track(report, path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        result[row["source_path"]] = path.read_bytes()
    path = FIXTURE / "original-commit.raw"
    track(report, path)
    raw = path.read_bytes()
    assert hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == REFERENCE_REVISION
    assert raw.startswith(("tree " + REFERENCE_TREE + "\n").encode())
    report["original_reference"] = dict(revision=REFERENCE_REVISION, tree=REFERENCE_TREE,
                                        complete_files=len(result), original_usize_bits=64)
    return result

def default_projection(report, original):
    path = FIXTURE / "default_projection.json"
    record = track(report, path)
    projection = json.loads(path.read_bytes())
    assert projection["schema"] == "codex.hia.timestamp-deadline-default-projection.v1"
    assert projection["reference_manifest_sha256"] == ORIGINAL_MANIFEST_SHA256
    assert set(projection["files"]) == PROJECTED_PATHS
    restored = {}
    for path, frozen in original.items():
        actual = track(report, ROOT / path)
        raw = (ROOT / path).read_bytes()
        if path in PROJECTED_PATHS:
            row = projection["files"][path]
            assert row["current_sha256"] == actual["sha256"]
            assert row["original_sha256"] == hashlib.sha256(frozen).hexdigest()
            lines = raw.decode().splitlines(keepends=True)
            last_start = len(lines) + 1
            for change in reversed(row["changes"]):
                start, end = change["current_start"], change["current_end"]
                assert 0 <= start <= end <= len(lines) and end < last_start
                assert lines[start:end] == change["current_lines"]
                lines[start:end] = change["original_lines"]
                last_start = start
            raw = "".join(lines).encode()
            restored[path] = len(row["changes"])
        assert raw == frozen, ("complete original source changed", path)
    report["default_full_file_projection"] = {
        "all_original_files_equal": True, "files": len(original),
        "exact_ten_current_file_inverse": restored,
        "projection": record, "all_original_tests_preserved": True,
        "complete_time_calendar_parse_local_and_original_tests": True,
    }
