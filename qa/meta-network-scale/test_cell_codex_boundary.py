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



    def test_pure_contract_is_present_and_free_of_codex_imports(self):
        root = Path(__file__).resolve().parents[2]
        self.assertEqual(checker.check_pure_cell_contract(root), [])

    def test_pure_contract_rejects_renamed_target_dependency_and_codex_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "codex-rs/hepta-types/src").mkdir(parents=True)
            (root / "codex-rs/hepta-codex-adapter/src").mkdir(parents=True)
            (root / "codex-rs/Cargo.toml").write_text(
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n', encoding="utf-8"
            )
            manifest = root / "codex-rs/hepta-types/Cargo.toml"
            manifest.write_text(
                '[package]\nname = "codex-hepta-types"\n'
                '[dependencies]\nsha2 = { workspace = true }\n'
                '[target."cfg(unix)".build-dependencies]\n'
                'innocent = { package = "codex-core", version = "1" }\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
                'use codex_core::Codex;\npub trait NativeExecutionAdapter {}\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs").write_text(
                'pub use codex_hepta_types::*;\n', encoding="utf-8"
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
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n', encoding="utf-8"
            )
            (root / "codex-rs/hepta-types/Cargo.toml").write_text(
                '[package]\nname = "codex-hepta-types"\n'
                '[dependencies]\nsha2 = { workspace = true }\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
                'pub trait NativeExecutionAdapter {}\n', encoding="utf-8"
            )
            (root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs").write_text(
                'pub use codex_hepta_types::*;\npub struct RuntimeReceiptV1 {}\n',
                encoding="utf-8",
            )
            errors = checker.check_pure_cell_contract(root)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("duplicate execution contract", errors[0])

    def test_pure_contract_source_changes_trigger_exact_ci(self):
        workflow = (
            Path(__file__).resolve().parents[2] / ".github/workflows/hepta-cell-codex-boundary.yml"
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
            '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n'
            + workspace_extra,
            encoding="utf-8",
        )
        (root / "codex-rs/hepta-types/Cargo.toml").write_text(
            '[package]\nname = "codex-hepta-types"\n'
            f'[{section}]\npretty_assertions = {declaration}\n',
            encoding="utf-8",
        )
        (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
            "pub trait NativeExecutionAdapter {}\n", encoding="utf-8"
        )
        (root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs").write_text(
            "pub use codex_hepta_types::*;\n", encoding="utf-8"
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

    def test_pure_contract_rejects_assertion_helper_in_production_and_build_tables(self):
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
                        self.assertIn("non-pure dependency pretty_assertions", errors[0])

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
                removed = canonical.replace(
                    f"pub use codex_hepta_types::{name};\n", ""
                )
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
            dict(allowed, target={"cfg(unix)": {"dependencies": {"tokio": {"version": "1"}}}}),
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
                checker.check_foundation_build_boundary({"package": {"build": False}}, root),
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
                violations = checker.check_foundation_build_boundary({}, crate_root, name)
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
        self.add('''[target.'cfg(all(windows, target_env = "msvc"))']
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "target-feature=+crt-static"]
[target.aarch64-pc-windows-msvc]
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]
[target.'cfg(all(windows, target_env = "gnu"))']
rustflags = ["-C", "link-arg=-Wl,--stack,8388608"]
''')
        self.assertEqual(checker.check_cargo_configuration_sources(self.root), [])

    def test_target_rustflags_cannot_override_reviewed_windows_or_linux_profiles(self):
        for triple, flags, sub in (
            ('x86_64-unknown-linux-gnu', '["-C", "link-arg=-Wl,-rpath,/tmp/rogue"]', 'codex-rs'),
            ('aarch64-pc-windows-msvc', '["-C", "link-arg=/arm64hazardfree"]', 'codex-rs'),
            ('aarch64-pc-windows-msvc', '["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]', 'codex-rs/hepta-types'),
        ):
            with self.subTest(triple=triple, sub=sub):
                path = self.add(f'[target.{triple}]\nrustflags = {flags}\n', sub=sub)
                self.assertIn('rustflags', str(checker.check_cargo_configuration_sources(self.root)))
                path.unlink()

    def test_unreviewed_build_flags_and_target_redirects_denied(self):
        for entry in ('rustflags = ["--cfg", "bypass_auth"]',
                      'rustdocflags = ["--cfg", "bypass_auth"]',
                      'target = "unexpected-triple"',
                      'target-dir = "/tmp/unreviewed"',
                      'jobs = 1024'):
            with self.subTest(entry=entry):
                self.add('[build]\n' + entry + '\n')
                self.assertIn('[build]', str(checker.check_cargo_configuration_sources(self.root)))

    def test_loader_and_compiler_environment_injection_denied(self):
        for key, value in (('LD_PRELOAD', '/tmp/evil.so'), ('PATH', '/tmp/malware'),
                           ('RUSTUP_TOOLCHAIN', 'nightly'), ('CC', 'malicious-cc')):
            with self.subTest(key=key):
                self.add(f'[env]\n{key} = "{value}"\n')
                self.assertIn(key, str(checker.check_cargo_configuration_sources(self.root)))

    def test_unknown_cargo_execution_and_transport_tables_denied(self):
        configs = (
            '[alias]\ncheck = "!./unreviewed-wrapper"\n',
            '[credential-alias.custom]\nargs = ["/tmp/provider"]\n',
            '[credential]\nprovider = "cargo:token-from-stdout /tmp/provider"\n',
            '[http]\nproxy = "http://proxy.example.invalid"\n',
            '[net]\ngit-fetch-with-cli = true\n',
            '[unstable]\nunstable-options = true\n',
        )
        for config in configs:
            with self.subTest(config=config):
                self.add(config)
                self.assertIn('unreviewed Cargo configuration',
                              str(checker.check_cargo_configuration_sources(self.root)))

    def test_unreviewed_target_fields_denied(self):
        for config in ('[target.x86_64-unknown-linux-gnu]\nar = "/tmp/rogue"\n',
                       '[target.aarch64-pc-windows-msvc]\nunknown = "not-reviewed"\n'):
            with self.subTest(config=config):
                self.add(config)
                self.assertIn('unreviewed target', str(checker.check_cargo_configuration_sources(self.root)))

    def test_source_replacement_rejected(self):
        self.add('''[source.crates-io]
replace-with = "shadow"
[source.shadow]
directory = "/unsafe"
''')
        self.assertIn("[source]", str(checker.check_cargo_configuration_sources(self.root)))

    def test_registry_default_rejected(self):
        self.add('''[registry]
default = "malicious"
''')
        self.assertIn("[registry]", str(checker.check_cargo_configuration_sources(self.root)))

    def test_other_registries_rejected(self):
        self.add('''[registries.shadow]
index = "https://example.invalid/index"
''')
        self.assertIn("[registries]", str(checker.check_cargo_configuration_sources(self.root)))

    def test_root_and_member_configs_rejected(self):
        self.add('[source.crates-io]\nreplace-with = "shadow"\n', sub="")
        self.add('[source.crates-io]\nreplace-with = "shadow"\n',
                 sub="codex-rs/hepta-types", basename="config")
        self.assertEqual(len(checker.check_cargo_configuration_sources(self.root)), 2)

    def test_redirected_cargo_home_rejected(self):
        self.add('''[env]
CARGO_HOME = "/tmp/fake-registry"
''')
        self.assertIn("CARGO_HOME", str(checker.check_cargo_configuration_sources(self.root)))

    def test_tool_wrapper_rejected(self):
        self.add('''[build]
rustc-wrapper = "./tool"
''')
        self.assertIn("rustc-wrapper", str(checker.check_cargo_configuration_sources(self.root)))

    def test_target_runner_rejected(self):
        self.add('''[target.x86_64-unknown-linux-gnu]
runner = "/tmp/shadow"
''')
        self.assertIn("runner", str(checker.check_cargo_configuration_sources(self.root)))

    def test_target_linker_rejected(self):
        self.add('''[target.aarch64-unknown-linux-gnu]
linker = "/tmp/shadow"
''')
        self.assertIn("linker", str(checker.check_cargo_configuration_sources(self.root)))

    def test_invalid_toml_refused(self):
        self.add("[source\n")
        self.assertIn("unreadable Cargo configuration",
                      str(checker.check_cargo_configuration_sources(self.root)))

    def test_symlink_file_refused(self):
        outside = self.root / "outside"
        outside.write_text('''[source.crates-io]
replace-with = "shadow"
''')
        folder = self.root / "codex-rs" / ".cargo"
        folder.mkdir(parents=True)
        (folder / "config.toml").symlink_to(outside)
        self.assertIn("symbolic link",
                      str(checker.check_cargo_configuration_sources(self.root)))

    def test_symlink_dir_refused(self):
        outside = self.root / "outside"
        outside.mkdir()
        inside = self.root / "codex-rs" / "hepta-types"
        inside.mkdir(parents=True)
        (inside / ".cargo").symlink_to(outside, target_is_directory=True)
        self.assertIn("symbolic link",
                      str(checker.check_cargo_configuration_sources(self.root)))

    def test_malformed_target_refused(self):
        self.add('[target]\nx = "non-table"\n')
        self.assertIn("malformed target",
                      str(checker.check_cargo_configuration_sources(self.root)))

    def test_source_config_path_changes_trigger_exact_head_gate(self):
        workflow = (
            Path(__file__).resolve().parents[2] / ".github" /
            "workflows" / "hepta-cell-codex-boundary.yml"
        ).read_text(encoding="utf-8")
        for trigger in ('      - ".cargo/**"', '      - "codex-rs/.cargo/**"',
                        '      - "codex-rs/hepta-*/.cargo/**"'):
            self.assertIn(trigger, workflow)

    def test_approved_existing_windows_msvc_rustflags(self):
        self.add('''[target.'cfg(all(windows, target_env = "msvc"))']
rustflags = ["-C", "link-arg=/STACK:8388608", "-C", "target-feature=+crt-static"]
''')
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
        for field in ('rustflags = ["--cfg", "bypass_security"]',
                      'rustdocflags = ["--cfg", "bypass_security"]',
                      'target = "unexpected-triple"',
                      'target-dir = "/tmp/unreviewed"'):
            with self.subTest(field=field):
                self.add('[build]\n' + field + '\n')
                self.assertTrue(checker.check_cargo_configuration_sources(self.root))

    def test_target_rustflags_are_closed_world(self):
        for target, flags, sub in (
            ('x86_64-unknown-linux-gnu', '["-C", "link-arg=-Wl,-rpath,/tmp/untrusted"]', 'codex-rs'),
            ('aarch64-pc-windows-msvc', '["-C", "link-arg=/arm64hazardfree"]', 'codex-rs'),
            ('aarch64-pc-windows-msvc', '["-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree"]', 'codex-rs/hepta-types'),
        ):
            with self.subTest(target=target, sub=sub):
                path = self.add(f'[target.{target}]\nrustflags = {flags}\n', sub=sub)
                self.assertIn('rustflags', str(checker.check_cargo_configuration_sources(self.root)))
                path.unlink()

    def test_target_rustdocflags_denied(self):
        self.add('[target.x86_64-unknown-linux-gnu]\nrustdocflags = ["--cfg", "unreviewed"]\n')
        self.assertIn('rustdocflags', str(checker.check_cargo_configuration_sources(self.root)))

    def test_workspace_gate_rejects_unreviewed_environment(self):
        workspace = self.root / "codex-rs"
        workspace.mkdir()
        (workspace / "Cargo.toml").write_text(
            "[workspace]\n[workspace.dependencies]\n", encoding="utf-8"
        )
        for name in checker.CELL_CRATES:
            directory = workspace / name
            directory.mkdir()
            (directory / "Cargo.toml").write_text(
                f'[package]\nname = "codex-{name}"\n', encoding="utf-8"
            )
        self.assertEqual(checker.check_workspace(self.root), [])
        self.add('[env]\nCC = "/tmp/unreviewed-compiler"\n')
        errors = checker.check_workspace(self.root)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("unreviewed build environment 'CC'", errors[0])


    def test_reviewed_root_sqlite_fsync_profile_is_accepted(self):
        self.add(
            '[env]\n'
            'LIBSQLITE3_FLAGS = { value = "-DHAVE_FDATASYNC=__linux__", force = false }\n',
            sub="",
        )
        self.assertEqual(checker.check_cargo_configuration_sources(self.root), [])

    def test_sqlite_environment_exception_requires_exact_source_and_shape(self):
        reviewed = '{ value = "-DHAVE_FDATASYNC=__linux__", force = false }'
        for declaration, sub, basename in (
            ('{ value = "-DHAVE_FDATASYNC=0", force = false }', "", "config.toml"),
            ('{ value = "-DHAVE_FDATASYNC=__linux__" }', "", "config.toml"),
            ('{ value = "-DHAVE_FDATASYNC=__linux__", force = true }', "", "config.toml"),
            ('{ value = "-DHAVE_FDATASYNC=__linux__", force = 0 }', "", "config.toml"),
            ('{ value = "-DHAVE_FDATASYNC=__linux__", force = "false" }', "", "config.toml"),
            ('{ value = "-DHAVE_FDATASYNC=__linux__", force = false, relative = false }', "", "config.toml"),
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
                self.assertIn("unreviewed build environment 'LIBSQLITE3_FLAGS'", errors[0])
                path.unlink()

    def test_reviewed_root_sqlite_profile_does_not_admit_other_environment(self):
        for key in ("CC", "PATH", "RUSTFLAGS"):
            with self.subTest(key=key):
                self.add(
                    '[env]\n'
                    'LIBSQLITE3_FLAGS = { value = "-DHAVE_FDATASYNC=__linux__", force = false }\n'
                    f'{key} = "unreviewed"\n',
                    sub="",
                )
                errors = checker.check_cargo_configuration_sources(self.root)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"unreviewed build environment {key!r}", errors[0])




class Original4719BoundaryTests(unittest.TestCase):
    def test_pure_contract_rejects_renamed_target_dependency_and_codex_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "codex-rs/hepta-types/src").mkdir(parents=True)
            (root / "codex-rs/hepta-codex-adapter/src").mkdir(parents=True)
            (root / "codex-rs/Cargo.toml").write_text(
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n', encoding="utf-8"
            )
            manifest = root / "codex-rs/hepta-types/Cargo.toml"
            manifest.write_text(
                '[package]\nname = "codex-hepta-types"\n'
                '[dependencies]\nsha2 = { workspace = true }\n'
                '[target."cfg(unix)".build-dependencies]\n'
                'innocent = { package = "codex-core", version = "1" }\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
                'use codex_core::Codex;\npub trait NativeExecutionAdapter {}\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs").write_text(
                "".join(f"pub use codex_hepta_types::{name};\n" for name in checker.PURE_NATIVE_EXPORTS), encoding="utf-8"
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
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\n', encoding="utf-8"
            )
            (root / "codex-rs/hepta-types/Cargo.toml").write_text(
                '[package]\nname = "codex-hepta-types"\n'
                '[dependencies]\nsha2 = { workspace = true }\n',
                encoding="utf-8",
            )
            (root / "codex-rs/hepta-types/src/execution_contract.rs").write_text(
                'pub trait NativeExecutionAdapter {}\n', encoding="utf-8"
            )
            (root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs").write_text(
                "".join(f"pub use codex_hepta_types::{name};\n" for name in checker.PURE_NATIVE_EXPORTS) + 'pub struct RuntimeReceiptV1 {}\n',
                encoding="utf-8",
            )
            errors = checker.check_pure_cell_contract(root)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("duplicate execution contract", errors[0])



class Original55cBoundaryTests(unittest.TestCase):
    def test_identity_mismatch_fails_even_with_allowed_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "codex-rs").mkdir()
            (root / "codex-rs" / "Cargo.toml").write_text(
                "[workspace]\n[workspace.dependencies]\nsha2 = \"0.10\"\n", encoding="utf-8"
            )
            for name in checker.CELL_CRATES:
                target = root / "codex-rs" / name
                target.mkdir(parents=True)
                (target / "Cargo.toml").write_text(
                    (
                        f'[package]\nname = "codex-{name}"\n'
                        + ('[dependencies]\nsha2 = { workspace = true }\n' if name == "hepta-types" else "")
                    ),
                    encoding="utf-8",
                )
            self.assertEqual(checker.check_workspace(root), [])
            (root / "codex-rs" / checker.CELL_CRATES[0] / "Cargo.toml").write_text(
                '[package]\nname = "codex-core"\n', encoding="utf-8"
            )
            self.assertEqual(len(checker.check_workspace(root)), 1)



class OrdinaryBoundaryIntegrationTests(unittest.TestCase):
    def test_current_development_profile_preserves_only_reviewed_exception(self):
        original = {"dependencies": {"sha2": {"workspace": True}}}
        for declaration in ("1", {"workspace": True}):
            for target in (False, True):
                with self.subTest(declaration=declaration, target=target):
                    import copy
                    value = copy.deepcopy(original)
                    table = {"pretty_assertions": declaration}
                    if target:
                        value["target"] = {"cfg(unix)": {"dev-dependencies": table}}
                    else:
                        value["dev-dependencies"] = table
                    before = copy.deepcopy(value)
                    self.assertTrue(checker.check_foundation_manifest(value))
                    self.assertEqual(
                        checker.check_foundation_manifest_current_profile(
                            value, {"pretty_assertions": "1"}
                        ), []
                    )
                    self.assertEqual(value, before)

    def test_current_development_profile_rejects_renames_and_effect_tables(self):
        allowed = {"dependencies": {"sha2": {"workspace": True}}}
        for member, workspace in (
            ({"workspace": True}, {}),
            ({"workspace": True}, {"pretty_assertions": {"package": "codex-core"}}),
            ({"package": "codex-core", "version": "1"}, {"pretty_assertions": "1"}),
        ):
            value = dict(allowed, **{"dev-dependencies": {"pretty_assertions": member}})
            self.assertTrue(checker.check_foundation_manifest_current_profile(value, workspace))
        for section in ("dependencies", "build-dependencies"):
            value = dict(allowed)
            value[section] = dict(value.get(section, {}), pretty_assertions="1")
            self.assertTrue(
                checker.check_foundation_manifest_current_profile(
                    value, {"pretty_assertions": "1"}
                )
            )
        for section in ("dependencies", "build-dependencies"):
            value = dict(allowed, target={"cfg(unix)": {section: {"pretty_assertions": "1"}}})
            self.assertTrue(checker.check_foundation_manifest_current_profile(value, {"pretty_assertions": "1"}))

    def test_original_cli_reaches_abi_and_every_build_guard(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "codex-rs").mkdir()
            (root / "codex-rs/Cargo.toml").write_text(
                '[workspace]\n[workspace.dependencies]\nsha2 = "0.10"\npretty_assertions = "1"\n',
                encoding="utf-8",
            )
            for name in checker.CELL_CRATES:
                folder = root / "codex-rs" / name
                folder.mkdir()
                dependency = (
                    '[dependencies]\nsha2 = { workspace = true }\n'
                    '[dev-dependencies]\npretty_assertions = { workspace = true }\n'
                    if name == "hepta-types" else ""
                )
                (folder / "Cargo.toml").write_text(
                    f'[package]\nname = "codex-{name}"\n' + dependency,
                    encoding="utf-8",
                )
            pure = root / "codex-rs/hepta-types/src/execution_contract.rs"
            pure.parent.mkdir()
            pure.write_text("pub trait NativeExecutionAdapter {}\n", encoding="utf-8")
            facade = root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs"
            facade.parent.mkdir(parents=True)
            canonical = "".join(f"pub use codex_hepta_types::{name};\n" for name in checker.PURE_NATIVE_EXPORTS)
            facade.write_text(canonical, encoding="utf-8")
            def cli():
                output, errors = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                    result = checker.main(["--root", str(root)])
                return result, errors.getvalue()
            self.assertEqual(cli(), (0, ""))
            facade.write_text(canonical.replace("pub use codex_hepta_types::EXECUTION_CONTRACT_VERSION_V1;\n", ""), encoding="utf-8")
            result, error = cli()
            self.assertEqual(result, 1)
            self.assertIn("missing direct pure ABI re-export EXECUTION_CONTRACT_VERSION_V1", error)
            facade.write_text(canonical, encoding="utf-8")
            self.assertEqual(len(checker.CELL_CRATES), 7)
            for name in checker.CELL_CRATES:
                with self.subTest(crate=name):
                    build = root / "codex-rs" / name / "build.rs"
                    build.write_text("fn main() {}\n", encoding="utf-8")
                    result, error = cli()
                    self.assertEqual(result, 1)
                    self.assertIn(f"{name}: implicit build.rs is forbidden", error)
                    build.unlink()


if __name__ == "__main__":
    unittest.main()
