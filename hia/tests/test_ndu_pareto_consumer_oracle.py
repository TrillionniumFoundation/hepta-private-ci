"""Exercise real consumer staging and bindings, with compiler execution mocked.

The generated files are orchestration fixtures, never native ABI qualification.
"""

from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import ndu_pareto_consumer_oracle as oracle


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
        for name in ("ndu_pareto", "ndu_scalarization", "types_fixed", "ndu_aggregation"):
            (self.native / f"libcodex_hia_{name}.a").write_bytes(
                b"Orchestration fixture, not a native archive: " + name.encode())
        self.commands = []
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
        self.assertEqual(staged.read_bytes(), adapter.read_bytes())
        self.assertEqual(
            (work / "current-consumer/src/evaluator.rs").read_bytes(),
            (self.source / "codex-rs/hepta-ndu/src/evaluator.rs").read_bytes())
        expected = {str(path): oracle.sha(path)
                    for path in (adapter, staged, bridge_source, archive)}
        self.assertEqual({path: inputs[path] for path in expected}, expected)
        self.assertEqual(report["consumer_oracle"]["inputs"], inputs)
        commands = dict(self.commands)
        self.assertEqual(list(commands), ["original-build", "bridge-build", "current-build"])
        bridge_flags = [value for flag, value in zip(
            commands["bridge-build"], commands["bridge-build"][1:]) if flag == "--cfg"]
        self.assertIn('feature="ndu-aggregation"', bridge_flags)
        current_links = [value for flag, value in zip(
            commands["current-build"], commands["current-build"][1:]) if flag == "-l"]
        self.assertIn("static=codex_hia_ndu_aggregation", current_links)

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


if __name__ == "__main__":
    unittest.main()
