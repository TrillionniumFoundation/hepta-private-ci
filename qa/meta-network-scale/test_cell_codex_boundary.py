"""Fail-closed fixtures for the Hepta Cell/Codex dependency gate."""
import importlib.util
from pathlib import Path
import tempfile
import tomllib
import unittest

SOURCE = Path(__file__).with_name("check_cell_codex_boundary.py")
spec = importlib.util.spec_from_file_location("check_cell_codex_boundary", SOURCE)
assert spec is not None and spec.loader is not None
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class CellCodexBoundaryTests(unittest.TestCase):
    def test_shared_compute_manifest_preserves_exact_type_only_edges(self):
        for crate in checker.PURE_COMPUTE_CRATES:
            with self.subTest(crate=crate):
                self.assertEqual(
                    checker.check_manifest(
                        {"dependencies": {"codex-hepta-types": {"path": "../hepta-types"}}},
                        crate,
                    ),
                    [],
                )
                for section in checker.DEPENDENCY_SECTIONS:
                    for alias, declaration in (
                        ("codex-hepta-neuron", {"path": "../hepta-neuron"}),
                        ("codex-hepta-learning-ledger", {"path": "../hepta-learning-ledger"}),
                        ("innocent", {"package": "codex-core", "workspace": True}),
                        ("codex-hepta-types", {"path": "../core"}),
                        ("serde", "1"),
                    ):
                        with self.subTest(section=section, alias=alias):
                            self.assertTrue(
                                checker.check_manifest({section: {alias: declaration}}, crate)
                            )
                self.assertTrue(
                    checker.check_manifest(
                        {"target": {"cfg(unix)": {"dependencies": {
                            "codex-hepta-types": {"path": "../hepta-types"}
                        }}}}, crate
                    )
                )

    def test_shared_compute_sources_reject_concrete_effect_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for crate in checker.PURE_COMPUTE_CRATES:
                directory = root / "codex-rs" / crate / "src"
                directory.mkdir(parents=True)
                (directory / "lib.rs").write_text(
                    "#![forbid(unsafe_code)]\nuse codex_hepta_types::Digest32;\n",
                    encoding="utf-8",
                )
            self.assertEqual(checker.check_pure_compute_sources(root), [])
            path = root / "codex-rs" / "hepta-bellman-core" / "src" / "effect.rs"
            for source in (
                "pub use codex_hepta_learning_ledger::LedgerWriter;\n",
                "use std::fs;\n",
                "use std::{sync::Arc, process::Command};\n",
                "fn effect() { std::net::TcpStream::connect(\"localhost:1\"); }\n",
            ):
                with self.subTest(source=source):
                    path.write_text(source, encoding="utf-8")
                    self.assertTrue(checker.check_pure_compute_sources(root))

    def make_manifest(self, dependencies: str) -> dict:
        return tomllib.loads('[package]\nname = "codex-hepta-neuron"\n' + dependencies)

    def test_allowed_hepta_contracts_and_pure_utilities(self):
        data = self.make_manifest('''
[dependencies]
codex-hepta-types = { path = "../hepta-types" }
codex-utils-absolute-path = { workspace = true }
serde = "1"
''')
        self.assertEqual(checker.check_manifest(data, "hepta-neuron"), [])

    def test_bare_core_and_renamed_harness_dependencies_fail(self):
        data = self.make_manifest('''
[dependencies]
codex-core = { workspace = true }
innocent = { package = "codex-app-server-client", workspace = true }
other = { package = "codex_tools", version = "1" }
''')
        errors = checker.check_manifest(data, "hepta-neuron")
        self.assertEqual(len(errors), 3)
        for package in ("codex-core", "codex-app-server-client", "codex_tools"):
            self.assertTrue(any(package in value for value in errors), errors)

    def test_hepta_effect_owner_and_nonpure_codex_utils_are_forbidden(self):
        data = self.make_manifest('''
[dependencies]
codex-hepta-agentd = { workspace = true }
codex-utils-pty = { workspace = true }
''')
        errors = checker.check_manifest(data, "hepta-neuron")
        self.assertEqual(len(errors), 2)

    def test_target_dev_and_build_tables_cannot_bypass_gate(self):
        data = self.make_manifest('''
[target.'cfg(windows)'.dependencies]
window_api = { package = "codex-app-server-protocol", workspace = true }
[target.'cfg(unix)'.dev-dependencies]
local = { package = "codex-core", workspace = true }
[build-dependencies]
builder = { package = "codex-sandboxing", workspace = true }
''')
        errors = checker.check_manifest(data, "hepta-neuron")
        self.assertEqual(len(errors), 3)
        self.assertTrue(any("cfg(windows)" in value for value in errors))
        self.assertTrue(any("dev-dependencies" in value for value in errors))
        self.assertTrue(any("build-dependencies" in value for value in errors))

    def test_missing_manifest_is_a_failure_not_a_skip(self):
        with tempfile.TemporaryDirectory() as temp:
            errors = checker.check_workspace(Path(temp))
        self.assertEqual(len(errors), 1)
        self.assertIn("workspace: cannot resolve", errors[0])

    def test_root_workspace_alias_updates_trigger_boundary_ci(self):
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github"
            / "workflows"
            / "hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        paths = workflow.partition("  workflow_dispatch:")[0]
        self.assertIn('      - "codex-rs/Cargo.toml"', paths)
        for name in checker.CELL_CRATES:
            self.assertIn(f'      - "codex-rs/{name}/Cargo.toml"', paths)

    def test_workspace_renamed_core_cannot_bypass_gate(self):
        # A harmless-looking member alias inherits an actual codex-core crate.
        data = self.make_manifest('''
[dependencies]
innocent = { workspace = true }
''')
        workspace = {"innocent": {"package": "codex-core", "path": "core"}}
        errors = checker.check_manifest(data, "hepta-neuron", workspace)
        self.assertEqual(len(errors), 1)
        self.assertIn("codex-core", errors[0])

    def test_workspace_member_cannot_override_package_to_codex_core(self):
        data = self.make_manifest('''
[dependencies]
innocent = { workspace = true, package = "codex-core" }
''')
        workspace = {"innocent": {"package": "codex-hepta-types"}}
        errors = checker.check_manifest(data, "hepta-neuron", workspace)
        self.assertEqual(len(errors), 1)
        self.assertIn("codex-core", errors[0])

    def test_workspace_unknown_dependency_fails_closed(self):
        data = self.make_manifest('''
[dependencies]
missing = { workspace = true }
''')
        self.assertEqual(len(checker.check_manifest(data, "hepta-neuron", {})), 1)

    def test_identity_mismatch_fails_even_with_allowed_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "codex-rs").mkdir()
            (root / "codex-rs" / "Cargo.toml").write_text(
                "[workspace]\n[workspace.dependencies]\n", encoding="utf-8"
            )
            for name in checker.CELL_CRATES:
                target = root / "codex-rs" / name
                target.mkdir(parents=True)
                (target / "Cargo.toml").write_text(
                    f'[package]\nname = "codex-{name}"\n', encoding="utf-8"
                )
            self.assertEqual(checker.check_workspace(root), [])
            (root / "codex-rs" / checker.CELL_CRATES[0] / "Cargo.toml").write_text(
                '[package]\nname = "codex-core"\n', encoding="utf-8"
            )
            self.assertEqual(len(checker.check_workspace(root)), 1)


    def test_extracted_contract_rejects_codex_and_os_effect_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = (
                Path(tmp) / "codex-rs" / "hepta-types" / "src" / "execution_contract.rs"
            )
            path.parent.mkdir(parents=True)
            pure = (
                "pub struct CellExecutionIntentV1 {}\n"
                "pub struct ExecutionReceiptV1 {}\n"
                "pub struct RuntimeToolIntentV1 {}\n"
                "pub struct RuntimeReceiptV1 {}\n"
                "pub trait NativeExecutionAdapter {}\n"
                "use crate::Digest32;\n"
            )
            path.write_text(pure, encoding="utf-8")
            self.assertEqual(checker.check_pure_contract_source(Path(tmp)), [])
            for forbidden in (
                "use codex_core::model;\n",
                "pub use codex_app_server_client::Tool;\n",
                "extern crate codex_hepta_codex_adapter;\n",
                "use hepta_runtime::mcp;\n",
                "const BAD: &str = std::fs::read_to_string;\n",
            ):
                path.write_text(pure + forbidden, encoding="utf-8")
                self.assertTrue(checker.check_pure_contract_source(Path(tmp)), forbidden)

    def test_ci_tracks_pure_types_and_compatibility_facade(self):
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github" / "workflows" / "hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        # Only pull_request.paths can cause the isolation check to rerun.
        # A marker elsewhere (e.g. comments or workflow_dispatch) is not a gate.
        path_section = workflow.partition("  workflow_dispatch:")[0]
        patterns = [
            line[len('      - "') : -1]
            for line in path_section.splitlines()
            if line.startswith('      - "') and line.endswith('"')
        ]
        for tracked in (
            "codex-rs/hepta-types/Cargo.toml",
            "codex-rs/hepta-types/src/**",
            "codex-rs/hepta-codex-adapter/Cargo.toml",
            "codex-rs/hepta-codex-adapter/src/**",
        ):
            self.assertIn(tracked, patterns)
        # The P0 native dispatch gateway lives in lib.rs, not only the
        # compatibility facade's execution_contract.rs module. CI must
        # requalify the exact source whenever its callers or tests change.
        from fnmatch import fnmatchcase

        for source in (
            "codex-rs/hepta-codex-adapter/src/lib.rs",
            "codex-rs/hepta-codex-adapter/src/execution_contract.rs",
            "codex-rs/hepta-codex-adapter/src/execution_contract_tests.rs",
            "codex-rs/hepta-codex-adapter/Cargo.toml",
        ):
            self.assertTrue(
                any(fnmatchcase(source, pattern) for pattern in patterns),
                f"Cell/Codex boundary CI does not track {source}",
            )


    def test_exact_current_infer_support_edges_are_bounded(self):
        manifest = {
            "dependencies": {
                "codex-hepta-evidence": {"path": "../hepta-evidence"},
            },
            "dev-dependencies": {
                "codex-utils-cargo-bin": {"workspace": True},
            },
        }
        workspace = {"codex-utils-cargo-bin": {"path": "utils/cargo-bin"}}
        self.assertEqual(
            checker.check_manifest(manifest, "hepta-infer-core", workspace), []
        )
        # Neither package becomes a general Cell dependency allowance.
        self.assertTrue(checker.prohibited_package("codex-hepta-evidence"))
        self.assertTrue(checker.prohibited_package("codex-utils-cargo-bin"))

    def test_infer_support_edges_reject_owner_table_alias_and_root_drift(self):
        evidence = "codex-hepta-evidence"
        cargo_bin = "codex-utils-cargo-bin"
        current_root = {cargo_bin: {"path": "utils/cargo-bin"}}
        cases = [
            ("other-owner", "hepta-neuron", (), "dependencies", evidence,
             {"path": "../hepta-evidence"}, current_root),
            ("target-evidence", "hepta-infer-core", ("target", "cfg(unix)"),
             "dependencies", evidence, {"path": "../hepta-evidence"}, current_root),
            ("build-evidence", "hepta-infer-core", (), "build-dependencies",
             evidence, {"path": "../hepta-evidence"}, current_root),
            ("dev-evidence", "hepta-infer-core", (), "dev-dependencies",
             evidence, {"path": "../hepta-evidence"}, current_root),
            ("evidence-alias", "hepta-infer-core", (), "dependencies", "metrics",
             {"package": evidence, "path": "../hepta-evidence"}, current_root),
            ("evidence-path", "hepta-infer-core", (), "dependencies", evidence,
             {"path": "../core"}, current_root),
            ("evidence-features", "hepta-infer-core", (), "dependencies", evidence,
             {"path": "../hepta-evidence", "features": ["other"]}, current_root),
            ("workspace-evidence", "hepta-infer-core", (), "dependencies", evidence,
             {"workspace": True}, {evidence: {"path": "hepta-evidence"}}),
            ("production-binary", "hepta-infer-core", (), "dependencies",
             cargo_bin, {"workspace": True}, current_root),
            ("build-binary", "hepta-infer-core", (), "build-dependencies",
             cargo_bin, {"workspace": True}, current_root),
            ("target-binary", "hepta-infer-core", ("target", "cfg(unix)"),
             "dev-dependencies", cargo_bin, {"workspace": True}, current_root),
            ("binary-alias", "hepta-infer-core", (), "dev-dependencies", "helper",
             {"workspace": True}, {"helper": {"package": cargo_bin,
                                             "path": "utils/cargo-bin"}}),
            ("missing-root", "hepta-infer-core", (), "dev-dependencies",
             cargo_bin, {"workspace": True}, {}),
            ("root-package", "hepta-infer-core", (), "dev-dependencies",
             cargo_bin, {"workspace": True},
             {cargo_bin: {"package": "codex-core", "path": "core"}}),
            ("root-path", "hepta-infer-core", (), "dev-dependencies",
             cargo_bin, {"workspace": True}, {cargo_bin: {"path": "core"}}),
            ("member-package", "hepta-infer-core", (), "dev-dependencies",
             cargo_bin, {"workspace": True, "package": "codex-core"}, current_root),
            ("workspace-integer", "hepta-infer-core", (), "dev-dependencies",
             cargo_bin, {"workspace": 1}, current_root),
        ]
        for name, crate, keys, section, alias, declaration, workspace in cases:
            with self.subTest(case=name):
                manifest = {section: {alias: declaration}}
                for key in reversed(keys):
                    manifest = {key: manifest}
                self.assertTrue(checker.check_manifest(manifest, crate, workspace))



if __name__ == "__main__":
    unittest.main()
