"""Behavioral regressions for exact-revision Cargo impact selection."""

from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "hepta_ci_dependencies.py"
spec = importlib.util.spec_from_file_location("hepta_ci_dependencies", SCRIPT)
ci = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ci
spec.loader.exec_module(ci)


def cleanup_git_fixture_with_bounded_retry(temp: tempfile.TemporaryDirectory) -> None:
    """Retry only a transient nonempty Git directory during fixture teardown.

    Git/runner filesystem activity can briefly race with TemporaryDirectory's
    recursive removal after *all synchronous Git operations have returned*.
    Preserve real test failure and do not silently ignore permanent cleanup
    errors: the final cleanup attempt or a different errno must still raise.
    """
    for attempt in range(7):
        try:
            temp.cleanup()
        except OSError as exc:
            if exc.errno != errno.ENOTEMPTY or attempt == 6:
                raise
            time.sleep(min(0.02 * 2**attempt, 0.25))
        else:
            return


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.graph = ci.Graph(
            {f"codex-rs/{n}": n for n in ("leaf", "owner", "host", "unrelated")},
            frozenset({("leaf", "owner", False), ("owner", "host", False)}),
        )

    def test_git_fixture_cleanup_retries_only_enotempty(self):
        class FlakyFixture:
            def __init__(self, fail_errno, until):
                self.attempts = 0
                self.fail_errno = fail_errno
                self.until = until

            def cleanup(self):
                self.attempts += 1
                if self.attempts <= self.until:
                    raise OSError(self.fail_errno, "test fixture cleanup failure")

        transient = FlakyFixture(errno.ENOTEMPTY, 2)
        cleanup_git_fixture_with_bounded_retry(transient)
        self.assertEqual(transient.attempts, 3)
        permanent = FlakyFixture(errno.EACCES, 1)
        with self.assertRaises(OSError):
            cleanup_git_fixture_with_bounded_retry(permanent)
        self.assertEqual(permanent.attempts, 1)
        persistent = FlakyFixture(errno.ENOTEMPTY, 7)
        with self.assertRaises(OSError):
            cleanup_git_fixture_with_bounded_retry(persistent)
        self.assertEqual(persistent.attempts, 7)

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
        self.addCleanup(cleanup_git_fixture_with_bounded_retry, self.temp)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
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


class DocumentInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(cleanup_git_fixture_with_bounded_retry, self.tmp)
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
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


class ExecutionShardTests(unittest.TestCase):
    def test_shard_indices_require_exact_integers(self):
        selected = {"packages": ["a", "b"], "full_workspace": False}
        for index, count in (
            (True, 4),
            (False, 4),
            (0, True),
            (0, False),
            (0.0, 4),
            (0, 2.0),
            ("0", 4),
            (0, "4"),
        ):
            with self.subTest(index=index, count=count):
                with self.assertRaises(ValueError):
                    ci.execution_shard(selected, index, count)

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

    def test_full_workspace_is_run_intact_once(self):
        selected = {"packages": ["a", "b"], "full_workspace": True}
        commands = [
            ci.execution_command(
                {
                    **selected,
                    "packages": ci.execution_shard(selected, index, 4)["packages"],
                },
                "test",
            )
            for index in range(4)
        ]
        self.assertEqual(
            commands, [["just", "test", "--locked", "--workspace"], None, None, None]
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

    def test_v8_sandbox_feature_matches_verified_native_artifact(self):
        for full_workspace in (False, True):
            with self.subTest(full_workspace=full_workspace):
                selected = {
                    "packages": ["codex-core", "codex-v8-poc"],
                    "full_workspace": full_workspace,
                }
                packages = (
                    ["--workspace"]
                    if full_workspace
                    else ["-p", "codex-core", "-p", "codex-v8-poc"]
                )
                features = ["--features", "codex-v8-poc/sandbox"]
                self.assertEqual(
                    ci.execution_command(selected, "test"),
                    ["just", "test", "--locked", *packages, *features],
                )
                self.assertEqual(
                    ci.execution_command(selected, "clippy"),
                    [
                        "cargo",
                        "clippy",
                        "--locked",
                        *packages,
                        *features,
                        "--all-targets",
                        "--",
                        "-D",
                        "clippy::correctness",
                    ],
                )
                self.assertEqual(
                    ci.execution_command(selected, "fmt"),
                    [
                        "cargo",
                        "fmt",
                        *(["--all"] if full_workspace else packages),
                        "--",
                        "--check",
                    ],
                )
                self.assertIsNone(ci.execution_command(selected, "plan"))
                self.assertEqual(selected["packages"], ["codex-core", "codex-v8-poc"])

    def test_v8_feature_follows_its_shard_without_changing_package_coverage(self):
        packages = ["codex-core", "codex-v8-poc", "other", "unrelated"]
        selected = {"packages": packages, "full_workspace": False}
        shards = [ci.execution_shard(selected, index, 4) for index in range(4)]
        actual = []
        for shard in shards:
            with self.subTest(shard=shard["index"]):
                scoped = {**selected, "packages": shard["packages"]}
                command = ci.execution_command(scoped, "test")
                self.assertEqual(command[:3], ["just", "test", "--locked"])
                assigned = [
                    command[index + 1]
                    for index, argument in enumerate(command)
                    if argument == "-p"
                ]
                self.assertEqual(assigned, shard["packages"])
                actual.extend(assigned)
                self.assertEqual("--features" in command, "codex-v8-poc" in assigned)
                if "codex-v8-poc" in assigned:
                    self.assertEqual(
                        command[-2:], ["--features", "codex-v8-poc/sandbox"]
                    )
                else:
                    self.assertEqual(
                        command, ["just", "test", "--locked", "-p", assigned[0]]
                    )
                self.assertNotIn("--features", ci.execution_command(scoped, "fmt"))
        self.assertEqual(sorted(actual), packages)
        self.assertEqual(len({shard["coverage_digest"] for shard in shards}), 1)

    def test_full_workspace_v8_feature_keeps_one_intact_execution(self):
        selected = {
            "packages": ["codex-core", "codex-v8-poc"],
            "full_workspace": True,
        }
        commands = [
            ci.execution_command(
                {
                    **selected,
                    "packages": ci.execution_shard(selected, index, 4)["packages"],
                },
                "test",
            )
            for index in range(4)
        ]
        self.assertEqual(
            commands,
            [
                [
                    "just",
                    "test",
                    "--locked",
                    "--workspace",
                    "--features",
                    "codex-v8-poc/sandbox",
                ],
                None,
                None,
                None,
            ],
        )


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
            (
                "hepta-agentd",
                "codex-hepta-agentd",
                [
                    "codex-hepta-agentd",
                    "hepta-authority-host",
                    "hepta-dev-memory-owner",
                ],
            ),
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
            for name in ("core", "app-server", "tui", "hepta-infer-worker-host")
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
            if name == "codex-hepta-infer-worker-host":
                binaries = ["hepta-infer-worker", "hepta-joint-propose"]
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
        record_output = None
        if command[0] == sys.executable:
            record_output = Path(command[command.index("--output") + 1])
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
            build_output = "\n".join(output) + "\n"
            if record_output and self.build_code == 0:
                # Match the real executor: its console stays empty; artifacts
                # live in the complete log named and hashed by its receipt.
                log = record_output.with_name(
                    record_output.name + f".{len(self.calls):032x}.log"
                )
                log.write_bytes(build_output.encode("utf-8"))
                identity = {
                    "commit": self.fixture.git("rev-parse", "HEAD"),
                    "tree": self.fixture.git("rev-parse", "HEAD^{tree}"),
                    "parents": self.fixture.git("log", "-1", "--format=%P").split(),
                    "dirty": False,
                }
                record_output.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "status": "passed",
                            "command_exit_code": 0,
                            "exit_code": 0,
                            "returncode": 0,
                            "timed_out": False,
                            "output_limit_exceeded": False,
                            "command": command,
                            "working_directory": str(kwargs["cwd"].resolve()),
                            "before": identity,
                            "after": identity,
                            "tested_sha": identity["commit"],
                            "log_file": log.name,
                            "log_bytes": log.stat().st_size,
                            "log_sha256": self.runtime.file_digest(log),
                        }
                    ),
                    encoding="utf-8",
                )
                build_output = ""
            return subprocess.CompletedProcess(command, self.build_code, build_output)
        if command[:2] == ["just", "test"]:
            self.test_environment = kwargs["env"]
        return subprocess.CompletedProcess(command, 0, "")

    def dispatch(self, *, action="test", shard=0, full=False, record_output=None):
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
            "4",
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

    def test_arg0_preflight_build_precedes_original_suite_and_binds_actual_output(self):
        self.select("codex-arg0")
        status, result = self.dispatch()
        self.assertEqual(status, 0)
        self.assertEqual(result["packages"], ["codex-arg0"])
        self.assertEqual(result["execution_shard"]["packages"], ["codex-arg0"])
        self.assertFalse(result["full_workspace"])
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
        self.assertEqual(
            self.calls[-1], ["just", "test", "--locked", "-p", "codex-arg0"]
        )
        artifacts = result["runtime_binary_artifacts"]
        self.assertEqual(len(artifacts), 1)
        artifact = artifacts[0]
        self.assertEqual(
            (artifact["package"], artifact["target"]),
            ("codex-arg0", "test_arg0_preflight"),
        )
        self.assertEqual(
            self.test_environment["CARGO_BIN_EXE_test_arg0_preflight"],
            artifact["path"],
        )
        self.assertEqual(
            artifact["sha256"], self.runtime.file_digest(Path(artifact["path"]))
        )
        self.assertEqual(
            [cmd[:2] for cmd in self.calls],
            [["cargo", "metadata"], ["cargo", "build"], ["just", "test"]],
        )

    def test_arg0_preflight_wrong_or_missing_build_output_cannot_start_tests(self):
        self.select("codex-arg0")
        for corruption in ("owner", "source", "harness", "missing", "outside"):
            with self.subTest(corruption=corruption):
                self.corrupt = corruption
                with self.assertRaises(ValueError):
                    self.dispatch()
                self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))

    def test_agentd_complete_runtime_plan_precedes_unchanged_package_suite(self):
        self.select("codex-hepta-agentd")
        expected = [
            {
                "package": "codex-cli",
                "manifest": "cli/Cargo.toml",
                "binaries": ["codex"],
            },
            {
                "package": "codex-hepta-agentd",
                "manifest": "hepta-agentd/Cargo.toml",
                "binaries": [
                    "codex-hepta-agentd",
                    "hepta-authority-host",
                    "hepta-dev-memory-owner",
                ],
            },
            {
                "package": "codex-hepta-infer-worker-host",
                "manifest": "hepta-infer-worker-host/Cargo.toml",
                "binaries": ["hepta-infer-worker", "hepta-joint-propose"],
            },
        ]
        self.assertEqual(self.runtime.binary_plan(["codex-hepta-agentd"]), expected)
        status, result = self.dispatch()
        self.assertEqual(status, 0)
        self.assertEqual(result["packages"], ["codex-hepta-agentd"])
        self.assertEqual(result["execution_shard"]["packages"], ["codex-hepta-agentd"])
        self.assertFalse(result["full_workspace"])
        self.assertEqual(
            self.calls[-1], ["just", "test", "--locked", "-p", "codex-hepta-agentd"]
        )
        self.assertEqual(
            result["test_binary_builds"], self.runtime.build_commands(expected)
        )
        artifacts = result["runtime_binary_artifacts"]
        self.assertEqual(
            {(row["package"], row["target"]) for row in artifacts},
            {
                (row["package"], binary)
                for row in expected
                for binary in row["binaries"]
            },
        )
        self.assertEqual(len(artifacts), 6)
        for artifact in artifacts:
            for name in {artifact["target"], artifact["target"].replace("-", "_")}:
                self.assertEqual(
                    self.test_environment["CARGO_BIN_EXE_" + name], artifact["path"]
                )
            self.assertEqual(
                artifact["sha256"], self.runtime.file_digest(Path(artifact["path"]))
            )
        codex = next(row for row in artifacts if row["target"] == "codex")
        self.assertEqual(
            self.test_environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"], codex["path"]
        )
        self.assertEqual(
            [command[:2] for command in self.calls],
            [["cargo", "metadata"]] + [["cargo", "build"]] * 3 + [["just", "test"]],
        )

    def test_agentd_each_wrong_runtime_artifact_prevents_test_dispatch(self):
        self.select("codex-hepta-agentd")
        original_native = self.native
        required = (
            "codex",
            "codex-hepta-agentd",
            "hepta-authority-host",
            "hepta-dev-memory-owner",
            "hepta-infer-worker",
            "hepta-joint-propose",
        )
        for binary in required:
            for corruption in ("owner", "source", "harness", "missing", "outside"):
                with self.subTest(binary=binary, corruption=corruption):

                    def native(command, **kwargs):
                        result = original_native(command, **kwargs)
                        if command[:2] != ["cargo", "build"]:
                            return result
                        records = []
                        for line in result.stdout.splitlines():
                            artifact = json.loads(line)
                            if artifact["target"]["name"] == binary:
                                if corruption == "missing":
                                    continue
                                if corruption == "owner":
                                    artifact["package_id"] = "unrelated-owner"
                                elif corruption == "source":
                                    artifact["target"]["src_path"] += ".unrelated"
                                elif corruption == "harness":
                                    artifact["profile"]["test"] = True
                                elif corruption == "outside":
                                    outside = (
                                        self.root / "outside-agentd-target" / binary
                                    )
                                    outside.parent.mkdir(exist_ok=True)
                                    outside.write_bytes(b"outside compiler output")
                                    artifact["executable"] = str(outside)
                            records.append(json.dumps(artifact))
                        return subprocess.CompletedProcess(
                            command, result.returncode, "\n".join(records) + "\n"
                        )

                    with patch.object(self, "native", side_effect=native):
                        with self.assertRaises(ValueError):
                            self.dispatch()
                    self.assertFalse(
                        any(cmd[:2] == ["just", "test"] for cmd in self.calls)
                    )

    def test_agentd_declared_owner_manifest_cannot_move_outside_workspace(self):
        self.select("codex-hepta-agentd")
        for owner in (
            "codex-cli",
            "codex-hepta-agentd",
            "codex-hepta-infer-worker-host",
        ):
            with self.subTest(owner=owner):
                package = next(
                    row for row in self.metadata["packages"] if row["name"] == owner
                )
                original = package["manifest_path"]
                package["manifest_path"] = str(
                    self.root / "unrelated" / owner / "Cargo.toml"
                )
                try:
                    with self.assertRaises(ValueError):
                        self.dispatch()
                    self.assertFalse(
                        any(cmd[:2] == ["just", "test"] for cmd in self.calls)
                    )
                finally:
                    package["manifest_path"] = original

    def test_agentd_environment_rebinds_original_alias_and_rechecks_every_binary(self):
        plan = self.runtime.binary_plan(["codex-hepta-agentd"])
        with (
            patch.object(subprocess, "run", side_effect=self.native),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            artifacts = self.runtime.build_binaries(self.root / "codex-rs", plan)
        self.assertEqual(len(artifacts), 6)
        inherited = {
            "HEPTA_COGNITIVE_TEST_CODEX_EXE": "/unverified/codex",
            "CARGO_BIN_EXE_codex": "/unverified/codex",
            "UNRELATED": "retained",
        }
        environment = self.runtime.test_environment(
            artifacts, ["codex-hepta-agentd"], inherited
        )
        codex = next(row for row in artifacts if row["target"] == "codex")
        self.assertEqual(environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"], codex["path"])
        self.assertEqual(environment["CARGO_BIN_EXE_codex"], codex["path"])
        self.assertEqual(environment["UNRELATED"], "retained")
        self.assertEqual(
            inherited["HEPTA_COGNITIVE_TEST_CODEX_EXE"], "/unverified/codex"
        )
        for artifact in artifacts:
            with self.subTest(binary=artifact["target"]):
                path = Path(artifact["path"])
                original = path.read_bytes()
                path.write_bytes(original + b"\nchanged after the build")
                try:
                    with self.assertRaises(ValueError):
                        self.runtime.test_environment(
                            artifacts, ["codex-hepta-agentd"], inherited
                        )
                finally:
                    path.write_bytes(original)

    def test_agentd_and_existing_consumers_deduplicate_only_runtime_builds(self):
        plan = self.runtime.binary_plan(
            ["codex-hepta-agentd", "codex-hepta-infer-worker-host", "codex-core"]
        )
        actual = [
            (row["package"], binary) for row in plan for binary in row["binaries"]
        ]
        self.assertEqual(len(actual), len(set(actual)))
        self.assertEqual(
            set(actual),
            {
                ("codex-cli", "codex"),
                ("codex-code-mode-host", "codex-code-mode-host"),
                ("codex-hepta-agentd", "codex-hepta-agentd"),
                ("codex-hepta-agentd", "hepta-authority-host"),
                ("codex-hepta-agentd", "hepta-dev-memory-owner"),
                ("codex-hepta-infer-worker-host", "hepta-infer-worker"),
                ("codex-hepta-infer-worker-host", "hepta-joint-propose"),
                ("codex-rmcp-client", "test_stdio_server"),
                ("codex-rmcp-client", "test_streamable_http_server"),
            },
        )
        self.assertTrue(
            all(
                "--tests" not in command and "--all-targets" not in command
                for command in self.runtime.build_commands(plan)
            )
        )

    def test_full_workspace_keeps_the_intact_test_command_and_binds_infer(self):
        self.select("codex-core")
        status, result = self.dispatch(full=True)
        self.assertEqual(status, 0)
        self.assertEqual(self.calls[-1], ["just", "test", "--locked", "--workspace"])
        codex = next(
            a for a in result["runtime_binary_artifacts"] if a["target"] == "codex"
        )
        self.assertEqual(
            self.test_environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"], codex["path"]
        )
        status, result = self.dispatch(full=True, shard=1)
        self.assertEqual((status, self.calls), (0, []))
        self.assertNotIn("test_binary_builds", result)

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
        for code, expected in ((23, 23), (-9, 137)):
            with self.subTest(code=code):
                self.build_code = code
                status, result = self.dispatch()
                self.assertEqual(status, expected)
                self.assertNotIn("runtime_binary_artifacts", result)
                self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))

    def test_dirty_preparation_preserves_build_failure_and_stops_success(self):
        self.select("codex-rmcp-client")
        original_native = self.native
        source = "codex-rs/rmcp-client/src/lib.rs"

        def native(command, **kwargs):
            result = original_native(command, **kwargs)
            if command[:2] == ["cargo", "build"]:
                self.fixture.write(source, "// fixture changed during preparation\n")
            return result

        for code, expected in ((23, 23), (-9, 137), (0, 1)):
            with self.subTest(code=code):
                self.fixture.write(source, "// selected change\n")
                self.build_code = code
                errors = io.StringIO()
                with (
                    patch.object(self, "native", side_effect=native),
                    contextlib.redirect_stderr(errors),
                ):
                    status, result = self.dispatch()
                self.assertEqual(
                    (
                        status,
                        any(cmd[:2] == ["just", "test"] for cmd in self.calls),
                        "runtime_binary_artifacts" in result,
                    ),
                    (expected, False, False),
                )
                diagnostic = json.loads(errors.getvalue().splitlines()[-1])
                self.assertEqual(
                    (
                        diagnostic["kind"],
                        diagnostic["source_unchanged"],
                        diagnostic["preparation_failed"],
                    ),
                    ("runtime_binary_source_check", False, code != 0),
                )

    def test_preparation_dispatch_error_stops_suite(self):
        self.select("codex-rmcp-client")
        original_native = self.native

        def native(command, **kwargs):
            if command[:2] == ["cargo", "build"]:
                raise OSError(errno.EACCES, "fixture compiler dispatch denied")
            return original_native(command, **kwargs)

        errors = io.StringIO()
        with (
            patch.object(self, "native", side_effect=native),
            contextlib.redirect_stderr(errors),
        ):
            status, result = self.dispatch()
        self.assertEqual(status, 2)
        self.assertNotIn("runtime_binary_artifacts", result)
        self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))
        diagnostic = json.loads(errors.getvalue())
        self.assertEqual(
            (diagnostic["kind"], diagnostic["status"], diagnostic["exit_code"]),
            ("runtime_binary_preparation", "failed", 2),
        )

    def test_source_check_io_failure_cannot_start_suite_or_mask_build_failure(self):
        self.select("codex-rmcp-client")
        original_git = ci.git
        for code, expected in ((0, 2), (23, 23)):
            with self.subTest(code=code):
                self.build_code = code
                checks = 0

                def git(root, *args):
                    nonlocal checks
                    if args[:3] == ("diff", "--no-ext-diff", "--quiet"):
                        checks += 1
                        if checks == 2:
                            raise OSError(errno.EACCES, "fixture source check denied")
                    return original_git(root, *args)

                errors = io.StringIO()
                with (
                    patch.object(ci, "git", side_effect=git),
                    contextlib.redirect_stderr(errors),
                ):
                    status, result = self.dispatch()
                self.assertEqual(status, expected)
                self.assertNotIn("runtime_binary_artifacts", result)
                self.assertFalse(any(cmd[:2] == ["just", "test"] for cmd in self.calls))
                diagnostic = json.loads(errors.getvalue().splitlines()[-1])
                self.assertEqual(
                    (diagnostic["source_unchanged"], diagnostic["preparation_failed"]),
                    (None, code != 0),
                )

    def test_recorded_builds_keep_separate_records_and_the_original_test_command(self):
        self.select("codex-core")
        output = self.root.parent / "runtime-test-record.json"
        record_path = output.resolve()
        status, result = self.dispatch(record_output=output)
        self.assertEqual(status, 0)
        commands = [cmd for cmd in self.calls if cmd[0] == sys.executable]
        self.assertEqual(len(commands), 4)
        self.assertEqual(
            [cmd[3] for cmd in commands],
            [str(record_path) + f".runtime-build-{index}" for index in range(3)]
            + [str(record_path)],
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


if __name__ == "__main__":
    unittest.main()
