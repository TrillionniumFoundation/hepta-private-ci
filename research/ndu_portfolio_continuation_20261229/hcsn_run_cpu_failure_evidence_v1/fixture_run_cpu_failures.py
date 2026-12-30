"""Stdlib orchestration fixtures; no HCSN/scientific entrypoint is imported."""
import argparse
import ast
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

CANDIDATE = None
NAMES = ("hx_renewal", "theta_memory", "hx_readout", "hx_opposed",
         "analytic_target", "renewal_risk", "positive_weight_q48")
OUT = b"toy.stdout\xff\n"
ERR = b"toy.stderr\xfe\n"


class FailureEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="run-cpu-toy-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output_index = 0
        stub = types.ModuleType("tools.hcsn.qualification_20261229.renewal_inputs")
        stub.preflight = lambda root: {"passed": True, "observed_sha256": {}}
        stub.receipt_matches = lambda preflight, payload: True
        spec = importlib.util.spec_from_file_location("run_cpu_candidate", CANDIDATE)
        self.module = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {stub.__name__: stub}), mock.patch.object(
            sys, "path", sys.path.copy()
        ):
            spec.loader.exec_module(self.module)
        self.module.ROOT = self.root
        tree = ast.parse(Path(CANDIDATE).read_text())
        paths = next(ast.literal_eval(node.value) for node in ast.walk(tree)
                     if isinstance(node, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "paths" for t in node.targets))
        for relative in ["tools/hcsn/" + p for p in paths] + [
            "tools/parameter_field/observable_readout.py"
        ]:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"# fixture-only identity bytes\n")
        self.counts = {"theta_memory": 42, "analytic_target": 41,
                       "renewal_risk": 1550, "positive_weight_q48": 195}
        for name in NAMES:
            self.write_child(name)

    def write_child(self, name, raw=None, code=0, delay=False, absent=False):
        if raw is None:
            raw = json.dumps({"all_checks_passed": True,
                              "checked": self.counts.get(name, 1),
                              "passed": self.counts.get(name, 1)})
        target = self.root / "tools/hcsn" / (name + "_20261229/qualify.py")
        target.write_text(
            "import os,sys,time\nfrom pathlib import Path\n"
            + "os.write(1, " + repr(OUT) + ")\nos.write(2, " + repr(ERR) + ")\n"
            + ("time.sleep(5)\n" if delay else "")
            + ("" if absent else "Path(sys.argv[2]).write_text(" + repr(raw) + ")\n")
            + "raise SystemExit(" + str(code) + ")\n"
        )

    def invoke(self, *, full=False, patches=()):
        output = self.root / ("output-" + str(self.output_index))
        self.output_index += 1
        captured = io.StringIO()
        error = None
        argv = ["run_cpu.py", "--output", str(output)]
        if not full:
            argv.append("--renewal-risk-only")
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(sys, "argv", argv))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(captured))
            for patch in patches:
                stack.enter_context(patch)
            try:
                self.module.main()
            except BaseException as caught:
                error = caught
        summary_path = output / "SUMMARY.json"
        report = json.loads(summary_path.read_text()) if summary_path.exists() else None
        return output, report, error, captured.getvalue()

    def assert_failed(self, report, error):
        self.assertIsInstance(error, SystemExit)
        self.assertEqual(error.code, 1)
        self.assertFalse(report["all_sections_passed"])

    def assert_logs(self, output, name="renewal_risk"):
        self.assertEqual((output / (name + ".stdout")).read_bytes(), OUT)
        self.assertEqual((output / (name + ".stderr")).read_bytes(), ERR)

    def fake_environment(self):
        modules = {name: types.ModuleType(name) for name in ("numpy", "scipy", "torch", "mpmath")}
        for module in modules.values():
            module.__version__ = "toy-only"
        modules["torch"].set_num_threads = lambda count: self.assertEqual(count, 1)
        modules["torch"].cuda = types.SimpleNamespace(is_available=lambda: False)
        tests = types.ModuleType("toy_unittests")
        tests.load_tests = lambda loader, tests, pattern: unittest.TestSuite(
            unittest.FunctionTestCase(lambda: None) for _ in range(4))
        return (mock.patch.dict(sys.modules, modules),
                mock.patch.object(self.module.importlib, "import_module", return_value=tests))

    def test_success_preserves_binary_streams(self):
        output, report, error, _ = self.invoke()
        self.assertIsNone(error)
        self.assertTrue(report["all_sections_passed"])
        self.assert_logs(output)
        self.assertFalse((output / "SUMMARY.json.tmp").exists())

    def test_real_timeout_retains_partial_streams(self):
        self.write_child("renewal_risk", delay=True)
        real_run = subprocess.run
        def shortened(*args, **kwargs):
            self.assertEqual(kwargs["timeout"], 180)
            kwargs["timeout"] = 0.5
            return real_run(*args, **kwargs)
        output, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module.subprocess, "run", side_effect=shortened),))
        self.assert_failed(report, error)
        self.assertTrue(report["sections"]["renewal_risk"]["timed_out"])
        self.assertIsNone(report["sections"]["renewal_risk"]["returncode"])
        self.assert_logs(output)

    def test_malformed_json_retained(self):
        self.write_child("renewal_risk", raw='{"unfinished":')
        output, report, error, _ = self.invoke()
        self.assert_failed(report, error)
        self.assertIn("JSONDecodeError", report["sections"]["renewal_risk"]["error"])
        self.assertEqual((output / "renewal_risk.json").read_text(), '{"unfinished":')
        self.assert_logs(output)

    def test_nonobject_json_rejected(self):
        self.write_child("renewal_risk", raw="[]")
        output, report, error, _ = self.invoke()
        self.assert_failed(report, error)
        self.assertIn("JSON object", report["sections"]["renewal_risk"]["error"])
        self.assert_logs(output)

    def test_nonfinite_json_cannot_break_summary(self):
        for raw in ('{"x":NaN}', '{"x":1e999}'):
            with self.subTest(raw=raw):
                self.write_child("renewal_risk", raw=raw)
                output, report, error, _ = self.invoke()
                self.assert_failed(report, error)
                self.assertIsNone(report["sections"]["renewal_risk"]["result"])
                self.assertEqual((output / "renewal_risk.json").read_text(), raw)
                self.assert_logs(output)

    def test_missing_result_fails(self):
        self.write_child("renewal_risk", absent=True)
        output, report, error, _ = self.invoke()
        self.assert_failed(report, error)
        self.assertIsNone(report["sections"]["renewal_risk"]["result"])
        self.assert_logs(output)

    def test_nonzero_exit_retains_result_and_streams(self):
        self.write_child("renewal_risk", code=7)
        output, report, error, _ = self.invoke()
        self.assert_failed(report, error)
        self.assertEqual(report["sections"]["renewal_risk"]["returncode"], 7)
        self.assertTrue(report["sections"]["renewal_risk"]["result"]["all_checks_passed"])
        self.assert_logs(output)

    def test_hash_failure_keeps_completed_identities(self):
        missing = "tools/hcsn/direct_stem_20261227/upstream/config.py"
        (self.root / missing).unlink()
        spawn = mock.Mock(side_effect=AssertionError("No child allowed after hash failure"))
        output, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module.subprocess, "run", spawn),))
        self.assertIsInstance(error, FileNotFoundError)
        self.assertFalse(report["all_sections_passed"])
        self.assertEqual(report["stage"], "source_sha256")
        self.assertEqual(report["active_source"], missing)
        self.assertEqual(len(report["source_sha256"]), 1)
        self.assertEqual(report["sections"], {})
        spawn.assert_not_called()
        self.assertTrue((output / "INPUT_PREFLIGHT.json").is_file())

    def test_preflight_denial_prevents_execution(self):
        spawn = mock.Mock(side_effect=AssertionError("No child after preflight rejection"))
        output, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module, "preflight", return_value={"passed": False}),
            mock.patch.object(self.module.subprocess, "run", spawn)))
        self.assert_failed(report, error)
        self.assertEqual(report["sections"], {})
        spawn.assert_not_called()
        self.assertTrue((output / "INPUT_PREFLIGHT.json").is_file())

    def test_preflight_exception_still_saves_summary(self):
        _, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module, "preflight", side_effect=OSError("toy-preflight")),))
        self.assertIsInstance(error, OSError)
        self.assertFalse(report["all_sections_passed"])
        self.assertIn("toy-preflight", report["orchestration_error"])
        self.assertEqual(report["stage"], "input_preflight")

    def test_receipt_exception_is_section_failure(self):
        output, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module, "receipt_matches", side_effect=KeyError("toy-binding")),))
        self.assert_failed(report, error)
        self.assertIn("toy-binding", report["sections"]["renewal_risk"]["error"])
        self.assertTrue(report["sections"]["renewal_risk"]["result"]["all_checks_passed"])
        self.assert_logs(output)

    def test_spawn_failure_is_recorded(self):
        output, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module.subprocess, "run", side_effect=OSError("toy-spawn")),))
        self.assert_failed(report, error)
        self.assertIn("toy-spawn", report["sections"]["renewal_risk"]["error"])
        self.assertEqual((output / "renewal_risk.stdout").read_bytes(), b"")
        self.assertEqual((output / "renewal_risk.stderr").read_bytes(), b"")

    def test_summary_io_failure_does_not_mask_original(self):
        (self.root / "tools/hcsn/direct_stem_20261227/upstream/config.py").unlink()
        output, report, error, diagnostic = self.invoke(patches=(
            mock.patch("os.replace", side_effect=PermissionError("toy-summary-replace")),))
        self.assertIsNone(report)
        self.assertIsInstance(error, FileNotFoundError)
        self.assertIn("toy-summary-replace", diagnostic)
        partial = json.loads((output / "SUMMARY.json.tmp").read_text())
        self.assertFalse(partial["all_sections_passed"])
        self.assertIn("FileNotFoundError", partial["orchestration_error"])

    def test_full_toy_run_continues_after_malformed_child(self):
        self.write_child("hx_readout", raw="{")
        output, report, error, _ = self.invoke(full=True, patches=self.fake_environment())
        self.assert_failed(report, error)
        self.assertEqual(set(report["sections"]), set(NAMES) | {"torch_long_duration"})
        self.assertFalse(report["sections"]["hx_readout"]["passed"])
        self.assertTrue(all(value["passed"] for name, value in report["sections"].items()
                            if name != "hx_readout"))
        for name in NAMES:
            self.assert_logs(output, name)

    def test_torch_runner_exception_preserves_partial_log(self):
        def interrupted(runner, suite):
            runner.stream.write("toy partial unittest log\n")
            raise RuntimeError("toy-unittest-interrupt")
        patches = self.fake_environment() + (
            mock.patch.object(self.module.unittest.TextTestRunner, "run", interrupted),)
        output, report, error, _ = self.invoke(full=True, patches=patches)
        self.assert_failed(report, error)
        self.assertEqual((output / "torch.log").read_text(), "toy partial unittest log\n")
        self.assertIn("toy-unittest-interrupt", report["sections"]["torch_long_duration"]["error"])
        self.assertTrue(all(report["sections"][name]["passed"] for name in NAMES))

    def test_original_renewal_count_gate_remains(self):
        self.write_child("renewal_risk", raw=json.dumps(
            {"all_checks_passed": True, "checked": 1549, "passed": 1549}))
        _, report, error, _ = self.invoke()
        self.assert_failed(report, error)

    def test_original_binding_gate_remains(self):
        _, report, error, _ = self.invoke(patches=(
            mock.patch.object(self.module, "receipt_matches", return_value=False),))
        self.assert_failed(report, error)
        self.assertFalse(report["sections"]["renewal_risk"]["required_input_binding_passed"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    arguments = parser.parse_args()
    CANDIDATE = arguments.candidate.resolve()
    unittest.main(argv=[sys.argv[0]], verbosity=2)
