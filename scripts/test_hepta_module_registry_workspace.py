"""Exercise explicit ordinary package bindings against real local Cargo graphs."""

import json
from pathlib import Path
import tempfile
import unittest

from hepta_module_registry import compare_registry
from hepta_module_registry import discover_cargo_hepta_crates
from hepta_workspace import inspect_workspace
from hepta_workspace import verify_workspace


class WorkspaceBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.workspace = self.root / "codex-rs"
        self.write(
            "docs/modules/MODULES.json",
            json.dumps(
                {
                    "modules": [
                        {
                            "id": "runtime.codex",
                            "rootBindings": [{"path": "codex-rs/hepta-owner"}],
                        },
                        {"id": "kernel.operations", "rootBindings": []},
                    ]
                }
            ),
        )
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers = ["hepta-owner", "app"]\n',
        )
        self.package("hepta-owner", "codex-hepta-owner")
        self.package("app", "codex-api-client")
        self.bind("app")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def package(self, path, name, extra=""):
        self.write(
            f"codex-rs/{path}/Cargo.toml",
            f'[package]\nname = "{name}"\nversion = "0.1.0"\n{extra}',
        )
        self.write(f"codex-rs/{path}/src/lib.rs", "pub fn fixture() {}\n")

    def bind(self, *paths, additional=()):
        self.write(
            "docs/modules/CARGO_BINDINGS.json",
            json.dumps(
                {
                    "schema": "hepta.cargo-module-binding.v1",
                    "bindings": [
                        {
                            "packagePath": "codex-rs/hepta-owner",
                            "module": "runtime.codex",
                        },
                        *(
                            {
                                "packagePath": "codex-rs/" + path,
                                "module": "runtime.codex",
                            }
                            for path in paths
                        ),
                        *additional,
                    ],
                }
            ),
        )

    def test_explicit_member_uses_declared_owner_and_preserves_hepta_counters(self):
        report = compare_registry(self.root)
        self.assertEqual(report["status"], "aligned")
        self.assertEqual(report["cargoHeptaCrateCount"], 1)
        self.assertEqual(report["boundCrateCount"], 1)
        self.assertEqual(
            report["explicitWorkspaceBindings"],
            [
                {
                    "package": "codex-api-client",
                    "path": "codex-rs/app",
                    "module": "runtime.codex",
                }
            ],
        )
        self.assertEqual(report["unregisteredBindings"], [])
        self.assertEqual(
            [crate.package for crate in discover_cargo_hepta_crates(self.root)],
            ["codex-hepta-owner"],
        )

    def test_unbound_ordinary_member_is_not_implicitly_assigned(self):
        self.bind()
        report = compare_registry(self.root)
        self.assertEqual(report["status"], "aligned")
        self.assertEqual(report["explicitWorkspaceBindings"], [])
        self.assertEqual(report["unclaimedCargoCrates"], [])

    def test_automatic_local_members_include_build_dev_and_target_dependencies(self):
        self.package("support", "independent-package-name")
        self.bind("app", "support")
        for section in (
            "dependencies",
            "dev-dependencies",
            "build-dependencies",
            "target.'cfg(windows)'.dependencies",
        ):
            with self.subTest(section=section):
                self.package(
                    "app",
                    "codex-api-client",
                    f'[{section}]\nhelper = {{ path = "../support", package = "independent-package-name" }}\n',
                )
                report = compare_registry(self.root)
                self.assertEqual(report["status"], "aligned")
                self.assertEqual(
                    {row["path"] for row in report["explicitWorkspaceBindings"]},
                    {"codex-rs/app", "codex-rs/support"},
                )

    def test_inherited_path_dependency_uses_workspace_origin(self):
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers = ["hepta-owner", "app"]\n'
            '[workspace.dependencies]\nhelper = { path = "support", package = "codex-support" }\n',
        )
        self.package("support", "codex-support")
        self.package(
            "app", "codex-api-client", "[dependencies]\nhelper.workspace = true\n"
        )
        self.bind("app", "support")
        self.assertEqual(compare_registry(self.root)["unregisteredBindings"], [])

    def test_unreachable_or_excluded_manifest_cannot_satisfy_a_binding(self):
        self.package("orphan", "codex-orphan")
        self.bind("app", "orphan")
        for reachable in (False, True):
            with self.subTest(reachable=reachable):
                self.write(
                    "codex-rs/Cargo.toml",
                    '[workspace]\nmembers = ["hepta-owner", "app"]\n'
                    + ('exclude = ["orphan"]\n' if reachable else ""),
                )
                if reachable:
                    self.package(
                        "app",
                        "codex-api-client",
                        '[dependencies]\ncodex-orphan = { path = "../orphan" }\n',
                    )
                report = compare_registry(self.root)
                self.assertEqual(report["status"], "drift")
                self.assertEqual(report["unregisteredBindings"], ["codex-rs/orphan"])

    def test_independent_workspace_dependency_is_not_a_member(self):
        self.package("foreign", "codex-foreign", "[workspace]\nmembers = []\n")
        self.package(
            "app",
            "codex-api-client",
            '[dependencies]\ncodex-foreign = { path = "../foreign" }\n',
        )
        self.bind("app", "foreign")
        count, errors, members = inspect_workspace(self.workspace)
        self.assertEqual(errors, [])
        self.assertEqual(count, 3)
        self.assertNotIn(self.workspace / "foreign", members)
        self.assertEqual(verify_workspace(self.workspace), (count, errors))
        report = compare_registry(self.root)
        self.assertEqual(report["status"], "drift")
        self.assertEqual(report["unregisteredBindings"], ["codex-rs/foreign"])

    def test_explicit_workspace_does_not_override_root_exclusion(self):
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers = ["hepta-owner", "app"]\nexclude = ["orphan"]\n',
        )
        self.package("orphan", "codex-orphan", 'workspace = ".."\n')
        self.package(
            "app",
            "codex-api-client",
            '[dependencies]\ncodex-orphan = { path = "../orphan" }\n',
        )
        self.bind("app", "orphan")
        _, errors, members = inspect_workspace(self.workspace)
        self.assertEqual(errors, [])
        self.assertNotIn(self.workspace / "orphan", members)
        report = compare_registry(self.root)
        self.assertEqual(report["status"], "drift")
        self.assertEqual(report["unregisteredBindings"], ["codex-rs/orphan"])

    def test_registry_patch_is_checked_without_becoming_a_member(self):
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers = ["hepta-owner", "app"]\n'
            '[patch.crates-io]\ncodex-orphan = { path = "orphan" }\n',
        )
        self.package("orphan", "codex-orphan")
        self.package(
            "app", "codex-api-client", '[dependencies]\ncodex-orphan = "0.1.0"\n'
        )
        self.bind("app", "orphan")
        count, errors, members = inspect_workspace(self.workspace)
        self.assertEqual((count, errors), (3, []))
        self.assertEqual(
            set(members), {self.workspace / "hepta-owner", self.workspace / "app"}
        )
        self.assertEqual(
            compare_registry(self.root)["unregisteredBindings"], ["codex-rs/orphan"]
        )
        self.package("orphan", "wrong-patch-name")
        with self.assertRaisesRegex(ValueError, "patch .* must name codex-orphan"):
            compare_registry(self.root)

    def test_patch_dependency_closure_does_not_acquire_membership(self):
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers = ["hepta-owner", "app"]\n'
            '[patch.crates-io]\ncodex-orphan = { path = "orphan" }\n',
        )
        self.package("helper", "codex-helper")
        self.package(
            "orphan",
            "codex-orphan",
            '[dependencies]\ncodex-helper = { path = "../helper" }\n',
        )
        self.package(
            "app", "codex-api-client", '[dependencies]\ncodex-orphan = "0.1.0"\n'
        )
        self.bind("app", "orphan", "helper")
        count, errors, members = inspect_workspace(self.workspace)
        self.assertEqual((count, errors), (4, []))
        self.assertNotIn(self.workspace / "orphan", members)
        self.assertNotIn(self.workspace / "helper", members)
        self.assertEqual(
            compare_registry(self.root)["unregisteredBindings"],
            ["codex-rs/helper", "codex-rs/orphan"],
        )

    def test_declared_or_direct_member_can_share_a_registry_patch_path(self):
        self.package("helper", "codex-helper")
        self.package(
            "orphan",
            "codex-orphan",
            '[dependencies]\ncodex-helper = { path = "../helper" }\n',
        )
        self.bind("app", "orphan", "helper")
        for explicit in (False, True):
            with self.subTest(explicit=explicit):
                declared = ', "orphan"' if explicit else ""
                self.write(
                    "codex-rs/Cargo.toml",
                    '[workspace]\nmembers = ["app", "hepta-owner"' + declared + "]\n"
                    '[patch.crates-io]\ncodex-orphan = { path = "orphan" }\n',
                )
                self.package(
                    "app",
                    "codex-api-client",
                    '[dependencies]\ncodex-orphan = "0.1.0"\n',
                )
                self.package(
                    "hepta-owner",
                    "codex-hepta-owner",
                    ""
                    if explicit
                    else '[build-dependencies]\ncodex-orphan = { path = "../orphan" }\n',
                )
                count, errors, members = inspect_workspace(self.workspace)
                self.assertEqual((count, errors), (4, []))
                self.assertEqual(
                    set(members),
                    {
                        self.workspace / path
                        for path in ("hepta-owner", "app", "orphan", "helper")
                    },
                )
                self.assertEqual(
                    compare_registry(self.root)["unregisteredBindings"], []
                )

    def test_missing_workspace_cannot_admit_an_ordinary_package(self):
        (self.workspace / "Cargo.toml").unlink()
        with self.assertRaisesRegex(ValueError, "invalid bound workspace"):
            compare_registry(self.root)

    def test_dependency_identity_mismatch_fails_structural_admission(self):
        self.package("support", "codex-actual")
        self.package(
            "app",
            "codex-api-client",
            '[dependencies]\ncodex-expected = { path = "../support" }\n',
        )
        self.bind("app", "support")
        with self.assertRaisesRegex(ValueError, "expects codex-expected"):
            compare_registry(self.root)

    def test_duplicate_unknown_and_stale_ordinary_bindings_stay_errors(self):
        cases = (
            (
                {"packagePath": "codex-rs/app", "module": "kernel.operations"},
                "ambiguousRootBindings",
            ),
            (
                {"packagePath": "codex-rs/app", "module": "unregistered.module"},
                "unknownModules",
            ),
            (
                {"packagePath": "codex-rs/removed", "module": "runtime.codex"},
                "unregisteredBindings",
            ),
        )
        for additional, field in cases:
            with self.subTest(field=field):
                self.bind("app", additional=[additional])
                report = compare_registry(self.root)
                self.assertEqual(report["status"], "drift")
                self.assertTrue(report[field])

    def test_existing_hepta_qualification_package_retains_legacy_audit_scope(self):
        self.package(
            "hepta-owner/fuzz", "codex-hepta-owner-fuzz", "[workspace]\nmembers = []\n"
        )
        self.bind("app", "hepta-owner/fuzz")
        report = compare_registry(self.root)
        self.assertEqual(report["status"], "aligned")
        self.assertEqual(report["cargoHeptaCrateCount"], 2)
        self.assertEqual(report["boundCrateCount"], 2)

    def test_fallback_requires_explicit_root_and_does_not_infer_module_from_name(self):
        (self.root / "docs/modules/CARGO_BINDINGS.json").unlink()
        path = self.root / "docs/modules/MODULES.json"
        document = json.loads(path.read_text())
        document["modules"][0]["rootBindings"].append({"path": "codex-rs/app"})
        path.write_text(json.dumps(document), encoding="utf-8")
        report = compare_registry(self.root)
        self.assertEqual(report["status"], "aligned")
        self.assertEqual(
            report["explicitWorkspaceBindings"][0]["module"], "runtime.codex"
        )


if __name__ == "__main__":
    unittest.main()
