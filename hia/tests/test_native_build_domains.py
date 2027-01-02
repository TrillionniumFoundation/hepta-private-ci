"""Regressions for domain separation; fixtures here never qualify native output."""

import argparse
import ast
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import native_build_domains as domains
import build_profiles as profiles


def arguments(root):
    repo = root / "source"
    values = {
        "repo": repo,
        "output": root / "full",
        "hepta_root": root / "compiler",
        "selected_profile": root / "profile",
        "selected_profile_sha256": "a" * 64,
        "consumer_mode": "native",
        "rustc": root / "rustc",
        "native_source_producer": root / "cold/selection.json",
        "native_source_preparation": root / "cold",
        "default_target_dir": root / "default-target",
        "native_target_dir": root / "native-target",
        "operations_original_workspace": root / "operations-original",
        "ndu_original_workspace": root / "ndu-original",
        "original_sha2_custody_archive": root / "original-sha2.crate",
    }
    values.update(
        {
            flag.replace("-", "_"): repo
            / "hia"
            / (flag.replace("-", "_") + ".selection.json")
            for flag in domains.BACKENDS
        }
    )
    return argparse.Namespace(**values)


def protocol_fixture():
    # This tests the reader's refusal boundaries, not a built native artifact.
    expected = {
        "source": {"commit": "1" * 40, "tree": "2" * 40, "files": {}},
        "modules": ["seek_sequence", "token_budget"],
        "platform_components": ["fd_transfer", "fd_sync"],
        "profile": profiles.NATIVE_PROFILE,
    }
    record = {
        "schema": domains.SELECTED_SCHEMA,
        "status": "passed",
        "consumer_mode": "native",
        "profile": profiles.NATIVE_PROFILE,
        "source_profile_sha256": profiles.sha(profiles.canonical(expected)),
        "source": expected["source"],
        "modules": expected["modules"],
        "platform_components": expected["platform_components"],
        "consumer_tests_executed_in_this_domain": False,
        "profile_root": "/fixture/profile",
        "output_root": "/fixture/output",
        "hepta_root": "/fixture/compiler",
        "preparation_root": "/fixture/preparation",
        "python": "/fixture/python",
        "rustc": {
            "path": "/fixture/rustc",
            "sha256": "3" * 64,
            "version": "unit fixture",
        },
        "artifacts": {"fixture": {"bytes": 1, "sha256": "4" * 64}},
        "native_source_identity": {
            "pin": {"revision": "5" * 40, "tree": "6" * 40, "status": ""}
        },
        **{key: False for key in domains.FLAGS},
    }
    selections = {
        flag: Path(record["profile_root"])
        / "hia"
        / (flag.replace("-", "_") + ".selection.json")
        for flag in domains.BACKENDS
    }
    commands = {
        "native-build": domains.build_command(
            Path(record["profile_root"]),
            Path(record["output_root"]) / "native",
            Path(record["hepta_root"]),
            Path(record["preparation_root"]),
            selections,
            record["python"],
        ),
        **{
            row[0]: domains.gate_command(
                Path(record["profile_root"]),
                Path(record["output_root"]),
                Path(record["hepta_root"]),
                record["rustc"]["path"],
                row,
                record["python"],
            )
            for row in domains.GATES
        },
    }
    record["stages"] = [
        {
            "name": name,
            "status": "passed",
            **(
                {"command": commands[name], "returncode": 0} if name in commands else {}
            ),
        }
        for name in domains.STAGES
    ]
    return expected, record


class DomainProtocolTests(unittest.TestCase):
    def test_full_command_keeps_original_consumers_targets_and_oracles(self):
        args = arguments(Path("/fixture"))
        command = domains.full_command(args.repo, args)
        self.assertEqual(
            command[:3], [sys.executable, "-B", "/fixture/source/hia/validate.py"]
        )
        for key in (
            "consumer-mode",
            "default-target-dir",
            "native-target-dir",
            "operations-original-workspace",
            "ndu-original-workspace",
            "original-sha2-custody-archive",
            "rustc",
        ):
            self.assertEqual(
                command[command.index("--" + key) + 1],
                str(getattr(args, key.replace("-", "_"))),
            )
        for key in (
            "native-source-producer",
            "native-source-preparation",
            *domains.BACKENDS,
        ):
            self.assertNotIn("--" + key, command)

    def test_selected_command_keeps_all_original_backend_choices(self):
        args = arguments(Path("/fixture"))
        command = domains.selected_command(args.repo, args, Path("/fixture/selected"))
        self.assertEqual(
            command[2:4], ["/fixture/profile/hia/native_build_domains.py", "_selected"]
        )
        self.assertEqual(command[command.index("--repo") + 1], "/fixture/source")
        self.assertEqual(command[command.index("--output") + 1], "/fixture/selected")
        for key in (
            "native-source-producer",
            "native-source-preparation",
            *domains.BACKENDS,
        ):
            self.assertEqual(
                command[command.index("--" + key) + 1],
                str(getattr(args, key.replace("-", "_"))),
            )
        self.assertNotIn("--default-target-dir", command)
        self.assertNotIn("--native-target-dir", command)

    def test_gate_inventory_includes_all_original_selected_readers_and_budgets(self):
        expected = (
            "build-receipt",
            "current-admission",
            "native-archive-budget",
            "native-elf-naming-budget",
            "native-elf-remainders-budget",
            "native-elf-shared-budget",
            "native-source-layout-abi",
            "native-link-receipt-abi",
            "fd-build-receipt",
            "fd-sync-build-receipt",
        )
        self.assertEqual(tuple(row[0] for row in domains.GATES), expected)
        self.assertEqual(
            domains.STAGES,
            (
                "native-build",
                "native-source-preparation",
                *expected,
                "profile-readback",
            ),
        )

    def test_protocol_fixture_accepts_only_its_exact_scope(self):
        expected, record = protocol_fixture()
        self.assertIs(domains.admit_selected_record(record, expected, "native"), record)
        for key, value in (
            ("profile", profiles.GNU_PROFILE),
            ("consumer_mode", "default"),
            ("source_profile_sha256", "0" * 64),
            ("modules", ["gaussian_pairwise_frame"]),
            ("platform_components", []),
            ("source", {"tree": "0" * 40}),
        ):
            changed = copy.deepcopy(record)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                domains.admit_selected_record(changed, expected, "native")

    def test_no_qualification_transfer_or_full_toolchain_claim(self):
        expected, record = protocol_fixture()
        for key in (*domains.FLAGS, "consumer_tests_executed_in_this_domain"):
            for value in (True, 0, None):
                changed = copy.deepcopy(record)
                changed[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    domains.admit_selected_record(changed, expected, "native")

    def test_missing_duplicate_failed_or_reordered_gate_refuses(self):
        expected, record = protocol_fixture()
        variants = [
            record["stages"][:-1],
            record["stages"] + record["stages"][:1],
            list(reversed(record["stages"])),
        ]
        failed = copy.deepcopy(record["stages"])
        failed[2]["status"] = "failed"
        variants.append(failed)
        for stages in variants:
            changed = {**record, "stages": stages}
            with self.subTest(stages=len(stages)), self.assertRaises(ValueError):
                domains.admit_selected_record(changed, expected, "native")

    def test_changed_command_or_missing_actual_exit_refuses(self):
        expected, record = protocol_fixture()
        for transform in (
            lambda row: row.pop("command"),
            lambda row: row.pop("returncode"),
            lambda row: row.update(returncode=1),
            lambda row: row["command"].append("--skip"),
            lambda row: row["command"].__setitem__(2, "/other/gate.py"),
        ):
            changed = copy.deepcopy(record)
            transform(changed["stages"][2])
            with self.assertRaises(ValueError):
                domains.admit_selected_record(changed, expected, "native")

    def test_inherited_profile_does_not_select_full_gnu_source(self):
        with patch.dict(
            os.environ,
            {
                "CODEX_HIA_TOOLCHAIN_JSON": "/wrong/lock",
                "CODEX_HIA_NATIVE_LIB_DIR": "/wrong/native",
                "CARGO_PROFILE_DEV_DEBUG": "0",
            },
        ):
            environment = domains.clean_environment()
        self.assertNotIn("CODEX_HIA_TOOLCHAIN_JSON", environment)
        self.assertNotIn("CODEX_HIA_NATIVE_LIB_DIR", environment)
        self.assertEqual(environment["CARGO_PROFILE_DEV_DEBUG"], "0")

    def test_reused_partial_nested_or_linked_outputs_refuse(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            prior = root / "prior"
            prior.mkdir()
            (prior / "partial").write_text("partial\n")
            for output in (source / "new", prior):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    domains.safe_outputs([output], [source])
            link = root / "link"
            link.symlink_to(source, target_is_directory=True)
            with self.assertRaises(ValueError):
                domains.safe_outputs([link / "new"], [source])
            with self.assertRaises(ValueError):
                domains.safe_outputs([root / "out", root / "out/other"], [source])

    def test_artifact_inventory_detects_change_addition_and_hardlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "build.json"
            path.write_text("original\n")
            before = domains.inventory(root)
            path.write_text("altered\n")
            self.assertNotEqual(before, domains.inventory(root))
            path.write_text("original\n")
            (root / "extra").write_text("extra\n")
            self.assertNotEqual(before, domains.inventory(root))
            (root / "extra").unlink()
            os.link(path, root / "alias")
            with self.assertRaises(ValueError):
                domains.inventory(root)

    def test_backend_selection_needs_exact_canonical_path_and_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = arguments(root)
            for directory in (args.repo / "hia", args.selected_profile / "hia"):
                directory.mkdir(parents=True)
                for flag in domains.BACKENDS:
                    (
                        directory / (flag.replace("-", "_") + ".selection.json")
                    ).write_text("{}\n")
            result = domains.selection_paths(args.repo, args.selected_profile, args)
            self.assertEqual(tuple(result), domains.BACKENDS)
            result["native-archive"].write_text('{"changed": true}\n')
            with self.assertRaises(ValueError):
                domains.selection_paths(args.repo, args.selected_profile, args)
            result["native-archive"].write_text("{}\n")
            other = root / "same-bytes.json"
            other.write_text("{}\n")
            args.native_archive = other
            with self.assertRaises(ValueError):
                domains.selection_paths(args.repo, args.selected_profile, args)

    def test_full_command_runs_even_when_selected_domain_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = arguments(root)
            for path in (
                args.repo,
                args.hepta_root,
                args.selected_profile,
                args.native_source_preparation,
            ):
                path.mkdir()
            with (
                patch.object(profiles, "verify"),
                patch.object(domains, "selection_paths"),
                patch.object(domains.subprocess, "run") as execute,
            ):
                execute.side_effect = [
                    argparse.Namespace(returncode=1),
                    argparse.Namespace(returncode=0),
                ]
                self.assertEqual(domains.qualify(args), 1)
            self.assertEqual(execute.call_count, 2)
            self.assertEqual(
                execute.call_args_list[1].args[0][2], str(args.repo / "hia/validate.py")
            )

    def test_pair_binding_refuses_changed_selected_artifacts_or_compiler(self):
        expected, record = protocol_fixture()
        complete = {
            "profile": profiles.GNU_PROFILE,
            "source": expected["source"],
            "compiler": copy.deepcopy(record["native_source_identity"]["pin"]),
            "rustc": {key: record["rustc"][key] for key in ("sha256", "version")},
            "modules": [*expected["modules"], *profiles.OWNED_MODULES],
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "native").mkdir()
            build = root / "native/build.json"
            build.write_text("unit fixture only\n")
            record["artifacts"] = domains.inventory(root)
            report = root / domains.SELECTED_REPORT
            report.write_bytes(profiles.canonical(record))
            with (
                patch.object(domains, "full_identity", return_value=complete),
                patch.object(profiles, "expected", return_value=(expected, b"fixture")),
            ):
                bound = domains.bind_domains(root, root, root, "native")
                self.assertEqual(bound["full_gnu"]["profile"], profiles.GNU_PROFILE)
                self.assertEqual(
                    bound["selected_native"]["profile"], profiles.NATIVE_PROFILE
                )
                self.assertTrue(all(bound[key] is False for key in domains.FLAGS))
                build.write_text("changed unit fixture\n")
                with self.assertRaises(ValueError):
                    domains.bind_domains(root, root, root, "native")
                build.write_text("unit fixture only\n")
                original_pin = copy.deepcopy(record["native_source_identity"]["pin"])
                record["native_source_identity"]["pin"]["tree"] = "f" * 40
                report.write_bytes(profiles.canonical(record))
                with self.assertRaises(ValueError):
                    domains.bind_domains(root, root, root, "native")
                record["native_source_identity"]["pin"] = original_pin
                record["rustc"]["sha256"] = "a" * 64
                report.write_bytes(profiles.canonical(record))
                with self.assertRaises(ValueError):
                    domains.bind_domains(root, root, root, "native")

    def test_duplicate_or_missing_matrix_domain_refuses_before_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "source").mkdir()
            (root / "compiler").mkdir()
            (root / "reports").mkdir()
            args = argparse.Namespace(
                repo=root / "source",
                hepta_root=root / "compiler",
                reports=root / "reports",
                job_result="success",
                expected_revision="1" * 40,
            )
            with self.assertRaises(ValueError):
                domains.matrix(args)
            args.job_result = "failure"
            with self.assertRaises(ValueError):
                domains.matrix(args)


class OwnedFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (HIA / "tests/test_build_receipt.py").read_text()
        tree = ast.parse(cls.source)
        names = {"owned_modules", "receipt_name", "helper_source"}
        nodes = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in names
        ]
        cls.helpers = {
            "OWNED_MODULES": profiles.OWNED_MODULES,
            "OWNED_HELPERS": {
                "gaussian_pairwise_frame": "gaussian_owned",
                "gaussian_pairwise_forecast": "gaussian_forecast_owned",
            },
        }
        exec(
            compile(
                ast.Module(body=nodes, type_ignores=[]),
                "original-receipt-helpers",
                "exec",
            ),
            cls.helpers,
        )

    def test_pure_driver_and_receipt_paths_remain_available(self):
        self.assertEqual(
            self.helpers["receipt_name"]("seek_sequence", ()), "seek_sequence.link"
        )
        pure = self.helpers["helper_source"](())
        self.assertIn('include!("source/hia/cargo_build.rs");', pure)
        self.assertIn("link_native(&arg);", pure)
        self.assertNotIn("cargo_owned_build.rs", pure)
        self.assertIn("--sha256", pure)

    def test_owned_receipt_uses_actual_independent_reader(self):
        for module in profiles.OWNED_MODULES:
            owned = (module,)
            self.assertEqual(
                self.helpers["receipt_name"](module, owned), module + ".owned.link"
            )
            self.assertEqual(
                self.helpers["receipt_name"]("seek_sequence", owned),
                "seek_sequence.link",
            )
            driver = self.helpers["helper_source"](owned)
            self.assertIn('include!("source/hia/cargo_owned_build.rs")', driver)
            self.assertIn(
                self.helpers["OWNED_HELPERS"][module] + "::link_owned_native(&arg)",
                driver,
            )
            self.assertIn('link_native("' + module + '")', driver)
            self.assertIn("link_native(&arg)", driver)
        with self.assertRaises(ValueError):
            self.helpers["helper_source"](("other",))

    def test_owned_selection_uses_original_profile_admission(self):
        lock = {"modules": ["seek_sequence"], "entry_profiles": {}}
        self.assertEqual(self.helpers["owned_modules"](lock), ())
        for module in profiles.OWNED_MODULES:
            changed = copy.deepcopy(lock)
            changed["modules"].append(module)
            with self.assertRaises(ValueError):
                self.helpers["owned_modules"](changed)
            changed["gaussian_pairwise_allocator_profile"] = "libc-calloc-free-v1"
            changed["entry_profiles"][module] = "borrowed-buffers-u32-v1"
            self.assertEqual(self.helpers["owned_modules"](changed), (module,))
            changed["entry_profiles"][module] = "other"
            with self.assertRaises(ValueError):
                self.helpers["owned_modules"](changed)

    def test_both_owned_routes_have_distinct_dispatch_and_receipts(self):
        owned = profiles.OWNED_MODULES
        driver = self.helpers["helper_source"](owned)
        for module, helper in self.helpers["OWNED_HELPERS"].items():
            self.assertEqual(
                self.helpers["receipt_name"](module, owned), module + ".owned.link"
            )
            self.assertIn(
                'if arg == "'
                + module
                + '" { '
                + helper
                + "::link_owned_native(&arg); }",
                driver,
            )
            self.assertIn("--pure-owned:" + module, driver)
        self.assertEqual(driver.count('include!("source/hia/cargo_owned_build.rs")'), 2)

    def test_owned_helper_sequence_rejects_duplicates_reordering_and_unknowns(self):
        first, second = profiles.OWNED_MODULES
        for value in (
            (first, first),
            (second, first),
            (first, "other"),
            [first],
            first,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.helpers["helper_source"](value)

    def test_original_gate_retains_owned_negative_cases_and_all_module_loop(self):
        for label in (
            "owned-requires-independent-feature",
            "owned-rejected-by-pure-reader",
            "owned-refuses-pure-receipt",
            "owned-wrong-receipt-",
            "owned-changed-bytes-",
            "changed-bytes-",
            "invalid-build-state-",
            "reject-rehashed-",
            "duplicate-rehashed-archive-member",
        ):
            self.assertIn(label, self.source)
        tree = ast.parse(self.source)
        loops = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.For)
            and isinstance(node.iter, ast.Name)
            and node.iter.id == "modules"
        ]
        self.assertTrue(
            any(
                'run(f"accepted-{module}"' in ast.get_source_segment(self.source, node)
                or "accepted-{module}" in ast.get_source_segment(self.source, node)
                for node in loops
            )
        )


if __name__ == "__main__":
    unittest.main()
