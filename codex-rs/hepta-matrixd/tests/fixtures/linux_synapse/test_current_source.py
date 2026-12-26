"""Synthetic Git/graph tests for the current producer; never a Rust or Synapse receipt."""

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from .commands import Commands
from .files import describe, read_json
from .source import PortGuard, load_verified_helper, prepare_source, restore_source


class CurrentSourceCandidate(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-current-source-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "repo"
        self.root.mkdir()
        repo = Path(__file__).resolve().parents[5]
        helper_name = "scripts/hepta_synapse_source_candidate.py"
        self.common = load_verified_helper(
            (repo / helper_name).read_bytes(), repo / helper_name)
        self.helper = self.root / helper_name
        self.helper.parent.mkdir()
        shutil.copyfile(repo / helper_name, self.helper)
        self.helper.chmod(0o644)
        self.recipe = {
            "schema": "hepta.synapse.current-source-policy.v1",
            "expected_packages": [{
                "name": "example", "version": "1.0.0", "source": "path",
                "manifest_path": "codex-rs/example/Cargo.toml",
                "required_features": ["checked"],
            }],
            "forbidden_packages": ["pin-utils"],
            "workspace_features": {
                "codex-hepta-matrixd": ["real-synapse-e2e"],
                "codex-hepta-matrix-sdk": ["qualification-failpoints"],
            },
            "qualification": "source_and_locked_graph_only",
        }
        policy = self.root / self.common.RECIPE
        policy.parent.mkdir(parents=True)
        policy.write_text(json.dumps(self.recipe))
        policy.chmod(0o644)
        files = {
            "codex-rs/Cargo.toml": '[workspace]\nmembers=["example","hepta-matrixd","hepta-matrix-sdk"]\n',
            "codex-rs/Cargo.lock": (
                'version=4\n[[package]]\nname="example"\nversion="1.0.0"\n'
                '[[package]]\nname="codex-hepta-matrixd"\nversion="0.0.0"\n'
                '[[package]]\nname="codex-hepta-matrix-sdk"\nversion="0.0.0"\n'
            ),
            "MODULE.bazel.lock": "{}\n",
            "payload.bin": "tracked binary fixture\n",
        }
        bound = (
            *self.common.POLICIES, "justfile", "scripts/run-nextest.py",
            "codex-rs/.config/nextest.toml",
            "codex-rs/hepta-matrixd/tests/real_synapse_e2e.rs",
            "codex-rs/hepta-matrixd/tests/fixtures/run-hermetic-synapse-linux.py",
            "codex-rs/hepta-matrixd/tests/fixtures/run-hermetic-synapse.sh",
            "codex-rs/hepta-matrixd/tests/fixtures/synapse-loopback-proxy.py",
        )
        files.update({name: "# synthetic fixture; not compiled or qualified\n" for name in bound})
        self.metadata = {
            "version": 1, "workspace_root": str(self.root / "codex-rs"),
            "workspace_members": [], "packages": [], "resolve": {"nodes": []},
        }
        for name, directory, version, features in (
            ("example", "example", "1.0.0", ["checked"]),
            ("codex-hepta-matrixd", "hepta-matrixd", "0.0.0", ["real-synapse-e2e"]),
            ("codex-hepta-matrix-sdk", "hepta-matrix-sdk", "0.0.0", ["qualification-failpoints"]),
        ):
            manifest = f"codex-rs/{directory}/Cargo.toml"
            files[manifest] = f'[package]\nname="{name}"\nversion="{version}"\n'
            package_id = f"path+file://{self.root}/codex-rs/{directory}#{version}"
            self.metadata["workspace_members"].append(package_id)
            self.metadata["packages"].append({
                "name": name, "version": version, "source": None, "id": package_id,
                "manifest_path": str(self.root / manifest),
            })
            self.metadata["resolve"]["nodes"].append({
                "id": package_id, "features": features, "dependencies": [],
            })
        for name, body in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
            path.chmod(0o644)
        (self.root / "inside-link").symlink_to("payload.bin")
        self.git = Path(shutil.which("git")).resolve()
        self.environment = {
            "PATH": "/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_OPTIONAL_LOCKS": "0",
            "GIT_AUTHOR_NAME": "synthetic test", "GIT_AUTHOR_EMAIL": "test@invalid",
            "GIT_COMMITTER_NAME": "synthetic test", "GIT_COMMITTER_EMAIL": "test@invalid",
        }
        self.commands = Commands(
            self.base / "setup-commands",
            {"git": {"path": str(self.git), **describe(self.git)}},
            self.environment, self.root,
        )
        for label, arguments in (
            ("init", ["init"]), ("add", ["add", "."]),
            ("commit", ["commit", "-m", "synthetic source-only fixture"]),
        ):
            self.commands.run("git", arguments, label=label)
        self.source = self.commands.text("git", ["rev-parse", "HEAD"], label="source")
        self.guard = self.new_guard("seal")
        self.artifact = self.base / "producer"
        self.artifact.mkdir()
        source_files = self.common.source_files(self.guard, self.source)
        self.record = {
            "schema": self.common.SCHEMA, "status": "candidate_generated",
            "source_mode": "integrated", "source_commit": self.source,
            "source_tree": self.commands.text("git", ["rev-parse", "HEAD^{tree}"], label="tree"),
            "promotion_allowed": False, "changed_paths": [],
            "original_dependency_policy_unchanged": True,
            "github_run_id": os.environ.get("GITHUB_RUN_ID"),
            "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "policy_inputs": self.common.describe(self.root, self.common.POLICIES),
            "lock_inputs": self.common.describe(self.root, self.common.LOCKS),
            "recipe_sha256": self.common.checksum(policy), "files": source_files,
        }
        for name in ("source.patch", "candidate.patch"):
            (self.artifact / name).write_bytes(b"")
        shutil.copyfile(policy, self.artifact / "recipe.json")
        self.common.write_json(self.artifact / "source-files.json", source_files)
        self.common.write_json(self.artifact / "metadata.json", self.metadata)
        self.common.write_json(self.artifact / "integration.json", {
            "schema": "hepta.synapse.committed-source.v1",
            **{key: self.record[key] for key in (
                "source_commit", "source_tree", "recipe_sha256", "policy_inputs", "lock_inputs",
            )},
            "promotion_allowed": False,
        })
        self.record["artifacts"] = self.common.describe(self.artifact, self.common.ARTIFACTS)
        self.record["integration"] = {
            "manifest_sha256": self.record["artifacts"]["integration.json"]["sha256"],
            "source_policy_path": self.common.RECIPE,
        }
        # This is deliberately synthetic consumer input, not an executed Cargo receipt.
        tool = {"path": "/synthetic/cargo", "bytes": 1, "sha256": "1" * 64}
        self.record["tools"] = {"cargo": tool}
        self.record["commands"] = [{
            "label": "locked-metadata", "tool": tool, "exit_code": 0,
            "arguments": self.common.metadata_arguments(self.root),
            "stdout": {"path": "synthetic-metadata.stdout", **describe(self.artifact / "metadata.json")},
            "tools_unchanged": True,
        }]
        self.seal()

    def new_guard(self, name):
        output = self.base / name
        output.mkdir()
        commands = Commands(
            output / "commands", {"git": {"path": str(self.git), **describe(self.git)}},
            self.environment, self.root,
        )
        return PortGuard(self.root, output, commands)

    def seal(self):
        path = self.artifact / "RESULT.json"
        path.write_text(json.dumps(self.record))
        self.result_sha = self.common.checksum(path)

    def restore(self, name):
        guard = self.new_guard(name)
        return self.common.restore_candidate(
            guard, self.artifact, self.result_sha, self.source)

    def test_current_candidate_roundtrip_preserves_tree_and_original_index(self):
        output = self.base / "restore"
        output.mkdir()
        tree = restore_source(
            self.root, self.artifact, self.result_sha, self.source,
            output, self.commands,
        )
        original_index = describe(self.root / ".git/index")
        evidence = self.base / "private-source"
        evidence.mkdir()
        seal = prepare_source(
            self.root, self.artifact, self.result_sha, self.source,
            self.base / "qualified", evidence, self.commands,
        )
        self.assertEqual(tree, seal["candidate_tree"])
        self.assertEqual(seal["qualification_tree"], self.record["source_tree"])
        self.assertEqual(describe(self.root / ".git/index"), original_index)
        self.assertTrue(seal["original_head_unchanged"])
        self.assertFalse(seal["promotion_allowed"])
        self.assertEqual({x["tool"] for x in self.commands.records}, {"git"})
        self.assertEqual(read_json(evidence / "producer/source-files.json"), self.record["files"])
        self.assertEqual(read_json(evidence / "producer/metadata.json"), self.metadata)

    def test_changed_lock_policy_and_vendor_are_rejected_without_rewrite(self):
        for index, name in enumerate(("codex-rs/Cargo.lock", "codex-rs/deny.toml", "codex-rs/example/Cargo.toml")):
            path = self.root / name
            original = path.read_bytes()
            changed = original + b"# unreviewed change\n"
            path.write_bytes(changed)
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "changed"):
                self.restore(f"changed-source-{index}")
            self.assertEqual(path.read_bytes(), changed)
            path.write_bytes(original)

    def test_executable_mode_drift_is_rejected(self):
        (self.root / "payload.bin").chmod(0o755)
        with self.assertRaises(ValueError):
            self.restore("changed-mode")

    def test_extra_ignored_compile_input_is_rejected(self):
        with (self.root / ".git/info/exclude").open("a") as stream:
            stream.write("\nextra-input\n")
        (self.root / "extra-input").write_text("not part of the committed source")
        self.assertEqual(
            self.commands.text(
                "git", ["status", "--porcelain=v1"], label="ignored-input-hidden"),
            "",
        )
        with self.assertRaisesRegex(ValueError, "untracked or ignored"):
            self.restore("extra-input")

    def test_metadata_feature_source_and_outside_path_are_rejected(self):
        self.common.validate_graph(self.root, self.recipe, self.metadata)
        for mutation in ("feature", "source", "outside"):
            value = copy.deepcopy(self.metadata)
            if mutation == "feature":
                value["resolve"]["nodes"][0]["features"] = []
            elif mutation == "source":
                value["packages"][0]["source"] = "registry+https://invalid.example/index"
            else:
                value["packages"][0]["manifest_path"] = "/outside/Cargo.toml"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.common.validate_graph(self.root, self.recipe, value)

    def test_cross_workflow_attempt_is_rejected(self):
        self.record.update(github_run_id="123", github_run_attempt="1")
        self.seal()
        with patch.dict(os.environ, {"GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}):
            with self.assertRaisesRegex(ValueError, "workflow"):
                self.restore("wrong-attempt")

    def test_duplicate_result_field_is_rejected(self):
        path = self.artifact / "RESULT.json"
        original = path.read_text()
        path.write_text('{"schema":"duplicate",' + original[1:])
        self.result_sha = self.common.checksum(path)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            self.restore("duplicate-json")

    def test_nonempty_delta_and_failed_metadata_cannot_be_accepted(self):
        original_record = copy.deepcopy(self.record)
        for mutation in ("delta", "metadata"):
            self.record = copy.deepcopy(original_record)
            (self.artifact / "candidate.patch").write_bytes(b"")
            if mutation == "delta":
                (self.artifact / "candidate.patch").write_bytes(b"unreviewed overlay")
                self.record["artifacts"]["candidate.patch"] = describe(self.artifact / "candidate.patch")
            else:
                self.record["commands"][0]["exit_code"] = 37
            self.seal()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.restore("wrong-" + mutation)

    def test_producer_command_failure_retains_actual_exit_and_logs(self):
        python = Path(sys.executable).resolve()
        runner = self.common.Recorder(
            self.root, self.base / "failed-producer",
            {"git": self.git, "cargo": python, "rustc": python},
        )
        with self.assertRaisesRegex(ValueError, "command failed"):
            runner.run("intentional-failure", [
                "cargo", "-c", "import sys; print('owned test failure'); sys.exit(37)",
            ])
        result = read_json(runner.output / "RESULT.json")
        self.assertNotEqual(result["status"], "candidate_generated")
        self.assertEqual(result["commands"][-1]["exit_code"], 37)
        self.assertTrue(result["commands"][-1]["tools_unchanged"])
        stdout = runner.output / result["commands"][-1]["stdout"]["path"]
        self.assertEqual(stdout.read_text(), "owned test failure\n")

    def test_producer_rejects_explicit_empty_and_nonempty_environment_overrides(self):
        python = Path(sys.executable).resolve()
        tools = {"git": self.git, "cargo": python, "rustc": python}
        names = (
            "RUSTC", "RUSTDOC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
            "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTC_WRAPPER",
            "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS",
            "CARGO_ENCODED_RUSTFLAGS", "LD_PRELOAD", "LD_LIBRARY_PATH",
            "CARGO_PROFILE_DEV_DEBUG",
            "CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_RUSTFLAGS",
            "CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER",
        )
        original = self.common.source_files(self.guard, self.source)
        for index, name in enumerate(names):
            for suffix, value in (("empty", ""), ("set", "unreviewed")):
                output = self.base / f"environment-{index}-{suffix}"
                with (
                    self.subTest(name=name, value=value),
                    patch.dict(os.environ, {name: value}, clear=True),
                    patch("subprocess.run") as subprocess_run,
                    self.assertRaisesRegex(ValueError, "Inherited compiler/loader override"),
                ):
                    self.common.Recorder(self.root, output, tools)
                subprocess_run.assert_not_called()
                self.assertFalse((output / "RESULT.json").exists())
        self.assertEqual(self.common.source_files(self.guard, self.source), original)

    def test_producer_rejects_explicit_empty_compiler_configuration_keys(self):
        cargo_home = self.base / "private-cargo-home"
        cargo_home.mkdir()
        directories = (self.root / ".cargo", self.root / "codex-rs/.cargo", cargo_home)
        declarations = [
            ("build", name) for name in ("rustc", "rustc-wrapper", "rustc-workspace-wrapper")
        ] + [
            ("env", name) for name in (
                "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTC_WRAPPER",
                "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
            )
        ]
        with patch.dict(os.environ, {"CARGO_HOME": str(cargo_home)}, clear=True):
            for directory in directories:
                directory.mkdir(parents=True, exist_ok=True)
                for filename in ("config", "config.toml"):
                    path = directory / filename
                    for table, name in declarations:
                        for value in ("", "unreviewed"):
                            raw = f'[{table}]\n{name} = {json.dumps(value)}\n'.encode()
                            path.write_bytes(raw)
                            with (
                                self.subTest(path=str(path), table=table, name=name, value=value),
                                self.assertRaisesRegex(ValueError, "Cargo configuration overrides"),
                            ):
                                self.common.compiler_config_inputs(self.root)
                            self.assertEqual(path.read_bytes(), raw)
                            path.unlink()
            path = cargo_home / "config.toml"
            path.write_text("[net]\noffline = true\n")
            self.assertEqual(
                self.common.compiler_config_inputs(self.root),
                {str(path): describe(path)},
            )


    def test_committed_policy_rejects_retired_keyring_facades(self):
        repo = Path(__file__).resolve().parents[5]
        committed = self.common.load_recipe(repo)
        expected = {item["name"]: item for item in committed["expected_packages"]}
        self.assertNotIn("keyring", expected)
        self.assertEqual(expected["keyring-core"]["version"], "1.0.0")
        self.assertEqual(expected["keyring-core"]["source"], "registry")
        self.assertEqual(
            expected["zbus-secret-service-keyring-store"]["required_features"],
            ["crypto-rust"],
        )
        self.assertIn("keyring", committed["forbidden_packages"])
        recipe = copy.deepcopy(self.recipe)
        recipe["forbidden_packages"] = committed["forbidden_packages"]
        self.common.validate_graph(self.root, recipe, self.metadata)
        lock = self.root / "codex-rs/Cargo.lock"
        original = lock.read_bytes()
        registry = "registry+https://github.com/rust-lang/crates.io-index"
        try:
            for version in ("3.6.3", "4.2.0"):
                for metadata_has_facade in (False, True):
                    value = copy.deepcopy(self.metadata)
                    package_id = f"{registry}#keyring@{version}"
                    changed = original + (
                        f'[[package]]\nname="keyring"\nversion="{version}"\n'
                        f'source="{registry}"\nchecksum="{"1" * 64}"\n'
                    ).encode()
                    lock.write_bytes(changed)
                    if metadata_has_facade:
                        value["packages"].append({
                            "name": "keyring", "version": version, "source": registry,
                            "id": package_id, "manifest_path": "/registry/keyring/Cargo.toml",
                        })
                        value["resolve"]["nodes"].append({
                            "id": package_id, "features": ["v1"], "dependencies": [],
                        })
                    original_metadata = copy.deepcopy(value)
                    with (
                        self.subTest(version=version, metadata_has_facade=metadata_has_facade),
                        self.assertRaisesRegex(ValueError, "Retired forbidden package reappeared"),
                    ):
                        self.common.validate_graph(self.root, recipe, value)
                    self.assertEqual(lock.read_bytes(), changed)
                    self.assertEqual(value, original_metadata)
        finally:
            lock.write_bytes(original)


    def test_committed_policy_matches_active_locked_dependency_identities(self):
        repo = Path(__file__).resolve().parents[5]
        recipe = self.common.load_recipe(repo)
        locked = tomllib.loads((repo / "codex-rs/Cargo.lock").read_text())["package"]
        for expected in recipe["expected_packages"]:
            with self.subTest(package=expected["name"]):
                selected = [item for item in locked if item["name"] == expected["name"]]
                self.assertEqual(len(selected), 1)
                self.assertEqual(selected[0]["version"], expected["version"])
                if expected["source"] == "path":
                    self.assertIsNone(selected[0].get("source"))
                    self.assertIsNone(selected[0].get("checksum"))
                else:
                    self.assertTrue(selected[0]["source"].startswith("registry+"))
                    self.assertRegex(selected[0]["checksum"], r"^[0-9a-f]{64}$")

    def test_committed_matrix_policy_follows_workspace_and_locked_edges(self):
        repo = Path(__file__).resolve().parents[5]
        recipe = self.common.load_recipe(repo)
        expected = {item["name"]: item for item in recipe["expected_packages"]}
        workspace = tomllib.loads((repo / "codex-rs/Cargo.toml").read_text())["workspace"]
        adapter = tomllib.loads((repo / "codex-rs/hepta-matrix-sdk/Cargo.toml").read_text())
        locked = tomllib.loads((repo / "codex-rs/Cargo.lock").read_text())["package"]
        sdk = [item for item in locked if item["name"] == "matrix-sdk"]
        sqlite = [item for item in locked if item["name"] == "matrix-sdk-sqlite"]
        self.assertEqual(len(sdk), 1)
        self.assertEqual(len(sqlite), 1)
        self.assertEqual(
            workspace["dependencies"]["matrix-sdk"]["version"],
            "=" + expected["matrix-sdk"]["version"],
        )
        self.assertTrue(
            set(expected["matrix-sdk"]["required_features"])
            <= set(workspace["dependencies"]["matrix-sdk"]["features"])
        )
        self.assertEqual(
            adapter["dev-dependencies"]["matrix-sdk-sqlite"]["version"],
            "=" + expected["matrix-sdk-sqlite"]["version"],
        )
        self.assertEqual(
            [expected[name]["source"] for name in ("matrix-sdk", "matrix-sdk-sqlite")],
            ["registry", "registry"],
        )
        self.assertIsNone(expected["matrix-sdk-sqlite"]["manifest_path"])
        self.assertIn("anymap3", sdk[0]["dependencies"])
        self.assertIn("matrix-sdk-sqlite", sdk[0]["dependencies"])
        self.assertNotIn("anymap2", expected)
        self.assertNotIn("anymap2", {item["name"] for item in locked})

    def test_unused_patch_cannot_satisfy_an_active_package_requirement(self):
        lock = self.root / "codex-rs/Cargo.lock"
        changed = lock.read_bytes() + (
            '[[patch.unused]]\nname="unused-compat"\nversion="1.0.0"\n'
        ).encode()
        lock.write_bytes(changed)
        self.common.validate_graph(self.root, self.recipe, self.metadata)
        recipe = copy.deepcopy(self.recipe)
        recipe["expected_packages"].append({
            "name": "unused-compat",
            "version": "1.0.0",
            "source": "path",
            "manifest_path": "codex-rs/unused-compat/Cargo.toml",
            "required_features": [],
        })
        original_metadata = copy.deepcopy(self.metadata)
        with self.assertRaisesRegex(ValueError, "Expected exactly one reviewed dependency version"):
            self.common.validate_graph(self.root, recipe, self.metadata)
        self.assertEqual(lock.read_bytes(), changed)
        self.assertEqual(self.metadata, original_metadata)



if __name__ == "__main__":
    unittest.main()
