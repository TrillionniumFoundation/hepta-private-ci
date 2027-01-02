"""Regression coverage for exact HIA build-input delegation."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
from hepta_hia_source_inputs import matches_hia_source_input
from hepta_module_source_roots import resolve_source_roots

SPEC = importlib.util.spec_from_file_location(
    "lane_b_hia_inputs", SCRIPTS / "hepta-lane-b-truth.py"
)
assert SPEC and SPEC.loader
LANE_B = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LANE_B)


def bindings() -> list[dict]:
    truth = json.loads(
        (ROOT / "qualification/lane-b/LANE_B_IMPLEMENTATION_TRUTH.json").read_text()
    )
    return [
        anchor
        for entry in truth["modules"]
        for operation in json.loads((ROOT / entry["mapPath"]).read_text())["operations"]
        for anchor in operation.get("delegatedCallees", [])
        if "sourceInput" in anchor
    ]


class HiaSourceInputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.anchor = copy.deepcopy(
            next(
                row
                for row in bindings()
                if row["path"] == "hia/supervisor_restart.hepta"
            )
        )
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        binding = self.anchor["sourceInput"]
        paths = {
            self.anchor["path"],
            binding["hostManifest"],
            binding["bridge"],
            binding["buildScript"],
            binding["buildHelper"],
            "docs/modules/MODULES.json",
            "codex-rs/Cargo.toml",
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/src/lib.rs",
        }
        for relative in paths:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        self.owner = self.anchor["ownerModule"]
        self.packages = [(self.root / binding["hostManifest"]).parent]

    def accepted(self, anchor: dict | None = None, owner: str | None = None) -> bool:
        return matches_hia_source_input(
            self.root, owner or self.owner, self.packages, anchor or self.anchor
        )

    def rewrite(self, key: str, text: str, digest: str | None = None) -> None:
        path = self.root / self.anchor["sourceInput"][key]
        path.write_text(text)
        if digest is not None:
            self.anchor["sourceInput"][digest] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()

    def test_all_real_hia_inputs_have_their_registered_direct_build_owner(self) -> None:
        registry = json.loads((ROOT / "docs/modules/MODULES.json").read_text())[
            "modules"
        ]
        owners = {row["id"]: row for row in registry}
        actual = bindings()
        self.assertTrue(actual)
        for anchor in actual:
            owner = anchor["ownerModule"]
            packages = [
                ROOT / path for path in resolve_source_roots(ROOT, owners[owner])
            ]
            with self.subTest(path=anchor["path"], owner=owner):
                self.assertTrue(matches_hia_source_input(ROOT, owner, packages, anchor))

    def test_registered_host_binding_is_accepted(self) -> None:
        self.assertTrue(self.accepted())

    def test_unknown_owner_and_another_hosts_roots_are_rejected(self) -> None:
        for owner in ("unregistered.hia", "runtime.fleet"):
            anchor = copy.deepcopy(self.anchor)
            anchor["ownerModule"] = owner
            with self.subTest(owner=owner):
                self.assertFalse(self.accepted(anchor, owner))

    def test_target_and_dependency_identity_must_match(self) -> None:
        for field, value in (
            ("buildTarget", "codex-hepta-supervisor"),
            ("buildTarget", "codex-utils-hia-native::supervisor_lifecycle"),
        ):
            anchor = copy.deepcopy(self.anchor)
            anchor[field] = value
            self.assertFalse(self.accepted(anchor))
        self.anchor["sourceInput"]["dependency"] = "same-name-bridge"
        self.assertFalse(self.accepted())

    def test_wrong_host_or_dependency_feature_is_rejected(self) -> None:
        for key, value in (
            ("hostFeature", "default"),
            ("dependencyFeature", "supervisor-lifecycle"),
            ("module", "supervisor_lifecycle"),
        ):
            anchor = copy.deepcopy(self.anchor)
            anchor["sourceInput"][key] = value
            with self.subTest(key=key):
                self.assertFalse(self.accepted(anchor))

    def test_actual_host_feature_must_enable_the_direct_bridge_feature(self) -> None:
        path = self.root / self.anchor["sourceInput"]["hostManifest"]
        original = path.read_text()
        self.assertIn('"codex-utils-hia-native/supervisor-restart"', original)
        path.write_text(
            original.replace(
                '"codex-utils-hia-native/supervisor-restart"',
                '"codex-utils-hia-native/supervisor-lifecycle"',
            )
        )
        self.assertFalse(self.accepted())

    def test_missing_direct_dependency_cannot_be_supplied_by_a_transitive_one(
        self,
    ) -> None:
        path = self.root / self.anchor["sourceInput"]["hostManifest"]
        text, count = re.subn(
            r"(?m)^codex-utils-hia-native\s*=.*\n", "", path.read_text()
        )
        self.assertEqual(count, 1)
        path.write_text(text)
        self.assertFalse(self.accepted())

    def test_same_package_name_at_another_path_is_not_the_bridge(self) -> None:
        workspace = self.root / "codex-rs/Cargo.toml"
        text = workspace.read_text()
        self.assertIn('path = "utils/hia-native"', text)
        workspace.write_text(
            text.replace(
                'path = "utils/hia-native"', 'path = "utils/copied-hia-native"'
            )
        )
        self.assertFalse(self.accepted())

    def test_wrong_input_same_basename_and_path_escape_are_rejected(self) -> None:
        for path in (
            "elsewhere/supervisor_restart.hepta",
            "hia/../hia/supervisor_restart.hepta",
            "../hia/supervisor_restart.hepta",
            str(self.root / "hia/supervisor_restart.hepta"),
        ):
            anchor = copy.deepcopy(self.anchor)
            anchor["path"] = path
            with self.subTest(path=path):
                self.assertFalse(self.accepted(anchor))

    def test_source_content_and_symlink_substitution_are_rejected(self) -> None:
        source = self.root / self.anchor["path"]
        original = source.read_bytes()
        source.write_bytes(original + b"\n")
        self.assertFalse(self.accepted())
        source.write_bytes(original)
        duplicate = source.with_suffix(".copy")
        duplicate.write_bytes(original)
        source.unlink()
        source.symlink_to(duplicate)
        self.assertFalse(self.accepted())

    def test_commented_build_call_is_not_an_executed_feature_binding(self) -> None:
        path = self.root / self.anchor["sourceInput"]["buildScript"]
        text, count = re.subn(
            r'if std::env::var_os\("CARGO_FEATURE_SUPERVISOR_RESTART"\).is_some\(\) \{\s*link_native\("supervisor_restart"\);\s*\}',
            lambda match: "/* " + match.group(0) + " */",
            path.read_text(),
        )
        self.assertEqual(count, 1)
        self.rewrite("buildScript", text, "buildScriptSha256")
        self.assertFalse(self.accepted())

    def test_helper_must_validate_the_exact_hia_source_path(self) -> None:
        path = self.root / self.anchor["sourceInput"]["buildHelper"]
        text = path.read_text()
        self.assertIn('format!("{module}.hepta")', text)
        text = text.replace('format!("{module}.hepta")', 'format!("{module}.other")')
        self.rewrite("buildHelper", text, "buildHelperSha256")
        self.assertFalse(self.accepted())

    def test_bridge_must_call_the_matching_abi_entry(self) -> None:
        path = self.root / self.anchor["sourceInput"]["bridge"]
        text = path.read_text().replace(
            "codex_hia_supervisor_restart", "codex_hia_supervisor_lifecycle"
        )
        self.rewrite("bridge", text, "bridgeSha256")
        self.assertFalse(self.accepted())

    def test_export_must_be_gated_by_the_same_feature(self) -> None:
        lib = self.root / "codex-rs/utils/hia-native/src/lib.rs"
        lib.write_text(
            lib.read_text().replace(
                'feature = "supervisor-restart"', 'feature = "supervisor-lifecycle"'
            )
        )
        self.assertFalse(self.accepted())

    def test_unknown_binding_fields_and_digest_drift_are_rejected(self) -> None:
        anchor = copy.deepcopy(self.anchor)
        anchor["sourceInput"]["allowUnowned"] = True
        self.assertFalse(self.accepted(anchor))
        self.anchor["sourceInput"]["buildHelperSha256"] = "0" * 64
        self.assertFalse(self.accepted())

    def test_binding_cannot_turn_an_ordinary_source_into_an_hia_input(self) -> None:
        self.anchor["path"] = "codex-rs/hepta-supervisor/src/lib.rs"
        self.assertFalse(self.accepted())


class LaneBOperationInventoryTests(unittest.TestCase):
    """Exercise the operation-index guard independently of Git source proofs."""

    def setUp(self) -> None:
        self.truth = json.loads(
            (ROOT / "qualification/lane-b/LANE_B_IMPLEMENTATION_TRUTH.json").read_text()
        )
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        for entry in self.truth["modules"]:
            target = self.root / entry["mapPath"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / entry["mapPath"], target)

    def load_maps(self) -> list[dict]:
        with (
            mock.patch.object(LANE_B, "ROOT", self.root),
            mock.patch.object(
                LANE_B, "verify_source_base", return_value=("0" * 40, "1" * 40)
            ),
            mock.patch.object(
                LANE_B, "verify_module_source_base", return_value=("0" * 40, "1" * 40)
            ),
            mock.patch.object(LANE_B, "verify_observed_source"),
        ):
            return LANE_B.module_maps(self.truth)

    def mutate_agentd(self, mutation) -> None:
        path = self.root / "docs/modules/runtime.agentd/IMPLEMENTATION_MAP.json"
        data = json.loads(path.read_text())
        mutation(data["operations"])
        path.write_text(json.dumps(data))

    def test_exact_reviewed_inventory_retains_all_94_operations(self) -> None:
        maps = self.load_maps()
        self.assertEqual(sum(len(row["operations"]) for row in maps), 94)
        self.assertEqual(self.truth["operationCount"], 94)

    def test_missing_operation_is_rejected(self) -> None:
        self.mutate_agentd(lambda operations: operations.pop())
        with self.assertRaisesRegex(LANE_B.Invalid, "operation index"):
            self.load_maps()

    def test_duplicate_operation_with_unchanged_count_is_rejected(self) -> None:
        self.mutate_agentd(
            lambda operations: operations.__setitem__(1, copy.deepcopy(operations[0]))
        )
        with self.assertRaisesRegex(LANE_B.Invalid, "operation index"):
            self.load_maps()

    def test_unknown_operation_with_unchanged_count_is_rejected(self) -> None:
        self.mutate_agentd(
            lambda operations: operations[0].__setitem__(
                "designOperation", "unregistered_operation"
            )
        )
        with self.assertRaisesRegex(LANE_B.Invalid, "operation index"):
            self.load_maps()


if __name__ == "__main__":
    unittest.main()
