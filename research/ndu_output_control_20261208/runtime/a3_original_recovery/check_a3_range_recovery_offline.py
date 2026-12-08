"""Offline transport recovery checks; no account, HTTP, neural or provider calls."""

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace


SOURCE = Path(__file__).with_name("a3_range_recovery_v1.py")
spec = importlib.util.spec_from_file_location("a3_recovery_reference", SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

headers = {
    "Content-Range": "bytes 9437184-10485759/56675744",
    "Content-Length": "1048576",
    "ETag": '"fixed"',
}
assert (
    module.validate_range_headers(206, headers, 9437184, 10485759, 56675744, None)
    == '"fixed"'
)
assert (
    module.validate_range_headers(206, headers, 9437184, 10485759, 56675744, '"fixed"')
    == '"fixed"'
)
negative_headers = [
    (200, headers, None),
    (206, {**headers, "Content-Range": "bytes 0-1048575/56675744"}, None),
    (206, {**headers, "Content-Range": "bytes 9437184-10485759/56675745"}, None),
    (206, {**headers, "Content-Length": "1048575"}, None),
    (206, {**headers, "Content-Encoding": "gzip"}, None),
    (206, headers, '"different"'),
    (206, {**headers, "Content-Range": "bytes 9437184-10485759/*"}, None),
]
rejections = []
for status, h, etag in negative_headers:
    try:
        module.validate_range_headers(status, h, 9437184, 10485759, 56675744, etag)
    except ValueError as exc:
        rejections.append(str(exc))
    else:
        raise AssertionError("Incorrect response was admitted")

archive = b"ABCDEFGHIJKL"
ndu = b"N" * 1447
manifest = b"M" * 344
module.CHUNK = 4
module.PREFIX_BYTES = 4
module.PREFIX_SHA = module.sha(archive[:4])
module.ARCHIVE_BYTES = len(archive)
module.ARCHIVE_SHA = module.sha(archive)
module.NDU_SHA = module.sha(ndu)
module.MANIFEST_SHA = module.sha(manifest)
declared = {
    "NDU_RESULT.json": {"bytes": len(ndu), "sha256": module.NDU_SHA},
    "RESULTS.tar.gz": {"bytes": len(archive), "sha256": module.ARCHIVE_SHA},
}


def fixture_download(url, path, **kwargs):
    assert url == "fixture-manifest"
    assert kwargs == {
        "expected_size": 344,
        "max_bytes": 65536,
        "require_content_length": True,
    }
    path.write_bytes(manifest)


def fixture_range(transport, redirect, url, path, start, end, previous_etag):
    assert url == "fixture-archive"
    body = archive[start : end + 1]
    assert len(body) == end - start + 1
    path.write_bytes(body)
    return {
        "start": start,
        "end": end,
        "total": len(archive),
        "bytes": len(body),
        "sha256": module.sha(body),
        "etag": '"fixture"',
        "http_status": 206,
        "content_range_exact": True,
        "content_length_exact": True,
    }


adapter = SimpleNamespace(
    transport=SimpleNamespace(download=fixture_download),
    _manifest_entries=lambda *args: declared,
)
module.official_adapter = lambda: (adapter, None)
module.original_catalog = lambda unused: (
    {
        "hepta-execution-manifest.json": "fixture-manifest",
        "RESULTS.tar.gz": "fixture-archive",
    },
    {"offline_fixture": True},
)
module.fetch_range = fixture_range

with tempfile.TemporaryDirectory() as temporary:
    parent = Path(temporary)
    module.ORIGINAL = parent / "original"
    module.ORIGINAL.mkdir()
    (module.ORIGINAL / "RESULTS.tar.gz").write_bytes(archive[:4])
    (module.ORIGINAL / "NDU_RESULT.json").write_bytes(ndu)
    module.ROOT = parent / "recoverable"
    (module.ROOT / "chunks").mkdir(parents=True)
    orphan = module.ROOT / "chunks/000000004.bin"
    orphan.write_bytes(archive[4:8])
    old_assembly = module.ROOT / "old/cache/RESULTS.tar.gz"
    old_assembly.parent.mkdir(parents=True)
    old_assembly.write_bytes(archive[:5])
    evidence = module.ROOT / "new"
    evidence.mkdir()
    module.run(SimpleNamespace(max_ranges=2, wall_seconds=480), evidence)
    result = json.loads((evidence / "RESULT.json").read_text())
    row = json.loads(orphan.with_suffix(".json").read_text())
    assert row["orphan_reconciled_by_fresh_exact_range"] is True
    assert orphan.read_bytes() == archive[4:8]
    assert old_assembly.read_bytes() == archive[:5]
    assert (evidence / "cache/RESULTS.tar.gz").read_bytes() == archive
    assert (evidence / "cache/NDU_RESULT.json").read_bytes() == ndu
    assert (
        result["full_archive_sha256_verified"]
        and not result["official_cache_import_performed"]
    )
    module.ROOT = parent / "different"
    (module.ROOT / "chunks").mkdir(parents=True)
    bad_orphan = module.ROOT / "chunks/000000004.bin"
    bad_orphan.write_bytes(b"BAD!")
    evidence = module.ROOT / "attempt"
    evidence.mkdir()
    try:
        module.run(SimpleNamespace(max_ranges=2, wall_seconds=480), evidence)
    except ValueError as exc:
        assert str(exc) == "ORPHAN_RANGE_DIFFERS_FROM_FRESH_READ"
    else:
        raise AssertionError("Different orphan bytes were admitted")
    assert bad_orphan.read_bytes() == b"BAD!"
    assert not bad_orphan.with_suffix(".json").exists()

receipt = {
    "schema": "hepta.original-a3-range-recovery.offline-checks.v1",
    "status": "passed",
    "helper_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "reference_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "positive_header_checks": 2,
    "negative_header_checks": rejections,
    "valid_orphan_reconciled_by_fresh_identical_range": True,
    "different_orphan_refused_and_preserved": True,
    "previous_incomplete_assembly_preserved_new_phase_rebuilds": True,
    "network_calls": 0,
    "account_calls": 0,
    "science_calls": 0,
    "fixture_values_are_not_provider_evidence": True,
}
path = SOURCE.with_name("A3_RANGE_OFFLINE_CHECKS.json")
with path.open("x") as stream:
    json.dump(receipt, stream, sort_keys=True, indent=2)
    stream.write("\n")
print(json.dumps(receipt, sort_keys=True))
