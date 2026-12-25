"""Bounded stream retention regressions; no subprocess or model execution."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from hepta.hia_agent_process_output import (
    ProcessOutputJournal, STDOUT_CAP, STDERR_CAP, partial_stream, retain_process_output)
from hepta.hia_agent_service import HIAAgentService
from hepta.hia_agent_store import AgentRejected, AgentStore
from abi_output_support import MemoryStore


def observation(**extra):
    return {"mode": "reference", "returncode": 1, "pipes_drained": True,
            "group_absence_observed": True, **extra}


class OutputTests(unittest.TestCase):
    def test_complete_binary_and_empty_streams(self):
        store = MemoryStore()
        binding = {"context": {"id": "fixed"}, "candidate": "retained"}
        journal = ProcessOutputJournal(store, binding)
        binding["context"]["id"] = "mutated"
        captured = journal.capture(b"\x00\xff\n", b"", observation())
        record = store.receipt(captured["receipt"])
        self.assertTrue(captured["complete"])
        self.assertEqual(record["binding"]["context"]["id"], "fixed")
        for name, raw in (("stdout", b"\x00\xff\n"), ("stderr", b"")):
            row = record["streams"][name]
            self.assertTrue(row["complete"])
            self.assertEqual(row["observed_sha256"], sha256(raw).hexdigest())
            self.assertEqual(store.rows[int(row["artifact"]["id"])][0], raw)

    def test_exact_original_caps_then_one_byte_over(self):
        for name, cap in (("stdout", STDOUT_CAP), ("stderr", STDERR_CAP)):
            with self.subTest(name=name):
                store, streams = MemoryStore(), {"stdout": b"", "stderr": b""}
                streams[name] = b"x" * cap
                journal = ProcessOutputJournal(store, {})
                exact = journal.capture(**streams, observation=observation())
                self.assertTrue(exact["complete"])
                streams[name] = b"y"
                over = journal.capture(**streams, observation=observation())
                row = store.receipt(over["receipt"])["streams"][name]
                self.assertFalse(over["complete"])
                self.assertEqual(row["retained_bytes"], 0)
                self.assertEqual(row["observed_bytes"], 1)
                self.assertEqual(row["reason"], "operation_stream_cap")
                self.assertEqual(journal.used[name], cap)

    def test_cumulative_cap_preserves_exact_remaining_prefix(self):
        store = MemoryStore()
        journal = ProcessOutputJournal(store, {})
        journal.capture(b"", b"a" * (STDERR_CAP - 1), observation())
        last = journal.capture(b"", b"bc", observation())
        row = store.receipt(last["receipt"])["streams"]["stderr"]
        self.assertEqual(store.rows[int(row["artifact"]["id"])][0], b"b")
        self.assertEqual(row["observed_sha256"], sha256(b"bc").hexdigest())
        self.assertFalse(row["complete"])
        self.assertEqual(journal.used["stderr"], STDERR_CAP)
        self.assertFalse(journal.capture(b"", b"", observation())["complete"])

    def test_unknown_eof_and_unavailable_are_never_complete(self):
        store = MemoryStore()
        journal = ProcessOutputJournal(store, {})
        output = journal.capture(b"partial", None, observation(pipes_drained=False))
        record = store.receipt(output["receipt"])
        self.assertFalse(output["complete"])
        self.assertEqual(record["streams"]["stdout"]["observed_scope"], "captured_prefix")
        self.assertEqual(record["streams"]["stdout"]["reason"], "unconfirmed_pipe_eof")
        self.assertIsNone(record["streams"]["stderr"]["artifact"])
        self.assertIsNone(record["streams"]["stderr"]["observed_sha256"])

    def test_stream_write_failure_still_attempts_other_stream_and_receipt(self):
        store = MemoryStore(fail_kind="process-stdout-complete")
        journal = ProcessOutputJournal(store, {})
        with self.assertRaises(AgentRejected) as raised:
            journal.capture(b"out", b"err", observation())
        self.assertEqual(raised.exception.code, "E_HIA_PROCESS_OUTPUT")
        self.assertEqual(journal.used, {"stdout": 3, "stderr": 3})
        record = store.receipt(raised.exception.details_artifact)
        self.assertFalse(record["operation_complete"])
        self.assertIsNone(record["streams"]["stdout"]["artifact"])
        self.assertEqual(record["streams"]["stderr"]["observed_bytes"], 3)
        self.assertTrue(record["streams"]["stderr"]["complete"])
        self.assertIn("returncode=1", str(raised.exception))

    def test_receipt_failure_never_returns_success(self):
        store = MemoryStore(fail_kind="process-output-receipt")
        journal = ProcessOutputJournal(store, {})
        with self.assertRaises(AgentRejected) as raised:
            journal.capture(b"out", b"err", observation())
        self.assertIsNone(raised.exception.details_artifact)
        self.assertFalse(journal.complete)
        self.assertEqual(len(store.rows), 2)
        self.assertEqual(journal.used, {"stdout": 3, "stderr": 3})

    def test_corrupt_returned_identity_is_not_accepted(self):
        store = MemoryStore(corrupt=True)
        journal = ProcessOutputJournal(store, {})
        with self.assertRaises(AgentRejected) as raised:
            journal.capture(b"out", b"err", observation())
        record = store.receipt(raised.exception.details_artifact)
        self.assertFalse(record["streams"]["stdout"]["complete"])
        self.assertIsNone(record["streams"]["stdout"]["artifact"])

    def test_original_error_survives_secondary_retention_failure(self):
        first = AgentRejected("E_LITERAL_FIRST", "original execution failure",
                              "execution", retry_action="observe_original")
        journal = ProcessOutputJournal(MemoryStore(fail_kind="process-stdout-complete"), {})
        result = retain_process_output(journal.capture, b"out", b"err", observation(), first)
        self.assertIsNone(result)
        self.assertEqual(first.code, "E_LITERAL_FIRST")
        self.assertEqual(str(first), "original execution failure")
        self.assertEqual(first.output_retention_error["code"], "E_HIA_PROCESS_OUTPUT")
        response = HIAAgentService._error(object(), "literal", first)
        self.assertEqual(response["error"]["code"], "E_LITERAL_FIRST")
        self.assertTrue(response["error"]["message"].startswith("original execution failure"))
        self.assertIn("output retention failure", response["error"]["message"])
        self.assertEqual(response["error"]["details_artifact"], first.details_artifact)

    def test_first_error_survives_interrupted_retention(self):
        first = OSError("original I/O failure")
        def interrupted(*_):
            raise KeyboardInterrupt("literal retention interruption")
        self.assertIsNone(retain_process_output(interrupted, b"", b"", observation(), first))
        self.assertEqual(str(first), "original I/O failure")
        self.assertEqual(first.output_retention_error["type"], "KeyboardInterrupt")

    def test_first_error_and_primary_receipt_survive_successful_retention(self):
        first = AgentRejected("E_LITERAL_FIRST", "original", details_artifact={"id": "original"})
        journal = ProcessOutputJournal(MemoryStore(), {})
        output = retain_process_output(journal.capture, b"", b"trace", observation(), first)
        self.assertTrue(output["complete"])
        self.assertEqual(first.details_artifact, {"id": "original"})
        record = journal.store.receipt(output["receipt"])
        self.assertEqual(record["observation"]["first_error"]["code"], "E_LITERAL_FIRST")
        from types import SimpleNamespace
        response = HIAAgentService._error(SimpleNamespace(store=journal.store), "literal", first)
        linked = journal.store.receipt(response["error"]["details_artifact"])
        self.assertEqual(linked["original_details_artifact"], {"id": "original"})
        self.assertEqual(linked["process_output_receipt"], output["receipt"])
        self.assertEqual(response["error"]["code"], "E_LITERAL_FIRST")
        journal.store.fail_kind = "process-output-error"
        response = HIAAgentService._error(SimpleNamespace(store=journal.store), "literal", first)
        self.assertEqual(response["error"]["code"], "E_LITERAL_FIRST")
        self.assertEqual(response["error"]["details_artifact"], output["receipt"])
        self.assertIn("original details", response["error"]["message"])
        self.assertIn("error-link retention failed", response["error"]["message"])

    def test_partial_timeout_uses_latest_prefix_without_concatenation(self):
        first = subprocess.TimeoutExpired("literal", 1, output=b"ab", stderr=b"x")
        latest = subprocess.TimeoutExpired("literal", 5, output=b"abcd", stderr=None)
        self.assertEqual(partial_stream(latest, first, "output"), b"abcd")
        self.assertEqual(partial_stream(latest, first, "stderr"), b"x")
        self.assertIsNone(partial_stream(OSError("none"), ValueError("none"), "output"))

    def test_real_agent_store_roundtrips_bounded_raw_bytes(self):
        # Run only in the future clean isolated test environment, with all
        # HEPTA_* implementation-selection variables absent.
        import os
        self.assertFalse(any(key.startswith("HEPTA_") for key in os.environ))
        with TemporaryDirectory(prefix="hia-stream-store-test-") as root:
            store = AgentStore(Path(root) / "state")
            try:
                journal = ProcessOutputJournal(store, {"fixture": "real-store"})
                output = journal.capture(b"\x00binary\xff\n", b"fault line\n", observation())
                record, _metadata = store.get_json(output["receipt"])
                for name, expected in (("stdout", b"\x00binary\xff\n"), ("stderr", b"fault line\n")):
                    raw, metadata = store.get(record["streams"][name]["artifact"])
                    self.assertEqual(raw, expected)
                    self.assertTrue(metadata["complete"])
                self.assertEqual(record["streams"]["stderr"]["observed_bytes"], 11)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
