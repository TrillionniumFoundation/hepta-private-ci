#!/usr/bin/env python3
"""Exact current source inverse; no historical execution qualification transfers."""

import hashlib
import json
from pathlib import Path
import sys

MANIFEST = Path(__file__).with_suffix(".json")
MANIFEST_SHA256 = "755738cfd8b02fb105c9b96f43bc16363b5ba49017891ee381fe29c173251bfe"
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
    "codex-rs/hepta-neuron/Cargo.toml",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/src/lib.rs",
    "hia/build.py",
    "hia/cargo_owned_build.rs",
    "hia/owned_allocator_backend.py",
    "hia/platform_manifest.py",
    "hia/toolchain.json",
    "hia/joint_module_roles.json",
    "hia/tests/test_network_host_abi.py",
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
    assert value["source_base"] == "2eadb0889d28bdbdb4121770419dedff8b3efcd4"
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


def registration_view(root, lock, roles):
    """Bind the actual 193 documents before returning their historical 192 view."""
    assert type(lock) is dict and type(roles) is dict
    modules, rows, profiles = lock["modules"], roles["modules"], lock["entry_profiles"]
    assert type(modules) is list and type(rows) is list and type(profiles) is dict
    assert all(type(name) is str for name in modules)
    assert all(type(row) is dict and type(row.get("module")) is str for row in rows)
    forecast = "gaussian_pairwise_forecast"
    if (forecast not in modules and forecast not in profiles
            and all(row["module"] != forecast for row in rows)):
        return lock, roles
    historical = []
    for relative, value in (("hia/toolchain.json", lock),
                            ("hia/joint_module_roles.json", roles)):
        path = Path(root) / relative
        assert path.is_file() and not path.is_symlink(), relative
        raw = path.read_bytes()
        previous = project(relative, raw)
        canonical = lambda item: json.dumps(
            item, sort_keys=True, ensure_ascii=False, allow_nan=False)
        assert canonical(value) == canonical(json.loads(raw)), relative
        historical.append(json.loads(previous))
    previous_lock, previous_roles = historical
    assert len(modules) == len(rows) == 193
    assert len(previous_lock["modules"]) == len(previous_roles["modules"]) == 192
    assert modules[-1] == rows[-1]["module"] == forecast
    return previous_lock, previous_roles
