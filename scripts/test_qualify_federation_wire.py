"""The standalone runner must not weaken applicable nextest settings."""

import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import qualify_federation_wire as runner

from qualify_federation_wire import project_nextest_config


CONFIG = """
[profile.default]
retries = 1
slow-timeout = { period = "30s", terminate-after = 2 }

[[profile.default.overrides]]
filter = 'package(present) & test(slow)'
slow-timeout = { period = "60s", terminate-after = 3 }

[[profile.default.overrides]]
filter = 'package(absent) & test(unavailable)'
retries = 2

[profile.local]
inherits = "default"

[test-groups.serial]
max-threads = 1
"""


class NextestProjectionTests(unittest.TestCase):
    def test_only_absent_exact_package_conjunction_is_removed(self):
        text, removed = project_nextest_config(CONFIG, {"present"})
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0]["override"]["retries"], 2)
        before = tomllib.loads(CONFIG)
        after = tomllib.loads(text)
        self.assertEqual(after["profile"]["default"]["retries"], 1)
        self.assertEqual(
            after["profile"]["default"]["slow-timeout"],
            before["profile"]["default"]["slow-timeout"],
        )
        self.assertEqual(
            after["profile"]["default"]["overrides"],
            before["profile"]["default"]["overrides"][:1],
        )
        self.assertEqual(after["profile"]["local"], before["profile"]["local"])
        self.assertEqual(after["test-groups"], before["test-groups"])

    def test_present_graph_preserves_config_bytes(self):
        self.assertEqual(
            project_nextest_config(CONFIG, {"present", "absent"}), (CONFIG, [])
        )

    def test_removing_the_last_profile_override_preserves_its_other_settings(self):
        source = (
            CONFIG
            + """
[[profile.local.overrides]]
filter = 'package(absent) & kind(test)'
retries = 3
"""
        )
        text, removed = project_nextest_config(source, {"present"})
        self.assertEqual(len(removed), 2)
        self.assertEqual(
            tomllib.loads(text)["profile"]["local"], {"inherits": "default"}
        )

    def test_leading_absent_conjunction_does_not_hide_a_live_disjunction(self):
        for predicate in (
            "package(absent) & test(unavailable) | test(present)",
            "package(absent) & (test(unavailable)) | test(present)",
            "package(absent) & (test(unavailable) | test(other)) | test(present)",
            "(package(absent) & test(unavailable)) | test(present)",
        ):
            source = CONFIG.replace("package(absent) & test(unavailable)", predicate)
            with self.subTest(predicate=predicate):
                self.assertEqual(
                    project_nextest_config(source, {"present"}), (source, [])
                )

    def test_absent_package_applies_to_the_whole_inner_disjunction(self):
        source = CONFIG.replace(
            "package(absent) & test(unavailable)",
            "package(absent) & (test(unavailable) | test(present)) & kind(test)",
        )
        _, removed = project_nextest_config(source, {"present"})
        self.assertEqual(len(removed), 1)

    def test_nonexact_or_nonconjunctive_filters_are_not_rewritten(self):
        for predicate in (
            "package(absent) | test(present)",
            "package(absent*) & test(present)",
            "package(~absent) & test(present)",
            "test(present) & package(absent)",
            "package(absent) & test(/unavailable|present/)",
            "package(absent) & (test(unavailable)",
            "package(absent) & test(unavailable))",
            "package(absent) & test(unavailable) || test(present)",
        ):
            source = CONFIG.replace("package(absent) & test(unavailable)", predicate)
            with self.subTest(predicate=predicate):
                self.assertEqual(
                    project_nextest_config(source, {"present"}), (source, [])
                )

    def test_grouped_union_of_absent_packages_is_removed(self):
        predicate = (
            "(package(agentd) & (kind(test) | test(=runtime::writer))) | "
            "(package(worker) & (test(=native::boundary) | test(=batch::full)))"
        )
        source = CONFIG.replace("package(absent) & test(unavailable)", predicate)
        text, removed = project_nextest_config(source, {"present"})
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0]["override"]["filter"], predicate)
        self.assertEqual(
            tomllib.loads(text)["profile"]["default"]["overrides"],
            tomllib.loads(CONFIG)["profile"]["default"]["overrides"][:1],
        )
        for present_arm in ("agentd", "worker"):
            with self.subTest(present_arm=present_arm):
                self.assertEqual(
                    project_nextest_config(source, {"present", present_arm}),
                    (source, []),
                )

    def test_nested_absent_union_keeps_all_other_policy_bytes(self):
        predicate = (
            "(((package(absent) & test(=unavailable))) | "
            "((package(missing) & kind(test)) | (package(other) & test(slow))))"
        )
        source = CONFIG.replace("package(absent) & test(unavailable)", predicate)
        expected, _ = project_nextest_config(CONFIG, {"present"})
        self.assertEqual(project_nextest_config(source, {"present"})[0], expected)

    def test_grouped_union_with_unknown_or_malformed_arm_is_unchanged(self):
        for predicate in (
            "(package(absent) & test(unavailable)) | test(=present)",
            "(package(absent) & test(unavailable)) | (package(~other) & kind(test))",
            "(package(absent) & test(/unavailable|present/)) | (package(other) & kind(test))",
            "(package(absent) & test(unavailable)) || (package(other) & kind(test))",
            "(package(absent) & test(unavailable)) | (package(other) & kind(test)",
            "(package(absent) & test(unavailable)) | !(package(other) & kind(test))",
            "(package(absent) & test(unavailable)) & (package(other) & kind(test))",
        ):
            source = CONFIG.replace("package(absent) & test(unavailable)", predicate)
            with self.subTest(predicate=predicate):
                self.assertEqual(
                    project_nextest_config(source, {"present"}), (source, [])
                )


class QualificationSelectionTests(unittest.TestCase):
    def test_test_phase_runs_canonical_dependency_and_wire_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cargo_root = root / "codex-rs"
            manifest = cargo_root / "hepta-memory-federation-wire/Cargo.toml"
            manifest.parent.mkdir(parents=True)
            lint_policy = '[workspace.lints.rust]\nunsafe_code = "deny"\n'
            manifest.write_text(lint_policy)
            (cargo_root / "Cargo.toml").write_text(lint_policy)
            config = cargo_root / ".config/nextest.toml"
            config.parent.mkdir()
            config.write_text(
                CONFIG.replace(
                    "package(present)", "package(codex-hepta-memory-federation)"
                )
            )
            metadata = {
                "workspace_root": str(manifest.parent),
                "packages": [
                    {"name": "codex-hepta-memory-federation"},
                    {"name": "codex-hepta-memory-federation-wire"},
                ],
            }
            output = root / "qualification"
            with (
                mock.patch.object(runner, "CARGO_ROOT", cargo_root),
                mock.patch.object(runner, "MANIFEST", manifest),
                mock.patch.object(
                    runner.subprocess,
                    "check_output",
                    return_value=json.dumps(metadata),
                ),
                mock.patch.object(runner, "run", return_value="") as run,
            ):
                runner.qualify("test", output)
            commands = [call.args[0] for call in run.call_args_list]
            selections = [
                (
                    command[command.index("-p") + 1] if "-p" in command else None,
                    "--lib" in command,
                )
                for command in commands
            ]
            self.assertEqual(
                selections,
                [("codex-hepta-memory-federation", True), (None, False)],
            )
            for command in commands:
                self.assertEqual(command[:2], ["just", "test"])
                self.assertEqual(
                    command[command.index("--manifest-path") + 1], str(manifest)
                )
                self.assertEqual(
                    command[command.index("--config-file") + 1],
                    str(output / "nextest.toml"),
                )
                self.assertIn("--locked", command)
            projection = json.loads((output / "nextest-projection.json").read_text())
            self.assertTrue(projection["allOtherSettingsUnchanged"])
            self.assertEqual(len(projection["removedAbsentPackageOverrides"]), 1)


if __name__ == "__main__":
    unittest.main()
