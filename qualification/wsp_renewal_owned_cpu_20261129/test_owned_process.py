"""Bounded actual Linux process controls; no scientific inputs or numerical calls."""
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest.mock import patch
import owned_process as owner


class OwnedProcessTests(unittest.TestCase):
    def exercise(self, code, run_wall=3, side_effect=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "attempt"
        argv = [sys.executable, "-B", "-c", code]
        if side_effect:
            with patch.object(owner.os, "pidfd_open", side_effect=side_effect):
                launch, result = owner.supervise(argv, root, {"test": True}, run_wall=run_wall)
        else:
            launch, result = owner.supervise(argv, root, {"test": True}, run_wall=run_wall)
        raw = (root / "OWNED_LAUNCH.json").read_bytes()
        self.assertEqual(result["launch_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(json.loads((root / "PROCESS_RESULT.json").read_bytes()), result)
        self.assertEqual(owner.children(), [])
        return root, launch, result

    def test_success_fresh_group_and_actual_limits(self):
        code = ("import json,os,resource,signal;"
            "print(json.dumps({'pid':os.getpid(),'group':os.getpgrp(),"
            "'affinity':len(os.sched_getaffinity(0)),"
            "'fsize':resource.getrlimit(resource.RLIMIT_FSIZE),"
            "'memory':resource.getrlimit(resource.RLIMIT_AS),"
            "'sigchld':signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"
            "'threads':[os.getenv(k) for k in "
            "('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')]}))")
        root, _, result = self.exercise(code)
        actual = json.loads((root / "STDOUT.log").read_bytes())
        self.assertEqual(actual["pid"], actual["group"])
        self.assertEqual(actual["affinity"], 1)
        self.assertEqual(actual["threads"], ["1"] * 4)
        self.assertEqual(actual["fsize"], [32 << 20] * 2)
        self.assertEqual(actual["memory"], [2 << 30] * 2)
        self.assertTrue(actual["sigchld"])
        self.assertEqual(result["terminal"], "SUCCEEDED")
        self.assertTrue(result["child_reaped"] and result["process_group_terminated"])
        self.assertGreater(result["waited_cpu_seconds"], 0)

    def test_nonzero_child_is_retained_failure(self):
        _, _, result = self.exercise("raise SystemExit(7)")
        self.assertEqual(result["terminal"], "FAILED")
        self.assertEqual(result["child_exit_code"], 7)
        self.assertTrue(result["cleanup_certain"])

    def test_timeout_reaps_owned_grandchild(self):
        _, _, result = self.exercise("import os,time;os.fork();time.sleep(10)", run_wall=.3)
        self.assertEqual(result["terminal"], "TIMED_OUT")
        self.assertEqual(result["child_signal"], signal.SIGKILL)
        self.assertEqual(len(result["orphan_receipts"]), 1)
        self.assertTrue(result["child_reaped"] and result["cleanup_certain"])

    def test_successful_leader_with_live_orphan_is_not_success(self):
        code = "import os,time\np=os.fork()\nif p:os._exit(0)\ntime.sleep(10)\n"
        _, _, result = self.exercise(code)
        self.assertEqual(result["child_exit_code"], 0)
        self.assertEqual(result["terminal"], "FAILED")
        self.assertEqual(len(result["orphan_receipts"]), 1)
        self.assertTrue(result["cleanup_certain"])

    def test_first_pidfd_failure_still_cleans_exact_child(self):
        actual = os.pidfd_open
        calls = []
        def fault(pid):
            calls.append(pid)
            if len(calls) == 1:
                raise OSError("injected first pidfd failure")
            return actual(pid)
        _, _, result = self.exercise("import time;time.sleep(10)", side_effect=fault)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["terminal"], "FAILED")
        self.assertTrue(result["child_reaped"] and result["cleanup_certain"])
        self.assertIn("injected first pidfd failure", result["error"])

    def test_pidfd_close_ack_failure_retains_actual_cost_and_rejects_success(self):
        actual_open, actual_close = os.pidfd_open, os.close
        opened, injected = [], []
        def traced_open(pid):
            fd = actual_open(pid); opened.append(fd); return fd
        def close_ack(fd):
            actual_close(fd)
            if opened and fd == opened[-1] and not injected:
                injected.append(fd)
                raise OSError("injected close acknowledgement failure")
        with patch.object(owner.os, "pidfd_open", side_effect=traced_open), \
                patch.object(owner.os, "close", side_effect=close_ack):
            _, _, result = self.exercise("pass")
        self.assertTrue(injected)
        self.assertEqual(result["terminal"], "UNKNOWN_CLEANUP")
        self.assertTrue(result["child_reaped"] and result["process_group_terminated"])
        self.assertFalse(result["cleanup_certain"])
        self.assertGreater(result["scientific_cpu_seconds"], 0)
        self.assertIn("close acknowledgement", result["close_errors"][0])

    def test_unreaped_cost_is_prefix_not_zero_total(self):
        partial=owner.science_costs(0.125,None,False)
        self.assertEqual(partial["waited_cpu_seconds"],0.125)
        self.assertIsNone(partial["scientific_cpu_seconds"])
        self.assertFalse(partial["scientific_cost_complete"])
        full=owner.science_costs(0.125,0.25,True)
        self.assertEqual(full["scientific_cpu_seconds"],0.125)
        self.assertTrue(full["scientific_cost_complete"])

    def test_exec_failure_still_reaps_child(self):
        with tempfile.TemporaryDirectory() as temp:
            _, result = owner.supervise(["/nonexistent-fixed-control"], Path(temp) / "attempt",
                {"test": True}, run_wall=3)
            self.assertEqual(result["terminal"], "FAILED")
            self.assertEqual(result["child_exit_code"], 126)
            self.assertTrue(result["cleanup_certain"])

    def test_preexisting_directory_is_untouched(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            marker = root / "marker"; marker.write_bytes(b"original")
            before = sorted(p.name for p in root.iterdir())
            with self.assertRaises(FileExistsError):
                owner.supervise([sys.executable, "-B", "-c", "pass"], root, {"test": True})
            self.assertEqual(sorted(p.name for p in root.iterdir()), before)
            self.assertEqual(marker.read_bytes(), b"original")

    def test_wall_override_cannot_expand_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "never"
            with self.assertRaises(ValueError):
                owner.supervise([sys.executable], root, {}, run_wall=541)
            self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
