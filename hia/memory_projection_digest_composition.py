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
    row = project_phase_consumer_role(root, row)
    rows[-1] = row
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


# BEGIN EXACT PHASE OWNER SOURCE REGISTRATION
PHASE_CONSUMER_ROLE = json.loads('{"module": "neuron_phase_belief", "role": "current_opt_in_production", "production_protocol_superseded": false, "replacement": null, "entry_profile": "borrowed-buffers-u32-v1", "hia_source": "hia/neuron_phase_belief.hepta", "production_link_sites": ["codex-rs/utils/hia-native/build.rs"], "production_entry": "Under the explicit hia-native Cargo feature, PhaseBeliefCellV1::parse_hia_p32b3 selects the separately sealed HIA P32B3 backend and the safe six-argument 200/72/0 borrowed bridge. The admitted static archive digest is part of that backend seal; the default Rust backend, typed owner commit/replay/deduplication, clone and forecast boundaries remain independent. The current cold decoder still refuses this new backend. Native failures propagate without a successful Rust fallback. This is a source route declaration, not native, owner, cold-recovery, capacity or whole-product qualification; each current source tuple must run its original gates.", "consumer_packages": [{"package": "codex-hepta-neuron", "path": "codex-rs/hepta-neuron", "link_feature": "neuron-phase-belief"}], "source_git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d", "source_sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676", "authored_from_revision": "e6d6f5762658bcf672ebe6f77546613b0cd2b2e8", "historical_qualification_transferred": false, "performance_qualified": false, "production_owner_linked": true, "static_native_qualification_required": true, "owner_qualification_required": true, "whole_product_qualified": false, "production_source_revision": "21a961ba9c155077414c90d6ceb31721f9221121"}')
PHASE_CONSUMER_SOURCE_FILES = json.loads('[{"path": "codex-rs/hepta-neuron/BUILD.bazel", "bytes": 1825, "sha256": "5e93f6ffeddada86af817a7a25756ef539c3728242cbeca0c161299c772699f3", "git_blob": "56c582c2e1c3ff6cff1349c073da1ab2fea0371b"}, {"path": "codex-rs/hepta-neuron/Cargo.toml", "bytes": 1720, "sha256": "d18f18403ca52a80968e99430b1beb2b42436ff090624ad3c81ff66596ac17ae", "git_blob": "58b6235acf85df55e8598c3c56d1794146823c86"}, {"path": "codex-rs/hepta-neuron/src/cell_phase_belief_clone_tests.rs", "bytes": 15755, "sha256": "2a0d1fa35c80675a95d84315baa675aac60e2ee8c9655ccd6d95f6c7f4981f86", "git_blob": "9341738078a5a27811f289c867688b7d81ba65c3"}, {"path": "codex-rs/hepta-neuron/src/cell_phase_belief_hia_evidence.rs", "bytes": 1814, "sha256": "ef8aedad64087118b8e100ac082e927d0b4c9acc82a355f51c4b465fc1287389", "git_blob": "f2089e0c682c69c23fc0b1fab713a04ba17fb548"}, {"path": "codex-rs/hepta-neuron/src/cell_phase_belief_hia_tests.rs", "bytes": 19845, "sha256": "3e93333700bdc5f97ae5e9379d982e632948dc1ad1adb3d427a3de66f69355da", "git_blob": "db46f9f31c076bcda3b5c09d986e2eab081c29c9"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_cell.rs", "bytes": 16031, "sha256": "3cee37e3b1b292e9f6fe74d6729aab0ddd4c87027f8ca9d6fcafaecdf8bb20f9", "git_blob": "3a7ac8d9c1a4e0000cef19d6ab06606822027c11"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_clone.rs", "bytes": 13099, "sha256": "5013e2378dc503f82f4dedb3ec418c4aefef57abe9de2d57efe41cb9746f6986", "git_blob": "0a5144318efef0b34ce1be05db21e918827524ce"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_forecast.rs", "bytes": 10502, "sha256": "a8cb7d65fdc95b30ccfad0701d483a9b26ea3816fbde82960460f243bfb073c5", "git_blob": "6e4dccdde55703f2dee62c6cab45957fe4131b1e"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_native.rs", "bytes": 3508, "sha256": "9776d220619b11e292451d2b960dcafee15a313811975b064ff862e8d1a4677f", "git_blob": "70defe40768d7fe935ef02e46253683373da56c7"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_native_test_calls.rs", "bytes": 427, "sha256": "865fe540b83bf863a47ea7d159d669da2e3829b0fec0fb2315e8f38ef0e77957", "git_blob": "d3c818d377dabbbf0fe5c9236b7b52b53ace3cee"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_native_tests.rs", "bytes": 8960, "sha256": "0d7c48012c087cee3028069cb7fdb9a1f331891b32163765450bb1bef2d2032a", "git_blob": "de775f29c7b0c7beb36e0dd37ab874f517339276"}, {"path": "codex-rs/utils/hia-native/BUILD.bazel", "bytes": 738, "sha256": "0f90c99a4ec92ea8b319d0298fed3c38c6e37775c8ab7690a70b998fe1d52424", "git_blob": "38c0a1a0fcd91165a38fea68a8425e25df2a4d61"}, {"path": "codex-rs/utils/hia-native/Cargo.toml", "bytes": 6035, "sha256": "b529511e6eecd32d544bb21bebb2281a9f3b9a5132ef054875a9ddd2bf431cf1", "git_blob": "3be44e41cb89c9b477d5478ffba055b79f58f66e"}, {"path": "codex-rs/utils/hia-native/build.rs", "bytes": 19241, "sha256": "6ce57033123da9c12311619ddd5d67cb01f7d1d5dff77e516c2f35e1af05d1d2", "git_blob": "db4148160bc0e7104aff4b8c01c20e917c1110a5"}, {"path": "codex-rs/utils/hia-native/fixtures/phase_belief_oracle_v1.tsv", "bytes": 130772, "sha256": "57d7e1bd9bc14c93b1ff13604ce8509eff397c4db36af2c8ddbfc23034afc5c9", "git_blob": "d3fc1e7c6302815a45c5950439bea4c22f71bee2"}, {"path": "codex-rs/utils/hia-native/src/borrowed.rs", "bytes": 1583, "sha256": "64befd08864665eaa9bfe8d9bd8364e6ad07eb3bfa47a8a72da7ab423e910228", "git_blob": "2f93b71eaea6ed258360c0963553820531b8998a"}, {"path": "codex-rs/utils/hia-native/src/lib.rs", "bytes": 32557, "sha256": "32710ba02df654c383ed869dc6f1a789cc622459a707de964f4b17e9adcc39f3", "git_blob": "7e2b45f1fa3541617e93c74f73b5da39da864c54"}, {"path": "codex-rs/utils/hia-native/src/neuron_phase_belief.rs", "bytes": 1189, "sha256": "756d16f3fa14a544c0292a899b8dd238ef70dce63c8381b99ed51192c141c3fe", "git_blob": "aff698d9f24e8dc05ed7b056b77e15380b7c36bd"}, {"path": "codex-rs/utils/hia-native/src/neuron_phase_belief_tests.rs", "bytes": 5207, "sha256": "f72feac483600ace3acb4a07a90f5d27cf93c0f8c0651da4d3a296e782cf0007", "git_blob": "6b78c23b4ab15cc1f0f18d9c7c99b65deae8b37b"}, {"path": "hia/cargo_build.rs", "bytes": 18654, "sha256": "14c86695afacc5b2698738c206e3a4b5e069da525c378aa76b76700d39eeb48b", "git_blob": "3dd73ee702936c4ef8802aaf782bfd034b20940a"}, {"path": "hia/neuron_phase_belief.hepta", "bytes": 54770, "sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676", "git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d"}]')


def project_phase_consumer_role(root, row):
    assert type(row) is dict
    before = json.dumps(PHASE_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False)
    actual = json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False)
    if actual == before:
        return copy.deepcopy(row)
    for field in (
        "production_protocol_superseded", "historical_qualification_transferred",
        "performance_qualified", "whole_product_qualified",
    ):
        assert row[field] is False
    for field in (
        "production_owner_linked", "static_native_qualification_required",
        "owner_qualification_required",
    ):
        assert row[field] is True
    assert actual == json.dumps(
        PHASE_CONSUMER_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False)
    for item in PHASE_CONSUMER_SOURCE_FILES:
        exact(item, (Path(root) / item["path"]).read_bytes())
    return copy.deepcopy(PHASE_ROLE)
# END EXACT PHASE OWNER SOURCE REGISTRATION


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
