"""Check opt-in host dependency identities by evaluating the actual Bazel macros.

These recording tests exercise graph construction and the declared Cargo/BUILD
contracts. Native compilation and Bazel analysis remain separate gates.
"""

import ast
import copy
from pathlib import Path
from types import SimpleNamespace
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[2]


class Label(str):
    def __new__(cls, value):
        if ":" not in value:
            value += ":" + value.rsplit("/", 1)[-1]
        return super().__new__(cls, value)

    @property
    def name(self):
        return self.rsplit(":", 1)[-1]


def linux_select(branches):
    return branches.get("@platforms//os:linux", branches["//conditions:default"])


def starlark_type(value):
    for python_type, name in (
        (str, "string"),
        (bool, "bool"),
        (int, "int"),
        (list, "list"),
        (dict, "dict"),
    ):
        if isinstance(value, python_type):
            return name
    raise TypeError(f"unsupported graph fixture value: {value!r}")


class GraphRecorder:
    def __init__(self, package="probe", *, manifest=None, build_script=False):
        self.package = "codex-rs/" + package
        self.directory = ROOT / self.package if manifest is not None else None
        self.build_script = build_script
        self.targets = {}
        if manifest is None:
            self.data = {
                "binaries": {
                    "ordinary": "src/main.rs",
                    "host-tool": "src/bin/host-tool.rs",
                },
                "deps": ["//deps:normal", "@crates//:external"],
                "dev_deps": ["//deps:normal", "//deps:test-support"],
                "build_deps": ["//deps:build"],
                "aliases": {
                    "//deps:normal": "normal",
                    "//deps:test-support": "test_support",
                    "//deps:build": "build",
                    "@crates//:external": "external",
                },
            }
        else:
            self.data = self.manifest_data(manifest)
        self.scope = {
            "native": self,
            "DEP_DATA": {self.package: self.data},
            "RESOLVED_PLATFORMS": [],
            "all_crate_deps": self.dependencies,
            "WINDOWS_RUSTC_LINK_FLAGS": [],
            "WINDOWS_GNULLVM_INCOMPATIBLE": [],
            "WINDOWS_GNULLVM_ONLY": [],
            "Label": Label,
            "select": linux_select,
            "type": starlark_type,
            "load": lambda *args: None,
            "glob": self.glob,
            "package_name": self.package_name,
            "fail": self.fail,
        }
        for kind in (
            "rust_library",
            "rust_binary",
            "rust_test",
            "rust_proc_macro",
            "workspace_root_test",
            "cargo_build_script",
            "alias",
        ):
            self.scope[kind] = self.rule(kind)
        for path, names in (
            (
                "bazel/rules/crate_aliases.bzl",
                {"_selected_aliases", "crate_aliases"},
            ),
            (
                "bazel/rules/testing/rust_test_dependencies.bzl",
                {"rust_test_dependencies"},
            ),
            (
                "defs.bzl",
                {
                    "codex_rust_crate",
                    "_test_shard_count",
                    "_integration_test_target_name",
                },
            ),
        ):
            module = ast.parse((ROOT / path).read_text(encoding="utf-8"))
            module.body = [
                node
                for node in module.body
                if isinstance(node, ast.FunctionDef) and node.name in names
            ]
            exec(compile(module, str(ROOT / path), "exec"), self.scope)

    def manifest_data(self, manifest):
        workspace = tomllib.loads(
            (ROOT / "codex-rs/Cargo.toml").read_text(encoding="utf-8")
        )["workspace"]["dependencies"]
        data = {
            "binaries": {
                entry["name"]: entry["path"] for entry in manifest.get("bin", [])
            },
            "aliases": {},
        }
        for source, destination in (
            ("dependencies", "deps"),
            ("dev-dependencies", "dev_deps"),
            ("build-dependencies", "build_deps"),
        ):
            dependencies = []
            for name, spec in manifest.get(source, {}).items():
                spec = spec if isinstance(spec, dict) else {}
                if source == "dependencies" and spec.get("optional"):
                    continue
                resolved = workspace[name] if spec.get("workspace") else spec
                if isinstance(resolved, dict) and "path" in resolved:
                    base = (
                        ROOT / "codex-rs" if spec.get("workspace") else self.directory
                    )
                    label = (
                        "//"
                        + (base / resolved["path"])
                        .resolve()
                        .relative_to(ROOT)
                        .as_posix()
                    )
                else:
                    label = "@crates//:" + name
                dependencies.append(label)
                data["aliases"][label] = name.replace("-", "_")
            data[destination] = list(dict.fromkeys(dependencies))
        return data

    def dependencies(self, **kwargs):
        kinds = [
            kind
            for flag, kind in (
                ("normal", "deps"),
                ("normal_dev", "dev_deps"),
                ("build", "build_deps"),
            )
            if kwargs.get(flag)
        ]
        if not kinds:
            kinds = ["deps"]
        return list(
            dict.fromkeys(
                dependency
                for kind in kinds
                for dependency in self.data.get(kind, [])
                if not kwargs.get("cargo_only") or dependency.startswith("@crates//:")
            )
        )

    def rule(self, kind):
        def record(**attributes):
            name = attributes["name"]
            if name in self.targets:
                raise AssertionError(f"duplicate target: {name}")
            self.targets[name] = (kind, copy.deepcopy(attributes))

        return record

    def filegroup(self, **attributes):
        self.rule("filegroup")(**attributes)

    def package_name(self):
        return self.package

    def package_relative_label(self, value):
        return Label("//" + self.package + value if value.startswith(":") else value)

    def glob(self, patterns, *, exclude=(), allow_empty=False):
        del allow_empty
        if self.directory is not None:
            excluded = {
                path for pattern in exclude for path in self.directory.glob(pattern)
            }
            return sorted(
                {
                    path.relative_to(self.directory).as_posix()
                    for pattern in patterns
                    for path in self.directory.glob(pattern)
                    if path.is_file() and path not in excluded
                }
            )
        files = []
        for pattern in patterns:
            if pattern == "src/**/*.rs":
                files += ["src/lib.rs", *self.data["binaries"].values()]
            elif pattern == "build.rs" and self.build_script:
                files.append("build.rs")
            elif pattern in {"tests/*.rs", "tests/**"}:
                files.append("tests/lifecycle.rs")
        return [path for path in files if path not in exclude]

    @staticmethod
    def fail(message):
        raise ValueError(message)

    def generate(self, **kwargs):
        self.scope["codex_rust_crate"](name="probe", crate_name="probe", **kwargs)
        return {name: value for name, (_, value) in self.targets.items()}

    @classmethod
    def actual(cls, package):
        directory = ROOT / "codex-rs" / package
        manifest = tomllib.loads((directory / "Cargo.toml").read_text(encoding="utf-8"))
        recorder = cls(package, manifest=manifest)
        path = directory / "BUILD.bazel"
        exec(
            compile(path.read_text(encoding="utf-8"), str(path), "exec"), recorder.scope
        )
        return {
            name: attributes for name, (_, attributes) in recorder.targets.items()
        }, manifest


class EvalHostFeatureGraphTests(unittest.TestCase):
    def fixture(self, **extra):
        return GraphRecorder(build_script=True).generate(
            opt_in_binary_features={"host": ["host-tool"]},
            opt_in_feature_deps={"host": ["@crates//:host-extra"]},
            unit_test_dependency_replacements={"//deps:normal": "//deps:qualification"},
            unit_test_features=["qualification"],
            compile_data=["schema.json"],
            lib_data_extra=["runtime.json"],
            deps_extra=["//deps:extra"],
            rustc_env_files=["env.txt"],
            **extra,
        )

    def test_empty_replacements_preserve_every_existing_target(self):
        baseline = self.fixture()
        self.assertEqual(
            baseline,
            self.fixture(opt_in_feature_dependency_replacements={}),
        )
        self.assertEqual(
            baseline,
            self.fixture(opt_in_feature_dependency_replacements={"host": {}}),
        )

    def test_host_library_binary_and_harness_share_deps_and_aliases(self):
        baseline = self.fixture()
        targets = self.fixture(
            opt_in_feature_dependency_replacements={
                "host": {"//deps:normal": "//deps:host"}
            }
        )
        changed = {name for name in baseline if targets[name] != baseline[name]}
        self.assertEqual(
            changed,
            {"probe-host-lib", "host-tool", "host-tool-bin-unit-tests-bin"},
        )
        for name in changed:
            with self.subTest(target=name):
                attributes = targets[name]
                self.assertIn("//deps:host", attributes["deps"])
                self.assertNotIn("//deps:normal", attributes["deps"])
                self.assertEqual(attributes["aliases"][Label("//deps:host")], "normal")
                self.assertNotIn(Label("//deps:normal"), attributes["aliases"])
                self.assertIn("@crates//:external", attributes["deps"])
                self.assertEqual(attributes["crate_features"], ["host"])
        self.assertEqual(targets["probe-host-lib"]["compile_data"], ["schema.json"])
        self.assertEqual(targets["probe-host-lib"]["rustc_env_files"], ["env.txt"])
        self.assertIn("probe-build-script", targets["probe-host-lib"]["deps"])
        self.assertIn("probe-build-script", targets["host-tool"]["deps"])
        self.assertIn("probe-host-lib", targets["host-tool"]["deps"])
        self.assertIn("@crates//:host-extra", targets["host-tool"]["deps"])
        self.assertEqual(targets["host-tool"]["tags"], ["manual"])
        self.assertNotIn(
            "CARGO_BIN_EXE_host-tool", targets["probe-lifecycle-test"]["env"]
        )

    def test_unknown_feature_replacement_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown opt-in feature"):
            self.fixture(
                opt_in_feature_dependency_replacements={
                    "undeclared": {"//deps:normal": "//deps:host"}
                }
            )

    def test_actual_eval_host_closure_uses_one_ledger_instance(self):
        evaluation, manifest = GraphRecorder.actual("hepta-intelligence-eval")
        roles, _ = GraphRecorder.actual("hepta-cell-roles")
        bellman, _ = GraphRecorder.actual("hepta-bellman-operator")
        ledger, ledger_manifest = GraphRecorder.actual("hepta-learning-ledger")
        self.assertEqual(manifest["features"]["default"], [])
        self.assertEqual(ledger_manifest["features"]["default"], [])
        self.assertIn(
            "codex-hepta-learning-ledger/review-host",
            manifest["features"]["fixed-calibration-host"],
        )
        ledger_base = "//codex-rs/hepta-learning-ledger"
        roles_base = "//codex-rs/hepta-cell-roles"
        bellman_base = "//codex-rs/hepta-bellman-operator"
        cases = (
            (
                "",
                ledger_base + ":hepta-learning-ledger-review-host",
                "hepta-intelligence-eval-fixed-calibration-host-lib",
            ),
            (
                "-qualification",
                ledger_base + ":hepta-learning-ledger-review-host-qualification-lib",
                "hepta-intelligence-eval-fixed-calibration-host-test-lib",
            ),
        )
        for suffix, ledger_label, eval_name in cases:
            with self.subTest(qualification=bool(suffix)):
                roles_name = "hepta-cell-roles-eval-host" + suffix + "-lib"
                bellman_name = "hepta-bellman-operator-eval-host" + suffix + "-lib"
                roles_label = roles_base + ":" + roles_name
                bellman_label = bellman_base + ":" + bellman_name
                eval_target = evaluation[eval_name]
                for old, selected, alias in (
                    (ledger_base, ledger_label, "codex_hepta_learning_ledger"),
                    (roles_base, roles_label, "codex_hepta_cell_roles"),
                ):
                    self.assertIn(selected, eval_target["deps"])
                    self.assertNotIn(old, eval_target["deps"])
                    self.assertEqual(eval_target["aliases"][Label(selected)], alias)
                    self.assertNotIn(Label(old), eval_target["aliases"])
                for target, old, selected, alias in (
                    (
                        roles[roles_name],
                        bellman_base,
                        bellman_label,
                        "codex_hepta_bellman_operator",
                    ),
                    (
                        bellman[bellman_name],
                        ledger_base,
                        ledger_label,
                        "codex_hepta_learning_ledger",
                    ),
                ):
                    self.assertIn(selected, target["deps"])
                    self.assertNotIn(old, target["deps"])
                    self.assertEqual(target["aliases"][Label(selected)], alias)
                    self.assertNotIn(Label(old), target["aliases"])
                    self.assertEqual(target.get("crate_features", []), [])
                    self.assertEqual(target.get("testonly", False), bool(suffix))
                    self.assertEqual(target["tags"], ["manual"])
                    self.assertEqual(
                        target["target_compatible_with"], ["@platforms//os:linux"]
                    )
        production = ledger_base + ":hepta-learning-ledger-review-host"
        roles_production = roles_base + ":hepta-cell-roles-eval-host-lib"
        for binary in (
            "hepta-fixed-calibration-profile",
            "hepta-fixed-product-evaluation",
        ):
            for name in (binary, binary + "-bin-unit-tests-bin"):
                target = evaluation[name]
                self.assertIn(production, target["deps"])
                self.assertIn(roles_production, target["deps"])
                self.assertNotIn(ledger_base, target["deps"])
                self.assertNotIn(roles_base, target["deps"])
                self.assertEqual(
                    target["aliases"][Label(production)],
                    "codex_hepta_learning_ledger",
                )
        qualification = (
            ledger_base + ":hepta-learning-ledger-review-host-qualification-lib"
        )
        harness = evaluation[
            "hepta-intelligence-eval-fixed-calibration-host-unit-tests"
        ]
        self.assertIn(qualification, harness["deps"])
        self.assertEqual(
            harness["aliases"][Label(qualification)],
            "codex_hepta_learning_ledger",
        )
        self.assertEqual(
            ledger["hepta-learning-ledger-review-host-lib"]["crate_features"],
            ["review-host"],
        )
        self.assertEqual(
            ledger["hepta-learning-ledger-review-host-qualification-lib"][
                "crate_features"
            ],
            [
                "qualification-legacy-write",
                "qualification-state-observation",
                "review-host",
            ],
        )

    def test_actual_default_and_qualification_instances_keep_their_contract(self):
        evaluation, _ = GraphRecorder.actual("hepta-intelligence-eval")
        roles, _ = GraphRecorder.actual("hepta-cell-roles")
        bellman, _ = GraphRecorder.actual("hepta-bellman-operator")
        ledger, _ = GraphRecorder.actual("hepta-learning-ledger")
        ledger_base = "//codex-rs/hepta-learning-ledger"
        for name, targets in (
            ("hepta-intelligence-eval", evaluation),
            ("hepta-cell-roles", roles),
            ("hepta-bellman-operator", bellman),
            ("hepta-learning-ledger", ledger),
        ):
            self.assertEqual(targets[name]["crate_features"], [])
            self.assertFalse(targets[name].get("testonly", False))
        self.assertIn(ledger_base, evaluation["hepta-intelligence-eval"]["deps"])
        self.assertIn(
            "//codex-rs/hepta-cell-roles",
            evaluation["hepta-intelligence-eval"]["deps"],
        )
        self.assertIn(
            "//codex-rs/hepta-bellman-operator", roles["hepta-cell-roles"]["deps"]
        )
        self.assertIn(ledger_base, bellman["hepta-bellman-operator"]["deps"])
        standard = evaluation["hepta-intelligence-eval-test-lib"]
        self.assertEqual(standard["crate_features"], ["qualification-file-observation"])
        self.assertIn(
            ledger_base + ":hepta-learning-ledger-qualification-lib", standard["deps"]
        )
        self.assertIn("//codex-rs/hepta-cell-roles", standard["deps"])
        self.assertEqual(
            ledger["hepta-learning-ledger-qualification-lib"]["crate_features"],
            ["qualification-legacy-write", "qualification-state-observation"],
        )

    def test_declared_features_and_library_root_reach_each_generated_variant(self):
        targets = self.fixture(crate_features=["declared"], crate_root="src/owned.rs")
        for name in ("probe", "probe-test-lib", "probe-host-lib"):
            self.assertEqual(targets[name]["crate_root"], "src/owned.rs")
        for name in ("ordinary", "ordinary-bin-unit-tests-bin"):
            self.assertEqual(targets[name]["crate_features"], ["declared"])
        for name in ("probe-host-lib", "host-tool", "host-tool-bin-unit-tests-bin"):
            self.assertEqual(targets[name]["crate_features"], ["declared", "host"])
        self.assertEqual(
            targets["probe-test-lib"]["crate_features"], ["declared", "qualification"]
        )

    def test_extra_sources_reach_only_the_declared_test_compilations(self):
        kwargs = {
            "unit_test_extra_srcs": ["src/qualification_support.rs"],
            "integration_test_extra_srcs": {
                "tests/lifecycle.rs": ["support/lifecycle.rs"]
            },
        }
        direct = self.fixture(**kwargs)
        wrapped = self.fixture(integration_test_use_workspace_launcher=True, **kwargs)
        self.assertIn("src/qualification_support.rs", direct["probe-test-lib"]["srcs"])
        self.assertNotIn("src/qualification_support.rs", direct["probe"]["srcs"])
        self.assertNotIn(
            "src/qualification_support.rs", direct["probe-host-lib"]["srcs"]
        )
        for targets, name in (
            (direct, "probe-lifecycle-test"),
            (direct, "probe-lifecycle-test-windows-cross-bin"),
            (wrapped, "probe-lifecycle-test-bin"),
            (wrapped, "probe-lifecycle-test-windows-cross-bin"),
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    targets[name]["srcs"],
                    ["tests/lifecycle.rs", "support/lifecycle.rs"],
                )

    def test_unit_retry_override_preserves_the_integration_retry_contract(self):
        targets = self.fixture(
            unit_test_flaky=False,
            test_shard_counts={
                "probe-unit-tests": 2,
                "ordinary-bin-unit-tests": 2,
                "host-tool-bin-unit-tests": 2,
                "probe-lifecycle-test": 2,
            },
        )
        for name in (
            "probe-unit-tests",
            "ordinary-bin-unit-tests",
            "host-tool-bin-unit-tests",
        ):
            self.assertFalse(targets[name]["flaky"])
            self.assertEqual(targets[name]["shard_count"], 2)
        self.assertTrue(targets["probe-lifecycle-test"]["flaky"])
        self.assertTrue(targets["probe-lifecycle-test-windows-cross"]["flaky"])

    def test_integration_replacement_precedence_and_own_library_conflict(self):
        own = "//codex-rs/probe:probe"
        kwargs = {
            "integration_test_use_unit_test_dependencies": True,
            "integration_test_dependency_replacements_by_test": {
                "lifecycle": {"//deps:normal": "//deps:stem"}
            },
            "integration_test_dependency_replacements": {
                "probe-lifecycle-test": {
                    "//deps:normal": "//deps:target",
                    own: "//deps:own-test",
                }
            },
            "integration_test_library_targets": {
                "probe-lifecycle-test": "//deps:own-test"
            },
        }
        targets = self.fixture(**kwargs)
        for name in ("probe-lifecycle-test", "probe-lifecycle-test-windows-cross-bin"):
            attributes = targets[name]
            self.assertIn("//deps:target", attributes["deps"])
            self.assertNotIn("//deps:stem", attributes["deps"])
            self.assertNotIn("//deps:qualification", attributes["deps"])
            self.assertIn("//deps:own-test", attributes["deps"])
            self.assertNotIn("probe-test-lib", attributes["deps"])
            self.assertEqual(attributes["aliases"][Label("//deps:target")], "normal")
        self.assertIn("//deps:qualification", targets["probe-test-lib"]["deps"])
        self.assertIn("//deps:normal", targets["probe"]["deps"])
        kwargs["integration_test_library_targets"] = {
            "probe-lifecycle-test": "//deps:different-own-test"
        }
        with self.assertRaisesRegex(ValueError, "conflicting integration own-library"):
            self.fixture(**kwargs)

    def test_windows_staging_requires_both_declared_helpers(self):
        module = ast.parse((ROOT / "defs.bzl").read_text(encoding="utf-8"))
        module.body = [
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "_windows_sandbox_bundle_setup"
        ]
        self.assertEqual(len(module.body), 1)
        scope = {}
        exec(compile(module, str(ROOT / "defs.bzl"), "exec"), scope)
        setup = scope["_windows_sandbox_bundle_setup"]
        runner = "CARGO_BIN_EXE_codex-command-runner"
        installer = "CARGO_BIN_EXE_codex-windows-sandbox-setup"
        for helpers in ({}, {"runner": runner}, {"setup": installer}):
            with self.subTest(helpers=helpers):
                self.assertEqual(
                    setup(SimpleNamespace(attr=SimpleNamespace(runfile_env=helpers))),
                    "",
                )
        self.assertEqual(
            setup(
                SimpleNamespace(
                    attr=SimpleNamespace(
                        runfile_env={"runner": runner, "setup": installer}
                    )
                )
            ),
            "call :stage_windows_sandbox_helpers\nif errorlevel 1 exit /b 1",
        )


if __name__ == "__main__":
    unittest.main()
