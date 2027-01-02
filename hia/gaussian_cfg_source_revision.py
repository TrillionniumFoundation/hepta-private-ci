#!/usr/bin/env python3
"""Exact current source inverse; no historical execution qualification transfers."""

import hashlib
import json
from pathlib import Path
import sys

MANIFEST = Path(__file__).with_suffix(".json")
MANIFEST_SHA256 = "d2ec14a370389a97fcb3bee4f3fd3c71da20b8213bc52c4f0873904c3a055fdf"
SOURCE_PATHS = (
    "codex-rs/hepta-neuron/BUILD.bazel",
    "codex-rs/hepta-neuron/src/gaussian_pairwise_frame.rs",
    "codex-rs/hepta-neuron/src/gaussian_pairwise_frame_tests.rs",
    "codex-rs/hepta-neuron/src/lib.rs",
    "codex-rs/hepta-neuron/src/phase_belief_cell.rs",
    "codex-rs/utils/hia-native/build.rs",
    "hia/cargo_owned_object.rs",
    "hia/consumer_manifest.py",
    "hia/memory_projection_digest_composition.py",
    "hia/tests/test_memory_projection_digest_abi.py",
    "hia/tests/test_memory_projection_digest_source.py",
    "hia/tests/test_neuron_phase_belief_registration.py",
)
QUALIFICATION_FIELDS = (
    "historical_qualification_transferred",
    "native_qualification_transferred",
    "performance_qualification_transferred",
)


def identity(content):
    assert type(content) is bytes
    return {
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(content)).encode() + b"\0" + content
        ).hexdigest(),
    }


def validated_layer(raw):
    if sys.flags.optimize:
        raise RuntimeError("reviewed source inversion requires active assertions")
    assert type(raw) is bytes
    assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256
    value = json.loads(raw)
    assert set(value) == {"schema", "source_base", "sources", *QUALIFICATION_FIELDS}
    assert value["schema"] == "codex.hia.gaussian-cfg-source-revision.v1"
    assert value["source_base"] == "0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171"
    assert all(value[field] is False for field in QUALIFICATION_FIELDS)
    rows = value["sources"]
    assert type(rows) is list and tuple(row["path"] for row in rows) == SOURCE_PATHS
    for row in rows:
        assert set(row) == {"path", "previous_identity", "current_identity", "operations"}
        for key in ("previous_identity", "current_identity"):
            assert set(row[key]) == {"bytes", "sha256", "git_blob"}
            assert type(row[key]["bytes"]) is int and row[key]["bytes"] > 0
        assert type(row["operations"]) is list and row["operations"]
        for operation in row["operations"]:
            assert set(operation) == {"occurrences", "current_text", "previous_text"}
            assert type(operation["occurrences"]) is int and operation["occurrences"] == 1
            assert type(operation["current_text"]) is str and operation["current_text"]
            assert type(operation["previous_text"]) is str
    return value


def layer():
    assert MANIFEST.is_file() and not MANIFEST.is_symlink()
    return validated_layer(MANIFEST.read_bytes())


def project(path, content):
    """Accept one complete reviewed current image before undoing literal edits."""
    assert type(path) is str and type(content) is bytes
    rows = [row for row in layer()["sources"] if row["path"] == path]
    if not rows:
        return content
    row, = rows
    assert identity(content) == row["current_identity"], path
    text = content.decode("utf-8")
    for operation in row["operations"]:
        assert text.count(operation["current_text"]) == 1, path
        text = text.replace(operation["current_text"], operation["previous_text"], 1)
    previous = text.encode("utf-8")
    assert identity(previous) == row["previous_identity"], path
    return previous
