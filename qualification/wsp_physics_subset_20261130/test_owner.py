"""Four new actual ownership controls; no model/data import or forward."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from owner import bound

class Ownership(unittest.TestCase):
    def test_actual_success_retains_complete_output_and_waited_cpu(self):
        with tempfile.TemporaryDirectory() as tmp:
            log=Path(tmp)/"success.log"
            result=bound([sys.executable,"-c","print('complete-original-output')"],log,2,2,2)
            self.assertEqual(log.read_text(),"complete-original-output\n")
            self.assertEqual(result["returncode"],0)
            self.assertTrue(result["reaped"] and result["cleanup_confirmed"])
            self.assertGreater(result["complete_wait4_cpu_seconds"],0)

    def test_original_nonzero_is_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=bound([sys.executable,"-c","raise SystemExit(23)"],Path(tmp)/"failed.log",2,2,2)
            self.assertEqual(result["returncode"],23)
            self.assertTrue(result["reaped"] and result["cleanup_confirmed"])

    def test_real_deadline_sigkill_retains_prefix_and_reaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            log=Path(tmp)/"killed.log"
            result=bound([sys.executable,"-c","import time;print('durable-prefix',flush=True);time.sleep(5)"],log,2,.15,2)
            self.assertEqual(log.read_text(),"durable-prefix\n")
            self.assertEqual(result["returncode"],-9)
            self.assertTrue(result["timeout"] and result["reaped"] and result["cleanup_confirmed"])

    def test_attempt_two_rejects_before_create_or_fork(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"must-not-exist"
            run=subprocess.run([sys.executable,str(Path(__file__).with_name("owner.py")),str(output)],
                capture_output=True,env=dict(os.environ,GITHUB_RUN_ATTEMPT="2"),timeout=2)
            self.assertNotEqual(run.returncode,0)
            self.assertIn(b"rerun forbidden",run.stderr)
            self.assertFalse(output.exists())

if __name__=="__main__":unittest.main()
