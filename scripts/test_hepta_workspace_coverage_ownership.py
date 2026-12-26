"""Exercise ownership decisions against committed workspace and registry inputs."""

import json
import unittest

import test_hepta_workspace_coverage as fixtures
from hepta_workspace_coverage import workspace_coverage


class WorkspaceCoverageOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.WorkspaceCoverageTests(methodName="runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        modules = json.loads((self.root / "docs/modules/MODULES.json").read_text())
        modules["modules"].append(
            {"id": "control.engineering", "owner": "engineering", "rootBindings": []}
        )
        self.fixture.json("docs/modules/MODULES.json", modules)
        self.namespaces = [
            {
                "module": "demo.domain",
                "rootBindings": [{"path": "codex-rs/domain", "mode": "exclusive"}],
            },
            {
                "module": "demo.other",
                "rootBindings": [{"path": "canonical/client", "mode": "exclusive"}],
            },
            {"module": "control.engineering", "rootBindings": []},
        ]
        self.work_packages = []

    def report(self):
        self.fixture.json(
            "docs/delivery/PATH_OWNERSHIP.json",
            {"schema": "hepta.path-ownership.v3", "moduleNamespaces": self.namespaces},
        )
        self.fixture.json(
            "docs/delivery/WORK_PACKAGES.json",
            {
                "schema": "hepta.work-package-registry.v4",
                "packages": self.work_packages,
            },
        )
        return workspace_coverage(self.root, self.fixture.commit())

    def delivery(self, name, module, scopes, *, mutation=True, coowners=()):
        return {
            "id": name,
            "module": module,
            "owner": "registered-owner",
            "state": "planned",
            "sourceMutationAllowed": mutation,
            "coOwnerModules": list(coowners),
            "allowedWritePaths": scopes,
        }

    def test_all_members_and_domains_remain_visible_without_name_inference(self):
        report = self.report()
        ownership = report["ownership"]
        self.assertEqual(
            sorted((r["path"], r["package"]) for r in ownership["members"]),
            sorted((r["path"], r["package"]) for r in report["packages"]),
        )
        self.assertEqual(
            [row["id"] for row in ownership["canonicalDomains"]],
            ["control.engineering", "demo.domain", "demo.other"],
        )
        self.assertTrue(ownership["registries"]["exactCanonicalNamespaceCoverage"])
        rows = {row["package"]: row for row in ownership["members"]}
        self.assertEqual(rows["codex-hepta-domain"]["status"], "canonical-module")
        self.assertEqual(rows["codex-client"]["status"], "unassigned")
        self.assertEqual(rows["codex-auto"]["status"], "unassigned")
        self.assertEqual(rows["codex-bridge"]["status"], "unassigned")
        self.assertEqual(ownership["summary"]["unresolvedMembers"], 3)
        self.assertFalse(ownership["authority"]["sourceEvidenceIsOwnership"])
        self.assertFalse(ownership["authority"]["dependencyIsOwnership"])
        self.assertEqual(report["summary"]["nativeConsumerMembers"], 2)

    def test_explicit_namespace_assigns_package_but_alias_alone_does_not(self):
        before = self.report()
        self.namespaces[1]["rootBindings"].append(
            {"path": "codex-rs/client", "mode": "exclusive"}
        )
        after = self.report()
        row = next(
            r for r in after["ownership"]["members"] if r["package"] == "codex-client"
        )
        self.assertEqual(
            (row["status"], row["primaryModule"]), ("source-namespace", "demo.other")
        )
        self.assertEqual(after["packages"], before["packages"])
        self.assertEqual(after["nativeSelection"], before["nativeSelection"])

    def test_shared_tool_uses_registered_engineering_delivery_without_native_feature(
        self,
    ):
        self.fixture.write(
            "codex-rs/auto/Cargo.toml",
            '[package]\nname = "codex-auto"\nversion = "0.1.0"\n',
        )
        self.work_packages.append(
            self.delivery("TOOL-EXISTING", "control.engineering", ["codex-rs/auto/**"])
        )
        report = self.report()
        row = next(
            r for r in report["ownership"]["members"] if r["package"] == "codex-auto"
        )
        self.assertEqual(
            (row["status"], row["primaryModule"]), ("engineering-delivery", None)
        )
        self.assertEqual(row["engineeringDeliveryPackages"], ["TOOL-EXISTING"])
        original = next(r for r in report["packages"] if r["package"] == "codex-auto")
        self.assertEqual(
            original["canonicalBinding"], {"status": "unbound", "modules": []}
        )
        self.assertFalse(original["hia"]["declaresFeature"])
        self.assertEqual(original["hia"]["consumerModules"], [])
        self.assertEqual(original["qualification"]["status"], "unknown")

    def test_file_partition_and_foreign_work_package_cannot_claim_entire_crate(self):
        self.namespaces[1]["rootBindings"].append(
            {"path": "codex-rs/auto/src/lib.rs", "mode": "exclusive"}
        )
        self.work_packages.append(
            self.delivery(
                "FOREIGN-TASK",
                "demo.domain",
                ["codex-rs/auto/src/lib.rs"],
                coowners=["demo.other"],
            )
        )
        report = self.report()
        row = next(
            r for r in report["ownership"]["members"] if r["package"] == "codex-auto"
        )
        self.assertEqual((row["status"], row["primaryModule"]), ("partial-only", None))
        self.assertEqual(row["namespacePartitions"][0]["extent"], "partial-path")
        self.assertEqual(row["deliveryPackages"][0]["coOwnerModules"], ["demo.other"])
        self.assertIn("remaining whole package", row["openReason"])

    def test_partial_and_decision_only_engineering_scopes_remain_unresolved(self):
        self.work_packages.extend(
            [
                self.delivery(
                    "PARTIAL", "control.engineering", ["codex-rs/auto/src/*.rs"]
                ),
                self.delivery(
                    "DECISION",
                    "control.engineering",
                    ["codex-rs/bridge/**"],
                    mutation=False,
                ),
            ]
        )
        report = self.report()
        rows = {r["package"]: r for r in report["ownership"]["members"]}
        for name in ("codex-auto", "codex-bridge"):
            self.assertEqual(rows[name]["status"], "partial-only")
            self.assertEqual(rows[name]["engineeringDeliveryPackages"], [])

    def test_conflicting_whole_namespace_never_overrides_explicit_cargo_binding(self):
        self.namespaces[1]["rootBindings"].append(
            {"path": "codex-rs/domain", "mode": "exclusive"}
        )
        report = self.report()
        row = next(
            r
            for r in report["ownership"]["members"]
            if r["package"] == "codex-hepta-domain"
        )
        self.assertEqual((row["status"], row["primaryModule"]), ("conflict", None))
        self.assertEqual(
            {r["kind"] for r in row["conflicts"]},
            {"whole-package-domain-conflict", "overlapping-exclusive-namespaces"},
        )

    def test_missing_namespace_and_unknown_or_duplicate_identities_fail_closed(self):
        self.namespaces.pop()
        report = self.report()
        self.assertEqual(
            report["ownership"]["registries"]["missingCanonicalNamespaces"],
            ["control.engineering"],
        )
        self.assertEqual(report["ownership"]["status"], "open")
        self.namespaces.append(self.namespaces[0])
        with self.assertRaisesRegex(ValueError, "duplicate path ownership module"):
            self.report()
        self.namespaces[-1] = {"module": "unknown.module", "rootBindings": []}
        with self.assertRaisesRegex(ValueError, "unknown or duplicate"):
            self.report()

    def test_unknown_and_duplicate_delivery_packages_are_rejected(self):
        self.work_packages.append(
            self.delivery("BAD", "unknown.module", ["codex-rs/auto/**"])
        )
        with self.assertRaisesRegex(ValueError, "unknown or duplicate delivery"):
            self.report()
        self.work_packages[0]["module"] = "control.engineering"
        self.work_packages.append(self.work_packages[0])
        with self.assertRaisesRegex(ValueError, "duplicate delivery"):
            self.report()

    def test_invalid_broad_delivery_patterns_cannot_close_unassigned_members(self):
        for pattern in ("**/**", "codex-rs/*/**", "codex-rs/auto/s?c/**"):
            with self.subTest(pattern=pattern):
                self.work_packages = [
                    self.delivery("INVALID", "control.engineering", [pattern])
                ]
                with self.assertRaisesRegex(ValueError, "canonical exact POSIX path"):
                    self.report()

    def test_namespace_and_delivery_paths_keep_existing_canonical_restrictions(self):
        for pattern in (
            " codex-rs/auto/**",
            "~root/auto/**",
            ".git/**",
            "codex-rs/auto/\x7f.rs",
        ):
            with self.subTest(pattern=pattern):
                self.work_packages = [
                    self.delivery("INVALID", "control.engineering", [pattern])
                ]
                with self.assertRaises(ValueError):
                    self.report()
        self.work_packages = []
        self.namespaces[1]["rootBindings"].append({"path": ".git", "mode": "exclusive"})
        with self.assertRaisesRegex(ValueError, "protected Git path"):
            self.report()

    def test_registry_inputs_are_exact_commit_data_and_not_dirty_worktree(self):
        first = self.report()
        revision = first["source"]["commit"]
        self.fixture.write(
            "docs/delivery/WORK_PACKAGES.json", "uncommitted invalid registry"
        )
        self.fixture.write(
            "docs/delivery/PATH_OWNERSHIP.json", "uncommitted invalid registry"
        )
        self.assertEqual(workspace_coverage(self.root, revision), first)
        self.assertTrue(
            {"docs/delivery/WORK_PACKAGES.json", "docs/delivery/PATH_OWNERSHIP.json"}
            <= {row["path"] for row in first["inputs"]}
        )

    def test_absent_delivery_registries_are_explicitly_unknown(self):
        self.report()
        for name in ("WORK_PACKAGES", "PATH_OWNERSHIP"):
            (self.root / "docs/delivery" / (name + ".json")).unlink()
        report = workspace_coverage(self.root, self.fixture.commit())
        self.assertEqual(report["ownership"]["registries"]["pathOwnership"], "missing")
        self.assertEqual(report["ownership"]["registries"]["workPackages"], "missing")
        self.assertEqual(report["ownership"]["status"], "open")
        self.assertEqual(report["ownership"]["summary"]["unresolvedMembers"], 3)


if __name__ == "__main__":
    unittest.main()
