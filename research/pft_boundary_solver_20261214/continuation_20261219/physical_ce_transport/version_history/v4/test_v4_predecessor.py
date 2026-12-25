"""Read-only recorded-receipt checks; never execute a CLI, cache or cloud task."""

import copy
import json
from pathlib import Path
import unittest

import supervise as t


class FailedPreparationGateTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).resolve().parent / "test_fixtures/v3_failed_preparation"
        self.stop = (fixture / "STOPPED.json").read_bytes()
        self.ledger = (fixture / "LEDGER.jsonl").read_bytes()
        self.stderr = (fixture / "STDERR.bin").read_bytes()
        self.pin = json.loads((t.HERE / "PROTOCOL.json").read_text())["predecessor_failed_preparation_stop"]

    def rebound(self, events):
        # Rebind hashes only to test semantic rejection independently of the
        # outer immutable-byte check. Production never recomputes these pins.
        previous, lines = None, []
        for index, event in enumerate(events):
            event.update(sequence=index, previous_sha256=previous)
            raw = t.canonical(event)
            previous = t.sha(raw)
            lines.append(raw)
        ledger = b"".join(lines)
        stop = t.canonical({**events[-1]["data"], "last_ledger_event_sha256": previous})
        pin = {**self.pin, "stop_sha256": t.sha(stop), "ledger_sha256": t.sha(ledger)}
        return stop, ledger, self.stderr, pin

    def test_exact_recorded_known_failure_is_the_only_admitted_predecessor(self):
        admitted = t.verify_failed_preparation_predecessor(self.stop, self.ledger, self.stderr, self.pin)
        self.assertEqual(admitted["ledger_events"], 9)
        self.assertEqual(admitted["local_commands"], 1)
        self.assertEqual(admitted["returncode"], 1)
        self.assertEqual(admitted["original_keys"], [])
        self.assertEqual(admitted["original_identity"], {})
        self.assertTrue(admitted["local_process_group_stopped"])
        self.assertTrue(admitted["prior_cost_is_separate_from_new_run"])

    def test_unknown_or_additional_work_never_passes_even_with_rebound_test_hashes(self):
        for change in ("count", "key", "job", "unknown", "exit", "group", "signal", "scan", "stage", "source"):
            events = [json.loads(line) for line in self.ledger.splitlines()]
            result, stopped = events[7]["data"], events[8]["data"]
            if change == "count":
                stopped["cost"]["local_commands"] = 2
            elif change == "key":
                stopped["original_keys"] = ["UNRESOLVED_ORIGINAL_KEY"]
            elif change == "job":
                stopped["original_identity"] = {"job_id": "UNRESOLVED_ORIGINAL_JOB"}
            elif change == "unknown":
                result["state"] = "unknown"
            elif change == "exit":
                result["returncode"] = None
            elif change == "group":
                result["local_process_group_stopped"] = False
            elif change == "signal":
                result["pending_signal"] = 15
            elif change == "scan":
                result["lifecycle"]["group_before_reap"]["scan_complete"] = False
            elif change == "stage":
                events[5]["data"]["stage"] = result["stage"] = "colab_submit"
            elif change == "source":
                events[3]["data"]["science"]["files"]["prepare_problem.py"] = "0" * 64
            stopped["last_command_receipt"] = copy.deepcopy(result)
            with self.subTest(change=change), self.assertRaises(t.Stopped):
                t.verify_failed_preparation_predecessor(*self.rebound(events))

    def test_exact_nine_event_chain_stderr_and_byte_pins_are_required(self):
        with self.assertRaisesRegex(t.Stopped, "hash_mismatch"):
            t.verify_failed_preparation_predecessor(self.stop + b" ", self.ledger, self.stderr, self.pin)
        events = [json.loads(line) for line in self.ledger.splitlines()]
        events.insert(8, {"schema": "pft.physical-ce.transport-event.v1", "kind": "cloud_submit_intent", "data": {}})
        with self.assertRaisesRegex(t.Stopped, "ledger_extent"):
            t.verify_failed_preparation_predecessor(*self.rebound(events))
        events = [json.loads(line) for line in self.ledger.splitlines()]
        events[6]["kind"] = "cloud_submit_intent"
        with self.assertRaisesRegex(t.Stopped, "chain_mismatch"):
            t.verify_failed_preparation_predecessor(*self.rebound(events))
        changed = self.stderr.replace(b"ValueError: Q proposal residual", b"ValueError: OTHER failure reason")
        pin = {**self.pin, "stderr_sha256": t.sha(changed), "stderr_bytes": len(changed)}
        with self.assertRaises(t.Stopped):
            t.verify_failed_preparation_predecessor(self.stop, self.ledger, changed, pin)


if __name__ == "__main__":
    unittest.main()
