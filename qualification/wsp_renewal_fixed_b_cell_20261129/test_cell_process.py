"""Small actual owned processes; no private inputs, model calls or cloud jobs."""
import errno
import json
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch
import unittest
from cell_process import launch_owned


class ProcessTests(unittest.TestCase):
    def test_fork_keeps_official_group_and_waits_for_all_child_cpu(self):
        with tempfile.TemporaryDirectory() as root:
            directory=Path(root)/"attempt"
            def task(work,budget,stage):
                stage("SYNTHETIC")
                work["synthetic_iterations"]=1
                return dict(status="SYNTHETIC_COMPLETED",process_group=os.getpgrp())
            receipt=launch_owned(directory,task,{},lambda:None)
            result=json.loads((directory/"RESULT.json").read_text())
            self.assertEqual(result["process_group"],os.getpgrp())
            self.assertTrue(receipt["child_reaped"])
            self.assertTrue(receipt["scientific_result_qualified"])
            self.assertGreater(receipt["waited_child_cpu_seconds"],0)
            self.assertEqual(receipt["unresolved_upper_if_incomplete"],None)

    def test_external_timeout_kills_owned_child_and_preserves_unknown_work_bound(self):
        with tempfile.TemporaryDirectory() as root,patch("cell_process.PARENT_WALL",.08):
            def task(work,budget,stage):
                stage("SYNTHETIC_BLOCK")
                time.sleep(2)
                return dict(status="SHOULD_NOT_COMPLETE")
            directory=Path(root)/"attempt"
            receipt=launch_owned(directory,task,{},lambda:None)
            self.assertTrue(receipt["wall_timeout"])
            self.assertTrue(receipt["child_reaped"])
            self.assertFalse(receipt["scientific_result_qualified"])
            self.assertEqual(receipt["exit_code"],-9)
            self.assertTrue((directory/"STARTED.json").exists())
            self.assertIsNotNone(receipt["unresolved_upper_if_incomplete"])

    def test_failed_phase_retains_cost_and_cannot_be_reused(self):
        with tempfile.TemporaryDirectory() as root:
            directory=Path(root)/"attempt"
            def task(work,budget,stage):
                work["attempted_synthetic_operation"]=1
                raise ValueError("synthetic failure")
            receipt=launch_owned(directory,task,{},lambda:None)
            result=json.loads((directory/"RESULT.json").read_text())
            self.assertFalse(receipt["scientific_result_qualified"])
            self.assertEqual(result["work"]["attempted_synthetic_operation"],1)
            before=(directory/"PROCESS_RECEIPT.json").read_bytes()
            with self.assertRaises(FileExistsError):
                launch_owned(directory,task,{},lambda:None)
            self.assertEqual((directory/"PROCESS_RECEIPT.json").read_bytes(),before)

    def test_pidfd_failure_uses_confirmed_unreaped_pid_fallback(self):
        with tempfile.TemporaryDirectory() as root,patch("cell_process.os.pidfd_open",
                side_effect=OSError(errno.EMFILE,"synthetic pidfd failure")):
            def task(work,budget,stage):
                time.sleep(1)
                return dict(status="SHOULD_NOT_COMPLETE")
            receipt=launch_owned(Path(root)/"attempt",task,{},lambda:None)
            self.assertTrue(receipt["child_reaped"])
            self.assertFalse(receipt["scientific_result_qualified"])
            self.assertIn("synthetic pidfd failure",receipt["wait_error"])
            self.assertGreaterEqual(receipt["waited_child_cpu_seconds"],0)

    def test_unknown_wait_identity_never_claims_completed_cpu_or_qualification(self):
        real_fork,real_wait=os.fork,os.wait4
        pids=[]
        def fork():
            pid=real_fork()
            if pid>0:pids.append(pid)
            return pid
        try:
            with tempfile.TemporaryDirectory() as root,patch("cell_process.os.fork",side_effect=fork),patch(
                    "cell_process.os.wait4",side_effect=ChildProcessError(errno.ECHILD,"synthetic wait unknown")):
                receipt=launch_owned(Path(root)/"attempt",lambda *a:dict(status="SYNTHETIC"),
                    {},lambda:None)
                self.assertEqual(receipt["state"],"UNKNOWN")
                self.assertFalse(receipt["child_reaped"])
                self.assertIsNone(receipt["waited_child_cpu_seconds"])
                self.assertFalse(receipt["scientific_result_qualified"])
        finally:
            # The control deliberately hid the real child from the tested wait API.
            # The test owner still reaps it; production UNKNOWN never advances parents.
            for pid in pids:
                real_wait(pid,0)

    def test_pidfd_close_error_is_durable_uncertain_cleanup(self):
        actual_open,actual_close=os.pidfd_open,os.close
        descriptors=set()
        def opened(pid):
            fd=actual_open(pid);descriptors.add(fd);return fd
        def close(fd):
            actual_close(fd)
            if fd in descriptors:
                descriptors.remove(fd)
                raise OSError(errno.EINTR,"synthetic close acknowledgement")
        with tempfile.TemporaryDirectory() as root,patch("cell_process.os.pidfd_open",
                side_effect=opened),patch("cell_process.os.close",side_effect=close):
            directory=Path(root)/"attempt"
            receipt=launch_owned(directory,lambda *a:dict(status="SYNTHETIC"),{},lambda:None)
            self.assertTrue(receipt["child_reaped"])
            self.assertFalse(receipt["cleanup_certain"])
            self.assertEqual(receipt["state"],"UNKNOWN")
            self.assertFalse(receipt["scientific_result_qualified"])
            self.assertIn("close unresolved",receipt["wait_error"])
            self.assertTrue((directory/"PROCESS_RECEIPT.json").exists())

    def test_spawn_failure_is_durable_and_not_retryable(self):
        with tempfile.TemporaryDirectory() as root,patch("cell_process.os.fork",side_effect=OSError("fork denied")):
            directory=Path(root)/"attempt"
            receipt=launch_owned(directory,lambda *a:None,{},lambda:None)
            self.assertFalse(receipt["child_created"])
            self.assertTrue(receipt["attempt_started"])
            self.assertFalse(receipt["scientific_result_qualified"])
            self.assertTrue((directory/"PROCESS_RECEIPT.json").exists())


if __name__=="__main__":
    unittest.main()
