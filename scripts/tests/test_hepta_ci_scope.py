import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from scripts.hepta_ci_scope import GROUPS, changed_paths, select


class ScopeTests(unittest.TestCase):
    def test_memory_contract_inputs_keep_qualification_without_shared_native_fanout(
        self,
    ):
        for path in (
            "docs/modules/memory.federation/TECHNICAL.md",
            "docs/modules/memory.federation/IMPLEMENTATION_MAP.json",
            "docs/modules/knowledge.graph/IMPLEMENTATION_MAP.json",
            "qualification/module-execution-dossiers/detail/memory.federation.md",
            "scripts/hepta-implementation-maps.py",
        ):
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(scope["memory_federation"])
                self.assertFalse(scope["native"] or scope["full_repo"])

    def test_original_memory_source_and_build_triggers_require_qualification(self):
        for path in (
            ".github/workflows/blocking-ci.yml",
            ".github/workflows/memory-federation-v2-final-verify.yml",
            ".github/actions/hepta-synthetic-merge/action.yml",
            "codex-rs/hepta-memory-federation/src/lib.rs",
            "codex-rs/hepta-memory/src/cognitive_runtime.rs",
            "codex-rs/hepta-agentd/src/state.rs",
            "codex-rs/ext/hepta-memory/src/cognitive/federation.rs",
            "codex-rs/app-server/src/lib.rs",
            "qualification/memory-federation/V3_PRODUCTION_CLOSURE.md",
            "qualification/module-execution-dossiers/IMPLEMENTATION_PROFILES.json",
            "codex-rs/Cargo.lock",
        ):
            with self.subTest(path=path):
                self.assertTrue(select([path])["memory_federation"])
        self.assertTrue(select([], force_full=True)["memory_federation"])
        self.assertTrue(
            select(["codex-rs/hepta-infer-core/src/lib.rs"])["memory_federation"]
        )

    def test_unrelated_static_docs_do_not_claim_memory_qualification(self):
        for paths in (
            [],
            ["README.md"],
            ["docs/modules/inference.control/TECHNICAL.md"],
            ["docs/modules/SOURCE_BINDINGS.json"],
        ):
            with self.subTest(paths=paths):
                self.assertFalse(select(paths)["memory_federation"])

    def test_wal_windows_inputs_keep_scoped_native_and_add_windows(self):
        for path in (
            "codex-rs/hepta-control-plane/src/scope_lane_wal.rs",
            "codex-rs/hepta-control-plane/src/scope_lane_wal_tests.rs",
            "codex-rs/hepta-control-plane/src/lib.rs",
            "codex-rs/hepta-control-plane/Cargo.toml",
            "codex-rs/hepta-cell-roles/src/control_wal.rs",
            "codex-rs/hepta-cell-roles/src/control_wal_windows_identity_tests.rs",
            "codex-rs/hepta-cell-roles/src/control_owner.rs",
            "codex-rs/hepta-cell-roles/src/lib.rs",
            "codex-rs/hepta-cell-roles/Cargo.toml",
        ):
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(scope["native"])
                self.assertTrue(scope["windows_wal"])
                self.assertFalse(scope["full_repo"])
                self.assertTrue(scope["lifecycle"] and scope["effects"])

    def test_full_repository_fallback_keeps_original_wal_shared_triggers(self):
        for path in (
            "codex-rs/Cargo.lock",
            ".github/workflows/hepta-windows-scope-lane-wal.yml",
            "codex-rs/utils/windows-private-state/src/lib.rs",
            "codex-rs/utils/windows-private-state/tests/native_volume.rs",
            ".github/scripts/run_windows_private_state.py",
            ".github/scripts/test_windows_private_state_gate.py",
            "codex-rs/Cargo.toml",
        ):
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(scope["native"] and scope["full_repo"])
                self.assertTrue(scope["windows_wal"])

    def test_unrelated_scoped_and_prose_changes_do_not_run_windows_wal(self):
        for paths in (
            ["README.md"],
            ["codex-rs/hepta-infer-core/src/lib.rs"],
            ["codex-rs/hepta-control-plane/src/module_runtime.rs"],
        ):
            with self.subTest(paths=paths):
                self.assertFalse(select(paths)["windows_wal"])

    def test_repository_policy_regressions_keep_their_python_scope(self):
        paths = [
            "scripts/hepta_repository_controls.py",
            "scripts/hepta_main_protection.py",
            "scripts/test_hepta_control_hardening.py",
            "scripts/tests/test_hepta_repository_controls.py",
        ]
        scope = select(paths)
        self.assertTrue(scope["derived"])
        self.assertFalse(scope["native"] or scope["full_repo"])
        mixed = select(paths + ["codex-rs/hepta-infer-core/src/lib.rs"])
        self.assertTrue(mixed["inference"])
        self.assertFalse(mixed["full_repo"] or mixed["effects"] or mixed["learning"])
        for unknown in ["scripts/tests/other.py", "scripts/tests/test_hepta.rs"]:
            with self.subTest(path=unknown):
                self.assertTrue(select([unknown])["full_repo"])

    def test_authbus_outbox_fixture_requires_full_repo_bazel_validation(self):
        scope = select(["codex-rs/hepta-evidence/src/authbus_outbox_tests.rs"])
        self.assertTrue(all(scope[key] for key in GROUPS))
        self.assertTrue(scope["native"])
        self.assertTrue(scope["full_repo"])

    def test_plasticity_process_fixture_requires_full_repo_bazel_validation(self):
        scope = select(["codex-rs/hepta-agentd/tests/plasticity_process_e2e.rs"])
        self.assertTrue(all(scope[key] for key in GROUPS))
        self.assertTrue(scope["native"])
        self.assertTrue(scope["full_repo"])

    def test_taskflow_migration_fixture_requires_full_repo_bazel_validation(self):
        scope = select(["codex-rs/hepta-automation/tests/automation.rs"])
        self.assertTrue(all(scope[key] for key in GROUPS))
        self.assertTrue(scope["native"])
        self.assertTrue(scope["full_repo"])

    def test_readme_and_ordinary_prose_do_not_prepare_native_dependencies(self):
        self.assertFalse(
            select(["README.md", "docs/modules/inference.control/TECHNICAL.md"])[
                "native"
            ]
        )

    def test_inference_local_change_does_not_run_browser_learning_or_objective(self):
        scope = select(["codex-rs/hepta-infer-core/src/durable_control.rs"])
        self.assertTrue(scope["inference"])
        self.assertTrue(scope["native"])
        self.assertFalse(scope["full_repo"])
        for group in GROUPS - {"inference"}:
            self.assertFalse(scope[group])

    def test_topology_contract_stays_on_lifecycle_boundary(self):
        scope = select(["codex-rs/hepta-types/src/topology.rs"])
        self.assertTrue(scope["lifecycle"])
        self.assertTrue(scope["native"])
        self.assertFalse(scope["inference"])
        self.assertFalse(scope["effects"])
        self.assertFalse(scope["learning"])
        self.assertFalse(scope["objective"])
        self.assertFalse(scope["full_repo"])

    def test_runtime_module_abi_stays_on_lifecycle_boundary(self):
        scope = select(
            [
                "codex-rs/hepta-control-plane/src/module_runtime.rs",
                "codex-rs/hepta-supervisor/src/module_runtime.rs",
                "codex-rs/hepta-fleet/src/module_catalog.rs",
            ]
        )
        self.assertTrue(scope["lifecycle"])
        self.assertTrue(scope["native"])
        self.assertFalse(scope["inference"])
        self.assertFalse(scope["effects"])
        self.assertFalse(scope["learning"])
        self.assertFalse(scope["objective"])
        self.assertFalse(scope["full_repo"])

    def test_locked_rustix_v1_resolution_is_unified(self):
        # Keep this workspace's rustix 1.x package and qualified dependency
        # edges unified as a repository policy.
        lock = tomllib.loads(
            (Path(__file__).resolve().parents[2] / "codex-rs/Cargo.lock").read_text()
        )
        packages = lock["package"]
        versions = {
            package["version"]
            for package in packages
            if package["name"] == "rustix" and package["version"].startswith("1.")
        }
        self.assertEqual(len(versions), 1, f"split rustix v1 lock entries: {versions}")
        (resolved_version,) = versions
        for package in packages:
            for dependency in package.get("dependencies", []):
                if dependency.startswith("rustix 1."):
                    self.assertEqual(
                        dependency,
                        f"rustix {resolved_version}",
                        f"{package['name']} carries a stale rustix v1 edge",
                    )

    def test_shared_types_and_agentd_keep_cross_domain_coverage(self):
        for path in [
            "codex-rs/hepta-types/src/lib.rs",
            "codex-rs/hepta-agentd/src/state.rs",
        ]:
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(all(scope[key] for key in GROUPS))
                self.assertFalse(scope["full_repo"])
        lock_scope = select(["codex-rs/Cargo.lock"])
        self.assertTrue(all(lock_scope[key] for key in GROUPS))
        self.assertTrue(lock_scope["full_repo"])

    def test_hepta_bazel_inputs_force_real_bazel_ci(self):
        for path in [
            "codex-rs/hepta-operator-acceptance/BUILD.bazel",
            "codex-rs/hepta-ndu/BUILD",
            "codex-rs/hepta-automation/toolchain/rules.bzl",
        ]:
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(scope["full_repo"])
                self.assertTrue(all(scope[group] for group in GROUPS))

        # Source-only owner changes retain the existing scoped Cargo path.
        self.assertFalse(
            select(["codex-rs/hepta-operator-acceptance/src/lib.rs"])["full_repo"]
        )

    def test_generated_module_projections_do_not_force_native_builds(self):
        for path in [
            "docs/modules/SOURCE_BINDINGS.json",
            "docs/modules/MODULE_DOCS.json",
            "docs/readiness/STATUS.md",
        ]:
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(scope["derived"])
                self.assertFalse(scope["native"])

    def test_plasticity_change_runs_learning_and_lifecycle_only(self):
        scope = select(["codex-rs/hepta-plasticity/src/topology_v3.rs"])
        self.assertTrue(scope["learning"])
        self.assertTrue(scope["lifecycle"])
        for group in GROUPS - {"learning", "lifecycle"}:
            self.assertFalse(scope[group])

    def test_registry_is_runtime_consumed_lifecycle_input(self):
        scope = select(["docs/modules/MODULES.json"])
        self.assertTrue(scope["derived"])
        self.assertTrue(scope["lifecycle"])
        self.assertTrue(scope["native"])
        self.assertFalse(scope["full_repo"])
        for group in GROUPS - {"lifecycle"}:
            self.assertFalse(scope[group])

    def test_unknown_or_executable_document_selects_full(self):
        for path in [
            "docs/check.rs",
            "scripts/new-verifier.py",
            ".github/workflows/new.yml",
        ]:
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(all(scope[key] for key in GROUPS))
                self.assertTrue(scope["full_repo"])
        new_hepta = select(["codex-rs/hepta-new/src/lib.rs"])
        self.assertTrue(all(new_hepta[key] for key in GROUPS))
        self.assertFalse(new_hepta["full_repo"])

    def test_code_owned_markdown_is_not_assumed_pure_prose(self):
        self.assertTrue(select(["codex-rs/core/prompt.md"])["native"])

    def test_rename_keeps_source_and_destination_groups(self):
        scope = select(
            [
                "codex-rs/hepta-infer-core/src/old.rs",
                "codex-rs/hepta-learning-ledger/src/new.rs",
            ]
        )
        self.assertTrue(scope["inference"] and scope["learning"])

    def test_effectful_retirement_keeps_lifecycle_and_effect_tests(self):
        scope = select(["codex-rs/hepta-automation/src/timer_lifecycle.rs"])
        self.assertTrue(scope["effects"] and scope["lifecycle"])

    def test_manual_full_keeps_all_groups_even_with_no_paths(self):
        self.assertTrue(all(select([], force_full=True).values()))

    def test_generated_projection_is_derived_only(self):
        scope = select(["docs/readiness/STATUS.md"])
        self.assertTrue(scope["derived"])
        self.assertFalse(scope["native"])
        self.assertFalse(scope["full_repo"])

    def test_dossier_detail_only_trusts_markdown_as_prose(self):
        prose = select(["qualification/module-execution-dossiers/detail/owner.md"])
        self.assertTrue(prose["derived"])
        self.assertFalse(prose["native"])
        self.assertFalse(prose["full_repo"])

        for suffix in (".py", ".rs", ".sh", ".json", ".yaml", ".txt"):
            path = "qualification/module-execution-dossiers/detail/unsafe" + suffix
            with self.subTest(path=path):
                scope = select([path])
                self.assertTrue(scope["derived"])
                self.assertTrue(scope["full_repo"])
                self.assertTrue(scope["native"])
                self.assertTrue(all(scope[group] for group in GROUPS))

    def test_hepta_prefix_only_shortcuts_direct_python_helpers(self):
        for python_helper in (
            "scripts/hepta_repository_controls.py",
            "scripts/test_hepta_control_hardening.py",
            "scripts/tests/test_hepta_ci_exec.py",
        ):
            with self.subTest(path=python_helper):
                scope = select([python_helper])
                self.assertTrue(scope["derived"])
                self.assertFalse(scope["native"])
                self.assertFalse(scope["full_repo"])

        for untrusted in (
            "scripts/hepta_custom.rs",
            "scripts/hepta_custom.sh",
            "scripts/hepta_noextension",
            "scripts/test_hepta_custom.toml",
            "scripts/hepta_nested/driver.py",
            "scripts/test_hepta_special/run.py",
        ):
            with self.subTest(path=untrusted):
                scope = select([untrusted])
                self.assertTrue(scope["derived"])
                self.assertTrue(scope["full_repo"])
                self.assertTrue(scope["native"])
                self.assertTrue(all(scope[group] for group in GROUPS))

    def test_bad_paths_fail_instead_of_selecting_nothing(self):
        for path in [
            "",
            "../README.md",
            "/README.md",
            "docs/../foo.md",
            "docs\\foo.md",
            "docs/a\0.md",
            "docs/a\nb.md",
            "docs/a\rb.md",
            "docs/a\tb.md",
            "docs/a\x7fb.md",
            "docs/control-plane/\nOBJECTIVES.json",
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                select([path])

    def test_required_workflow_concurrency_is_scoped_by_source_repository(self):
        # Branch names are not globally unique: two forks can both use "fix".
        # Keep repositories isolated; exact-source PR lanes also bind PR and SHA.
        root = Path(__file__).resolve().parents[2]
        workflows = (
            "blocking-ci.yml",
            "v8-canary.yml",
            "automation-taskflow-focused.yml",
            "hepta-architecture-convergence.yml",
        )
        source_identities = {
            "blocking-ci.yml": (
                "${{ github.event.pull_request.number || github.ref_name }}::"
                "${{ github.event.pull_request.head.sha || 'main' }}"
            ),
            "hepta-architecture-convergence.yml": (
                "${{ github.event.pull_request.number || github.ref_name }}::"
                "${{ github.event.pull_request.head.sha || 'manual' }}"
            ),
        }
        for name in workflows:
            with self.subTest(workflow=name):
                content = (root / ".github" / "workflows" / name).read_text(
                    encoding="utf-8"
                )
                keys = [
                    line.strip()
                    for line in content.splitlines()
                    if line.startswith("  group: ")
                ]
                self.assertEqual(len(keys), 1)
                key = keys[0]
                self.assertIn(
                    "::${{ github.event.pull_request.head.repo.full_name || github.repository }}::",
                    key,
                )
                self.assertIn(
                    source_identities.get(
                        name,
                        "${{ github.event.pull_request.head.ref || github.ref_name }}",
                    ),
                    key,
                )

    def test_commit_id_validation_precedes_subprocess(self):
        with patch("subprocess.run") as run, self.assertRaises(ValueError):
            changed_paths("--output=/tmp/file", "a" * 40)
        run.assert_not_called()

    def test_git_diff_covers_real_rename_and_deleted_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return (
                    subprocess.check_output(
                        ["git", "-C", directory, *args], stderr=subprocess.DEVNULL
                    )
                    .decode()
                    .strip()
                )

            git("init", "-q")
            # Finish Git maintenance before the fixture removes its repository.
            git("config", "maintenance.autoDetach", "false")
            git("config", "maintenance.auto", "false")
            git("config", "gc.auto", "0")
            git("config", "user.name", "Scope Test")
            git("config", "user.email", "scope@localhost")
            old = root / "codex-rs/hepta-infer-core/src/old.rs"
            old.parent.mkdir(parents=True)
            old.write_text("fn original() {}\n")
            git("add", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            new = root / "docs/new name.md"
            new.parent.mkdir()
            old.rename(new)
            git("add", "-A")
            git("commit", "-qm", "renamed")
            head = git("rev-parse", "HEAD")
            previous = os.getcwd()
            try:
                os.chdir(directory)
                paths = changed_paths(base, head)
            finally:
                os.chdir(previous)
            # CI fetches the exact base and head independently at depth one.
            with tempfile.TemporaryDirectory() as checkout:

                def shallow_git(*args):
                    return (
                        subprocess.check_output(
                            ["git", "-C", checkout, *args],
                            stderr=subprocess.DEVNULL,
                        )
                        .decode()
                        .strip()
                    )

                shallow_git("init", "-q")
                for commit in (base, head):
                    shallow_git(
                        "fetch",
                        "-q",
                        "--no-tags",
                        "--depth=1",
                        root.as_uri(),
                        commit,
                    )
                shallow_git("checkout", "-q", "--detach", head)
                self.assertEqual(shallow_git("rev-parse", "HEAD"), head)
                self.assertEqual(
                    shallow_git("rev-parse", "--is-shallow-repository"), "true"
                )
                try:
                    os.chdir(checkout)
                    self.assertEqual(changed_paths(base, head), paths)
                finally:
                    os.chdir(previous)
            self.assertIn("codex-rs/hepta-infer-core/src/old.rs", paths)
            self.assertIn("docs/new name.md", paths)
            self.assertTrue(select(paths)["inference"])

    def test_original_control_ndu_publication_suite_remains_serial_and_nonempty(self):
        gate = (
            Path(__file__).resolve().parents[2]
            / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text(encoding="utf-8")
        owner_key = "control-ndu-atomic-owner.json"
        self.assertIn(owner_key, gate)
        owner_line = next(line for line in gate.splitlines() if owner_key in line)
        self.assertIn("--minimum-tests 30", owner_line)
        self.assertIn("just test --locked -p codex-hepta-control-plane", owner_line)
        self.assertIn("--lib ndu_publication --retries 0 --test-threads 1", owner_line)

    def test_plasticity_rollover_host_descriptor_and_regressions_require_learning(self):
        for name in [
            "plasticity_host.rs",
            "plasticity_process_bootstrap.rs",
            "plasticity_rollover_boundary_tests.rs",
            "plasticity_process_bootstrap_lineage_tests.rs",
        ]:
            with self.subTest(name=name):
                scope = select([f"codex-rs/hepta-agentd/src/{name}"])
                self.assertTrue(scope["learning"])
                self.assertTrue(scope["native"])


class CliCrateRootRegressionTests(unittest.TestCase):
    def test_both_cli_binaries_have_explicit_query_depth_roots(self):
        import tomllib

        repository_root = Path(__file__).resolve().parents[2]
        cli_root = repository_root / "codex-rs" / "cli"
        manifest = tomllib.loads((cli_root / "Cargo.toml").read_text())
        self.assertIs(manifest["package"]["autobins"], False)
        binaries = {entry["name"]: entry["path"] for entry in manifest["bin"]}
        # Cargo selects main.rs explicitly for the codex binary.
        # Both binaries must own their recursion limit before including the
        # shared implementation, which must never become a separate binary.
        self.assertEqual(binaries["codex"], "src/main.rs")
        self.assertEqual(binaries["hepta"], "src/hepta.rs")
        self.assertNotIn("src/main_impl.rs", binaries.values())
        implementation = (cli_root / "src/main_impl.rs").read_text()
        self.assertNotRegex(implementation, r"(?m)^#!\[recursion_limit\b")
        for name in ("codex", "hepta"):
            with self.subTest(binary=name):
                source = (cli_root / binaries[name]).read_text()
                self.assertTrue(source.startswith('#![recursion_limit = "256"]\n'))
                self.assertRegex(source, r'(?m)^include!\("main_impl\.rs"\);$')


class MergedScopeInputsTests(unittest.TestCase):
    def test_original_caller_parts_keep_the_same_canonical_contract_scope(self):
        for path in (
            "scripts/hepta_callers_manifest_parts/part-0000.toml.gz",
            "scripts/hepta_callers_manifest_parts/part-0042.toml.gz",
        ):
            with self.subTest(path=path):
                self.assertEqual(select([path]), select(["CALLERS.toml"]))
        self.assertTrue(select(["scripts/hepta_caller_manifest.py"])["full_repo"])
        for path in (
            "scripts/hepta_callers_manifest_parts/part-0.toml.gz",
            "scripts/hepta_callers_manifest_parts/part-0000.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(select([path])["full_repo"])

    def test_restored_source_wal_tests_require_the_real_windows_lane(self):
        scope = select(
            ["codex-rs/hepta-control-plane/src/scope_lane_wal_source16d_tests.rs"]
        )
        self.assertTrue(scope["native"])
        self.assertTrue(scope["windows_wal"])
        self.assertFalse(scope["full_repo"])


if __name__ == "__main__":
    unittest.main()
