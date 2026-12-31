"""Controller regression fixtures only; none of these synthetic bytes qualify native execution."""

import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualification_custody as C
import sqlite_durable_session_v6_runtime as CI
import validate as V
import validation_matrix as M


class RuntimeControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo, self.output, self.target = (
            self.root / name for name in ("repo", "out", "native-target")
        )
        (self.repo / "codex-rs").mkdir(parents=True)
        source = self.repo / CI.TEST_SOURCE
        source.parent.mkdir(parents=True)
        source.write_text("// Controller-only test-source identity, never compiled.\n")
        self.output.mkdir()
        self.target.mkdir()
        self.run = V.Run(self.output)
        self.run.summary.update(
            output_root=str(self.output), source_root=str(self.repo)
        )
        self.run.summary["cargo_targets"]["native"] = str(self.target)
        self.config = self.output / "nextest.toml"
        self.store = self.output / "nextest"
        self.config.write_text(
            "[store]\ndir="
            + json.dumps(str(self.store))
            + '\n[profile.local.junit]\npath="junit.xml"\n'
        )
        self.run.summary["external_configuration_hashes"][str(self.config)] = C.sha(
            self.config
        )
        provider = self.output / "reports" / (CI.V6.STAGES[-1] + ".json")
        provider.write_text('{"controller_fixture_only":true}\n')
        root = self.output / CI.V6.ROOT
        package = root / "package"
        (package / "pic/artifacts").mkdir(parents=True)
        for role, filename in CI.ROLE_FILES.items():
            (package / "pic/artifacts" / filename).write_bytes(
                b"controller-only provider role " + role.encode()
            )
        bridge = package / "pic/artifacts" / CI.ROLE_FILES["bridge"]
        self.run.summary["sqlite_durable_session_v6"] = {
            "package": str(package),
            "report": C.identity(provider),
            "bridge": C.identity(bridge),
            "compiled_bridge_sha256": C.sha(bridge),
            "members": CI.P.inventory(root),
            "rust_consumer_qualified": False,
            "production_writer_migrated": False,
        }
        self.executables = {
            CI.PACKAGE: self.target / "unit-tests",
            CI.TEST_BINARY: self.target / "public-api-tests",
        }
        self.helper = self.target / "fixture-helper"
        for path in [*self.executables.values(), self.helper]:
            path.write_bytes(b"\x7fELFsynthetic-controller-only-not-executable-code")
            path.chmod(0o751)
        self.ids = sorted(
            [[CI.TEST_BINARY, name] for name in CI.CASES]
            + [
                [CI.PACKAGE, "sqlite_error_capture::durable::tests::" + name]
                for name in CI.CLASSIFIERS
            ]
        )
        self.inventory = {
            "test-count": len(self.ids),
            "rust-build-meta": {
                "target-directory": str(self.target),
                "non-test-binaries": {
                    "controller-package": [
                        {
                            "name": "fixture-helper",
                            "kind": "bin",
                            "path": "fixture-helper",
                        }
                    ]
                },
            },
            "rust-suites": {
                binary: {
                    "binary-id": binary,
                    "package-name": CI.PACKAGE,
                    "binary-path": str(path),
                    "status": "listed",
                    "testcases": {
                        name: {
                            "kind": "test",
                            "filter-match": {"status": "matches"},
                            "ignored": False,
                        }
                        for selected, name in self.ids
                        if selected == binary
                    },
                }
                for binary, path in self.executables.items()
            },
        }
        self.environment = {
            CI.V6.ENVIRONMENT: str(package),
            "CODEX_HIA_NATIVE_LIB_DIR": str(self.output / "native"),
        }
        self.commands = []
        self.behavior = "success"
        self.dependencies = ()

    def write_runtime_files(self, working):
        for case, roles in zip(CI.CASES, CI.OBSERVATIONS, strict=True):
            directory = working / case
            directory.mkdir()
            result = {
                "schema": "codex.hia.sqlite-v6-public-api.v1",
                "test": case,
                "passed": True,
                "rust_public_api_executed": True,
                "production_writer_migrated": False,
                "hermetic_host_runtime_claimed": False,
                "namespace_id": 1,
                "artifacts": CI.artifact_identities(self.run.summary),
            }
            if self.behavior == "wrong-image" and case == CI.CASES[0]:
                result["artifacts"]["policy"]["sha256"] = "f" * 64
            if self.behavior == "scope-inflation" and case == CI.CASES[0]:
                result["production_writer_migrated"] = True
            if self.behavior == "noninteger-namespace" and case == CI.CASES[0]:
                result["namespace_id"] = True
            if not (self.behavior == "missing-report" and case == CI.CASES[2]):
                (directory / "result.json").write_text(json.dumps(result) + "\n")
            selected = (
                roles[:-1]
                if self.behavior == "missing-observation" and case == CI.CASES[2]
                else roles
            )
            (directory / "observations.jsonl").write_text(
                "".join(
                    json.dumps(
                        {"role": role, "observed": "synthetic controller fixture only"}
                    )
                    + "\n"
                    for role in selected
                )
            )
        for case, name in (
            (CI.CASES[1], "ordinary.sqlite"),
            (CI.CASES[2], "durable.sqlite"),
        ):
            # A header-shaped parser fixture, explicitly not an executed database.
            (working / case / name).write_bytes(
                b"SQLite format 3\x00" + bytes(512 - 16)
            )
        if self.behavior == "changed-environment":
            (working / "environment.json").write_text("{}\n")

    def execute_fixture(self, command, **kwargs):
        self.commands.append(command)
        if command[0] == "cargo":
            self.assertEqual(
                command,
                [
                    *CI.Q.full_inventory_command(CI.PACKAGE, False, self.config),
                    "--features",
                    CI.FEATURE,
                ],
            )
            kwargs["stdout"].write(json.dumps(self.inventory).encode())
        else:
            self.assertEqual(
                command,
                [
                    *V.owner_command(CI.PACKAGE, False, self.config),
                    "--features",
                    CI.FEATURE,
                ],
            )
            self.assertEqual(command[command.index("--run-ignored") + 1], "all")
            self.assertEqual(command[command.index("--no-tests") + 1], "fail")
            self.assertEqual(command[command.index("--retries") + 1], "0")
            self.assertNotIn("-E", command)
            self.assertEqual(
                kwargs["env"][CI.V6.ENVIRONMENT], self.environment[CI.V6.ENVIRONMENT]
            )
            working = Path(kwargs["env"][CI.OUTPUT_ENVIRONMENT])
            self.assertEqual(working, self.output / (CI.RUNTIME + "-files"))
            self.write_runtime_files(working)
            ids = self.ids[:-1] if self.behavior == "missing-execution" else self.ids
            document = ET.Element("testsuites")
            suite = ET.SubElement(
                document,
                "testsuite",
                tests=str(len(ids)),
                failures="0",
                errors="0",
                skipped="0",
            )
            for binary, name in ids:
                ET.SubElement(suite, "testcase", classname=binary, name=name)
            path = self.store / "local/junit.xml"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(ET.tostring(document))
            kwargs["stderr"].write((str(len(ids)) + " passed, 0 skipped\n").encode())
            if self.behavior == "changed-elf":
                path = self.executables[CI.TEST_BINARY]
                path.write_bytes(path.read_bytes() + b"changed")
            if self.behavior == "changed-source":
                path = self.repo / CI.TEST_SOURCE
                path.write_text(path.read_text() + "// changed during execution\n")
            if self.behavior == "changed-pretest":
                path = self.output / CI.RUNTIME_ARCHIVE
                path.write_bytes(path.read_bytes() + b"changed")
            if self.behavior == "command-failure":
                return types.SimpleNamespace(returncode=100)
        return types.SimpleNamespace(returncode=0)

    def execute(self):
        with (
            mock.patch.object(V.subprocess, "run", side_effect=self.execute_fixture),
            mock.patch.object(
                CI.V6,
                "recheck",
                return_value={
                    "source_provider_unchanged": True,
                    "rust_consumer_qualified": False,
                },
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            result = CI.owner_tests(
                self.run,
                self.repo,
                self.config,
                self.environment,
                self.dependencies,
                V.owner_command,
                V.junit_result,
            )
        return result, {row["name"]: row for row in self.run.summary["stages"]}

    def test_complete_original_command_source_elf_and_public_observations_replay(self):
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        self.assertTrue(all(row["status"] == "passed" for row in stages.values()))
        observed = CI.replay_runtime(
            self.repo, self.output, self.run.summary, V.owner_command
        )
        self.assertEqual(observed["executed_test_count"], 11)
        self.assertEqual(observed["public_api_cases"], list(CI.CASES))
        self.assertFalse(observed["production_writer_migrated"])
        self.assertFalse(
            self.run.summary["sqlite_durable_session_v6"]["rust_consumer_qualified"]
        )
        self.assertEqual(len(self.commands), 2)

    def test_matrix_requires_public_runtime_replay_when_declared(self):
        result, _ = self.execute()
        self.assertEqual(result["status"], "passed")
        self.run.summary["plan"] = {
            "complete_consumer_gate_enabled": False,
            "consumer_modes": [],
            "owner_packages": [],
            "reports": {},
            "sqlite_durable_session_v6": True,
            "junit": {
                CI.RUNTIME: {
                    "package": CI.PACKAGE,
                    "mode": "native",
                    "features": [CI.FEATURE],
                    "v6_resource": True,
                }
            },
        }
        with (
            mock.patch.object(CI.V6, "replay") as provider,
            mock.patch.object(
                CI,
                "replay_runtime",
                side_effect=ValueError("actual-v6-runtime-refusal"),
            ) as runtime,
        ):
            with self.assertRaisesRegex(ValueError, "actual-v6-runtime-refusal"):
                M.check_evidence(self.repo, self.output, self.run.summary)
        provider.assert_called_once()
        runtime.assert_called_once()

    def test_original_provider_package_cannot_be_relocated(self):
        summary = copy.deepcopy(self.run.summary)
        summary["sqlite_durable_session_v6"]["package"] = str(
            self.root / "relocated-package"
        )
        with self.assertRaisesRegex(ValueError, "relocated"):
            CI.artifact_identities(summary)

    def test_every_original_and_public_identity_is_mandatory(self):
        for binary, name in self.ids:
            with self.subTest(binary=binary, name=name):
                data = copy.deepcopy(self.inventory)
                del data["rust-suites"][binary]["testcases"][name]
                data["test-count"] -= 1
                path = self.root / "inventory.json"
                path.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "lost an original"):
                    CI.admit_inventory(path)

    def test_required_cases_cannot_be_ignored_or_filtered(self):
        for binary, name in self.ids:
            for change in ("ignored", "filtered"):
                with self.subTest(binary=binary, name=name, change=change):
                    data = copy.deepcopy(self.inventory)
                    row = data["rust-suites"][binary]["testcases"][name]
                    if change == "ignored":
                        row["ignored"] = True
                    else:
                        row["filter-match"] = {"status": "mismatch"}
                    path = self.root / "inventory.json"
                    path.write_text(json.dumps(data))
                    with self.assertRaises(ValueError):
                        CI.admit_inventory(path)

    def test_future_complete_crate_cases_remain_selected(self):
        name = "future_original_ignored_case"
        self.inventory["rust-suites"][CI.PACKAGE]["testcases"][name] = {
            "kind": "test",
            "filter-match": {"status": "matches"},
            "ignored": True,
        }
        self.ids.append([CI.PACKAGE, name])
        self.ids.sort()
        self.inventory["test-count"] += 1
        result, _ = self.execute()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            CI.replay_runtime(
                self.repo, self.output, self.run.summary, V.owner_command
            )["executed_test_count"],
            12,
        )

    def test_incomplete_compilation_blocks_the_actual_runtime(self):
        name = CI.CASES[0]
        del self.inventory["rust-suites"][CI.TEST_BINARY]["testcases"][name]
        self.inventory["test-count"] -= 1
        result, stages = self.execute()
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(stages[CI.RUNTIME + "-compiled-custody"]["status"], "failed")
        self.assertTrue(all(command[0] == "cargo" for command in self.commands))

    def test_failed_provider_blocks_only_its_dependent_runtime(self):
        self.dependencies = ({"name": "provider", "status": "failed"},)
        result, stages = self.execute()
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(all(row["status"] == "blocked" for row in stages.values()))
        self.assertEqual(self.commands, [])

    def test_missing_actual_execution_does_not_pass_inventory_count(self):
        self.behavior = "missing-execution"
        result, _ = self.execute()
        self.assertEqual(result["status"], "failed")
        with self.assertRaisesRegex(ValueError, "did not complete"):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)

    def test_failed_command_still_preserves_its_new_junit_and_files(self):
        self.behavior = "command-failure"
        result, stages = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertIn("execution_junit", stages[CI.RUNTIME + "-posthash"])
        self.assertTrue((self.output / CI.FILES_ARCHIVE).is_file())
        with self.assertRaisesRegex(ValueError, "did not complete"):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)

    def test_missing_public_result_is_preserved_but_not_qualified(self):
        self.behavior = "missing-report"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")
        self.assertIn("runtime_files", stages[CI.RUNTIME + "-posthash"])

    def test_changed_image_is_not_authorized_by_its_own_case_report(self):
        self.behavior = "wrong-image"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_unsupported_product_scope_is_rejected(self):
        self.behavior = "scope-inflation"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_boolean_namespace_is_not_an_integer_observation(self):
        self.behavior = "noninteger-namespace"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_incomplete_actual_observation_sequence_is_rejected(self):
        self.behavior = "missing-observation"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_changed_environment_is_preserved_and_rejected(self):
        self.behavior = "changed-environment"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")
        self.assertIn("runtime_files", stages[CI.RUNTIME + "-posthash"])

    def test_executed_elf_change_is_rejected(self):
        self.behavior = "changed-elf"
        result, stages = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_actual_test_source_change_is_rejected(self):
        self.behavior = "changed-source"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_pretest_archive_change_is_rejected(self):
        self.behavior = "changed-pretest"
        _, stages = self.execute()
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_mandatory_input_deletions_cannot_replay(self):
        result, _ = self.execute()
        self.assertEqual(result["status"], "passed")
        for name in (
            "inventory.json",
            "nextest.toml",
            "provider.json",
            "public-api.rs",
            "environment.json",
        ):
            with self.subTest(name=name):
                summary = copy.deepcopy(self.run.summary)
                stage = next(
                    row
                    for row in summary["stages"]
                    if row["name"] == CI.RUNTIME + "-pretest"
                )
                del stage["result"]["inputs"][name]
                with self.assertRaises(ValueError):
                    CI.replay_runtime(self.repo, self.output, summary, V.owner_command)

    def test_replay_rejects_filtering_and_missing_retained_test_or_helper(self):
        result, _ = self.execute()
        self.assertEqual(result["status"], "passed")
        for mutation in ("filter", "test", "helper"):
            with self.subTest(mutation=mutation):
                summary = copy.deepcopy(self.run.summary)
                stages = {row["name"]: row for row in summary["stages"]}
                if mutation == "filter":
                    stages[CI.RUNTIME]["command"] += ["-E", "test(one_case)"]
                else:
                    bundle = stages[CI.RUNTIME + "-compiled-custody"]["result"][
                        "preserved"
                    ]
                    if mutation == "test":
                        bundle["executables"].pop()
                    else:
                        bundle["non_test_binaries"].clear()
                        bundle["non_test_binary_count"] = 0
                with self.assertRaises(ValueError):
                    CI.replay_runtime(self.repo, self.output, summary, V.owner_command)

    def test_replay_requires_actual_zero_exit_and_exact_output_roles(self):
        result, _ = self.execute()
        self.assertEqual(result["status"], "passed")
        for name in (CI.RUNTIME + "-compiled-custody", CI.RUNTIME):
            for field, replacement in (
                ("returncode", None),
                ("returncode", 1),
                ("returncode", False),
                ("returncode", "0"),
                ("stdout", None),
                ("stdout", "/other/command.stdout"),
                ("stderr", None),
                ("stderr", "/other/command.stderr"),
            ):
                with self.subTest(name=name, field=field, replacement=replacement):
                    summary = copy.deepcopy(self.run.summary)
                    stage = next(
                        row for row in summary["stages"] if row["name"] == name
                    )
                    if replacement is None:
                        del stage[field]
                    else:
                        stage[field] = replacement
                    with self.assertRaises(ValueError):
                        CI.replay_runtime(
                            self.repo, self.output, summary, V.owner_command
                        )

    def test_previous_junit_is_retained_and_cannot_be_reused(self):
        previous = self.store / "local/junit.xml"
        previous.parent.mkdir(parents=True)
        previous.write_text("<controller-only-previous-junit/>\n")
        old = previous.read_bytes()
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        before = stages[CI.RUNTIME + "-pretest"]["result"]
        self.assertIn("previous-junit.xml", before["inputs"])
        retained = Path(before["inputs"]["previous-junit.xml"]["retained"]["path"])
        self.assertEqual(retained.read_bytes(), old)
        self.assertNotEqual(previous.read_bytes(), old)
        self.assertEqual(
            CI.replay_runtime(
                self.repo, self.output, self.run.summary, V.owner_command
            )["executed_test_count"],
            11,
        )


class PlanControls(unittest.TestCase):
    def test_native_runtime_is_required_without_removing_provider_v7_or_original_gates(
        self,
    ):
        base = {
            "domain_abi_modules": [],
            "platform_components": [],
            "owners": [],
            "lock": {"modules": []},
            "sqlite_owned_resource_v7": True,
        }
        for mode in ("default", "native", "all"):
            old = M.plan(base, mode, True)
            current = M.plan({**base, "sqlite_durable_session_v6": True}, mode, True)
            extra = set(CI.V6.STAGES) | {"sqlite-v6-container-lifecycle-controls"}
            if mode != "default":
                extra.update(
                    CI.RUNTIME + suffix
                    for suffix in (
                        "-environment",
                        "-compiled-custody",
                        "-pretest",
                        "",
                        "-posthash",
                    )
                )
                self.assertEqual(
                    current["junit"][CI.RUNTIME],
                    {
                        "package": CI.PACKAGE,
                        "mode": "native",
                        "features": [CI.FEATURE],
                        "v6_resource": True,
                    },
                )
            self.assertEqual(set(current["stages"]) - set(old["stages"]), extra)
            self.assertTrue(set(old["stages"]) <= set(current["stages"]))
            self.assertTrue(set(old["junit"]) <= set(current["junit"]))
            for name, counter in old["reports"].items():
                self.assertEqual(current["reports"][name], counter)

    def test_matrix_cannot_replace_original_provider_replay_with_runtime_claim(self):
        summary = {
            "stages": [],
            "plan": {
                "complete_consumer_gate_enabled": False,
                "consumer_modes": [],
                "owner_packages": [],
                "junit": {},
                "reports": {},
                "sqlite_durable_session_v6": True,
            },
        }
        with mock.patch.object(
            CI.V6, "replay", side_effect=ValueError("original-provider-refused")
        ) as provider:
            with self.assertRaisesRegex(ValueError, "original-provider-refused"):
                M.check_evidence(Path("/repo"), Path("/out"), summary)
        provider.assert_called_once()

    def test_missing_runtime_cannot_replay_as_complete(self):
        with self.assertRaisesRegex(ValueError, "did not complete"):
            CI.replay_runtime(
                Path("/repo"), Path("/out"), {"stages": []}, V.owner_command
            )


if __name__ == "__main__":
    unittest.main()
