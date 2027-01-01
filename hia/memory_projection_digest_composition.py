#!/usr/bin/env python3
"""Remove only the byte-bound canonical module before original digest admission.

This is a source composition proof.  It does not transfer either component's
native, Rust consumer, capacity, or full-product qualification.
"""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

MANIFEST = "hia/memory_projection_digest_composition.json"
MANIFEST_SHA256 = "a50bc03126e05f5e4a9c754ab2bd46a9e9f05c346dd415b4196d3e5e7f124a10"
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



MEMO_PROFILE = "memory-projection-digest-owned-memo-extents-v1"
MEMO_EXPORT_PATH = "codex-rs/utils/hia-native/src/lib.rs"
MEMO_EXPORT_IDENTITY = {
    "bytes": 32369,
    "sha256": "9c9a245aad757b4c90f87c2d2909409c07b5b6d3f250301d9615cdbac0b081a6",
    "git_blob": "8af1de686ce2eb5c3c080480bc6758f459436adc",
}
MEMO_EXPORT = "#[cfg(feature = \"memory-projection-digest\")]\npub use memory_projection_digest::memory_projection_digest_memo;\n"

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


def ordered_sort_api():
    path = Path(__file__).with_name("ordered_stable_sort.py")
    spec = importlib.util.spec_from_file_location("ordered_sort_source_author", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
        assert len(modules) in (189, 190)
        composed = len(modules) == 190
        if composed:
            memo_profile = lock["memory_profiles"].pop(DIGEST_MODULE)
            assert type(memo_profile) is str and memo_profile == MEMO_PROFILE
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
            assert DIGEST_MODULE not in lock["memory_profiles"]
            assert CANONICAL_MODULE not in modules
            assert CANONICAL_MODULE not in lock["memory_profiles"]

        assert len(modules) == len(module_roles) == 189
        assert modules[-1] == DIGEST_MODULE
        assert module_roles[-1]["module"] == DIGEST_MODULE
        digest_role = module_roles[-1]
        assert {key: digest_role[key] for key in SOURCE_FIELDS} == source_fields(
            (self.root / "hia/memory_projection_digest.hepta").read_bytes()
        )
        # The complete ordered-support source is a separate implementation
        # layer.  Admit all of its current bytes before recovering its exact
        # original role identity in the returned predecessor view.  A projected
        # 189 view must already contain that identity; it cannot accept the
        # current 190 registration in place of its complete original source.
        support_source = (self.root / "hia/knowledge_support_normalize.hepta").read_bytes()
        support_before = ordered_sort_api().recover(support_source, "support")
        support_role, = [row for row in roles["modules"]
                         if row["module"] == "knowledge_support_normalize"]
        expected_support = support_source if composed else support_before
        assert {key: support_role[key] for key in SOURCE_FIELDS} == source_fields(expected_support)
        support_role.update(source_fields(support_before))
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
        """Undo the one canonical layer, then verify the complete d5 byte image."""
        assert type(path) is str and path in self.production
        assert type(content) is bytes
        row = self.production[path]
        if self.composed and path == MEMO_EXPORT_PATH:
            exact(MEMO_EXPORT_IDENTITY, content)
            fragment = MEMO_EXPORT.encode("utf-8")
            assert content.count(fragment) == 1
            content = content.replace(fragment, b"", 1)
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
