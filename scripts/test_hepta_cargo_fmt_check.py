import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import hepta_cargo_fmt_check as check


class CargoFmtCheckTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()

    def package(self, name, kinds, *, edition="2021", dependencies=()):
        directory = self.root / name
        directory.mkdir(exist_ok=True)
        manifest = directory / "Cargo.toml"
        manifest.write_text("", encoding="utf-8")
        targets = []
        for kind in kinds:
            source = directory / f"{kind}.rs"
            source.write_text("", encoding="utf-8")
            targets.append(
                {"src_path": str(source), "edition": edition, "kind": [kind]}
            )
        return {
            "manifest_path": str(manifest),
            "targets": targets,
            "dependencies": list(dependencies),
        }

    def test_all_target_kinds_and_recursive_external_dependencies_are_retained(self):
        external = self.package("external", ["proc-macro"], edition="2024")
        nested = self.package("nested", ["lib"])
        external["dependencies"] = [
            {"name": "nested", "path": str(self.root / "nested")}
        ]
        nested["dependencies"] = [
            {"name": "external", "path": str(self.root / "external")}
        ]
        member = self.package(
            "member", ["lib", "bin", "test", "example", "bench", "custom-build"]
        )
        second = self.package("second", ["lib"], edition="2018")
        member["dependencies"] = [
            {"name": "external", "path": str(self.root / "external")},
            {"name": "second", "path": str(self.root / "second")},
            {"name": "registry", "path": None},
            {"name": "absent", "path": str(self.root / "absent")},
        ]
        documents = {
            None: {"packages": [member, second]},
            Path(external["manifest_path"]): {"packages": [external]},
            Path(nested["manifest_path"]): {"packages": [nested]},
        }
        with patch.object(
            check, "load_metadata", side_effect=lambda cwd, path: documents[path]
        ) as load:
            actual = check.collect_targets(self.root)
        expected = {
            item["src_path"]: item["edition"]
            for package in [member, second, external, nested]
            for item in package["targets"]
        }
        self.assertEqual(actual, expected)
        self.assertEqual(
            [call.args[1] for call in load.call_args_list], list(documents)
        )
        self.assertEqual(len(actual), 9)

    def test_canonical_duplicate_keeps_first_edition(self):
        package = self.package("member", ["lib"])
        inner = self.root / "member" / "inner"
        inner.mkdir()
        package["targets"].append(
            {
                "src_path": str(inner / ".." / "lib.rs"),
                "edition": "2024",
                "kind": ["test"],
            }
        )
        with patch.object(check, "load_metadata", return_value={"packages": [package]}):
            actual = check.collect_targets(self.root)
        self.assertEqual(actual, {str(self.root / "member" / "lib.rs"): "2021"})

    def test_missing_source_remains_an_input_for_rustfmt_to_reject(self):
        package = self.package("member", ["lib"])
        source = Path(package["targets"][0]["src_path"])
        source.unlink()
        with patch.object(check, "load_metadata", return_value={"packages": [package]}):
            actual = check.collect_targets(self.root)
        self.assertIn(str(source), actual)

    def test_empty_metadata_target_set_is_rejected(self):
        with patch.object(check, "load_metadata", return_value={"packages": []}):
            with self.assertRaisesRegex(RuntimeError, "Failed to find targets"):
                check.collect_targets(self.root)

    def test_long_quoted_unicode_inputs_are_all_checked_within_windows_limit(self):
        rustfmt = r"C:\Program Files\Rust\bin\rustfmt.exe"
        targets = {
            f'C:\\workspace with spaces\\{"長😀" * 30}\\case-{index:04}-"quoted".rs': "2021"
            if index % 2
            else "2024"
            for index in range(600)
        }
        commands = check.format_commands(targets, rustfmt)
        self.assertGreater(len(commands), 2)
        observed = {}
        for command in commands:
            self.assertEqual(command[0], rustfmt)
            self.assertEqual(command[-3], "--edition")
            self.assertEqual(command[-1], "--check")
            units = len(subprocess.list2cmdline(command).encode("utf-16-le")) // 2 + 1
            self.assertLessEqual(units, 16_000)
            for source in command[1:-3]:
                self.assertNotIn(source, observed)
                observed[source] = command[-2]
        self.assertEqual(observed, targets)

    def test_single_unrepresentable_input_fails_before_formatter_start(self):
        with patch.object(
            check, "collect_targets", return_value={"x" * 20_000: "2021"}
        ):
            with patch.object(check.subprocess, "call") as run:
                with self.assertRaisesRegex(
                    RuntimeError, "exceeds the command-line budget"
                ):
                    check.run_check(self.root, "rustfmt")
        run.assert_not_called()

    def many_targets(self):
        return {
            str(self.root / ("x" * 120 + f"-{index:04}.rs")): "2021"
            for index in range(300)
        }

    def test_failure_is_preserved_while_all_batches_keep_original_cwd_and_options(self):
        targets = self.many_targets()
        commands = check.format_commands(targets, "rustfmt")
        with patch.object(check, "collect_targets", return_value=targets):
            with patch.object(
                check.subprocess, "call", side_effect=[7] + [0] * (len(commands) - 1)
            ) as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    status = check.run_check(self.root, "rustfmt")
        self.assertEqual(status, 7)
        self.assertEqual([call.args[0] for call in run.call_args_list], commands)
        self.assertTrue(
            all(call.kwargs == {"cwd": self.root} for call in run.call_args_list)
        )
        self.assertEqual(
            {path for command in commands for path in command[1:-3]}, set(targets)
        )

    def test_spawn_failure_cannot_pass_and_does_not_drop_later_inputs(self):
        targets = self.many_targets()
        commands = check.format_commands(targets, "rustfmt")
        with patch.object(check, "collect_targets", return_value=targets):
            with patch.object(
                check.subprocess,
                "call",
                side_effect=[OSError("spawn failed")] + [0] * (len(commands) - 1),
            ) as run:
                with (
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    status = check.run_check(self.root, "rustfmt")
        self.assertEqual(status, 1)
        self.assertEqual(run.call_count, len(commands))

    def test_metadata_keeps_offline_fallback_manifest_and_cargo_selection(self):
        manifest = self.root / "other" / "Cargo.toml"
        document = {"packages": []}
        failed = subprocess.CalledProcessError(
            101, ["cargo"], stderr="offline resolution unavailable"
        )
        success = subprocess.CompletedProcess(["cargo"], 0, json.dumps(document), "")
        with patch.dict(os.environ, {"CARGO": "/toolchain/cargo"}):
            with patch.object(
                check.subprocess, "run", side_effect=[failed, success]
            ) as run:
                self.assertEqual(check.load_metadata(self.root, manifest), document)
        expected = [
            "/toolchain/cargo",
            "metadata",
            "--format-version",
            "1",
            "--no-deps",
            "--manifest-path",
            str(manifest),
        ]
        self.assertEqual(
            [call.args[0] for call in run.call_args_list],
            [expected + ["--offline"], expected],
        )
        self.assertTrue(
            all(
                call.kwargs["cwd"] == self.root and call.kwargs["check"]
                for call in run.call_args_list
            )
        )

    def test_both_metadata_errors_and_invalid_json_fail_closed(self):
        for response in [
            subprocess.CalledProcessError(101, ["cargo"], stderr="manifest rejected"),
            subprocess.CompletedProcess(["cargo"], 0, "not metadata", ""),
            subprocess.CompletedProcess(["cargo"], 0, "{}", ""),
        ]:
            with self.subTest(response=response):
                with patch.object(
                    check.subprocess, "run", side_effect=[response, response]
                ) as run:
                    with self.assertRaisesRegex(RuntimeError, "Cargo metadata failed"):
                        check.load_metadata(self.root, None)
                self.assertEqual(run.call_count, 2)

    def test_cli_reports_discovery_failure_as_nonzero(self):
        with patch.object(
            check, "collect_targets", side_effect=RuntimeError("missing dependency")
        ):
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(check.main(["--rustfmt", "rustfmt"]), 1)
        self.assertIn("missing dependency", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
