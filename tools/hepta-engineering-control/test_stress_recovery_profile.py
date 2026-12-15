from contextlib import redirect_stderr
from pathlib import Path
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from control_engineering_v2.stress_recovery_profile import main, run_engineering_stress


class StressProfileTests(unittest.TestCase):
    def test_cli_rejects_report_database_alias_before_diagnostic_work(self):
        for alias in ("same-path", "normalized-path", "existing-hard-link"):
            with self.subTest(alias=alias), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                database = root / "diagnostic.sqlite3"
                output = database
                if alias == "normalized-path":
                    output = root / "unused" / ".." / database.name
                elif alias == "existing-hard-link":
                    database.write_bytes(b"retained owner data")
                    output = root / "report.json"
                    os.link(database, output)
                errors = io.StringIO()
                with (
                    mock.patch(
                        "control_engineering_v2.stress_recovery_profile.run_engineering_stress",
                        side_effect=AssertionError("diagnostic must not start"),
                    ) as workload,
                    redirect_stderr(errors),
                ):
                    result = main(
                        [
                            "--database",
                            str(database),
                            "--source-commit",
                            "a" * 40,
                            "--source-tree",
                            "b" * 40,
                            "--output",
                            str(output),
                        ]
                    )
                self.assertEqual(result, 1)
                self.assertEqual(
                    json.loads(errors.getvalue())["error"],
                    "stress_output_database_alias",
                )
                workload.assert_not_called()
                if alias == "existing-hard-link":
                    self.assertEqual(database.read_bytes(), b"retained owner data")
                    self.assertEqual(output.read_bytes(), b"retained owner data")
                else:
                    self.assertEqual(list(root.iterdir()), [])

    def test_concurrent_growth_crash_and_reopen_profile_is_bounded(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = run_engineering_stress(
                Path(temporary) / "engineering.sqlite3",
                source_commit="a" * 40,
                source_tree="b" * 40,
                workers=2,
                records=12,
                reopen_cycles=3,
            )
            self.assertEqual(report.committed_records, 12)
            self.assertEqual(report.crash_exit_code, 77)
            self.assertTrue(report.crash_transaction_rolled_back)
            self.assertTrue(report.audit_chain_verified)
            self.assertFalse(report.release_authority)

    def test_existing_database_is_preserved_before_diagnostic_work(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "already-owned.sqlite3"
            data = b"retained owner data"
            path.write_bytes(data)
            with self.assertRaises(FileExistsError):
                run_engineering_stress(
                    path,
                    source_commit="a" * 40,
                    source_tree="b" * 40,
                    workers=1,
                    records=1,
                    reopen_cycles=1,
                )
            self.assertEqual(path.read_bytes(), data)

    def test_cli_emits_finite_measurement_report_and_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "report.json"
            result = main(
                [
                    "--database",
                    str(root / "diagnostic.sqlite3"),
                    "--source-commit",
                    "a" * 40,
                    "--source-tree",
                    "b" * 40,
                    "--workers",
                    "1",
                    "--records",
                    "2",
                    "--reopen-cycles",
                    "1",
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(result, 0)
            report = json.loads(output.read_text())
            self.assertEqual(report["committed_records"], 2)
            self.assertEqual(report["crash_exit_code"], 77)
            self.assertEqual(len(report["reportDigest"]), 64)


if __name__ == "__main__":
    unittest.main()
