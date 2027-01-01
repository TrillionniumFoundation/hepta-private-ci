"""Compatibility controls for complete consumer selection and oracle compiler routing."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate


class ConsumerModeCompatibilityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-mode-compatibility-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "source"
        self.repo.mkdir()

    def test_both_cli_spellings_select_the_complete_consumer_path(self):
        cases = [((), "all")]
        cases += [(("--feature-mode", value), "all" if value == "both" else value)
                  for value in ("both", "default", "native")]
        cases += [(("--consumer-mode", value), value) for value in ("all", "default", "native")]
        for index, (options, mode) in enumerate(cases):
            with self.subTest(options=options):
                output = self.root / ("output-" + str(index))
                argv = ["validate.py", "--repo", str(self.repo), "--output", str(output), *options]
                with patch.object(sys, "argv", argv), patch.object(validate, "validate", return_value=23) as gate:
                    self.assertEqual(validate.main(), 23)
                self.assertEqual(gate.call_args.kwargs["consumer_mode"], mode)
                self.assertIs(gate.call_args.kwargs["complete_consumers"], True)
                self.assertTrue(output.is_dir())

    def test_conflicting_and_invalid_cli_modes_fail_before_any_output_or_execution(self):
        options = [
            ("--feature-mode", feature, "--consumer-mode", consumer)
            for feature in ("both", "default", "native")
            for consumer in ("all", "default", "native")
        ]
        options += [
            ("--consumer-mode", consumer, "--feature-mode", feature)
            for consumer in ("all", "default", "native")
            for feature in ("both", "default", "native")
        ]
        options += [
            ("--feature-mode", "all"),
            ("--consumer-mode", "both"),
        ]
        for index, flags in enumerate(options):
            with self.subTest(flags=flags):
                output = self.root / ("rejected-" + str(index))
                argv = ["validate.py", "--repo", str(self.repo), "--output", str(output), *flags]
                with patch.object(sys, "argv", argv), patch.object(validate, "validate") as gate, \
                     contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                    validate.main()
                self.assertEqual(raised.exception.code, 2)
                gate.assert_not_called()
                self.assertFalse(output.exists())

    def test_original_positional_and_keyword_api_modes_enter_the_same_matrix(self):
        class RunBoundary(Exception):
            pass
        for mode in ("both", "default", "native"):
            for positional in (False, True):
                with self.subTest(mode=mode, positional=positional), \
                     patch.object(validate.validation_matrix, "consumer_modes",
                                  wraps=validate.validation_matrix.consumer_modes) as selection, \
                     patch.object(validate, "Run", side_effect=RunBoundary), self.assertRaises(RunBoundary):
                    if positional:
                        validate.validate(self.repo, self.root / "unused", None, None, None, None, mode, True)
                    else:
                        validate.validate(self.repo, self.root / "unused", None, None,
                                          feature_mode=mode, complete_consumers=True)
                selection.assert_called_once_with("all" if mode == "both" else mode)
        for options in ({"feature_mode": "invalid"},
                        {"feature_mode": "native", "consumer_mode": "native"}):
            with self.subTest(options=options), patch.object(validate, "Run") as run, \
                 self.assertRaises(ValueError):
                validate.validate(self.repo, self.root / "unused", None, None, **options)
            run.assert_not_called()

    def test_every_environment_selected_oracle_receives_the_admitted_rustc(self):
        modules = ["tabular_statistics", "tabular_cell_bounds",
                   "memory_engram_resource_budget", "cognitive_learned_order"]
        data = {"lock": {"revision": "a" * 40}, "owners": [], "link_owners": [], "python_owners": [],
                "domain_abi_modules": modules, "platform_count": 0, "platform_components": []}
        selected = str(self.root / "admitted-rustc")
        captured = {}
        def stage(run, name, command=None, **options):
            if name in {module + "-abi" for module in modules}:
                captured[name] = dict(options["env"])
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": data,
                      "rustc": {"path": selected},
                      "nextest-configuration": {"sha256": "routing-fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result, "routing_fixture_only": True}
            run.summary["stages"].append(item)
            return item
        output = self.root / "routing"
        output.mkdir()
        with patch.dict(os.environ, {"HIA_ORACLE_RUSTC": "/unadmitted/rustc"}), \
             patch.object(validate.Run, "stage", stage), \
             patch.object(validate, "prepare_runtime_support", return_value={}), \
             patch.object(validate, "owner_tests"):
            self.assertEqual(validate.validate(self.repo, output, self.root / "compiler", None), 0)
        self.assertEqual(set(captured), {module + "-abi" for module in modules})
        for environment in captured.values():
            self.assertEqual(environment["RUSTC"], selected)
            self.assertEqual(environment["HIA_ORACLE_RUSTC"], selected)
            self.assertEqual(environment["GIT_OPTIONAL_LOCKS"], "0")
            self.assertEqual(environment["NEXTEST_TEST_THREADS"], "2")
        summary = json.loads((output / "summary.json").read_text())
        self.assertEqual((summary["consumer_mode"], summary["feature_mode"]), ("all", "both"))


if __name__ == "__main__":
    unittest.main()
