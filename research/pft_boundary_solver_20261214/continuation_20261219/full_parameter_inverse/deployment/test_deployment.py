"""Local dummy-process checks; never loads a model or calls a remote service."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
import io


HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


supervisor = load("supervise_full_parameter")
builder = load("build_bundle")


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux process supervision")
class DeploymentChecks(unittest.TestCase):
    def run_dummy(self, program, stop=None, wall=5):
        with tempfile.TemporaryDirectory(prefix="pft-full-parameter-supervision-") as temporary:
            directory = Path(temporary)
            result = supervisor.supervise(
                [sys.executable, "-B", "-c", program], directory, directory,
                sorted(os.sched_getaffinity(0))[:1], stop or {"number": None},
                wall_seconds=wall, memory_bytes=1024**3, cpu_seconds=10,
                sample_seconds=0.02, cleanup_grace_seconds=0.5)
            stdout = (directory / "stdout.bin").read_text()
            started = directory / "CHILD_STARTED.json"
            return result, stdout, None if not started.exists() else json.loads(started.read_text())

    def test_normal_child_tree_and_final_reap_order(self):
        events = []
        original_wait = supervisor.wait_without_reaping
        original_reap = os.wait4
        def peek(pid):
            events.append("peek")
            return original_wait(pid)
        def reap(pid, options):
            events.append("reap")
            return original_reap(pid, options)
        program = ("import subprocess,sys; "
                   "result=subprocess.run([sys.executable,'-B','-c','print(123)']); "
                   "print(456,flush=True); sys.exit(result.returncode)")
        with mock.patch.object(supervisor, "wait_without_reaping", side_effect=peek), \
             mock.patch.object(supervisor.os, "wait4", side_effect=reap):
            result, stdout, started = self.run_dummy(program)
        self.assertEqual(result["state"], "succeeded")
        self.assertEqual(stdout.strip().splitlines(), ["123", "456"])
        self.assertTrue(result["owned_process_group_stopped"])
        self.assertTrue(result["leader_retained_until_cleanup"])
        self.assertEqual(result["cleanup_actions"], [])
        self.assertEqual(events.count("reap"), 1)
        self.assertEqual(events[-1], "reap")
        self.assertEqual(started["pid"], started["session"])
        self.assertGreaterEqual(result["wait4_cpu_user_seconds"], 0)
        self.assertGreater(result["sampled_group_rss_peak_bytes"], 0)

    def test_timeout_stops_owned_launcher_and_child_preserving_partial(self):
        program = (
            "import subprocess,sys,signal,time\n"
            "child=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(30)'])\n"
            "def stop(sig,frame):\n"
            "    child.wait(timeout=1)\n"
            "    raise SystemExit(4)\n"
            "signal.signal(signal.SIGTERM,stop)\n"
            "print('partial',flush=True)\n"
            "time.sleep(30)\n"
        )
        result, stdout, started = self.run_dummy(program, wall=0.35)
        self.assertEqual(result["reason"], "wall_timeout")
        self.assertEqual(result["state"], "failed")
        self.assertTrue(result["owned_process_group_stopped"])
        self.assertEqual(stdout.strip(), "partial")
        self.assertTrue(result["partial_outputs_preserved"])
        self.assertFalse(result["automatic_retry"])
        self.assertTrue(all(item["process_group"] == started["pid"] for item in result["cleanup_actions"]))
        self.assertLess(result["wall_seconds"], 3)

    def test_signal_flag_stops_started_group_without_exception_handler(self):
        flag = {"number": None}
        original = supervisor.process_group_members
        def observing(pgid):
            value = original(pgid)
            flag["number"] = signal.SIGTERM
            return value
        with mock.patch.object(supervisor, "process_group_members", side_effect=observing):
            result, _stdout, _started = self.run_dummy("import time;time.sleep(30)", stop=flag)
        self.assertEqual(result["reason"], "signal_15")
        self.assertTrue(result["owned_process_group_stopped"])
        self.assertEqual(result["signal_received"], signal.SIGTERM)

    def test_cpu_qualification_rejects_non_cpu_runtime(self):
        value = {"complete": True, "runtime": {"torch": "2.13.0+cpu", "transformers": "4.57.3",
                 "cuda": None, "hip": None, "gpt_neox_imported": True},
                 "pip_check": {"returncode": 0}}
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "qualification.json"
            path.write_text(json.dumps(value))
            self.assertIn("sha256", supervisor.qualified_environment(path))
            value["runtime"]["hip"] = "present"
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, "not qualified"):
                supervisor.qualified_environment(path)

    def test_source_bundle_roundtrip_is_exact_and_deterministic(self):
        entries = builder.source_entries()
        self.assertEqual(len(entries), 13)
        first = builder.archive_bytes(entries)
        self.assertEqual(first, builder.archive_bytes(entries))
        self.assertEqual(hashlib.sha256(entries["full_parameter_inverse/SOURCE_FREEZE.json"]).hexdigest(),
                         supervisor.FREEZE_SHA)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with zipfile.ZipFile(io.BytesIO(first)) as archive:
                archive.extractall(directory)
            self.assertEqual(len(supervisor.verify_source(directory)), 11)
            changed = directory / "full_parameter_inverse/inverse_math.py"
            changed.write_bytes(changed.read_bytes() + b"\n# altered\n")
            with self.assertRaisesRegex(ValueError, "scientific source changed"):
                supervisor.verify_source(directory)


if __name__ == "__main__":
    unittest.main()
