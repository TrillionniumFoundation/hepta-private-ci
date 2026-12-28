"""Stop-order fixtures and a real owned-group cleanup control; no Cell execution."""
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import run_state_router_process_suite as suite
from .native_renewal import QualificationError, durable_json, exception_record


class ProcessSuiteTests(unittest.TestCase):
    def setUp(self):
        self.temporary = None
        root = os.environ.get("HEPTA_PROCESS_SUITE_CASES")
        if root:
            self.directory = Path(root)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(native_FFI_calls=0,reference_Cell_evaluations=0,
                             processes_spawned=0,registered_native_qualifications=0)

    def tearDown(self):
        durable_json(self.directory/"CASE.json",self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def stopping_fixture(self, failed_index):
        attempted = []
        output = self.directory/"fixture_output"

        def run_case(root,target,index,fault,commit,reference):
            attempted.append(fault)
            return dict(fixture_only=True,index=index,fault=fault,returncode=1 if index==failed_index else 0,
                        exception=None,case_output=str(target/"not_an_actual_run"))

        def inspect(process,commit):
            if process["index"]==failed_index:
                raise QualificationError("fixture_child_failure")
            return dict(fixture_only=True,completed_control_index=process["index"])

        def write_fixture(path,value):
            durable_json(path,dict(value,development_orchestration_fixture=True,
                source_validation_mocked=True,actual_native_FFI_calls=0,
                actual_reference_Cell_evaluations=0,actual_case_processes=0))

        with patch.object(suite,"source_package",return_value={"manifest_sha256":"f"*64}), \
             patch.object(suite,"require_process_sources",return_value=None), \
             patch.object(suite,"run_case",side_effect=run_case), \
             patch.object(suite,"inspect_case",side_effect=inspect), \
             patch.object(suite,"durable_json",side_effect=write_fixture):
            with self.assertRaisesRegex(QualificationError,"fixture_child_failure") as caught:
                suite.run(output,"a"*40,os.environ["HEPTA_PROCESS_REFERENCE_ARCHIVE"])
        failure = json.loads((output/"SUITE_FAILURE.json").read_text())
        self.assertEqual(attempted,list(suite.CASES[:failed_index+1]))
        self.assertEqual(failure["unattempted_cases"],list(suite.CASES[failed_index+1:]))
        self.assertEqual(len(failure["completed_case_checks"]),failed_index)
        self.assertFalse((output/"SUITE.json").exists())
        self.assertFalse(failure["automatic_retry"])
        self.evidence.update(expected_refusal=exception_record(caught.exception),
            orchestration_fixture=True,attempted=attempted,unattempted=failure["unattempted_cases"])

    def test_first_failure_stops_all_three_registered_probes(self):
        self.stopping_fixture(0)

    def test_first_probe_failure_stops_remaining_two_without_repeating_main(self):
        self.stopping_fixture(1)

    def test_unowned_or_current_process_group_is_never_signalled(self):
        for process in (SimpleNamespace(pid=os.getpid(),hepta_owned_session=os.getpid()),
                        SimpleNamespace(pid=999999)):
            with patch.object(suite.os,"killpg",side_effect=AssertionError("must not signal")):
                with self.assertRaisesRegex(QualificationError,"owned fresh case session required") as caught:
                    suite.stop_owned_group(process)
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_real_fresh_session_terminates_and_reaps_its_waiting_child(self):
        program = """import json,os,signal,subprocess,sys
child_code = "import os,signal; print(os.getpid(),flush=True); signal.pause()"
child = subprocess.Popen([sys.executable,"-c",child_code],stdout=subprocess.PIPE,text=True)
ready = child.stdout.readline().strip()
def terminate(signum,frame):
    code = child.wait(timeout=2)
    print(json.dumps(dict(parent_pid=os.getpid(),child_pid=child.pid,child_returncode=code)),flush=True)
    raise SystemExit(0)
signal.signal(signal.SIGTERM,terminate)
print(json.dumps(dict(parent_pid=os.getpid(),child_pid=child.pid,child_ready=ready)),flush=True)
signal.pause()
"""
        raw,process = b"",None
        began = time.monotonic_ns()
        self.evidence.update(cleanup_control_has_no_native_or_reference_backend=True,
                             additional_child_creation_unknown=True)
        with (self.directory/"GROUP.stderr.log").open("xb") as stderr:
            try:
                process = subprocess.Popen([sys.executable,"-c",program],stdout=subprocess.PIPE,
                    stderr=stderr,stdin=subprocess.DEVNULL,start_new_session=True)
                process.hepta_owned_session = process.pid
                self.evidence["processes_spawned"] = 1
                selector = selectors.DefaultSelector()
                try:
                    selector.register(process.stdout,selectors.EVENT_READ)
                    self.assertTrue(selector.select(3),"bounded real process readiness")
                    raw = os.read(process.stdout.fileno(),4096)
                finally:
                    selector.close()
                ready = json.loads(raw)
                self.assertEqual(ready["parent_pid"],process.pid)
                self.assertEqual(ready["child_ready"],str(ready["child_pid"]))
                self.assertNotEqual(ready["child_pid"],process.pid)
                self.evidence.update(processes_spawned=2,additional_child_creation_unknown=False)
                result = suite.stop_owned_group(process)
                remainder,_ = process.communicate(timeout=2)
                raw += remainder
                closed = json.loads(remainder)
                self.assertEqual(result["leader_returncode"],0)
                self.assertEqual(result["errors"],[])
                self.assertEqual(closed["child_pid"],ready["child_pid"])
                self.assertEqual(closed["child_returncode"],-signal.SIGTERM)
                self.evidence.update(readiness=ready,cleanup=result,closed=closed,
                    measured_control_wall_ns=time.monotonic_ns()-began,
                    controlled_wait_is_not_main_work_or_overlap=True)
            finally:
                if process is not None and process.poll() is None:
                    self.evidence["final_cleanup"] = suite.stop_owned_group(process)
                if process is not None and process.stdout is not None:
                    process.stdout.close()
                stderr.flush()
                os.fsync(stderr.fileno())
                with (self.directory/"GROUP.stdout.log").open("xb") as stdout:
                    stdout.write(raw)
                    stdout.flush()
                    os.fsync(stdout.fileno())


if __name__=="__main__":
    unittest.main()
