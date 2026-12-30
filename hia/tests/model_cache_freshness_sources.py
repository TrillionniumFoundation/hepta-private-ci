"""Pinned whole source files and exact default projections for the cache oracle."""
import hashlib
import json
import re
from pathlib import Path

from model_cache_freshness_common import ROOT, track

FIXTURE = Path(__file__).resolve().parent / "fixtures/model_cache_freshness"
ORIGINAL_MANIFEST_SHA256 = "eb35e507005883c45329b9bf335f76b6d14d3654ee1b96b966fdce8d174cb97f"
REFERENCE_REVISION = "518f21957f4c511126dfc9954b6175aaa822a3ce"
REFERENCE_TREE = "a5ed420cb8d9ba05016f1d85ad9eaa6715113ce1"

def originals(report):
    manifest_path = FIXTURE / "originals.json"
    assert track(report, manifest_path)["sha256"] == ORIGINAL_MANIFEST_SHA256
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["schema"] == "codex.hia.model-cache-freshness-originals.v1"
    assert (manifest["source_revision"], manifest["source_tree"]) == (REFERENCE_REVISION, REFERENCE_TREE)
    assert all(manifest[key] for key in ("complete_models_manager_package", "complete_time_package",
                                       "complete_protocol_package", "workspace_lock_and_manifest_pinned"))
    assert not manifest["original_source_modified"]
    rows = manifest["files"]
    assert len(rows) == manifest["file_count"] == len({row["source_path"] for row in rows}) == 96
    result = {}
    for row in rows:
        path = ROOT / row["fixture_path"]
        actual = track(report, path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        result[row["source_path"]] = path.read_bytes()
    path = FIXTURE / "original-commit.raw"
    track(report, path)
    raw = path.read_bytes()
    assert hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == REFERENCE_REVISION
    assert raw.startswith(("tree " + REFERENCE_TREE + "\n").encode())
    return result

def remove_once(text, addition):
    assert text.count(addition) == 1, addition
    return text.replace(addition, "", 1)

def default_projection(report, original):
    values = {path: (ROOT / path).read_text() for path in original}
    lookup_projection_path = ROOT / "hia/tests/fixtures/model_metadata_lookup/default_projection.json"
    lookup_projection_identity = track(report, lookup_projection_path)
    lookup_projection = json.loads(lookup_projection_path.read_bytes())
    assert lookup_projection["schema"] == "codex.hia.model-metadata-lookup-default-projection.v1"
    assert lookup_projection["reference_manifest_sha256"] == "0eb8887e0e9b2e205439d56b4ecde1f85b902c18b15df9b8d27bdfb05eb76884"
    lookup_paths = {
        "codex-rs/models-manager/Cargo.toml", "codex-rs/models-manager/src/lib.rs",
        "codex-rs/models-manager/src/manager.rs", "codex-rs/utils/hia-native/Cargo.toml",
        "codex-rs/utils/hia-native/build.rs", "codex-rs/utils/hia-native/src/lib.rs",
    }
    assert set(values) & set(lookup_projection["files"]) == lookup_paths
    for lookup_path in sorted(lookup_paths):
        change = lookup_projection["files"][lookup_path]
        assert hashlib.sha256(values[lookup_path].encode()).hexdigest() == change["current_sha256"]
        lines = values[lookup_path].splitlines(keepends=True)
        previous = len(lines) + 1
        for row in reversed(change["changes"]):
            begin, end = row["current_start"], row["current_end"]
            assert 0 <= begin <= end <= len(lines) and end < previous
            assert lines[begin:end] == row["current_lines"]
            lines[begin:end] = row["original_lines"]
            previous = begin
        values[lookup_path] = "".join(lines)
        assert hashlib.sha256(values[lookup_path].encode()).hexdigest() == change["original_sha256"]
    report["lookup_migration_inverse_before_cache_inverse"] = {
        "files": sorted(lookup_paths), "projection": lookup_projection_identity,
        "all_existing_cache_projection_assertions_retained": True,
    }
    path = "codex-rs/models-manager/src/cache.rs"
    values[path] = remove_once(values[path], '    #[cfg(not(feature = "hia-native"))]\n')
    added = ('\n    #[cfg(feature = "hia-native")]\n'
             '    fn is_fresh(&self, ttl: Duration) -> bool {\n'
             '        crate::hia_native_model_cache_freshness::is_fresh(self.fetched_at, ttl)\n'
             '    }\n')
    values[path] = remove_once(values[path], added)
    path = "codex-rs/models-manager/src/lib.rs"
    values[path] = remove_once(values[path], '#[cfg(feature = "hia-native")]\nmod hia_native_model_cache_freshness;\n')
    path = "codex-rs/models-manager/Cargo.toml"
    for added in ('    "dep:codex-utils-hia-native",\n',
                  '    "codex-utils-hia-native/model-cache-freshness",\n',
                  'codex-utils-hia-native = { workspace = true, optional = true }\n'):
        values[path] = remove_once(values[path], added)
    path = "codex-rs/utils/hia-native/Cargo.toml"
    values[path] = remove_once(values[path], 'model-cache-freshness = ["hia-native"]\n')
    path = "codex-rs/utils/hia-native/build.rs"
    values[path] = remove_once(values[path],
        '    if std::env::var_os("CARGO_FEATURE_MODEL_CACHE_FRESHNESS").is_some() {\n'
        '        link_native("model_cache_freshness");\n    }\n')
    path = "codex-rs/utils/hia-native/src/lib.rs"
    values[path] = remove_once(values[path], '    feature = "model-cache-freshness",\n')
    values[path] = remove_once(values[path],
        '\n#[cfg(feature = "model-cache-freshness")]\nmod model_cache_freshness;\n'
        '#[cfg(feature = "model-cache-freshness")]\npub use model_cache_freshness::model_cache_freshness;\n')
    path = "codex-rs/Cargo.lock"
    block = re.search(r'\[\[package\]\]\nname = "codex-models-manager"\n.*?(?=\n\[\[package\]\]|\Z)',
                      values[path], re.DOTALL)
    assert block is not None
    reduced = remove_once(block.group(), ' "codex-utils-hia-native",\n')
    values[path] = values[path][:block.start()] + reduced + values[path][block.end():]
    for path, frozen in original.items():
        assert values[path].encode() == frozen, ("complete original source changed", path)
        track(report, ROOT / path)
    report["default_full_file_projection"] = {
        "all_original_files_equal": True, "files": len(original),
        "only_exact_optional_feature_route_and_own_lock_edge_removed": True,
        "complete_real_timestamp_protocol_models_sources_unchanged": True,
        "original_cache_io_and_tests_unchanged": True,
    }
