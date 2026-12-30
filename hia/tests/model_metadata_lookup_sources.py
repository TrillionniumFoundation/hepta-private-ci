"""Fixed complete original files and an exact integrated native-route inverse."""
import hashlib
import json
from pathlib import Path

from model_metadata_lookup_common import ROOT, track

FIXTURE = Path(__file__).resolve().parent / "fixtures/model_metadata_lookup"
ORIGINAL_MANIFEST_SHA256 = "0eb8887e0e9b2e205439d56b4ecde1f85b902c18b15df9b8d27bdfb05eb76884"
REFERENCE_REVISION = "550ceb4bb925a9704f2d26bfef1199dcf87460ab"
REFERENCE_TREE = "11c16e89b1f18b8a8c43a8c685265f31fe2ec2a0"
PROJECTED_PATHS = {
    "codex-rs/Cargo.toml",
    "codex-rs/models-manager/Cargo.toml",
    "codex-rs/models-manager/src/lib.rs",
    "codex-rs/models-manager/src/manager.rs",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "hia/build.py",
    "hia/toolchain.json",
    "codex-rs/Cargo.lock",
    "codex-rs/utils/time/Cargo.toml",
    "codex-rs/utils/time/src/lib.rs",
    "hia/cargo_build.rs",
}

def originals(report):
    manifest_path = FIXTURE / "originals.json"
    assert track(report, manifest_path)["sha256"] == ORIGINAL_MANIFEST_SHA256
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["schema"] == "codex.hia.model-metadata-lookup-originals.v1"
    assert (manifest["source_revision"], manifest["source_tree"]) == (REFERENCE_REVISION, REFERENCE_TREE)
    assert manifest["original_usize_bits"] == 64
    assert all(manifest[key] for key in (
        "complete_models_manager_package", "complete_time_package",
        "complete_protocol_package", "complete_output_truncation_package",
        "complete_template_package", "workspace_lock_and_manifest_pinned"))
    assert manifest["original_source_modified"] is False
    rows = manifest["files"]
    assert len(rows) == manifest["file_count"] == len({row["source_path"] for row in rows}) == 122
    result = {}
    for row in rows:
        assert set(row) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
        source = Path(row["source_path"])
        assert not source.is_absolute() and ".." not in source.parts
        assert row["source_path"].startswith(("codex-rs/", "hia/"))
        assert row["fixture_path"] == "hia/tests/fixtures/model_metadata_lookup/originals/" + row["source_path"] + ".txt"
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
    assert projection["schema"] == "codex.hia.model-metadata-lookup-default-projection.v1"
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
        "exact_thirteen_current_file_inverse": restored,
        "projection": record, "all_original_tests_preserved": True,
        "whole_manager_model_info_protocol_config_and_semantic_dependency_sources": True,
    }
