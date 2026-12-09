#!/usr/bin/env python3
"""Read-only verification of the retained failed initialization; no owner/model imports."""

import hashlib
import json
import struct
import tarfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ARCHIVE_SHA256 = "fb38c9511433539ba7f0bda359300d657c10bfde16ce30c5bede47359a40619b"
DOMAIN = b"hepta.authority-frontier-file.frame.v1\0"


def frontier(data, owner):
    assert len(data) <= 16 * 1024 * 1024
    assert data.startswith(b"HPTAFR01")
    offset = 8
    previous = bytes(32)
    records = []
    while offset < len(data):
        size = struct.unpack(">I", data[offset : offset + 4])[0]
        offset += 4
        assert 0 < size <= 16 * 1024
        payload = data[offset : offset + size]
        offset += size
        digest = data[offset : offset + 32]
        offset += 32
        assert len(payload) == size and len(digest) == 32
        assert hashlib.sha256(DOMAIN + payload).digest() == digest
        record = json.loads(payload)
        assert record["schema_version"] == 1
        assert record["owner_id"] == owner
        assert record["sequence"] == len(records)
        assert bytes(record["previous"]) == previous
        previous = digest
        records.append(record)
    assert offset == len(data) and records
    return records


def registry_digest(state):
    """Exact 3ade authority_lease.rs::frontier_for_state field encoding."""
    h = hashlib.sha256(b"hepta.kernel.authority.lease-frontier.v2\0")

    def u64(value):
        h.update(struct.pack("<Q", value))

    def text(value):
        encoded = value.encode("utf-8")
        u64(len(encoded))
        h.update(encoded)

    u64(state["authority_epoch"])
    u64(state["store_revision"])
    u64(len(state["leases"]))
    for lease_id, lease in sorted(state["leases"].items()):
        text(lease_id)
        h.update(struct.pack("<I", lease["schema_version"]))
        text(lease["lease_id"])
        u64(lease["authority_epoch"])
        u64(lease["revision"])
        binding = lease["binding"]
        for field in ("principal_id", "operation_class", "destination_id"):
            text(binding[field])
        h.update(bytes(binding["scope_sha256"]))
        h.update(bytes(binding["payload_sha256"]))
        u64(lease["issued_at_unix_ms"])
        u64(lease["expires_at_unix_ms"])
    u64(len(state["retired_revisions"]))
    for lease_id, revision in sorted(state["retired_revisions"].items()):
        text(lease_id)
        u64(revision)
    u64(len(state["revocations"]))
    for lease_id, revocation in sorted(state["revocations"].items()):
        text(lease_id)
        h.update(struct.pack("<I", revocation["schema_version"]))
        text(revocation["lease_id"])
        u64(revocation["authority_epoch"])
        u64(revocation["lease_revision"])
        u64(revocation["store_revision"])
        h.update(bytes(revocation["reason_sha256"]))
        u64(revocation["revoked_at_unix_ms"])
    return h.digest()


def main():
    archive = ROOT / "dense-initialization-originals.tar.gz"
    raw = archive.read_bytes()
    assert len(raw) == 3989
    assert hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA256
    manifest = json.loads((ROOT / "DENSE_COLLECTION.json").read_text())
    expected = {
        row["path"]: (row["bytes"], row["sha256"])
        for row in manifest["records"]
        if row["kind"] == "file"
    }
    files = {}
    directories = []
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            assert not member.name.startswith("/")
            assert ".." not in Path(member.name).parts
            assert member.isdir() or member.isfile()
            name = str(Path(member.name).relative_to("dense-initialization-originals"))
            if member.isdir():
                directories.append(name)
                continue
            assert name not in files
            files[name] = tar.extractfile(member).read()
    actual = {name: (len(data), hashlib.sha256(data).hexdigest()) for name, data in files.items()}
    assert actual == expected
    assert len(files) == 6 and sum(len(data) for data in files.values()) == 8401
    prefix = "independent-control-domain/"
    clock = frontier(files[prefix + "clock-floor/authority-frontier.v1"], "dense-clock")
    registry = frontier(
        files[prefix + "registry-floor/authority-frontier.v1"],
        "dense-qualification-actual-admin",
    )
    lease_owner = json.loads(files[prefix + "registry-state/authority-leases.json"])
    assert lease_owner["schema_version"] == 2
    assert lease_owner["owner_id"] == "dense-qualification-actual-admin"
    state = lease_owner["state"]
    assert registry[-1]["value"] == {
        "authority_epoch": state["authority_epoch"],
        "store_revision": state["store_revision"],
        "state_sha256": list(registry_digest(state)),
    }
    assert set(state["leases"]) == {"dense-original-memory-owner"}
    lease = state["leases"]["dense-original-memory-owner"]
    assert lease["revision"] == 1
    assert lease["issued_at_unix_ms"] == 1796826424972
    assert lease["expires_at_unix_ms"] - lease["issued_at_unix_ms"] == 600000
    assert prefix + "memory-cut" in directories
    assert not any(name.startswith(prefix + "memory-cut/") for name in files)
    assert not any(name.startswith("memory-domain/") for name in files)
    assert "source-window.json" not in files and "one-fit-intent.json" not in files
    result = {
        "schema": "hepta.failed-initialization.readonly-verification.v1",
        "archive_sha256": ARCHIVE_SHA256,
        "regular_files": len(files),
        "original_bytes": sum(len(data) for data in files.values()),
        "clock_frame_count": len(clock),
        "clock_values": [record["value"] for record in clock],
        "registry_frame_count": len(registry),
        "registry_frontier_matches_original_state": True,
        "memory_cut_empty": True,
        "no_cognitive_sqlite_original": True,
        "source_window_and_fit_intent_absent": True,
        "inferred_failure_stage": "Memory::new -> RegistryMemoryAuthorityV1::from_registry",
        "source_basis": "support/cell_head_artifact_memory.rs:125-138 at 3ade",
        "original_attempt_fit_calls": 0,
        "original_attempt_shadow_calls": 0,
        "new_behavior_tests": 0,
        "new_owner_or_model_calls": 0,
        "status": "passed",
        "scope": "Retained bytes and source-order inference; no reconstruction of transient clock/syscall failure.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
