"""Behavioral regressions for exact-revision Cargo impact selection."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "hepta_ci_dependencies.py"
spec = importlib.util.spec_from_file_location("hepta_ci_dependencies", SCRIPT)
ci = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ci
spec.loader.exec_module(ci)


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.graph = ci.Graph(
            {f"codex-rs/{n}": n for n in ("leaf", "owner", "host", "unrelated")},
            frozenset({("leaf", "owner", False), ("owner", "host", False)}),
        )

    def test_reverse_transitive_closure_not_all_packages(self):
        result = ci.select_packages(
            ["codex-rs/leaf/src/lib.rs"], self.graph, self.graph
        )
        self.assertEqual(
            result,
            {
                "packages": ["host", "leaf", "owner"],
                "full_workspace": False,
                "changed_packages": ["leaf"],
                "reasons": [],
            },
        )

    def test_does_not_run_dependencies_own_unrelated_tests(self):
        result = ci.select_packages(
            ["codex-rs/host/src/lib.rs"], self.graph, self.graph
        )
        self.assertEqual(result["packages"], ["host"])

    def test_dev_edge_selects_direct_consumer_not_its_downstream(self):
        graph = ci.Graph(
            self.graph.owners,
            frozenset({("leaf", "owner", True), ("owner", "host", False)}),
        )
        self.assertEqual(
            ci.select_packages(["codex-rs/leaf/tests/a.rs"], graph, graph)["packages"],
            ["leaf", "owner"],
        )

    def test_normal_edge_dominates_parallel_dev_edge(self):
        graph = ci.Graph(
            self.graph.owners, self.graph.edges | {("leaf", "owner", True)}
        )
        self.assertEqual(
            ci.select_packages(["codex-rs/leaf/src/lib.rs"], graph, graph)["packages"],
            ["host", "leaf", "owner"],
        )

    def test_removed_dependency_edge_is_not_lost(self):
        after = ci.Graph(self.graph.owners, frozenset())
        self.assertEqual(
            ci.select_packages(["codex-rs/leaf/Cargo.toml"], self.graph, after)[
                "packages"
            ],
            ["host", "leaf", "owner"],
        )

    def test_removed_package_is_not_passed_to_cargo(self):
        after = ci.Graph(
            {k: v for k, v in self.graph.owners.items() if v != "leaf"}, frozenset()
        )
        self.assertEqual(
            ci.select_packages(["codex-rs/leaf/src/lib.rs"], self.graph, after)[
                "packages"
            ],
            ["host", "owner"],
        )

    def test_same_directory_package_rename_keeps_old_consumers(self):
        after = ci.Graph(self.graph.owners | {"codex-rs/leaf": "new-leaf"}, frozenset())
        self.assertEqual(
            ci.select_packages(["codex-rs/leaf/Cargo.toml"], self.graph, after)[
                "packages"
            ],
            ["host", "new-leaf", "owner"],
        )

    def test_shared_unknown_and_build_inputs_fall_back(self):
        for path in (
            "codex-rs/Cargo.lock",
            "codex-rs/owner/build.rs",
            "assets/table.bin",
            ".github/workflows/test.yml",
            "scripts/hepta_ci_scope.py",
        ):
            with self.subTest(path=path):
                result = ci.select_packages([path], self.graph, self.graph)
                self.assertTrue(result["full_workspace"])
                self.assertEqual(result["packages"], sorted(self.graph.owners.values()))

    def test_invalid_paths_rejected(self):
        for path in ("", "/tmp/file", "codex-rs/../other", "foo\\bar", "a\0b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                ci.select_packages([path], self.graph, self.graph)

    def test_empty_exact_diff_runs_no_native_tests(self):
        self.assertEqual(ci.select_packages([], self.graph, self.graph)["packages"], [])


class ModulePathTests(unittest.TestCase):
    def test_raw_path_attribute_retains_module_input(self):
        target = "codex-rs/fixture/src/renamed.rs"
        self.assertEqual(
            ci.module_source_inputs(
                "codex-rs/fixture/src/lib.rs",
                '#[r#path = "renamed.rs"]\nmod module;',
                {target},
            ),
            ({target}, False),
        )

    def test_raw_cfg_attr_keeps_conditional_module_input_opaque(self):
        self.assertEqual(
            ci.module_source_inputs(
                "codex-rs/fixture/src/lib.rs",
                '#[r#cfg_attr(unix, r#path = "renamed.rs")]\nmod module;',
                {"codex-rs/fixture/src/renamed.rs"},
            ),
            (set(), True),
        )


class GitGraphTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        # Finish Git maintenance before the fixture removes its repository.
        self.git("config", "maintenance.autoDetach", "false")
        # These tests create many short-lived repositories; Git's opportunistic
        # background maintenance can race TemporaryDirectory.cleanup() after
        # a successful synchronous command and leave files inside .git.
        # Disable only that asynchronous housekeeping in each test fixture,
        # never the test's assertions, cleanup, or exact-revision checks.
        self.git("config", "maintenance.auto", "false")
        self.git("config", "gc.auto", "0")
        self.git("config", "user.name", "CI regression")
        self.git("config", "user.email", "ci@example.invalid")
        self.write(
            "codex-rs/Cargo.toml",
            """[workspace]
members = ["leaf", "owner", "host", "unrelated"]
[workspace.dependencies]
renamed = { package = "leaf", path = "leaf" }
""",
        )
        for name in ("leaf", "owner", "host", "unrelated"):
            self.write(
                f"codex-rs/{name}/Cargo.toml",
                f'[package]\nname = "{name}"\nversion = "0.1.0"\n',
            )
            self.write(f"codex-rs/{name}/src/lib.rs", "pub fn value() -> u32 { 1 }\n")
        self.base = self.commit()

    def git(self, *args):
        return ci.git(self.root, *args).decode().strip()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_git_fixture_disables_unowned_background_maintenance(self):
        self.assertEqual(self.git("config", "--get", "maintenance.auto"), "false")
        self.assertEqual(self.git("config", "--get", "gc.auto"), "0")
        # The command itself is still real Git against a durable history.
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_workspace_alias_optional_target_and_build_dependencies(self):
        with (self.root / "codex-rs/owner/Cargo.toml").open("a") as stream:
            stream.write(
                "[target.'cfg(windows)'.dependencies]\nrenamed = { workspace = true, optional = true }\n"
            )
        with (self.root / "codex-rs/host/Cargo.toml").open("a") as stream:
            stream.write('[build-dependencies]\nowner = { path = "../owner" }\n')
        head = self.commit()
        graph = ci.graph(self.root, head)
        self.assertEqual(
            graph.edges, {("leaf", "owner", False), ("owner", "host", False)}
        )
        self.assertEqual(
            ci.select_packages(["codex-rs/leaf/src/lib.rs"], graph, graph)["packages"],
            ["host", "leaf", "owner"],
        )

    def test_git_diff_is_zero_delimited_and_base_is_exact(self):
        self.write("codex-rs/leaf/src/a\nfile.rs", "// changed\n")
        head = self.commit()
        self.assertEqual(ci.plan(self.root, self.base, head)["packages"], ["leaf"])
        self.assertTrue(ci.plan(self.root, "missing", head)["full_workspace"])
        self.assertTrue(ci.plan(self.root, "f" * 40, head)["full_workspace"])

    def test_glob_members_and_excludes(self):
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers = ["*"]\nexclude = ["unrelated"]\n',
        )
        head = self.commit()
        self.assertEqual(
            set(ci.graph(self.root, head).owners.values()), {"leaf", "owner", "host"}
        )

    def test_cli_rejects_dirty_or_wrong_checkout(self):
        command = [
            sys.executable,
            str(SCRIPT),
            "--root",
            str(self.root),
            "--base",
            self.base,
        ]
        wrong = subprocess.run(command + ["--tested", "f" * 40], capture_output=True)
        self.assertNotEqual(wrong.returncode, 0)
        clean = subprocess.run(command + ["--tested", self.base], capture_output=True)
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual(json.loads(clean.stdout)["packages"], [])
        self.write("codex-rs/leaf/src/lib.rs", "// dirty\n")
        dirty = subprocess.run(command + ["--tested", self.base], capture_output=True)
        self.assertNotEqual(dirty.returncode, 0)

    def test_malformed_head_does_not_silently_skip(self):
        self.write("codex-rs/Cargo.toml", "this is not toml")
        head = self.commit()
        with self.assertRaises(tomllib.TOMLDecodeError):
            ci.plan(self.root, self.base, head)

    def test_workflow_output_distinguishes_scoped_and_full_plans(self):
        self.write("codex-rs/leaf/src/lib.rs", "// changed\n")
        head = self.commit()
        for full in (False, True):
            with self.subTest(full=full), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "github-output"
                subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        "--root",
                        str(self.root),
                        "--base",
                        self.base,
                        "--tested",
                        head,
                        "--github-output",
                        str(output),
                        *(["--full"] if full else []),
                    ],
                    check=True,
                    stdout=subprocess.PIPE,
                    text=True,
                )
                self.assertEqual(
                    output.read_text(),
                    f"has_packages=true\nfull_workspace={str(full).lower()}\n",
                )


class DocumentInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        # Finish Git maintenance before the fixture removes its repository.
        self.git("config", "maintenance.autoDetach", "false")
        # These tests create many short-lived repositories; Git's opportunistic
        # background maintenance can race TemporaryDirectory.cleanup() after
        # a successful synchronous command and leave files inside .git.
        # Disable only that asynchronous housekeeping in each test fixture,
        # never the test's assertions, cleanup, or exact-revision checks.
        self.git("config", "maintenance.auto", "false")
        self.git("config", "gc.auto", "0")
        self.git("config", "user.name", "Regression")
        self.git("config", "user.email", "regression@example.invalid")
        self.write(
            "codex-rs/Cargo.toml", '[workspace]\nmembers=["leaf","host","other"]\n'
        )
        for name in ("leaf", "host", "other"):
            self.write(
                f"codex-rs/{name}/Cargo.toml",
                f'[package]\nname="{name}"\nversion="0.1.0"\n',
            )
            self.write(f"codex-rs/{name}/src/lib.rs", "pub fn value() -> u32 { 1 }\n")
        self.write(
            "codex-rs/host/Cargo.toml",
            '[package]\nname="host"\nversion="0.1.0"\n[dependencies]\nleaf={path="../leaf"}\n',
        )
        self.doc = "docs/modules/example/TECHNICAL.md"
        self.write(self.doc, "# Module\n")
        self.base = self.commit()

    def git(self, *args):
        return ci.git(self.root, *args).decode().strip()

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_code_and_module_guide_stay_scoped(self):
        self.write("codex-rs/leaf/src/lib.rs", "pub fn value() -> u32 { 2 }\n")
        self.write(self.doc, "# Updated explanation\n")
        result = ci.plan(self.root, self.base, self.commit())
        self.assertFalse(result["full_workspace"])
        self.assertEqual(result["packages"], ["host", "leaf"])

    def test_pure_documentation_requires_no_cargo(self):
        self.write(self.doc, "# Only explanation changed\n")
        result = ci.plan(self.root, self.base, self.commit())
        self.assertFalse(result["full_workspace"])
        self.assertEqual(result["packages"], [])

    def test_embedded_markdown_still_selects_its_consumer(self):
        self.write(
            "codex-rs/leaf/src/lib.rs",
            'const DOC: &str = include_str!("../../../' + self.doc + '");\n',
        )
        base = self.commit()
        self.write(self.doc, "# Compiled input changed\n")
        result = ci.plan(self.root, base, self.commit())
        self.assertFalse(result["full_workspace"])
        self.assertEqual(result["packages"], ["host", "leaf"])

    def test_removed_include_edge_keeps_former_consumer(self):
        self.write(
            "codex-rs/leaf/src/lib.rs",
            'const DOC: &str = include_str!("../../../' + self.doc + '");\n',
        )
        base = self.commit()
        self.write("codex-rs/leaf/src/lib.rs", "// include removed\n")
        self.write(self.doc, "# Updated\n")
        self.assertEqual(
            ci.plan(self.root, base, self.commit())["packages"], ["host", "leaf"]
        )

    def test_rust_includes_follow_external_rust_sources(self):
        self.write(
            "codex-rs/leaf/src/lib.rs", 'include!("../../../shared/helper.rs");\n'
        )
        self.write(
            "shared/helper.rs",
            'const DOC: &str = include_str!("../' + self.doc + '");\n',
        )
        base = self.commit()
        self.write(self.doc, "# Transitive input\n")
        self.assertEqual(
            ci.plan(self.root, base, self.commit())["packages"], ["host", "leaf"]
        )

    def test_raw_multiline_include_and_filename_newline(self):
        self.write(
            "codex-rs/leaf/src/a\nfile.rs",
            'const DOC: &str = include_str! (\nr##"../../../' + self.doc + '"##\n);\n',
        )
        base = self.commit()
        self.write(self.doc, "# Raw-string input\n")
        self.assertEqual(
            ci.plan(self.root, base, self.commit())["packages"], ["host", "leaf"]
        )

    def test_computed_include_is_conservative_per_consumer(self):
        self.write(
            "codex-rs/leaf/src/lib.rs",
            'const DOC: &str = include_str!(concat!(env!("ROOT"), "/guide.md"));\n',
        )
        base = self.commit()
        self.write(self.doc, "# Potential computed input\n")
        self.assertEqual(
            ci.plan(self.root, base, self.commit())["packages"], ["host", "leaf"]
        )

    def test_unrelated_workspace_does_not_force_all_packages(self):
        self.write(
            "apps/independent/src/lib.rs",
            'const X: &str = include_str!(concat!(env!("ROOT"), "/x"));\n',
        )
        base = self.commit()
        self.write(self.doc, "# Plain prose\n")
        self.assertEqual(ci.plan(self.root, base, self.commit())["packages"], [])

    def test_canonical_json_is_not_classified_as_prose(self):
        self.write("docs/modules/MODULES.json", '{"modules":[]}\n')
        self.assertTrue(ci.plan(self.root, self.base, self.commit())["full_workspace"])

    def test_embedded_catalog_has_real_dependency(self):
        path = "docs/modules/MODULES.json"
        self.write(path, "{}\n")
        self.write(
            "codex-rs/leaf/src/lib.rs",
            'const C: &str = include_str!("../../../' + path + '");\n',
        )
        base = self.commit()
        self.write(path, '{"modules":[]}\n')
        result = ci.plan(self.root, base, self.commit())
        self.assertFalse(result["full_workspace"])
        self.assertEqual(result["packages"], ["host", "leaf"])

    def test_unknown_input_plus_prose_still_falls_back(self):
        self.write("assets/unknown.dat", "input")
        self.write(self.doc, "# Updated\n")
        self.assertTrue(ci.plan(self.root, self.base, self.commit())["full_workspace"])

    def test_missing_base_does_not_become_document_only_success(self):
        self.write(self.doc, "# Updated\n")
        self.assertTrue(ci.plan(self.root, "f" * 40, self.commit())["full_workspace"])

    def test_outer_scope_keeps_plain_documentation_lightweight(self):
        self.write(self.doc, "# Only explanation changed\n")
        head = self.commit()
        scope_script = SCRIPT.with_name("hepta_ci_scope.py")
        result = subprocess.run(
            [sys.executable, str(scope_script), "--base", self.base, "--head", head],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertFalse(json.loads(result.stdout)["scope"]["native"])

    def test_outer_scope_cannot_skip_an_embedded_document(self):
        self.write(
            "codex-rs/leaf/src/lib.rs",
            'const DOC: &str = include_str!("../../../' + self.doc + '");\n',
        )
        base = self.commit()
        self.write(self.doc, "# Compiled input changed\n")
        head = self.commit()
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT.with_name("hepta_ci_scope.py")),
                "--base",
                base,
                "--head",
                head,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertTrue(json.loads(result.stdout)["scope"]["native"])

    def test_native_build_script_routes_to_original_whole_repository_lane(self):
        self.write(
            "codex-rs/Cargo.toml",
            '[workspace]\nmembers=["hepta-neuron"]\n',
        )
        self.write(
            "codex-rs/hepta-neuron/Cargo.toml",
            '[package]\nname="codex-hepta-neuron"\nversion="0.1.0"\n',
        )
        self.write("codex-rs/hepta-neuron/src/lib.rs", "pub fn value() -> u32 { 1 }\n")
        base = self.commit()
        self.write("codex-rs/hepta-neuron/src/lib.rs", "pub fn value() -> u32 { 2 }\n")
        bounded_head = self.commit()
        bounded = ci.plan(self.root, base, bounded_head)
        self.assertFalse(bounded["full_workspace"])
        self.assertEqual(bounded["packages"], ["codex-hepta-neuron"])

        def outer_scope(head):
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT.with_name("hepta_ci_scope.py")),
                    "--base",
                    base,
                    "--head",
                    head,
                ],
                cwd=self.root,
                capture_output=True,
                text=True,
                check=True,
            )
            return json.loads(result.stdout)["scope"]

        bounded_scope = outer_scope(bounded_head)
        self.assertTrue(bounded_scope["native"])
        self.assertFalse(bounded_scope["full_repo"])
        self.assertEqual(
            [
                package
                for index in range(4)
                for package in ci.deterministic_shard(bounded, index, 4)["packages"]
            ],
            ["codex-hepta-neuron"],
        )
        self.write("codex-rs/hepta-neuron/build.rs", "fn main() {}\n")
        full_head = self.commit()
        full = ci.plan(self.root, base, full_head)
        self.assertTrue(full["full_workspace"])
        self.assertIn("build script: codex-rs/hepta-neuron/build.rs", full["reasons"])
        full_scope = outer_scope(full_head)
        self.assertTrue(full_scope["native"])
        self.assertTrue(full_scope["full_repo"])
        self.assertTrue(all(full_scope.values()))
        with self.assertRaisesRegex(ValueError, "cannot be silently sharded"):
            ci.deterministic_shard(full, 0, 4)
        self.assertEqual(
            ci.execution_command(full, "test"),
            ["just", "test", "--locked", "--workspace"],
        )


class ExecutionShardTests(unittest.TestCase):
    def test_shards_run_every_selected_package_once(self):
        packages = [f"package-{index:03d}" for index in range(137)]
        selected = {"packages": packages, "full_workspace": False}
        shards = [ci.execution_shard(selected, index, 4) for index in range(4)]
        commands = [
            ci.execution_command({**selected, "packages": shard["packages"]}, "test")
            for shard in shards
        ]
        for command in commands:
            self.assertEqual(command[:3], ["just", "test", "--locked"])
        actual = [package for command in commands for package in command[4::2]]
        self.assertEqual(sorted(actual), packages)
        self.assertLessEqual(max(len(shard["packages"]) for shard in shards), 35)
        self.assertEqual(len({shard["coverage_digest"] for shard in shards}), 1)

    def test_full_workspace_test_partitions_keep_the_complete_cargo_scope(self):
        selected = {"packages": ["a", "b"], "full_workspace": True}
        shards = [ci.execution_shard(selected, index, 4) for index in range(4)]
        commands = [
            ci.execution_command(
                {**selected, "packages": shard["packages"]},
                "test",
                test_partition=shard["test_partition"],
            )
            for shard in shards
        ]
        self.assertEqual(
            commands,
            [
                [
                    "just",
                    "test",
                    "--locked",
                    "--workspace",
                    "--partition",
                    f"hash:{i}/4",
                ]
                for i in range(1, 5)
            ],
        )
        self.assertEqual([shard["packages"] for shard in shards], [["a", "b"]] * 4)
        self.assertTrue(
            all(shard["partition_mode"] == "nextest-hash" for shard in shards)
        )
        self.assertEqual(len({shard["coverage_digest"] for shard in shards}), 1)

    def test_full_non_test_checks_and_single_test_shard_remain_intact(self):
        selected = {"packages": ["a", "b"], "full_workspace": True}
        for action in ("plan", "fmt", "clippy"):
            shards = [
                ci.execution_shard(selected, i, 4, action=action) for i in range(4)
            ]
            self.assertEqual([s["packages"] for s in shards], [["a", "b"], [], [], []])
            self.assertTrue(all("test_partition" not in s for s in shards))
        shard = ci.execution_shard(selected, 0, 1)
        self.assertNotIn("test_partition", shard)
        self.assertEqual(
            ci.execution_command(selected, "test"),
            ["just", "test", "--locked", "--workspace"],
        )

    def test_test_partition_cannot_narrow_another_native_check_or_package_plan(self):
        selected = {"packages": ["a"], "full_workspace": True}
        for action, full, partition in (
            ("fmt", True, "hash:1/4"),
            ("clippy", True, "hash:1/4"),
            ("test", False, "hash:1/4"),
            ("test", True, "hash:0/4"),
            ("test", True, "hash:4/2"),
            ("test", True, "hash:1/1"),
            ("test", True, "hash:1/5"),
        ):
            with self.subTest(action=action, full=full, partition=partition):
                with self.assertRaises(ValueError):
                    ci.execution_command(
                        {**selected, "full_workspace": full},
                        action,
                        test_partition=partition,
                    )

    def test_out_of_range_and_unsorted_inputs_fail(self):
        selected = {"packages": ["a", "b"], "full_workspace": False}
        for index, count in ((-1, 4), (4, 4), (0, 0), (0, 5), (1, 1)):
            with self.subTest(index=index, count=count):
                with self.assertRaises(ValueError):
                    ci.execution_shard(selected, index, count)
        for packages in (["b", "a"], ["a", "a"]):
            with self.subTest(packages=packages):
                with self.assertRaises(ValueError):
                    ci.execution_shard({**selected, "packages": packages}, 0, 4)


class RuntimeBinaryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = GitGraphTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        spec = importlib.util.spec_from_file_location(
            "runtime_binaries_under_test",
            SCRIPT.with_name("hepta_ci_runtime_binaries.py"),
        )
        self.runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.runtime)
        owners = [
            ("arg0", "codex-arg0", ["test_arg0_preflight"]),
            ("cli", "codex-cli", ["codex"]),
            ("code-mode-host", "codex-code-mode-host", ["codex-code-mode-host"]),
            (
                "rmcp-client",
                "codex-rmcp-client",
                ["test_stdio_server", "test_streamable_http_server"],
            ),
        ]
        consumers = [
            (name, "codex-" + name, [])
            for name in (
                "core",
                "app-server",
                "tui",
                "hepta-infer-worker-host",
                "hepta-agentd",
            )
        ]
        self.folders = {name: folder for folder, name, _ in owners + consumers}
        self.fixture.write(
            "codex-rs/Cargo.toml",
            "[workspace]\nmembers="
            + json.dumps([folder for folder, _, _ in owners + consumers])
            + "\n",
        )
        self.fixture.write(".gitignore", "/build artifacts/\n")
        packages = []
        for folder, name, binaries in owners + consumers:
            manifest = self.root / "codex-rs" / folder / "Cargo.toml"
            self.fixture.write(
                str(manifest.relative_to(self.root)),
                f'[package]\nname="{name}"\nversion="0.1.0"\n',
            )
            self.fixture.write(f"codex-rs/{folder}/src/lib.rs", "// fixture\n")
            targets = []
            for binary in binaries:
                path = self.root / "codex-rs" / folder / "src/bin" / f"{binary}.rs"
                self.fixture.write(str(path.relative_to(self.root)), "fn main() {}\n")
                targets.append({"name": binary, "kind": ["bin"], "src_path": str(path)})
            packages.append(
                {
                    "id": f"path+{manifest.parent.as_uri()}#{name}@0.1.0",
                    "name": name,
                    "manifest_path": str(manifest),
                    "targets": targets,
                }
            )
        self.target = self.root / "build artifacts"
        self.metadata = {"target_directory": str(self.target), "packages": packages}
        self.base = self.fixture.commit()
        self.calls = []
        self.build_code = 0
        self.corrupt = None
        self.original_run = subprocess.run

    def select(self, *packages):
        for package in packages:
            self.fixture.write(
                f"codex-rs/{self.folders[package]}/src/lib.rs", "// selected change\n"
            )
        self.head = self.fixture.commit()

    def native(self, command, **kwargs):
        if command[0] == "git":
            return self.original_run(command, **kwargs)
        self.calls.append(command)
        self.assertEqual(kwargs["cwd"], self.root / "codex-rs")
        if command[0] == sys.executable:
            self.assertEqual(Path(command[1]).name, "hepta_ci_exec.py")
            command = command[command.index("--") + 1 :]
        if command[:2] == ["cargo", "metadata"]:
            return subprocess.CompletedProcess(command, 0, json.dumps(self.metadata))
        if command[:2] == ["cargo", "build"]:
            package = next(
                p
                for p in self.metadata["packages"]
                if p["name"] == command[command.index("-p") + 1]
            )
            names = [
                command[index + 1]
                for index, arg in enumerate(command)
                if arg == "--bin"
            ]
            output = []
            for name in names:
                target = next(t for t in package["targets"] if t["name"] == name)
                path = self.target / "debug" / name
                if self.corrupt == "outside":
                    path = self.root / "outside" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"unit-test compiler output: " + name.encode())
                path.chmod(0o755)
                artifact = {
                    "reason": "compiler-artifact",
                    "package_id": package["id"],
                    "target": dict(target),
                    "profile": {"test": False},
                    "executable": str(path),
                }
                if self.corrupt == "owner":
                    artifact["package_id"] = "another-owner"
                elif self.corrupt == "source":
                    artifact["target"]["src_path"] += ".different"
                elif self.corrupt == "harness":
                    artifact["profile"]["test"] = True
                if self.corrupt != "missing":
                    output.append(json.dumps(artifact))
            return subprocess.CompletedProcess(
                command, self.build_code, "\n".join(output) + "\n"
            )
        if command[:2] == ["just", "test-planned-binaries"]:
            harness = self.target / "debug" / "fixture-test"
            harness.parent.mkdir(parents=True, exist_ok=True)
            harness.write_bytes(b"#!/bin/sh\nexit 0\n")
            harness.chmod(0o755)
            inventory = {
                "rust-build-meta": {
                    "target-directory": str(self.target),
                    "non-test-binaries": {},
                },
                "rust-binaries": {"fixture-test": {"binary-path": str(harness)}},
            }
            Path(command[2]).write_text(json.dumps(inventory))
            return subprocess.CompletedProcess(command, 0, "")
        if command[:2] == ["just", "test"]:
            self.test_environment = kwargs["env"]
        return subprocess.CompletedProcess(command, 0, "")

    def dispatch(
        self, *, action="test", shard=0, count=4, full=False, record_output=None
    ):
        self.calls = []
        argv = [
            str(SCRIPT),
            "--root",
            str(self.root),
            "--base",
            self.base,
            "--tested",
            self.head,
            "--shard-count",
            str(count),
            "--shard-index",
            str(shard),
            *(["--run"] if action == "test" else ["--action", action]),
            *(["--record-output", str(record_output)] if record_output else []),
            *(["--full"] if full else []),
        ]
        output = io.StringIO()
        status = 0
        with (
            patch.object(sys, "argv", argv),
            patch.object(subprocess, "run", side_effect=self.native),
            contextlib.redirect_stdout(output),
        ):
            try:
                ci.main()
            except SystemExit as error:
                status = error.code
        records = [
            json.loads(line)
            for line in output.getvalue().splitlines()
            if line.startswith("{")
        ]
        return status, next(
            record for record in reversed(records) if "tested_sha" in record
        )

    def test_each_shard_keeps_its_original_test_selection(self):
        packages = [
            "codex-core",
            "codex-hepta-infer-worker-host",
            "codex-rmcp-client",
            "codex-tui",
        ]
        self.select(*packages)
        digests = []
        for shard, package in enumerate(packages):
            with self.subTest(package=package):
                status, result = self.dispatch(shard=shard)
                self.assertEqual(status, 0)
                self.assertEqual(result["packages"], packages)
                self.assertEqual(result["execution_shard"]["packages"], [package])
                self.assertEqual(
                    self.calls[-1], ["just", "test", "--locked", "-p", package]
                )
                self.assertEqual(
                    result["test_binary_builds"],
                    [cmd for cmd in self.calls if cmd[:2] == ["cargo", "build"]],
                )
                digests.append(result["execution_shard"]["coverage_digest"])
                if package == "codex-hepta-infer-worker-host":
                    artifact = next(
                        a
                        for a in result["runtime_binary_artifacts"]
                        if a["target"] == "codex"
                    )
                    self.assertEqual(
                        self.test_environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"],
                        artifact["path"],
                    )
        self.assertEqual(len(set(digests)), 1)
        self.assertEqual(self.fixture.git("diff", "HEAD", "--"), "")

    def test_agentd_native_tests_receive_the_built_cli_instead_of_a_stale_override(
        self,
    ):
        self.select("codex-hepta-agentd")
        with patch.dict(
            "os.environ", {"HEPTA_COGNITIVE_TEST_CODEX_EXE": "/unverified/codex"}
        ):
            status, result = self.dispatch()
        self.assertEqual(status, 0)
        self.assertEqual(result["execution_shard"]["packages"], ["codex-hepta-agentd"])
        self.assertEqual(
            self.calls[-1], ["just", "test", "--locked", "-p", "codex-hepta-agentd"]
        )
        self.assertEqual(
            result["test_binary_builds"],
            [
                [
                    "cargo",
                    "build",
                    "--locked",
                    "-p",
                    "codex-cli",
                    "--bin",
                    "codex",
                    "--message-format=json-render-diagnostics",
                ]
            ],
        )
        (artifact,) = result["runtime_binary_artifacts"]
        self.assertEqual(artifact["target"], "codex")
        self.assertEqual(
            self.test_environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"], artifact["path"]
        )
        self.assertEqual(self.test_environment["CARGO_BIN_EXE_codex"], artifact["path"])

    def test_arg0_shard_builds_and_binds_only_its_normal_main_fixture(self):
        self.select("codex-arg0")
        with patch.dict(
            "os.environ", {"CARGO_BIN_EXE_test_arg0_preflight": "/unverified/fixture"}
        ):
            status, result = self.dispatch()
        self.assertEqual(status, 0)
        self.assertEqual(result["execution_shard"]["packages"], ["codex-arg0"])
        self.assertEqual(
            self.calls[-1], ["just", "test", "--locked", "-p", "codex-arg0"]
        )
        self.assertEqual(
            result["test_binary_builds"],
            [
                [
                    "cargo",
                    "build",
                    "--locked",
                    "-p",
                    "codex-arg0",
                    "--bin",
                    "test_arg0_preflight",
                    "--message-format=json-render-diagnostics",
                ]
            ],
        )
        (artifact,) = result["runtime_binary_artifacts"]
        self.assertEqual(artifact["target"], "test_arg0_preflight")
        self.assertEqual(
            self.test_environment["CARGO_BIN_EXE_test_arg0_preflight"], artifact["path"]
        )

    def test_shared_consumers_build_each_target_once_without_owner_tests(self):
        plan = self.runtime.binary_plan(
            ["codex-core", "codex-app-server", "codex-rmcp-client"]
        )
        commands = self.runtime.build_commands(plan)
        actual = [
            (cmd[cmd.index("-p") + 1], cmd[index + 1])
            for cmd in commands
            for index, value in enumerate(cmd)
            if value == "--bin"
        ]
        self.assertEqual(
            actual,
            [
                ("codex-cli", "codex"),
                ("codex-code-mode-host", "codex-code-mode-host"),
                ("codex-rmcp-client", "test_stdio_server"),
                ("codex-rmcp-client", "test_streamable_http_server"),
            ],
        )
        self.assertTrue(
            all(
                "--tests" not in command and "--all-targets" not in command
                for command in commands
            )
        )

    def test_full_workspace_keeps_the_intact_test_command_and_binds_infer(self):
        self.select("codex-core")
        digests = []
        fixture_sets = []
        for index in range(4):
            with self.subTest(shard=index):
                status, result = self.dispatch(full=True, shard=index)
                self.assertEqual(status, 0)
                self.assertTrue(result["full_workspace"])
                self.assertEqual(result["packages"], sorted(self.folders))
                self.assertEqual(
                    result["execution_shard"]["packages"], result["packages"]
                )
                self.assertEqual(
                    self.calls[-1],
                    [
                        "just",
                        "test",
                        "--locked",
                        "--workspace",
                        "--partition",
                        f"hash:{index + 1}/4",
                    ],
                )
                digests.append(result["execution_shard"]["coverage_digest"])
                fixture_sets.append(result["test_binary_builds"])
                codex = next(
                    a
                    for a in result["runtime_binary_artifacts"]
                    if a["target"] == "codex"
                )
                self.assertEqual(
                    self.test_environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"],
                    codex["path"],
                )
        self.assertEqual(len(set(digests)), 1)
        self.assertTrue(all(commands == fixture_sets[0] for commands in fixture_sets))
        status, result = self.dispatch(full=True, count=1)
        self.assertEqual(status, 0)
        self.assertNotIn("execution_shard", result)
        self.assertEqual(self.calls[-1], ["just", "test", "--locked", "--workspace"])

    def test_full_non_test_actions_keep_one_workspace_check_and_no_fixture_builds(self):
        self.select("codex-core")
        for action in ("plan", "fmt", "clippy"):
            for index in range(4):
                with self.subTest(action=action, shard=index):
                    status, result = self.dispatch(
                        action=action, full=True, shard=index
                    )
                    self.assertEqual(status, 0)
                    self.assertNotIn("test_binary_builds", result)
                    self.assertNotIn("test_partition", result["execution_shard"])
                    if index != 0 or action == "plan":
                        self.assertEqual(self.calls, [])
                    elif action == "fmt":
                        self.assertEqual(
                            self.calls, [["cargo", "fmt", "--all", "--", "--check"]]
                        )
                    else:
                        self.assertEqual(
                            self.calls,
                            [
                                [
                                    "cargo",
                                    "clippy",
                                    "--locked",
                                    "--workspace",
                                    "--all-targets",
                                    "--",
                                    "-D",
                                    "warnings",
                                ]
                            ],
                        )

    def test_plan_format_lint_and_empty_shards_never_build_binaries(self):
        self.select("codex-rmcp-client")
        for action in ("plan", "fmt", "clippy"):
            with self.subTest(action=action):
                status, result = self.dispatch(action=action)
                self.assertEqual(status, 0)
                self.assertNotIn("test_binary_builds", result)
                self.assertFalse(
                    any(
                        cmd[:2] in (["cargo", "metadata"], ["cargo", "build"])
                        for cmd in self.calls
                    )
                )
        status, result = self.dispatch(shard=3)
        self.assertEqual((status, self.calls), (0, []))
        self.assertNotIn("test_binary_builds", result)

    def test_build_failure_is_propagated_before_tests(self):
        self.select("codex-rmcp-client")
        for code, expected in ((7, 7), (101, 101), (-15, 143), (23, 23), (-9, 137)):
            with self.subTest(code=code):
                self.build_code = code
                status, result = self.dispatch()
                self.assertEqual(status, expected)
                self.assertNotIn("runtime_binary_artifacts", result)
                self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))

    def test_original_suite_nonzero_and_signal_exit_are_preserved(self):
        self.select("codex-arg0")
        original_native = self.native
        for code, expected in ((100, 100), (-15, 143)):
            with self.subTest(code=code):
                def suite_exit(command, **kwargs):
                    result = original_native(command, **kwargs)
                    effective = (
                        command[command.index("--") + 1 :]
                        if command[0] == sys.executable
                        else command
                    )
                    if effective[:2] == ["just", "test"]:
                        return subprocess.CompletedProcess(effective, code, "")
                    return result

                output = self.root.parent / f"original-arg0-suite-{code}.json"
                with patch.object(self, "native", side_effect=suite_exit):
                    status, result = self.dispatch(record_output=output)
                self.assertEqual(status, expected)
                self.assertEqual(len(result["runtime_binary_artifacts"]), 1)
                self.assertEqual(
                    result["runtime_binary_artifacts"][0]["target"],
                    "test_arg0_preflight",
                )
                self.assertEqual(
                    result["test_binary_builds"],
                    [[
                        "cargo", "build", "--locked", "-p", "codex-arg0",
                        "--bin", "test_arg0_preflight",
                        "--message-format=json-render-diagnostics",
                    ]],
                )
                state = json.loads(
                    Path(str(output) + ".bindings.json").read_text()
                )
                self.assertEqual(state["build_exit_code"], 0)
                self.assertEqual(state["test_exit_code"], expected)
                self.assertEqual(state["exit_code"], expected)
                self.assertEqual(state["status"], "failed")
                self.assertEqual(
                    state["command"], ["just", "test", "--locked", "-p", "codex-arg0"]
                )
                test_record = json.loads(
                    Path(str(output) + ".test.json").read_text()
                )
                self.assertEqual(test_record["command_exit_code"], code)
                self.assertEqual(self.fixture.git("diff", "HEAD", "--"), "")

    def test_original_preparation_dispatch_error_is_not_success(self):
        self.select("codex-arg0")
        original_native = self.native

        def cargo_absent(command, **kwargs):
            if command[:2] == ["cargo", "build"]:
                self.calls.append(command)
                raise OSError("cargo absent")
            return original_native(command, **kwargs)

        diagnostics = io.StringIO()
        with (
            patch.object(self, "native", side_effect=cargo_absent),
            contextlib.redirect_stderr(diagnostics),
        ):
            status, result = self.dispatch()
        self.assertEqual(status, 2)
        self.assertNotIn("runtime_binary_artifacts", result)
        self.assertEqual(sum(cmd[:2] == ["cargo", "build"] for cmd in self.calls), 1)
        self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))
        self.assertEqual(
            json.loads(diagnostics.getvalue()),
            {
                "kind": "runtime_binary_preparation",
                "tested_sha": self.head,
                "status": "failed",
                "error_type": "OSError",
                "error": "cargo absent",
                "exit_code": 2,
            },
        )
        self.assertEqual(self.fixture.git("diff", "HEAD", "--"), "")

    def test_dirty_preparation_stops_suite_without_hiding_build_exit(self):
        self.select("codex-rmcp-client")
        source = "codex-rs/rmcp-client/src/lib.rs"
        original_native = self.native

        def dirty_after_build(command, **kwargs):
            result = original_native(command, **kwargs)
            if command[:2] == ["cargo", "build"]:
                self.fixture.write(source, "// modified during preparation\n")
            return result

        for code, expected in ((0, 1), (7, 7), (-15, 143)):
            with self.subTest(code=code):
                self.build_code = code
                diagnostics = io.StringIO()
                try:
                    with (
                        patch.object(self, "native", side_effect=dirty_after_build),
                        contextlib.redirect_stderr(diagnostics),
                    ):
                        status, result = self.dispatch()
                    self.assertEqual(status, expected)
                    self.assertNotIn("runtime_binary_artifacts", result)
                    self.assertEqual(
                        json.loads(diagnostics.getvalue()),
                        {
                            "kind": "runtime_binary_source_check",
                            "tested_sha": self.head,
                            "status": "failed",
                            "source_unchanged": False,
                            "error_type": "CalledProcessError",
                            "preparation_failed": code != 0,
                        },
                    )
                    self.assertFalse(
                        any(cmd[:2] == ["just", "test"] for cmd in self.calls)
                    )
                    self.assertEqual(
                        sum(cmd[:2] == ["cargo", "build"] for cmd in self.calls), 1
                    )
                    self.assertTrue(self.fixture.git("diff", "HEAD", "--", source))
                finally:
                    self.fixture.git("checkout", "--", source)

    def test_source_check_error_stops_suite_without_hiding_build_exit(self):
        self.select("codex-rmcp-client")
        original_native = self.native
        for code, expected in ((0, 2), (7, 7), (-15, 143)):
            with self.subTest(code=code):
                self.build_code = code
                built = False

                def unavailable_after_build(command, **kwargs):
                    nonlocal built
                    if built and command[0] == "git" and "diff" in command:
                        raise OSError("source check unavailable after preparation")
                    result = original_native(command, **kwargs)
                    if command[:2] == ["cargo", "build"]:
                        built = True
                    return result

                diagnostics = io.StringIO()
                with (
                    patch.object(self, "native", side_effect=unavailable_after_build),
                    contextlib.redirect_stderr(diagnostics),
                ):
                    status, result = self.dispatch()
                self.assertEqual(status, expected)
                self.assertNotIn("runtime_binary_artifacts", result)
                self.assertEqual(
                    json.loads(diagnostics.getvalue()),
                    {
                        "kind": "runtime_binary_source_check",
                        "tested_sha": self.head,
                        "status": "failed",
                        "source_unchanged": None,
                        "error_type": "OSError",
                        "preparation_failed": code != 0,
                    },
                )
                self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))
                self.assertEqual(self.fixture.git("diff", "HEAD", "--"), "")

    def test_dirty_source_does_not_mask_artifact_validation_failure(self):
        self.select("codex-rmcp-client")
        self.corrupt = "source"
        source = "codex-rs/rmcp-client/src/lib.rs"
        original_native = self.native

        def dirty_after_build(command, **kwargs):
            result = original_native(command, **kwargs)
            if command[:2] == ["cargo", "build"]:
                self.fixture.write(source, "// modified during preparation\n")
            return result

        diagnostics = io.StringIO()
        with (
            patch.object(self, "native", side_effect=dirty_after_build),
            contextlib.redirect_stderr(diagnostics),
            self.assertRaisesRegex(ValueError, "wrong target"),
        ):
            self.dispatch()
        self.assertEqual(
            json.loads(diagnostics.getvalue()),
            {
                "kind": "runtime_binary_source_check",
                "tested_sha": self.head,
                "status": "failed",
                "source_unchanged": False,
                "error_type": "CalledProcessError",
                "preparation_failed": True,
            },
        )
        self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))
        self.assertTrue(self.fixture.git("diff", "HEAD", "--", source))

    def test_recorded_builds_keep_separate_records_and_the_original_test_command(self):
        self.select("codex-core")
        output = self.root.parent / "runtime-test-record.json"
        status, result = self.dispatch(record_output=output)
        self.assertEqual(status, 0)
        commands = [cmd for cmd in self.calls if cmd[0] == sys.executable]
        self.assertEqual(len(commands), 4)
        self.assertEqual(
            [cmd[3] for cmd in commands],
            [str(output) + f".runtime-build-{index}" for index in range(3)]
            + [str(output)],
        )
        self.assertEqual(
            [cmd[cmd.index("--") + 1 :] for cmd in commands[:-1]],
            result["test_binary_builds"],
        )
        self.assertEqual(
            commands[-1][5:], ["just", "test", "--locked", "-p", "codex-core"]
        )
        self.assertEqual(
            self.test_environment["CARGO_BIN_EXE_codex"],
            result["runtime_binary_artifacts"][0]["path"],
        )
        self.build_code = 23
        status, result = self.dispatch(record_output=output)
        self.assertEqual(status, 23)
        self.assertFalse(any("just" in cmd for cmd in self.calls))

    def test_artifacts_require_the_declared_owner_source_and_non_test_binary(self):
        self.select("codex-rmcp-client")
        for corruption in ("owner", "source", "harness", "missing", "outside"):
            with self.subTest(corruption=corruption):
                self.corrupt = corruption
                with self.assertRaises(ValueError):
                    self.dispatch()
                self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))

    def test_owner_manifest_must_be_in_the_expected_workspace_package(self):
        self.select("codex-rmcp-client")
        package = next(p for p in self.metadata["packages"] if p["name"] == "codex-cli")
        package["manifest_path"] = str(self.root / "unrelated" / "Cargo.toml")
        with self.assertRaises(ValueError):
            self.dispatch()
        self.assertFalse(any(cmd[:2] == ["cargo", "build"] for cmd in self.calls))

    def test_environment_binds_hashed_build_output_and_rechecks_changes(self):
        plan = self.runtime.binary_plan(["codex-hepta-infer-worker-host"])
        with (
            patch.object(subprocess, "run", side_effect=self.native),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            artifacts = self.runtime.build_binaries(self.root / "codex-rs", plan)
        inherited = {
            "HEPTA_COGNITIVE_TEST_CODEX_EXE": "/unverified/codex",
            "CARGO_BIN_EXE_codex": "/unverified/codex",
            "UNRELATED": "retained",
        }
        environment = self.runtime.test_environment(
            artifacts, ["codex-hepta-infer-worker-host"], inherited
        )
        self.assertEqual(
            environment,
            {
                "HEPTA_COGNITIVE_TEST_CODEX_EXE": artifacts[0]["path"],
                "CARGO_BIN_EXE_codex": artifacts[0]["path"],
                "UNRELATED": "retained",
            },
        )
        self.assertEqual(
            inherited["HEPTA_COGNITIVE_TEST_CODEX_EXE"], "/unverified/codex"
        )
        Path(artifacts[0]["path"]).write_bytes(b"changed after build")
        with self.assertRaisesRegex(ValueError, "changed after building"):
            self.runtime.test_environment(
                artifacts, ["codex-hepta-infer-worker-host"], inherited
            )


class BatchedExactTreeTests(unittest.TestCase):
    def setUp(self):
        self.fixture = GitGraphTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def test_many_sources_keep_every_input_with_bounded_git_processes(self):
        documents = set()
        for index in range(192):
            document = f"docs/batch/input-{index}.md"
            documents.add((document, "leaf"))
            self.fixture.write(document, f"# Input {index}\n")
            self.fixture.write(
                f"codex-rs/leaf/src/input_{index}.rs",
                f'const INPUT: &str = include_str!("../../../{document}");\n',
            )
        head = self.fixture.commit()
        original_popen = subprocess.Popen
        launches = []

        def launch(command, *args, **kwargs):
            if command[0] == "git":
                launches.append(command)
            return original_popen(command, *args, **kwargs)

        with patch.object(subprocess, "Popen", side_effect=launch):
            graph = ci.graph(self.root, head)
        self.assertTrue(documents <= graph.external_inputs)
        self.assertLessEqual(len(launches), 6)
        self.assertEqual(
            ci.select_packages(["docs/batch/input-191.md"], graph, graph)["packages"],
            ["leaf"],
        )

    def test_blob_identity_keeps_unusual_paths_and_exact_revision(self):
        path = "codex-rs/leaf/src/odd\n\tname.rs"
        before = b'include!("old.rs");\n\x00\xff'
        target = self.root / path
        target.write_bytes(before)
        head = self.fixture.commit()
        target.write_bytes(b"changed worktree bytes")
        with ci.ExactTree(self.root, head) as reader:
            self.assertEqual(reader.read(path), before)
            self.assertEqual(
                reader.read("codex-rs/leaf/Cargo.toml"),
                (self.root / "codex-rs/leaf/Cargo.toml").read_bytes(),
            )
        self.assertIsNotNone(reader.process.poll())

    def test_missing_source_fragment_keeps_consumer_conservative(self):
        self.fixture.write(
            "codex-rs/leaf/src/lib.rs",
            'include!("missing-source.rs");\n',
        )
        head = self.fixture.commit()
        graph = ci.graph(self.root, head)
        self.assertIn("leaf", graph.opaque_input_consumers)
        self.assertEqual(
            ci.select_packages(["docs/ordinary.md"], graph, graph)["packages"],
            ["leaf"],
        )


class ImpactShardTests(unittest.TestCase):
    def test_complete_impact_inventory_is_covered_once(self):
        packages = [f"pkg-{i:03d}" for i in range(135)]
        selected = {"packages": packages, "full_workspace": False}
        parts = [ci.deterministic_shard(selected, i, 4) for i in range(4)]
        flat = [p for part in parts for p in part["packages"]]
        self.assertEqual(sorted(flat), packages)
        self.assertEqual(len(set(flat)), 135)
        self.assertLessEqual(max(len(p["packages"]) for p in parts), 34)
        self.assertEqual(len({p["coverage_digest"] for p in parts}), 1)
        self.assertTrue(all(p["full_selected_packages"] == 135 for p in parts))

    def test_sharded_native_commands_execute_every_selected_package(self):
        packages = [f"pkg-{i:03d}" for i in range(134)]
        selected = {"packages": packages, "full_workspace": False}
        covered = []
        for index in range(4):
            part = ci.deterministic_shard(selected, index, 4)
            argv = ci.execution_command(selected, "test", shard=part)
            self.assertEqual(argv[:3], ["just", "test", "--locked"])
            self.assertEqual(argv[3::2], ["-p"] * len(part["packages"]))
            self.assertEqual(argv[4::2], part["packages"])
            covered.extend(part["packages"])
        self.assertEqual(sorted(covered), packages)

    def test_invalid_and_noncanonical_shards_fail_closed(self):
        chosen = {"packages": ["a", "b"], "full_workspace": False}
        for index, count in ((-1, 4), (4, 4), (0, 0), (0, 5), (1, 1)):
            with self.subTest(index=index, count=count):
                with self.assertRaisesRegex(ValueError, "invalid bounded"):
                    ci.deterministic_shard(chosen, index, count)
        for packages in (["b", "a"], ["a", "a"]):
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                ci.deterministic_shard(
                    {"packages": packages, "full_workspace": False}, 0, 2
                )

    def test_full_workspace_fallback_not_silently_marked_partial_success(self):
        chosen = {"packages": ["a", "b"], "full_workspace": True}
        with self.assertRaisesRegex(ValueError, "cannot be silently sharded"):
            ci.deterministic_shard(chosen, 0, 4)
        part = ci.deterministic_shard(chosen, 0, 1)
        self.assertEqual(
            ci.execution_command(chosen, "test", shard=part),
            ["just", "test", "--locked", "--workspace"],
        )

    def test_empty_extra_shards_do_not_lose_the_selected_package(self):
        chosen = {"packages": ["only"], "full_workspace": False}
        parts = [ci.deterministic_shard(chosen, i, 4) for i in range(4)]
        self.assertEqual([p["packages"] for p in parts], [["only"], [], [], []])
        self.assertIsNone(ci.execution_command(chosen, "test", shard=parts[1]))

    def test_workflow_executes_all_four_shards_and_retains_unique_artifacts(self):
        yaml = (
            Path(__file__).resolve().parents[2] / ".github/workflows/blocking-ci.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("shard: [0, 1, 2, 3]", yaml)
        self.assertIn("fail-fast: false", yaml)
        self.assertIn('--shard-count 4 --shard-index "$SHARD_INDEX"', yaml)
        self.assertIn("-shard-" + chr(36) + "{{ matrix.shard }}", yaml)
        self.assertIn('CARGO_PROFILE_TEST_DEBUG: "0"', yaml)
        self.assertIn('CARGO_INCREMENTAL: "0"', yaml)
        self.assertIn('CARGO_BUILD_JOBS: "2"', yaml)


class MergedDependencyPolicyTests(unittest.TestCase):
    def test_all_target_lint_keeps_source_warning_gate_and_current_v8_abi(self):
        selected = {"packages": ["codex-v8-poc"], "full_workspace": False}
        command = ci.execution_command(selected, "clippy")
        self.assertIn("--all-targets", command)
        self.assertIn("codex-v8-poc/sandbox", command)
        self.assertEqual(command[-3:], ["--", "-D", "warnings"])
        shard = ci.deterministic_shard(selected, 0, 1)
        self.assertEqual(ci.execution_command(selected, "clippy", shard=shard), command)

    def test_bounded_shards_reject_boolean_indices_without_changing_full_fallback(self):
        selected = {"packages": ["a", "b"], "full_workspace": False}
        for index, count in ((False, 1), (0, True)):
            with self.subTest(index=index, count=count):
                with self.assertRaisesRegex(ValueError, "invalid bounded"):
                    ci.deterministic_shard(selected, index, count)
        complete = {**selected, "full_workspace": True}
        self.assertEqual(ci.execution_shard(complete, 0, 4, action="clippy")["packages"], ["a", "b"])
        self.assertEqual(ci.execution_shard(complete, 1, 4, action="clippy")["packages"], [])

    def test_explicit_hash_shard_keeps_current_v8_and_rejects_conflicting_partition(self):
        selected = {"packages": ["codex-v8-poc"], "full_workspace": True}
        shard = ci.execution_shard(selected, 1, 4, action="test")
        command = ci.execution_command(selected, "test", shard=shard)
        self.assertEqual(
            command,
            ["just", "test", "--locked", "--workspace", "--features",
             "codex-v8-poc/sandbox", "--partition", "hash:2/4"],
        )
        with self.assertRaisesRegex(ValueError, "conflicting"):
            ci.execution_command(selected, "test", shard=shard, test_partition="hash:1/4")



if __name__ == "__main__":
    unittest.main()
