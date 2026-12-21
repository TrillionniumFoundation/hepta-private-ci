"""Exercise real consumer staging and bindings, with compiler execution mocked.

The generated files are orchestration fixtures, never native ABI qualification.
"""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ndu_pareto_consumer_oracle as oracle
import ndu_fixed_consumer_oracle as preference


class CurrentPreferenceCompilerReached(Exception):
    """Stop the orchestration test before claiming any preference execution."""


class ConsumerDependencyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-pareto-consumer-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.source = self.directory / "source"
        for relative in ("codex-rs/hepta-ndu/src", "codex-rs/utils/hia-native/src"):
            shutil.copytree(oracle.ROOT / relative, self.source / relative)
        self.native = self.directory / "native"
        self.native.mkdir()
        for name in ("ndu_pareto", "ndu_scalarization", "types_fixed", "ndu_aggregation",
                     "ndu_preference"):
            (self.native / f"libcodex_hia_{name}.a").write_bytes(
                b"Orchestration fixture, not a native archive: " + name.encode())
        self.commands = []
        self.preference_commands = []
        self.preference_inputs = {}
        root_patch = patch.object(oracle, "ROOT", self.source)
        command_patch = patch.object(oracle, "command", side_effect=self.fake_command)
        root_patch.start()
        command_patch.start()
        self.addCleanup(root_patch.stop)
        self.addCleanup(command_patch.stop)

    def fake_command(self, argv, work, stem):
        self.commands.append((stem, argv))
        if stem == "original-build":
            target = Path(argv[argv.index("--target-dir") + 1])
            dependencies = target / "debug/deps"
            dependencies.mkdir(parents=True)
            (dependencies / "libcodex_hepta_types-fixture.rlib").write_bytes(
                b"Orchestration fixture, not a Rust library")
            binary = target / "debug/hia-ndu-pareto-original"
        else:
            binary = Path(argv[argv.index("-o") + 1])
        binary.write_bytes(b"Orchestration fixture, not an executable: " + stem.encode())
        return {"argv": argv, "exit_code": 0}

    def test_current_adapter_is_staged_bound_and_linked(self):
        work = self.directory / "observations"
        report = {}
        _, _, inputs = oracle.build_consumers(work, self.native, report)
        adapter = self.source / "codex-rs/hepta-ndu/src/aggregation_native.rs"
        staged = work / "current-consumer/src/aggregation_native.rs"
        bridge_source = self.source / "codex-rs/utils/hia-native/src/ndu_aggregation.rs"
        archive = self.native / "libcodex_hia_ndu_aggregation.a"
        preference_bridge = self.source / "codex-rs/utils/hia-native/src/ndu_preference.rs"
        preference_archive = self.native / "libcodex_hia_ndu_preference.a"
        self.assertEqual(staged.read_bytes(), adapter.read_bytes())
        self.assertEqual(
            (work / "current-consumer/src/evaluator.rs").read_bytes(),
            (self.source / "codex-rs/hepta-ndu/src/evaluator.rs").read_bytes())
        expected = {str(path): oracle.sha(path)
                    for path in (adapter, staged, bridge_source, archive,
                                 preference_bridge, preference_archive)}
        self.assertEqual({path: inputs[path] for path in expected}, expected)
        self.assertEqual(report["consumer_oracle"]["inputs"], inputs)
        commands = dict(self.commands)
        self.assertEqual(list(commands), ["original-build", "bridge-build", "current-build"])
        bridge_flags = [value for flag, value in zip(
            commands["bridge-build"], commands["bridge-build"][1:]) if flag == "--cfg"]
        self.assertIn('feature="ndu-aggregation"', bridge_flags)
        self.assertIn('feature="ndu-preference"', bridge_flags)
        current_links = [value for flag, value in zip(
            commands["current-build"], commands["current-build"][1:]) if flag == "-l"]
        self.assertIn("static=codex_hia_ndu_aggregation", current_links)
        self.assertIn("static=codex_hia_ndu_preference", current_links)

    def test_missing_current_adapter_refuses_before_native_compilation(self):
        (self.source / "codex-rs/hepta-ndu/src/aggregation_native.rs").unlink()
        report = {}
        with self.assertRaisesRegex(FileNotFoundError, "aggregation_native.rs"):
            oracle.build_consumers(self.directory / "missing-adapter", self.native, report)
        self.assertEqual([stem for stem, _ in self.commands], ["original-build"])
        self.assertNotIn("consumer_oracle", report)

    def test_missing_aggregation_dependency_refuses_before_native_compilation(self):
        dependencies = (
            self.source / "codex-rs/utils/hia-native/src/ndu_aggregation.rs",
            self.native / "libcodex_hia_ndu_aggregation.a",
        )
        for index, dependency in enumerate(dependencies):
            with self.subTest(dependency=dependency.name):
                raw = dependency.read_bytes()
                dependency.unlink()
                self.commands.clear()
                report = {}
                try:
                    with self.assertRaises(FileNotFoundError):
                        oracle.build_consumers(
                            self.directory / f"missing-dependency-{index}", self.native, report)
                finally:
                    dependency.write_bytes(raw)
                self.assertEqual([stem for stem, _ in self.commands], ["original-build"])
                self.assertNotIn("consumer_oracle", report)

    def preference_fixture(self):
        work = self.directory / "policy"
        oracle.build_consumers(work, self.native, {})
        return (work / "original-consumer/target/debug/deps",
                work / "current-consumer/libcodex_utils_hia_native.rlib")

    def reach_preference_compiler(self, work, dependencies, bridge, report):
        real_sha = preference.sha

        def observe_input(path):
            digest = real_sha(path)
            self.preference_inputs[str(path)] = digest
            return digest

        def command(argv, **kwargs):
            self.preference_commands.append(argv)
            if "-o" in argv:
                binary = Path(argv[argv.index("-o") + 1])
                if binary.parent.name == "current":
                    raise CurrentPreferenceCompilerReached
                binary.write_bytes(b"Orchestration fixture, not a Rust executable")
            # A control-flow placeholder; the test stops before comparison.
            return subprocess.CompletedProcess(argv, 0, b"orchestration fixture\n", b"")

        with patch.object(preference, "ROOT", self.source), \
                patch.object(preference, "sha", side_effect=observe_input), \
                patch.object(preference.subprocess, "run", side_effect=command):
            preference.compare_preference_consumers(
                work, self.native, report, dependencies, bridge)

    def test_downstream_preference_stages_and_binds_its_native_adapter(self):
        dependencies, bridge = self.preference_fixture()
        work = self.directory / "preference"
        report = {}
        with self.assertRaises(CurrentPreferenceCompilerReached):
            self.reach_preference_compiler(work, dependencies, bridge, report)
        adapter = self.source / "codex-rs/hepta-ndu/src/preference_native.rs"
        self.assertEqual((work / "current/preference_native.rs").read_bytes(),
                         adapter.read_bytes())
        self.assertEqual((work / "current/preference.rs").read_bytes(),
                         (self.source / "codex-rs/hepta-ndu/src/preference.rs").read_bytes())
        archive = self.native / "libcodex_hia_ndu_preference.a"
        expected = {str(path): oracle.sha(path) for path in (adapter, archive, bridge)}
        self.assertEqual({path: self.preference_inputs[path] for path in expected}, expected)
        current = self.preference_commands[-1]
        self.assertIn('feature="hia-native"', current)
        links = [value for flag, value in zip(current, current[1:]) if flag == "-l"]
        self.assertIn("static=codex_hia_ndu_preference", links)
        policy = dict(self.commands)["current-build"]
        policy_links = [value for flag, value in zip(policy, policy[1:]) if flag == "-l"]
        self.assertEqual(set(links), set(policy_links))
        archives = [self.native / ("lib" + link.removeprefix("static=") + ".a")
                    for link in links]
        self.assertEqual({str(path): self.preference_inputs[str(path)] for path in archives},
                         {str(path): oracle.sha(path) for path in archives})
        self.assertNotIn("preference_consumer", report)

    def test_downstream_preference_refuses_missing_adapter_or_archive(self):
        dependencies, bridge = self.preference_fixture()
        paths = (self.source / "codex-rs/hepta-ndu/src/preference_native.rs",
                 self.native / "libcodex_hia_ndu_preference.a")
        for index, path in enumerate(paths):
            with self.subTest(dependency=path.name):
                raw = path.read_bytes()
                path.unlink()
                report = {}
                try:
                    with self.assertRaises(FileNotFoundError):
                        self.reach_preference_compiler(
                            self.directory / f"missing-preference-{index}",
                            dependencies, bridge, report)
                finally:
                    path.write_bytes(raw)
                self.assertNotIn("preference_consumer", report)


if __name__ == "__main__":
    unittest.main()
