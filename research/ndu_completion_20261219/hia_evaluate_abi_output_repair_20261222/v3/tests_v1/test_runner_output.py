"""Runner integration with an explicit fake Popen; never execute an image."""
from contextlib import ExitStack
from hashlib import sha256
import json
import signal
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hepta import hia_agent_runner as runner
from hepta.hia_agent_process_output import ProcessOutputJournal, STDERR_CAP
from hepta.hia_agent_store import AgentRejected
from abi_output_support import FUNCTION, SIGNATURE, MemoryStore

ARTIFACT = b"literal bytes, not a native image"
CASES = [{"function": FUNCTION, "arguments": [0, 0, 0]}]


class ProcessFixture:
    pid = 2147483000
    args = ["fixture-no-process"]

    def __init__(self, script, returncode):
        self.script = list(script)
        self.final_returncode = returncode
        self.returncode = None
        self.calls = []

    def communicate(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        self.returncode = self.final_returncode
        return item


def report(mode="native"):
    return json.dumps({"schema": "hepta.hia.agent." + mode + "-observation.v1",
        "artifact_sha256": sha256(ARTIFACT).hexdigest(), "planned_cases": 1,
        "repetitions": 1, "warmup": 0, "complete": True,
        "observations": [{"status": "returned", "values": [0], "mismatch": False}]}).encode()


class RunnerTests(unittest.TestCase):
    def invoke(self, process, journal, *, mode="native", kill_error=None,
               capture=None, clock=None):
        def killpg(_pid, operation):
            if kill_error is not None:
                raise kill_error
            if operation == 0:
                raise ProcessLookupError()
        with ExitStack() as stack:
            popen = stack.enter_context(patch.object(runner.subprocess, "Popen", return_value=process))
            stack.enter_context(patch.object(runner.os, "killpg", side_effect=killpg))
            stack.enter_context(patch.object(runner, "_execution_module", return_value=None))
            if clock is not None:
                stack.enter_context(patch.object(runner.time, "monotonic_ns", side_effect=lambda: clock[0]))
            options = {"timeout_ms": 30000, "memory_bytes": 268435456,
                       "_output_retainer": capture or journal.capture,
                       "_output_scope": {"phase": mode, "subject": "fixture"}}
            if mode == "reference":
                result = runner.run_reference_batch(SimpleNamespace(canonical_bytes=ARTIFACT),
                                                    CASES, **options)
            else:
                result = runner.run_native_batch(ARTIFACT, {FUNCTION: SIGNATURE}, CASES, **options)
            popen.assert_called_once()
            self.assertEqual(process.script, [])
            return result

    def assert_streams(self, result, journal, stdout, stderr):
        record = journal.store.receipt(result["process_output"]["receipt"])
        for name, raw in (("stdout", stdout), ("stderr", stderr)):
            row = record["streams"][name]
            self.assertEqual(row["observed_sha256"], sha256(raw).hexdigest())
            self.assertEqual(journal.store.rows[int(row["artifact"]["id"])][0], raw)
            self.assertTrue(row["complete"])
        return record

    def test_complete_native_literal_reply_is_retained(self):
        stdout, stderr = report(), b"diagnostic\n"
        journal = ProcessOutputJournal(MemoryStore(), {})
        result = self.invoke(ProcessFixture([(stdout, stderr)], 0), journal)
        self.assertEqual(result["status"], "returned")
        self.assertTrue(result["termination_confirmed"])
        self.assert_streams(result, journal, stdout, stderr)

    def test_complete_reference_literal_reply_is_retained(self):
        stdout, stderr = report("reference"), b""
        journal = ProcessOutputJournal(MemoryStore(), {})
        result = self.invoke(ProcessFixture([(stdout, stderr)], 0), journal, mode="reference")
        self.assertEqual(result["status"], "returned")
        self.assert_streams(result, journal, stdout, stderr)

    def test_fault_retains_original_stderr_instead_of_only_hash(self):
        stdout, stderr = b"", b"literal child failure; not reconstructed old stderr\n"
        journal = ProcessOutputJournal(MemoryStore(), {})
        result = self.invoke(ProcessFixture([(stdout, stderr)], 1), journal, mode="reference")
        self.assertEqual(result["status"], "faulted")
        self.assertEqual(result["returncode"], 1)
        self.assertIsNone(result["report"])
        self.assert_streams(result, journal, stdout, stderr)

    def test_trap_retains_both_streams(self):
        journal = ProcessOutputJournal(MemoryStore(), {})
        result = self.invoke(ProcessFixture([(b"partial", b"trap")], -signal.SIGABRT), journal)
        self.assertEqual(result["status"], "trapped")
        self.assert_streams(result, journal, b"partial", b"trap")

    def test_oversize_stream_is_incomplete_and_cannot_return(self):
        journal = ProcessOutputJournal(MemoryStore(), {})
        result = self.invoke(ProcessFixture([(report(), b"e" * (STDERR_CAP + 1))], 0), journal)
        self.assertEqual(result["status"], "invalid_report")
        self.assertFalse(result["process_output"]["complete"])
        record = journal.store.receipt(result["process_output"]["receipt"])
        self.assertEqual(record["streams"]["stderr"]["retained_bytes"], STDERR_CAP)
        self.assertEqual(record["streams"]["stderr"]["observed_bytes"], STDERR_CAP + 1)

    def test_timeout_drained_once_preserves_complete_streams(self):
        first = subprocess.TimeoutExpired("literal", 30, output=b"old")
        process = ProcessFixture([first, (b"full", b"deadline")], -signal.SIGKILL)
        journal = ProcessOutputJournal(MemoryStore(), {})
        result = self.invoke(process, journal)
        self.assertEqual(result["status"], "budget_exceeded")
        self.assertEqual(len(process.calls), 2)
        self.assertEqual(process.calls[1][1], {"timeout": 5})
        self.assert_streams(result, journal, b"full", b"deadline")

    def test_failed_drain_preserves_first_error_and_available_prefix(self):
        first = subprocess.TimeoutExpired("literal", 30, output=b"a")
        later = subprocess.TimeoutExpired("literal", 5, output=b"abc", stderr=b"e")
        process = ProcessFixture([first, later], None)
        journal = ProcessOutputJournal(MemoryStore(), {})
        with self.assertRaises(subprocess.TimeoutExpired) as raised:
            self.invoke(process, journal)
        self.assertIs(raised.exception, first)
        self.assertEqual(len(process.calls), 2)
        record = journal.store.receipt(first.details_artifact)
        self.assertFalse(record["operation_complete"])
        row = record["streams"]["stdout"]
        self.assertEqual(journal.store.rows[int(row["artifact"]["id"])][0], b"abc")
        self.assertEqual(row["reason"], "unconfirmed_pipe_eof")

    def test_communication_error_remains_first_after_drain(self):
        first = OSError("literal communicate error")
        process = ProcessFixture([first, (b"out", b"err")], 1)
        journal = ProcessOutputJournal(MemoryStore(), {})
        with self.assertRaises(OSError) as raised:
            self.invoke(process, journal)
        self.assertIs(raised.exception, first)
        record = journal.store.receipt(first.details_artifact)
        self.assertEqual(record["observation"]["first_error"]["message"], str(first))
        self.assertTrue(record["streams"]["stderr"]["complete"])

    def test_cleanup_failure_does_not_replace_first_exception(self):
        first = subprocess.TimeoutExpired("literal", 30, output=b"prefix")
        process = ProcessFixture([first], None)
        journal = ProcessOutputJournal(MemoryStore(), {})
        with self.assertRaises(subprocess.TimeoutExpired) as raised:
            self.invoke(process, journal, kill_error=PermissionError("literal kill failure"))
        self.assertIs(raised.exception, first)
        self.assertEqual(len(process.calls), 1)
        record = journal.store.receipt(first.details_artifact)
        self.assertFalse(record["operation_complete"])
        self.assertIsNone(record["observation"]["group_absence_observed"])

    def test_group_observation_failure_still_keeps_drained_streams(self):
        first = PermissionError("literal group observation")
        journal = ProcessOutputJournal(MemoryStore(), {})
        with self.assertRaises(PermissionError) as raised:
            self.invoke(ProcessFixture([(b"out", b"err")], 0), journal, kill_error=first)
        self.assertIs(raised.exception, first)
        record = journal.store.receipt(first.details_artifact)
        self.assertTrue(record["streams"]["stderr"]["complete"])
        self.assertFalse(record["observation"]["group_absence_observed"])

    def test_retention_time_is_inside_existing_runner_deadline(self):
        clock = [0]
        journal = ProcessOutputJournal(MemoryStore(), {})
        def capture(*args):
            result = journal.capture(*args)
            clock[0] = 30_000_000_000
            return result
        result = self.invoke(ProcessFixture([(report(), b"")], 0), journal,
                             capture=capture, clock=clock)
        self.assertEqual(result["status"], "budget_exceeded")
        self.assertTrue(result["process_output"]["complete"])
        self.assertEqual(int(result["wall_ns"]), 30_000_000_000)

    def test_retainer_cannot_enable_another_execution_mode(self):
        with patch.object(runner.subprocess, "Popen") as popen:
            with self.assertRaises(AgentRejected) as raised:
                runner.run_native_batch(ARTIFACT, {FUNCTION: SIGNATURE}, CASES,
                    _mode="scalar-call-loaded-execution", _output_retainer=lambda *_: None)
            self.assertEqual(raised.exception.code, "E_HIA_EXECUTION_PROFILE")
            popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
