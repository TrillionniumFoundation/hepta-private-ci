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
    def make_manifest(self, dependencies: str) -> dict:
        return tomllib.loads('[package]\nname = "codex-hepta-neuron"\n' + dependencies)

    def test_allowed_hepta_contracts_and_pure_utilities(self):
        data = self.make_manifest("""
[dependencies]
codex-hepta-types = { path = "../hepta-types" }
codex-utils-absolute-path = { workspace = true }
serde = "1"
""")
        self.assertEqual(checker.check_manifest(data, "hepta-neuron"), [])

    def test_bare_core_and_renamed_harness_dependencies_fail(self):
        data = self.make_manifest("""
[dependencies]
codex-core = { workspace = true }
innocent = { package = "codex-app-server-client", workspace = true }
other = { package = "codex_tools", version = "1" }
""")
        errors = checker.check_manifest(data, "hepta-neuron")
        self.assertEqual(len(errors), 3)
        for package in ("codex-core", "codex-app-server-client", "codex_tools"):
            self.assertTrue(any(package in value for value in errors), errors)

    def test_hepta_effect_owner_and_nonpure_codex_utils_are_forbidden(self):
        data = self.make_manifest("""
[dependencies]
codex-hepta-agentd = { workspace = true }
codex-utils-pty = { workspace = true }
""")
        errors = checker.check_manifest(data, "hepta-neuron")
        self.assertEqual(len(errors), 2)

    def test_target_dev_and_build_tables_cannot_bypass_gate(self):
        data = self.make_manifest("""
[target.'cfg(windows)'.dependencies]
window_api = { package = "codex-app-server-protocol", workspace = true }
[target.'cfg(unix)'.dev-dependencies]
local = { package = "codex-core", workspace = true }
[build-dependencies]
builder = { package = "codex-sandboxing", workspace = true }
""")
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
        data = self.make_manifest("""
[dependencies]
innocent = { workspace = true }
""")
        workspace = {"innocent": {"package": "codex-core", "path": "core"}}
        errors = checker.check_manifest(data, "hepta-neuron", workspace)
        self.assertEqual(len(errors), 1)
        self.assertIn("codex-core", errors[0])

    def test_workspace_member_cannot_override_package_to_codex_core(self):
        data = self.make_manifest("""
[dependencies]
innocent = { workspace = true, package = "codex-core" }
""")
        workspace = {"innocent": {"package": "codex-hepta-types"}}
        errors = checker.check_manifest(data, "hepta-neuron", workspace)
        self.assertEqual(len(errors), 1)
        self.assertIn("codex-core", errors[0])

    def test_workspace_unknown_dependency_fails_closed(self):
        data = self.make_manifest("""
[dependencies]
missing = { workspace = true }
""")
        self.assertEqual(len(checker.check_manifest(data, "hepta-neuron", {})), 1)

    def test_identity_mismatch_fails_even_with_allowed_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "codex-rs").mkdir()
            (root / "codex-rs" / "Cargo.toml").write_text(
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n',
                encoding="utf-8",
            )
            for name in checker.CELL_CRATES:
                target = root / "codex-rs" / name
                target.mkdir(parents=True)
                (target / "Cargo.toml").write_text(
                    (
                        f'[package]\nname = "codex-{name}"\n'
                        + (
                            "[dependencies]\nsha2 = { workspace = true }\n"
                            if name == "hepta-types"
                            else ""
                        )
                    ),
                    encoding="utf-8",
                )
            self.assertEqual(checker.check_workspace(root), [])
            (root / "codex-rs" / checker.CELL_CRATES[0] / "Cargo.toml").write_text(
                '[package]\nname = "codex-core"\n', encoding="utf-8"
            )
            self.assertEqual(len(checker.check_workspace(root)), 1)

    def test_pure_contract_is_present_and_free_of_codex_imports(self):
        root = Path(__file__).resolve().parents[2]
        self.assertEqual(checker.check_pure_cell_contract(root), [])

    def test_pure_contract_rejects_renamed_target_dependency_and_codex_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "codex-rs/hepta-types/src").mkdir(parents=True)
            (root / "codex-rs/hepta-codex-adapter/src").mkdir(parents=True)
            (root / "codex-rs/Cargo.toml").write_text(
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n',
                encoding="utf-8",
            )
            manifest = root / "codex-rs/hepta-types/Cargo.toml"
            manifest.write_text(
                '[package]\nname = "codex-hepta-types"\n'
                "[dependencies]\nsha2 = { workspace = true }\n"
                '[target."cfg(unix)".build-dependencies]\n'
                'innocent = { package = "codex-core", version = "1" }\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
                "use codex_core::Codex;\npub trait NativeExecutionAdapter {}\n",
                encoding="utf-8",
            )
            (
                root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs"
            ).write_text(
                "".join(
                    f"pub use codex_hepta_types::{name};\n"
                    for name in checker.PURE_NATIVE_EXPORTS
                ),
                encoding="utf-8",
            )
            errors = checker.check_pure_cell_contract(root)
            self.assertEqual(len(errors), 2, errors)
            self.assertTrue(any("non-pure dependency" in error for error in errors))
            self.assertTrue(any("imports a Codex crate" in error for error in errors))

    def test_codex_facade_cannot_create_second_contract_definition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "codex-rs/hepta-types/src").mkdir(parents=True)
            (root / "codex-rs/hepta-codex-adapter/src").mkdir(parents=True)
            (root / "codex-rs/Cargo.toml").write_text(
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/Cargo.toml").write_text(
                '[package]\nname = "codex-hepta-types"\n'
                "[dependencies]\nsha2 = { workspace = true }\n",
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
                "pub trait NativeExecutionAdapter {}\n", encoding="utf-8"
            )
            (
                root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs"
            ).write_text(
                "".join(
                    f"pub use codex_hepta_types::{name};\n"
                    for name in checker.PURE_NATIVE_EXPORTS
                )
                + "pub struct RuntimeReceiptV1 {}\n",
                encoding="utf-8",
            )
            errors = checker.check_pure_cell_contract(root)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("duplicate execution contract", errors[0])

    def test_pure_contract_source_changes_trigger_exact_ci(self):
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github/workflows/hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        for required in (
            "codex-rs/hepta-types/Cargo.toml",
            "codex-rs/hepta-types/src/**",
            "codex-rs/hepta-codex-adapter/src/execution_contract.rs",
        ):
            self.assertIn(required, workflow)

    def make_pure_contract_fixture(self, root, section, declaration, workspace_extra):
        (root / "codex-rs/hepta-types/src").mkdir(parents=True)
        (root / "codex-rs/hepta-codex-adapter/src").mkdir(parents=True)
        (root / "codex-rs/Cargo.toml").write_text(
            '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n' + workspace_extra,
            encoding="utf-8",
        )
        (root / "codex-rs/hepta-types/Cargo.toml").write_text(
            '[package]\nname = "codex-hepta-types"\n'
            f"[{section}]\npretty_assertions = {declaration}\n",
            encoding="utf-8",
        )
        (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
            "pub trait NativeExecutionAdapter {}\n", encoding="utf-8"
        )
        (root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs").write_text(
            "".join(
                f"pub use codex_hepta_types::{name};\n"
                for name in checker.PURE_NATIVE_EXPORTS
            ),
            encoding="utf-8",
        )

    def test_pure_contract_allows_assertion_helper_only_in_development_tables(self):
        for section in ("dev-dependencies", 'target."cfg(unix)".dev-dependencies'):
            for declaration in ('"1"', "{ workspace = true }"):
                with self.subTest(section=section, declaration=declaration):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        self.make_pure_contract_fixture(
                            root, section, declaration, 'pretty_assertions = "1"\n'
                        )
                        self.assertEqual(checker.check_pure_cell_contract(root), [])

    def test_pure_contract_rejects_assertion_helper_in_production_and_build_tables(
        self,
    ):
        for section in (
            "dependencies",
            "build-dependencies",
            'target."cfg(unix)".dependencies',
            'target."cfg(unix)".build-dependencies',
        ):
            for declaration in ('"1"', "{ workspace = true }"):
                with self.subTest(section=section, declaration=declaration):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        self.make_pure_contract_fixture(
                            root, section, declaration, 'pretty_assertions = "1"\n'
                        )
                        errors = checker.check_pure_cell_contract(root)
                        self.assertEqual(len(errors), 1, errors)
                        self.assertIn(
                            "non-pure dependency pretty_assertions", errors[0]
                        )

    def test_pure_contract_rejects_missing_or_renamed_workspace_assertion_helper(self):
        for section in ("dev-dependencies", 'target."cfg(unix)".dev-dependencies'):
            for workspace_extra, expected in (
                ("", "has no root workspace dependency"),
                (
                    'pretty_assertions = { package = "codex-core", version = "1" }\n',
                    "non-pure dependency codex-core",
                ),
            ):
                with self.subTest(section=section, workspace_extra=workspace_extra):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        self.make_pure_contract_fixture(
                            root, section, "{ workspace = true }", workspace_extra
                        )
                        errors = checker.check_pure_cell_contract(root)
                        self.assertEqual(len(errors), 1, errors)
                        self.assertIn(expected, errors[0])

    def test_pure_contract_rejects_member_package_override_for_assertion_helper(self):
        for section in ("dev-dependencies", 'target."cfg(unix)".dev-dependencies'):
            for declaration in (
                '{ package = "codex-core", version = "1" }',
                '{ workspace = true, package = "codex-core" }',
            ):
                with self.subTest(section=section, declaration=declaration):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        self.make_pure_contract_fixture(
                            root, section, declaration, 'pretty_assertions = "1"\n'
                        )
                        errors = checker.check_pure_cell_contract(root)
                        self.assertEqual(len(errors), 1, errors)
                        self.assertIn("non-pure dependency codex-core", errors[0])

    def test_native_facade_requires_every_direct_pure_reexport(self):
        canonical = "".join(
            f"pub use codex_hepta_types::{name};\n"
            for name in checker.PURE_NATIVE_EXPORTS
        )
        self.assertEqual(checker.check_native_facade_exports(canonical), [])
        for name in checker.PURE_NATIVE_EXPORTS:
            with self.subTest(name=name):
                removed = canonical.replace(f"pub use codex_hepta_types::{name};\n", "")
                errors = checker.check_native_facade_exports(removed)
                self.assertTrue(any(name in err for err in errors), errors)

    def test_native_facade_rejects_private_alias_and_shadowed_struct(self):
        canonical = "".join(
            f"pub use codex_hepta_types::{name};\n"
            for name in checker.PURE_NATIVE_EXPORTS
        )
        for injection in (
            "pub type RuntimeToolIntentV1 = u32;\n",
            "pub(crate) struct GenerationFenceWitnessV1;\n",
            "enum ToolOutcomeV1 { Unreviewed }\n",
            "pub const EXECUTION_CONTRACT_VERSION_V1: u8 = 255;\n",
        ):
            with self.subTest(injection=injection):
                errors = checker.check_native_facade_exports(canonical + injection)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("duplicate execution contract", errors[0])

    def test_native_facade_rejects_wrong_module_and_renamed_exports(self):
        canonical = "".join(
            f"pub use codex_hepta_types::{name};\n"
            for name in checker.PURE_NATIVE_EXPORTS
        )
        spoofed = canonical.replace(
            "pub use codex_hepta_types::RuntimeReceiptV1;",
            "pub use codex_core::RuntimeReceiptV1;",
        )
        errors = checker.check_native_facade_exports(spoofed)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("RuntimeReceiptV1", errors[0])

    def test_foundation_rejects_non_codex_runtime_and_renamed_dependency(self):
        allowed = {"dependencies": {"sha2": {"workspace": True}}}
        self.assertEqual(checker.check_foundation_manifest(allowed), [])
        for package in ("tokio", "rmcp", "reqwest", "codex-core"):
            variant = {
                "dependencies": {
                    "sha2": {"workspace": True},
                    "alias": {"package": package, "version": "1"},
                }
            }
            errors = checker.check_foundation_manifest(variant)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("exactly sha2", errors[0])

    def test_foundation_rejects_build_dev_target_dependency_injection(self):
        allowed = {"dependencies": {"sha2": {"workspace": True}}}
        variants = (
            dict(allowed, **{"build-dependencies": {"rust_helper": {"version": "1"}}}),
            dict(allowed, **{"dev-dependencies": {"codex-core": {"version": "1"}}}),
            dict(
                allowed,
                target={"cfg(unix)": {"dependencies": {"tokio": {"version": "1"}}}},
            ),
            {"dependencies": {"sha2": {"workspace": True, "features": ["asm"]}}},
        )
        for variant in variants:
            self.assertTrue(checker.check_foundation_manifest(variant), variant)

    def test_foundation_rejects_explicit_build_proc_macro_and_native_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertEqual(checker.check_foundation_build_boundary({}, root), [])
            for declaration in (
                {"package": {"build": "scripts/build.rs"}},
                {"package": {"build": True}},
                {"package": {"links": "native"}},
                {"lib": {"proc-macro": True}},
            ):
                errors = checker.check_foundation_build_boundary(declaration, root)
                self.assertEqual(len(errors), 1, declaration)
            self.assertEqual(
                checker.check_foundation_build_boundary(
                    {"package": {"build": False}}, root
                ),
                [],
            )

    def test_foundation_rejects_implicit_build_rs_even_without_build_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "build.rs"
            script.write_text("fn main() {}\\n", encoding="utf-8")
            self.assertTrue(checker.check_foundation_build_boundary({}, root))
            script.unlink()
            if hasattr(Path, "symlink_to"):
                script.symlink_to(root / "absent.rs")
                self.assertTrue(checker.check_foundation_build_boundary({}, root))

    def test_implicit_build_script_on_any_cell_crate_is_denied(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in checker.CELL_CRATES:
                crate_root = root / name
                crate_root.mkdir()
                self.assertEqual(
                    checker.check_foundation_build_boundary({}, crate_root, name), []
                )
                script = crate_root / "build.rs"
                script.write_text("fn main() {}\\n", encoding="utf-8")
                violations = checker.check_foundation_build_boundary(
                    {}, crate_root, name
                )
                self.assertEqual(
                    violations, [f"{name}: implicit build.rs is forbidden"]
                )

    def test_ci_monitors_implicit_scripts_for_every_cell_owner(self):
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github"
            / "workflows"
            / "hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        watched = workflow.partition("  workflow_dispatch:")[0]
        for name in checker.CELL_CRATES:
            self.assertIn(f'      - "codex-rs/{name}/build.rs"', watched)

    def test_p3_p5_claim_changes_trigger_fresh_cell_codex_proof(self):
        # Cell/Codex proof is source-specific, not transferable from the
        # earlier qualification SHA after scale or NDU evidence changes.
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github"
            / "workflows"
            / "hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        paths = workflow.partition("  workflow_dispatch:")[0]
        for source in (
            "qa/meta-network-scale/scale_matrix.py",
            "qa/meta-network-scale/test_scale_matrix.py",
            "docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json",
            "codex-rs/hepta-ndu/src/output_portfolio.rs",
            "codex-rs/hepta-ndu/src/output_portfolio_types.rs",
            "codex-rs/hepta-ndu/src/output_portfolio_tests.rs",
            ".github/workflows/hepta-ndu-portfolio-exact.yml",
            "scripts/test_hepta_ndu_portfolio_ci.py",
            ".github/workflows/blocking-ci.yml",
            "scripts/hepta_ci_scope.py",
            "scripts/hepta_ci_dependencies.py",
        ):
            with self.subTest(source=source):
                self.assertIn(f'      - "{source}"', paths)


class CargoConfigurationSourceTests(unittest.TestCase):
    """A manifest-pinned Cell dependency must not be rebound through Cargo config."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def add(self, data, sub="codex-rs", basename="config.toml"):
        folder = self.root / sub / ".cargo"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / basename
        target.write_text(data, encoding="utf-8")
        return target

    def test_approved_existing_windows_rustflags(self):
        # Byte/shape-equivalent to the real codex-rs/.cargo/config.toml.
        self.add("""[target.'cfg(all(windows, target_env = "msvc"))']
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "target-feature=+crt-static"]
[target.aarch64-pc-windows-msvc]
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]
[target.'cfg(all(windows, target_env = "gnu"))']
rustflags = ["-C", "link-arg=-Wl,--stack,8388608"]
""")
        self.assertEqual(checker.check_cargo_configuration_sources(self.root), [])

    def test_target_rustflags_cannot_override_reviewed_windows_or_linux_profiles(self):
        for triple, flags, sub in (
            (
                "x86_64-unknown-linux-gnu",
                '["-C", "link-arg=-Wl,-rpath,/tmp/rogue"]',
                "codex-rs",
            ),
            (
                "aarch64-pc-windows-msvc",
                '["-C", "link-arg=/arm64hazardfree"]',
                "codex-rs",
            ),
            (
                "aarch64-pc-windows-msvc",
                '["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]',
                "codex-rs/hepta-types",
            ),
        ):
            with self.subTest(triple=triple, sub=sub):
                path = self.add(f"[target.{triple}]\nrustflags = {flags}\n", sub=sub)
                self.assertIn(
                    "rustflags",
                    str(checker.check_cargo_configuration_sources(self.root)),
                )
                path.unlink()

    def test_unreviewed_build_flags_and_target_redirects_denied(self):
        for entry in (
            'rustflags = ["--cfg", "bypass_auth"]',
            'rustdocflags = ["--cfg", "bypass_auth"]',
            'target = "unexpected-triple"',
            'target-dir = "/tmp/unreviewed"',
            "jobs = 1024",
        ):
            with self.subTest(entry=entry):
                self.add("[build]\n" + entry + "\n")
                self.assertIn(
                    "[build]", str(checker.check_cargo_configuration_sources(self.root))
                )

    def test_loader_and_compiler_environment_injection_denied(self):
        for key, value in (
            ("LD_PRELOAD", "/tmp/evil.so"),
            ("PATH", "/tmp/malware"),
            ("RUSTUP_TOOLCHAIN", "nightly"),
            ("CC", "malicious-cc"),
        ):
            with self.subTest(key=key):
                self.add(f'[env]\n{key} = "{value}"\n')
                self.assertIn(
                    key, str(checker.check_cargo_configuration_sources(self.root))
                )

    def test_unknown_cargo_execution_and_transport_tables_denied(self):
        configs = (
            '[alias]\ncheck = "!./unreviewed-wrapper"\n',
            '[credential-alias.custom]\nargs = ["/tmp/provider"]\n',
            '[credential]\nprovider = "cargo:token-from-stdout /tmp/provider"\n',
            '[http]\nproxy = "http://proxy.example.invalid"\n',
            "[net]\ngit-fetch-with-cli = true\n",
            "[unstable]\nunstable-options = true\n",
        )
        for config in configs:
            with self.subTest(config=config):
                self.add(config)
                self.assertIn(
                    "unreviewed Cargo configuration",
                    str(checker.check_cargo_configuration_sources(self.root)),
                )

    def test_unreviewed_target_fields_denied(self):
        for config in (
            '[target.x86_64-unknown-linux-gnu]\nar = "/tmp/rogue"\n',
            '[target.aarch64-pc-windows-msvc]\nunknown = "not-reviewed"\n',
        ):
            with self.subTest(config=config):
                self.add(config)
                self.assertIn(
                    "unreviewed target",
                    str(checker.check_cargo_configuration_sources(self.root)),
                )

    def test_source_replacement_rejected(self):
        self.add("""[source.crates-io]
replace-with = "shadow"
[source.shadow]
directory = "/unsafe"
""")
        self.assertIn(
            "[source]", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_registry_default_rejected(self):
        self.add("""[registry]
default = "malicious"
""")
        self.assertIn(
            "[registry]", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_other_registries_rejected(self):
        self.add("""[registries.shadow]
index = "https://example.invalid/index"
""")
        self.assertIn(
            "[registries]", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_root_and_member_configs_rejected(self):
        self.add('[source.crates-io]\nreplace-with = "shadow"\n', sub="")
        self.add(
            '[source.crates-io]\nreplace-with = "shadow"\n',
            sub="codex-rs/hepta-types",
            basename="config",
        )
        self.assertEqual(len(checker.check_cargo_configuration_sources(self.root)), 2)

    def test_redirected_cargo_home_rejected(self):
        self.add("""[env]
CARGO_HOME = "/tmp/fake-registry"
""")
        self.assertIn(
            "CARGO_HOME", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_tool_wrapper_rejected(self):
        self.add("""[build]
rustc-wrapper = "./tool"
""")
        self.assertIn(
            "rustc-wrapper", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_target_runner_rejected(self):
        self.add("""[target.x86_64-unknown-linux-gnu]
runner = "/tmp/shadow"
""")
        self.assertIn(
            "runner", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_target_linker_rejected(self):
        self.add("""[target.aarch64-unknown-linux-gnu]
linker = "/tmp/shadow"
""")
        self.assertIn(
            "linker", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_invalid_toml_refused(self):
        self.add("[source\n")
        self.assertIn(
            "unreadable Cargo configuration",
            str(checker.check_cargo_configuration_sources(self.root)),
        )

    def test_symlink_file_refused(self):
        outside = self.root / "outside"
        outside.write_text("""[source.crates-io]
replace-with = "shadow"
""")
        folder = self.root / "codex-rs" / ".cargo"
        folder.mkdir(parents=True)
        (folder / "config.toml").symlink_to(outside)
        self.assertIn(
            "symbolic link", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_symlink_dir_refused(self):
        outside = self.root / "outside"
        outside.mkdir()
        inside = self.root / "codex-rs" / "hepta-types"
        inside.mkdir(parents=True)
        (inside / ".cargo").symlink_to(outside, target_is_directory=True)
        self.assertIn(
            "symbolic link", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_malformed_target_refused(self):
        self.add('[target]\nx = "non-table"\n')
        self.assertIn(
            "malformed target",
            str(checker.check_cargo_configuration_sources(self.root)),
        )

    def test_source_config_path_changes_trigger_exact_head_gate(self):
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github"
            / "workflows"
            / "hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        for trigger in (
            '      - ".cargo/**"',
            '      - "codex-rs/.cargo/**"',
            '      - "codex-rs/hepta-*/.cargo/**"',
        ):
            self.assertIn(trigger, workflow)

    def test_approved_existing_windows_msvc_rustflags(self):
        self.add("""[target.'cfg(all(windows, target_env = "msvc"))']
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "target-feature=+crt-static"]
""")
        self.assertEqual(checker.check_cargo_configuration_sources(self.root), [])

    def test_full_reviewed_windows_baseline_target_rustflags_pass(self):
        self.add("""[target.'cfg(all(windows, target_env = "msvc"))']
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "target-feature=+crt-static"]
[target.aarch64-pc-windows-msvc]
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]
[target.'cfg(all(windows, target_env = "gnu"))']
rustflags = ["-C", "link-arg=-Wl,--stack,8388608"]
""")
        self.assertEqual(checker.check_cargo_configuration_sources(self.root), [])

    def test_build_compiler_flags_and_target_redirects_are_forbidden(self):
        for field in (
            'rustflags = ["--cfg", "bypass_security"]',
            'rustdocflags = ["--cfg", "bypass_security"]',
            'target = "unexpected-triple"',
            'target-dir = "/tmp/unreviewed"',
        ):
            with self.subTest(field=field):
                self.add("[build]\n" + field + "\n")
                self.assertTrue(checker.check_cargo_configuration_sources(self.root))

    def test_target_rustflags_are_closed_world(self):
        for target, flags, sub in (
            (
                "x86_64-unknown-linux-gnu",
                '["-C", "link-arg=-Wl,-rpath,/tmp/untrusted"]',
                "codex-rs",
            ),
            (
                "aarch64-pc-windows-msvc",
                '["-C", "link-arg=/arm64hazardfree"]',
                "codex-rs",
            ),
            (
                "aarch64-pc-windows-msvc",
                '["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]',
                "codex-rs/hepta-types",
            ),
        ):
            with self.subTest(target=target, sub=sub):
                path = self.add(f"[target.{target}]\nrustflags = {flags}\n", sub=sub)
                self.assertIn(
                    "rustflags",
                    str(checker.check_cargo_configuration_sources(self.root)),
                )
                path.unlink()

    def test_target_rustdocflags_denied(self):
        self.add(
            '[target.x86_64-unknown-linux-gnu]\nrustdocflags = ["--cfg", "unreviewed"]\n'
        )
        self.assertIn(
            "rustdocflags", str(checker.check_cargo_configuration_sources(self.root))
        )

    def test_workspace_gate_rejects_unreviewed_environment(self):
        workspace = self.root / "codex-rs"
        workspace.mkdir()
        (workspace / "Cargo.toml").write_text(
            '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n', encoding="utf-8"
        )
        for name in checker.CELL_CRATES:
            directory = workspace / name
            directory.mkdir()
            (directory / "Cargo.toml").write_text(
                (
                    f'[package]\nname = "codex-{name}"\n'
                    + (
                        "[dependencies]\nsha2 = { workspace = true }\n"
                        if name == "hepta-types"
                        else ""
                    )
                ),
                encoding="utf-8",
            )
        self.assertEqual(checker.check_workspace(self.root), [])
        self.add('[env]\nCC = "/tmp/unreviewed-compiler"\n')
        errors = checker.check_workspace(self.root)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("unreviewed build environment 'CC'", errors[0])

    def test_reviewed_root_sqlite_fsync_profile_is_accepted(self):
        self.add(
            "[env]\n"
            'LIBSQLITE3_FLAGS = { value = "-DHAVE_FDATASYNC=__linux__", force = false }\n',
            sub="",
        )
        self.assertEqual(checker.check_cargo_configuration_sources(self.root), [])

    def test_sqlite_environment_exception_requires_exact_source_and_shape(self):
        reviewed = '{ value = "-DHAVE_FDATASYNC=__linux__", force = false }'
        for declaration, sub, basename in (
            ('{ value = "-DHAVE_FDATASYNC=0", force = false }', "", "config.toml"),
            ('{ value = "-DHAVE_FDATASYNC=__linux__" }', "", "config.toml"),
            (
                '{ value = "-DHAVE_FDATASYNC=__linux__", force = true }',
                "",
                "config.toml",
            ),
            ('{ value = "-DHAVE_FDATASYNC=__linux__", force = 0 }', "", "config.toml"),
            (
                '{ value = "-DHAVE_FDATASYNC=__linux__", force = "false" }',
                "",
                "config.toml",
            ),
            (
                '{ value = "-DHAVE_FDATASYNC=__linux__", force = false, relative = false }',
                "",
                "config.toml",
            ),
            ('"-DHAVE_FDATASYNC=__linux__"', "", "config.toml"),
            (reviewed, "codex-rs", "config.toml"),
            (reviewed, "codex-rs/hepta-types", "config.toml"),
            (reviewed, "", "config"),
        ):
            with self.subTest(declaration=declaration, sub=sub, basename=basename):
                path = self.add(
                    f"[env]\nLIBSQLITE3_FLAGS = {declaration}\n",
                    sub=sub,
                    basename=basename,
                )
                errors = checker.check_cargo_configuration_sources(self.root)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(
                    "unreviewed build environment 'LIBSQLITE3_FLAGS'", errors[0]
                )
                path.unlink()

    def test_reviewed_root_sqlite_profile_does_not_admit_other_environment(self):
        for key in ("CC", "PATH", "RUSTFLAGS"):
            with self.subTest(key=key):
                self.add(
                    "[env]\n"
                    'LIBSQLITE3_FLAGS = { value = "-DHAVE_FDATASYNC=__linux__", force = false }\n'
                    f'{key} = "unreviewed"\n',
                    sub="",
                )
                errors = checker.check_cargo_configuration_sources(self.root)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"unreviewed build environment {key!r}", errors[0])


class ReviewedNativeBoundaryTests(unittest.TestCase):
    """Exercise the real reviewed profiles and their privilege-changing mutations."""

    def source_manifest(self, crate):
        root = Path(__file__).resolve().parents[2]
        return tomllib.loads(
            (root / "codex-rs" / crate / "Cargo.toml").read_text(encoding="utf-8")
        )

    def workspace_dependencies(self):
        root = Path(__file__).resolve().parents[2]
        return tomllib.loads(
            (root / "codex-rs/Cargo.toml").read_text(encoding="utf-8")
        )["workspace"]["dependencies"]

    def populated_source_fixture(self, root):
        import shutil

        original = Path(__file__).resolve().parents[2]
        paths = {
            "codex-rs/Cargo.toml",
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/src/lib.rs",
            "codex-rs/hepta-bellman-operator/Cargo.toml",
            "codex-rs/hepta-bellman-operator/src/lib.rs",
            *(f"codex-rs/{crate}/Cargo.toml" for crate in checker.CELL_CRATES),
            *checker.REVIEWED_PROFILE["source_apis"],
            *checker.REVIEWED_NATIVE_BUILD_INPUTS,
        }
        for relative in paths:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / relative, target)

    def test_actual_reviewed_workspace_and_execution_contract_pass(self):
        root = Path(__file__).resolve().parents[2]
        self.assertEqual(checker.check_workspace(root), [])
        self.assertEqual(checker.check_pure_cell_contract(root), [])

    def test_hia_and_bellman_are_not_package_allowances(self):
        for package in ("codex-utils-hia-native", "codex-hepta-bellman-operator"):
            self.assertTrue(checker.prohibited_package(package))
            manifest = {"dependencies": {package: {"workspace": True}}}
            self.assertTrue(
                checker.check_manifest(
                    manifest, "hepta-plasticity", self.workspace_dependencies()
                )
            )

    def test_hia_extra_feature_and_default_activation_fail(self):
        import copy

        original = self.source_manifest("hepta-ndu")
        for capability in (
            "sqlite-owned-resource-v7",
            "sqlite-reconcile-transaction",
            "production-final-use-dispatch-binding",
            "fd-sync",
        ):
            with self.subTest(capability=capability):
                value = copy.deepcopy(original)
                value["features"]["hia-native"].append(
                    "codex-utils-hia-native/" + capability
                )
                self.assertTrue(
                    checker.check_manifest(
                        value, "hepta-ndu", self.workspace_dependencies()
                    )
                )
        for default in (
            ["hia-native"],
            ["codex-utils-hia-native/ndu-pareto"],
            ["default-alias"],
        ):
            with self.subTest(default=default):
                value = copy.deepcopy(original)
                value["features"]["default"] = default
                value["features"]["default-alias"] = ["hia-native"]
                self.assertTrue(
                    checker.check_manifest(
                        value, "hepta-ndu", self.workspace_dependencies()
                    )
                )
        value = copy.deepcopy(original)
        value["features"]["hidden-profile"] = [
            "codex-utils-hia-native?/sqlite-owned-resource-v7"
        ]
        self.assertTrue(
            checker.check_manifest(value, "hepta-ndu", self.workspace_dependencies())
        )

    def test_hia_inheritance_and_dependency_renaming_fail(self):
        import copy

        original = self.source_manifest("hepta-types")
        for dependency in (
            {"workspace": True, "optional": False},
            {
                "workspace": True,
                "optional": True,
                "features": ["sqlite-owned-resource-v7"],
            },
            {"path": "../utils/hia-native", "optional": True},
            {"workspace": True, "optional": True, "package": "codex-utils-hia-native"},
        ):
            with self.subTest(dependency=dependency):
                value = copy.deepcopy(original)
                value["dependencies"]["codex-utils-hia-native"] = dependency
                self.assertTrue(
                    checker.check_manifest(
                        value, "hepta-types", self.workspace_dependencies()
                    )
                )
        for inherited in (
            {
                "path": "utils/hia-native",
                "features": ["production-final-use-dispatch-binding"],
            },
            {"path": "core", "package": "codex-core"},
            {"path": "../outside/hia-native"},
        ):
            with self.subTest(inherited=inherited):
                workspace = self.workspace_dependencies()
                workspace["codex-utils-hia-native"] = inherited
                self.assertTrue(
                    checker.check_manifest(original, "hepta-types", workspace)
                )
        value = copy.deepcopy(original)
        value["target"] = {
            "cfg(unix)": {
                "build-dependencies": {
                    "innocent": {
                        "package": "codex-utils-hia-native",
                        "workspace": True,
                        "optional": True,
                    }
                }
            }
        }
        self.assertTrue(
            checker.check_manifest(value, "hepta-types", self.workspace_dependencies())
        )

    def test_bellman_qualification_features_are_not_implicitly_admitted(self):
        import copy

        original = self.source_manifest("hepta-ndu")
        for edge in (
            "codex-hepta-bellman-operator/qualification-unverified-input",
            "codex-hepta-bellman-operator?/qualification-unverified-input",
        ):
            value = copy.deepcopy(original)
            value["features"]["hia-native"].append(edge)
            self.assertTrue(
                checker.check_manifest(
                    value, "hepta-ndu", self.workspace_dependencies()
                )
            )
        value = copy.deepcopy(original)
        value["dependencies"]["codex-hepta-bellman-operator"]["features"] = [
            "qualification-unverified-input"
        ]
        self.assertTrue(
            checker.check_manifest(value, "hepta-ndu", self.workspace_dependencies())
        )

    def test_bellman_operator_paths_exclude_authority_and_alias_expansion(self):
        relative = "codex-rs/hepta-ndu/src/modality_portfolio_joint_protocol.rs"
        allowed = (
            "use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1 as Target;"
        )
        self.assertEqual(checker.reviewed_api_errors(relative, allowed), [])
        for source in (
            "use codex_hepta_bellman_operator::FinalUseTabularCapabilityV1;",
            "use codex_hepta_bellman_operator::FinalUseFenceV1;",
            "use codex_hepta_bellman_operator::authoritative::final_use::FinalUseFenceV1;",
            "use codex_hepta_bellman_operator::LedgerWriter;",
            "use codex_hepta_bellman_operator as owner;",
            "extern crate codex_hepta_bellman_operator as owner;",
            "use codex_hepta_bellman_operator::*;",
            "use codex_hepta_bellman_operator::{FrozenJointEntropicTargetV1, authoritative::*};",
        ):
            with self.subTest(source=source):
                self.assertTrue(checker.reviewed_api_errors(relative, source))
        self.assertTrue(
            checker.reviewed_api_errors("codex-rs/hepta-neuron/src/foreign.rs", allowed)
        )

    def test_hia_file_operations_remain_in_the_original_journal_files(self):
        original = "codex-rs/hepta-infer-core/src/journal_budget_io.rs"
        write = "codex_utils_hia_native::fd_transfer::write_all(file, bytes);"
        sync = "codex_utils_hia_native::fd_sync::sync_all(file);"
        self.assertEqual(checker.reviewed_api_errors(original, write + sync), [])
        for relative in (
            "codex-rs/hepta-neuron/src/continuous_time_native.rs",
            "codex-rs/hepta-ndu/src/aggregation_native.rs",
            "codex-rs/hepta-infer-core/src/new_owner.rs",
        ):
            with self.subTest(relative=relative):
                self.assertTrue(checker.reviewed_api_errors(relative, write + sync))
        for capability in (
            "production_final_use_dispatch_binding",
            "sqlite_owned_resource_v7",
        ):
            self.assertTrue(
                checker.reviewed_api_errors(
                    original, f"codex_utils_hia_native::{capability}();"
                )
            )

    def test_literals_cannot_manufacture_native_uses_but_macro_tokens_are_checked(self):
        relative = "codex-rs/hepta-ndu/src/modality_portfolio_joint_protocol.rs"
        harmless = (
            "// codex_hepta_bellman_operator::FinalUseFenceV1\n"
            "/* outer /* codex_utils_hia_native::fd_sync::sync_all */ inner */\n"
            'let text = r###"codex_hepta_bellman_operator::FinalUseFenceV1"###;\n'
        )
        self.assertEqual(checker.reviewed_api_errors(relative, harmless), [])
        self.assertTrue(
            checker.reviewed_api_errors(
                relative,
                "macro_rules! bypass { () => { codex_hepta_bellman_operator::FinalUseFenceV1 }; }",
            )
        )
        self.assertTrue(
            checker.reviewed_api_errors(
                relative,
                "fn bad<'a>() { let _ = r#codex_hepta_bellman_operator::FinalUseFenceV1; }",
            )
        )

    def test_foundation_sha2_assembly_target_is_exact(self):
        import copy

        manifest = self.source_manifest("hepta-types")
        self.assertEqual(checker.check_foundation_manifest(manifest), [])
        for target in (
            "cfg(unix)",
            'cfg(all(target_os = "linux", target_env = "musl"))',
        ):
            value = copy.deepcopy(manifest)
            value["target"][target] = {
                "dependencies": {"sha2": {"workspace": True, "features": ["asm"]}}
            }
            self.assertTrue(checker.check_foundation_manifest(value))
        value = copy.deepcopy(manifest)
        value["target"][checker.FOUNDATION_ASM_TARGET]["dependencies"]["sha2"][
            "features"
        ].append("unsafe-extra")
        self.assertTrue(checker.check_foundation_manifest(value))

    def test_library_feature_dependency_and_build_injection_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.populated_source_fixture(root)
            self.assertEqual(checker.check_workspace(root), [])
            manifest = root / "codex-rs/utils/hia-native/Cargo.toml"
            original = manifest.read_text(encoding="utf-8")
            replacements = (
                (
                    'fd-sync = ["hia-native"]',
                    'fd-sync = ["hia-native", "sqlite-owned-resource-v7"]',
                ),
                ("default = []", 'default = ["production-final-use-dispatch-binding"]'),
                ("hia-native = []", 'hia-native = ["sqlite-owned-resource-v7"]'),
            )
            for before, after in replacements:
                with self.subTest(replacement=after):
                    self.assertIn(before, original)
                    manifest.write_text(
                        original.replace(before, after, 1), encoding="utf-8"
                    )
                    self.assertTrue(checker.check_workspace(root))
            manifest.write_text(
                original
                + '\n[target."cfg(unix)".build-dependencies]\ncodex-core = { path = "../../core" }\n',
                encoding="utf-8",
            )
            self.assertTrue(checker.check_workspace(root))
            manifest.write_text(original, encoding="utf-8")
            builder = manifest.with_name("build.rs")
            builder.write_text("fn main() {}\n", encoding="utf-8")
            self.assertTrue(checker.check_workspace(root))

    def test_missing_or_redirected_reviewed_sources_cannot_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.populated_source_fixture(root)
            relative = "codex-rs/hepta-infer-core/src/journal_budget_io.rs"
            target = root / relative
            original = target.read_bytes()
            target.unlink()
            errors = checker.check_workspace(root)
            self.assertTrue(
                any(relative in error and "missing" in error for error in errors),
                errors,
            )
            alternate = root / "journal-copy.rs"
            alternate.write_bytes(original)
            target.symlink_to(alternate)
            self.assertTrue(checker.check_workspace(root))

    def test_native_build_include_closure_is_required_and_immutable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.populated_source_fixture(root)
            helper = root / "hia/cargo_fd_build.rs"
            original = helper.read_bytes()
            helper.unlink()
            errors = checker.check_workspace(root)
            self.assertTrue(
                any(
                    "unreviewed native build input" in e
                    and "hia/cargo_fd_build.rs" in e
                    for e in errors
                ),
                errors,
            )
            helper.write_bytes(original + b"\nfn unreviewed_build_hook() {}\n")
            errors = checker.check_workspace(root)
            self.assertTrue(
                any(
                    "source identity differs" in e and "hia/cargo_fd_build.rs" in e
                    for e in errors
                ),
                errors,
            )


class ReviewedGaussianPhaseBoundaryTests(unittest.TestCase):
    """Reject privilege expansion around the reviewed numerical-only extension."""

    def test_new_profiles_reject_additional_or_weak_native_edges(self):
        import copy

        original = ReviewedNativeBoundaryTests.source_manifest(self, "hepta-neuron")
        workspace = ReviewedNativeBoundaryTests.workspace_dependencies(self)
        for profile in (
            "hia-native",
            "gaussian-pairwise-native",
            "gaussian-pairwise-forecast-native",
        ):
            for edge in (
                "codex-utils-hia-native/fd-sync",
                "codex-utils-hia-native/sqlite-owned-resource-v7",
                "codex-utils-hia-native/production-final-use-dispatch-binding",
                "codex-utils-hia-native?/gaussian-pairwise-frame",
            ):
                with self.subTest(profile=profile, edge=edge):
                    value = copy.deepcopy(original)
                    value["features"][profile].append(edge)
                    self.assertTrue(
                        checker.check_manifest(value, "hepta-neuron", workspace)
                    )

    def test_new_native_profiles_cannot_be_activated_by_defaults_or_aliases(self):
        import copy

        original = ReviewedNativeBoundaryTests.source_manifest(self, "hepta-neuron")
        workspace = ReviewedNativeBoundaryTests.workspace_dependencies(self)
        for profile in (
            "hia-native",
            "gaussian-pairwise-native",
            "gaussian-pairwise-forecast-native",
        ):
            for indirect in (False, True):
                with self.subTest(profile=profile, indirect=indirect):
                    value = copy.deepcopy(original)
                    value["features"]["default"] = (
                        ["hidden-native"] if indirect else [profile]
                    )
                    value["features"]["hidden-native"] = [profile]
                    errors = checker.check_manifest(value, "hepta-neuron", workspace)
                    self.assertTrue(
                        any("default feature closure" in e for e in errors), errors
                    )

    def test_new_utility_features_cannot_gain_file_or_dispatch_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ReviewedNativeBoundaryTests.populated_source_fixture(self, root)
            manifest = root / "codex-rs/utils/hia-native/Cargo.toml"
            original = manifest.read_text(encoding="utf-8")
            self.assertEqual(checker.check_workspace(root), [])
            for feature in (
                "neuron-phase-belief",
                "gaussian-pairwise-frame",
                "gaussian-pairwise-forecast",
            ):
                for extra in ("fd-sync", "production-final-use-dispatch-binding"):
                    with self.subTest(feature=feature, extra=extra):
                        before = f'{feature} = ["hia-native"]'
                        after = f'{feature} = ["hia-native", "{extra}"]'
                        self.assertEqual(original.count(before), 1)
                        manifest.write_text(
                            original.replace(before, after, 1), encoding="utf-8"
                        )
                        errors = checker.check_workspace(root)
                        self.assertTrue(
                            any("gained unreviewed dependencies" in e for e in errors),
                            errors,
                        )
            manifest.write_text(original, encoding="utf-8")
            self.assertEqual(checker.check_workspace(root), [])

    def test_new_calls_remain_confined_to_the_exact_reviewed_source_paths(self):
        root = Path(__file__).resolve().parents[2]
        for name in (
            "gaussian_pairwise_forecast_native.rs",
            "gaussian_pairwise_forecast_native_tests.rs",
            "gaussian_pairwise_native.rs",
            "gaussian_pairwise_native_tests.rs",
            "phase_belief_native.rs",
        ):
            relative = "codex-rs/hepta-neuron/src/" + name
            source = (root / relative).read_text(encoding="utf-8")
            with self.subTest(source=relative):
                self.assertEqual(checker.reviewed_api_errors(relative, source), [])
                self.assertTrue(
                    checker.reviewed_api_errors(
                        "codex-rs/hepta-neuron/src/unreviewed.rs", source
                    )
                )
                self.assertTrue(
                    checker.reviewed_api_errors(
                        "codex-rs/hepta-ndu/src/" + name, source
                    )
                )
                for extra in (
                    "use codex_utils_hia_native as native;",
                    "extern crate codex_utils_hia_native as native;",
                    "use codex_utils_hia_native::*;",
                ):
                    self.assertTrue(
                        checker.reviewed_api_errors(relative, source + "\n" + extra)
                    )

    def test_owned_include_inputs_cannot_be_missing_or_changed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ReviewedNativeBoundaryTests.populated_source_fixture(self, root)
            self.assertEqual(checker.check_workspace(root), [])
            for relative in ("hia/cargo_owned_build.rs", "hia/cargo_owned_object.rs"):
                path = root / relative
                original = path.read_bytes()
                with self.subTest(path=relative, mutation="missing"):
                    path.unlink()
                    errors = checker.check_workspace(root)
                    self.assertTrue(
                        any(
                            relative in e and "unreviewed native build input" in e
                            for e in errors
                        ),
                        errors,
                    )
                with self.subTest(path=relative, mutation="changed"):
                    path.write_bytes(original + b"\nfn unreviewed_owned_hook() {}\n")
                    errors = checker.check_workspace(root)
                    self.assertTrue(
                        any(
                            relative in e and "source identity differs" in e
                            for e in errors
                        ),
                        errors,
                    )
                path.write_bytes(original)
            self.assertEqual(checker.check_workspace(root), [])

    def test_new_numeric_files_cannot_gain_owner_file_or_dispatch_apis(self):
        for name in (
            "gaussian_pairwise_forecast_native.rs",
            "gaussian_pairwise_forecast_native_tests.rs",
            "gaussian_pairwise_native.rs",
            "gaussian_pairwise_native_tests.rs",
            "phase_belief_native.rs",
        ):
            relative = "codex-rs/hepta-neuron/src/" + name
            for source in (
                "codex_utils_hia_native::fd_sync::sync_all(file);",
                "codex_utils_hia_native::fd_transfer::write_all(file, payload);",
                "codex_utils_hia_native::sqlite_owned_resource_v7();",
                "codex_utils_hia_native::production_final_use_dispatch_binding();",
                "codex_utils_hia_native::gaussian_pairwise_frame::unreviewed();",
                "codex_utils_hia_native::neuron_phase_belief::unreviewed();",
            ):
                with self.subTest(path=relative, source=source):
                    self.assertTrue(checker.reviewed_api_errors(relative, source))


if __name__ == "__main__":
    unittest.main()
