#!/usr/bin/env python3
"""Exercise CLI selection and development admission without compiling a product."""

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_cognitive_revision_abi as gate


class CognitiveRevisionCliTests(unittest.TestCase):
    def call_main(self, arguments):
        with patch.object(sys, "argv", ["test_cognitive_revision_abi.py", *arguments]):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                gate.main()

    def test_formal_directory_spellings_route_to_the_same_gate(self):
        for option in ("--artifacts", "--library-dir"):
            with self.subTest(option=option), patch.object(gate, "run", return_value={"passed": True}) as run:
                self.call_main([option, "/artifacts", "--build-profile", "current-locked",
                                "--original-dependency-target", "/dependencies", "--report", "/report.json"])
                run.assert_called_once_with(Path("/artifacts"), Path("/report.json"),
                                            Path("/dependencies"), None)

    def test_explicit_development_mode_is_not_routed_as_formal_artifacts(self):
        with patch.object(gate, "run", return_value={"passed": True, "production_admission": False}) as run:
            self.call_main(["--development-build", "/development", "--build-profile", "current-locked",
                            "--report", "/report.json"])
            run.assert_called_once_with(None, Path("/report.json"), None, Path("/development"))

    def test_ambiguous_or_historical_selection_fails_before_gate_execution(self):
        combinations = [
            ["--artifacts", "/artifacts", "--development-build", "/development", "--report", "/report.json"],
            ["--library-dir", "/artifacts", "--development-build", "/development", "--report", "/report.json"],
            ["--library-dir", "/artifacts", "--build-profile", "full-native44", "--report", "/report.json"],
            ["--report", "/report.json"],
            ["--library-dir", "/artifacts"],
        ]
        for arguments in combinations:
            with self.subTest(arguments=arguments), patch.object(gate, "run") as run:
                with self.assertRaises(SystemExit) as raised:
                    self.call_main(arguments)
                self.assertEqual(raised.exception.code, 2)
                run.assert_not_called()

    def test_development_receipt_cannot_claim_production_admission(self):
        with tempfile.TemporaryDirectory(prefix="cognitive-cli-") as directory:
            root = Path(directory)
            development = root / "development"
            development.mkdir()
            (development / "report.json").write_text(json.dumps({
                "passed": True, "production_admission": True,
            }))
            with patch.object(gate, "build_original") as oracle:
                report = gate.run(None, root / "result.json", development_build=development)
            self.assertFalse(report["passed"])
            self.assertFalse(report["production_admission"])
            self.assertEqual(report["native_calls"], 0)
            self.assertIn("development build receipt", report["error"])
            oracle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
