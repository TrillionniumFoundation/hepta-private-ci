#!/usr/bin/env python3
"""Remove byte-bound canonical and reviewed main source layers for admission.

This is a source composition proof.  It does not transfer either component's
native, Rust consumer, capacity, or full-product qualification.
"""

import copy
import hashlib
import json
from pathlib import Path
import sys

MANIFEST = "hia/memory_projection_digest_composition.json"
MANIFEST_SHA256 = "5998e9c1d407b0f62b2fbd44c6a16c1399d8ac0e1227f039a2efe04ba3901720"
PREDECESSOR = "d5c767efe11f76e024f3e34d2f54ee8a1cb03a00"
DIGEST_MODULE = "memory_projection_digest"
CANONICAL_MODULE = "memory_projection_canonicalize"
SOURCE_FIELDS = {"source_sha256", "source_git_blob"}
PRODUCTION_PATHS = {
    "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "codex-rs/hepta-memory/src/cognitive_store.rs",
    "codex-rs/hepta-memory/src/lib.rs",
    "codex-rs/hepta-memory/Cargo.toml",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
}


def identity(content):
    assert type(content) is bytes
    return {
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(content)).encode() + b"\0" + content
        ).hexdigest(),
    }


def exact(expected, content):
    assert type(expected) is dict
    assert set(expected) in (
        {"bytes", "sha256", "git_blob"},
        {"path", "bytes", "sha256", "git_blob"},
    )
    assert type(expected["bytes"]) is int and expected["bytes"] >= 0
    assert identity(content) == {
        key: expected[key] for key in ("bytes", "sha256", "git_blob")
    }, expected.get("path", "composition input")


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def source_fields(content):
    row = identity(content)
    return {"source_sha256": row["sha256"], "source_git_blob": row["git_blob"]}


# BEGIN EXACT PHASE REGISTRATION LAYER
PHASE_MODULE = "neuron_phase_belief"
PHASE_PROFILE = "borrowed-buffers-u32-v1"
PHASE_IDENTITY = {
    "bytes": 54770,
    "sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676",
    "git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d",
}
PHASE_ROLE = json.loads(r'''{
  "module": "neuron_phase_belief",
  "role": "retained_oracle_only",
  "production_protocol_superseded": false,
  "replacement": null,
  "entry_profile": "borrowed-buffers-u32-v1",
  "hia_source": "hia/neuron_phase_belief.hepta",
  "production_link_sites": [],
  "production_entry": "Retained static Phase kernel generated from the exact original numeric source. The locked module is built with the complete current inventory; no Rust owner or production link site is registered by this source change. Static native ABI, numerical comparison, owner commit/replay and performance qualifications remain independent and are not inherited from prior shared-library or research results.",
  "consumer_packages": [],
  "source_git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d",
  "source_sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676",
  "authored_from_revision": "e6d6f5762658bcf672ebe6f77546613b0cd2b2e8",
  "historical_qualification_transferred": false,
  "performance_qualified": false,
  "production_owner_linked": false,
  "static_native_qualification_required": true
}''')


def project_phase_registration(root, lock, roles):
    """Undo only the declared Phase layer before the original Memory proof."""
    if sys.flags.optimize:
        raise RuntimeError("Phase registration admission requires active assertions")
    assert type(lock) is dict and type(roles) is dict
    lock, roles = copy.deepcopy(lock), copy.deepcopy(roles)
    modules, rows = lock["modules"], roles["modules"]
    assert type(modules) is list and type(rows) is list
    assert all(type(name) is str for name in modules)
    assert all(type(row) is dict and type(row.get("module")) is str for row in rows)
    names = [row["module"] for row in rows]
    assert len(modules) == len(set(modules))
    assert len(names) == len(set(names))
    assert len(modules) == len(rows) and set(modules) == set(names)
    profiles, memory = lock["entry_profiles"], lock["memory_profiles"]
    assert type(profiles) is dict and type(memory) is dict
    if PHASE_MODULE not in modules:
        assert PHASE_MODULE not in profiles and PHASE_MODULE not in memory
        return lock, roles
    assert len(modules) == len(rows) == 191
    assert modules[-1] == names[-1] == PHASE_MODULE
    assert modules[-2] == names[-2] == CANONICAL_MODULE
    assert profiles[PHASE_MODULE] == PHASE_PROFILE
    assert PHASE_MODULE not in memory
    row = rows[-1]
    for field in (
        "production_protocol_superseded",
        "historical_qualification_transferred",
        "performance_qualified",
        "production_owner_linked",
    ):
        assert row[field] is False
    assert row["static_native_qualification_required"] is True
    assert json.dumps(
        row, sort_keys=True, ensure_ascii=False, allow_nan=False
    ) == json.dumps(
        PHASE_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False
    )
    exact(PHASE_IDENTITY, (Path(root) / PHASE_ROLE["hia_source"]).read_bytes())
    assert modules.pop() == PHASE_MODULE
    assert rows.pop()["module"] == PHASE_MODULE
    assert profiles.pop(PHASE_MODULE) == PHASE_PROFILE
    return lock, roles
# END EXACT PHASE REGISTRATION LAYER


class Composition:
    def __init__(self, root, *, manifest_bytes=None):
        if sys.flags.optimize:
            raise RuntimeError("composition admission requires active assertions")
        self.root = Path(root)
        raw = (
            (self.root / MANIFEST).read_bytes()
            if manifest_bytes is None
            else manifest_bytes
        )
        assert type(raw) is bytes
        assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256
        value = json.loads(raw)
        assert value["schema"] == (
            "codex.hia.memory-projection-digest.canonical-composition.v1"
        )
        assert value["predecessor_commit"] == PREDECESSOR
        assert value["appended_module"] == CANONICAL_MODULE
        assert type(value["predecessor_inventory_size"]) is int
        assert value["predecessor_inventory_size"] == 189
        assert type(value["composed_inventory_size"]) is int
        assert value["composed_inventory_size"] == 190
        assert value["original_189_qualification_transferred"] is False
        assert value["canonical_190_independent_qualification_required"] is True
        self.manifest = value
        self.registration_inputs = {
            row["path"]: row for row in value["predecessor_registration_inputs"]
        }
        assert len(self.registration_inputs) == 2
        assert set(self.registration_inputs) == {
            "hia/toolchain.json", "hia/joint_module_roles.json"
        }
        rows = value["production_sources"]
        assert type(rows) is list and len(rows) == 7
        self.production = {row["path"]: row for row in rows}
        assert set(self.production) == PRODUCTION_PATHS
        lock = json.loads((self.root / "hia/toolchain.json").read_bytes())
        roles = json.loads((self.root / "hia/joint_module_roles.json").read_bytes())
        _, _, self.composed = self.project_registrations(lock, roles)

    def project_registrations(self, lock, roles):
        """Return the exact original 189 view without mutating either input."""
        assert type(lock) is dict and type(roles) is dict
        lock = copy.deepcopy(lock)
        roles = copy.deepcopy(roles)
        modules = lock["modules"]
        module_roles = roles["modules"]
        assert type(modules) is list and type(module_roles) is list
        assert all(type(name) is str for name in modules)
        assert len(modules) == len(set(modules))
        assert all(type(row) is dict and type(row.get("module")) is str
                   for row in module_roles)
        names = [row["module"] for row in module_roles]
        assert len(names) == len(set(names))
        assert len(module_roles) == len(modules)
        assert set(names) == set(modules)
        lock, roles = project_phase_registration(self.root, lock, roles)
        modules, module_roles = lock["modules"], roles["modules"]
        assert len(modules) in (189, 190)
        composed = len(modules) == 190
        if composed:
            assert modules[-1] == CANONICAL_MODULE
            assert module_roles[-1]["module"] == CANONICAL_MODULE
            assert type(lock["memory_profiles"]) is dict
            assert lock["memory_profiles"].pop(CANONICAL_MODULE) == (
                self.manifest["appended_memory_profile"]
            )
            role = module_roles.pop()
            assert set(role) == (
                set(self.manifest["appended_role_without_current_source"])
                | SOURCE_FIELDS
            )
            metadata = {
                key: value for key, value in role.items()
                if key not in SOURCE_FIELDS
            }
            for field in (
                "historical_qualification_transferred",
                "production_protocol_superseded",
                "performance_qualified",
            ):
                assert metadata[field] is False
            assert json.dumps(
                metadata, sort_keys=True, ensure_ascii=False, allow_nan=False
            ) == json.dumps(
                self.manifest["appended_role_without_current_source"],
                sort_keys=True, ensure_ascii=False, allow_nan=False,
            )
            assert {key: role[key] for key in SOURCE_FIELDS} == source_fields(
                (self.root / "hia/memory_projection_canonicalize.hepta").read_bytes()
            )
            assert modules.pop() == CANONICAL_MODULE
        else:
            assert CANONICAL_MODULE not in modules
            assert CANONICAL_MODULE not in lock["memory_profiles"]

        assert len(modules) == len(module_roles) == 189
        assert modules[-1] == DIGEST_MODULE
        assert module_roles[-1]["module"] == DIGEST_MODULE
        digest_role = module_roles[-1]
        assert {key: digest_role[key] for key in SOURCE_FIELDS} == source_fields(
            (self.root / "hia/memory_projection_digest.hepta").read_bytes()
        )
        # Only this component's two current-source fields are normalized for the
        # predecessor identity proof.  All role metadata and every other role
        # remain covered by the exact complete predecessor serialization.
        comparison_roles = copy.deepcopy(roles)
        comparison_roles["modules"][-1].update(
            self.manifest["predecessor_digest_role_source"]
        )
        exact(self.registration_inputs["hia/toolchain.json"], encoded(lock))
        exact(self.registration_inputs["hia/joint_module_roles.json"],
              encoded(comparison_roles))
        return lock, roles, composed

    def project_production(self, path, content):
        """Undo only registered source layers, then verify the complete d5 image."""
        assert type(path) is str and path in self.production
        assert type(content) is bytes
        row = self.production[path]
        expected = (
            row["current_identity"] if self.composed
            else row["predecessor_identity"]
        )
        exact(expected, content)
        if self.composed:
            text = content.decode("utf-8")
            for operation in row["operations"]:
                assert set(operation) == {
                    "occurrences", "current_text", "predecessor_text"
                }
                assert type(operation["occurrences"]) is int
                assert operation["occurrences"] == 1
                assert type(operation["current_text"]) is str
                assert type(operation["predecessor_text"]) is str
                assert operation["current_text"]
                assert text.count(operation["current_text"]) == 1, path
                text = text.replace(
                    operation["current_text"], operation["predecessor_text"], 1
                )
            content = text.encode("utf-8")
        exact(row["predecessor_identity"], content)
        return content
