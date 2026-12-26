"""Read-only v4 retirement and prebound CPU admission; no runtime or model calls."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import supervise as t


class RetiredQueuedGateTests(unittest.TestCase):
    def setUp(self):
        self.protocol = json.loads((t.HERE / "PROTOCOL.json").read_bytes())
        self.prior = self.protocol["retired_queued_predecessor"]
        self.fixture = t.HERE / "test_fixtures/v4_retired"
        self.raw = {name: (self.fixture / name).read_bytes() for name in self.prior["files"]}
        self.run = self.prior["relative_run"]
        self.create = (self.fixture / "CPU_CREATE.json").read_bytes()
        self.bind = (self.fixture / "CPU_BIND.json").read_bytes()

    def rebound(self, raw, events=None):
        raw = dict(raw)
        if events is not None:
            for event in events:
                if event["kind"] == "command_result":
                    result = event["data"]
                    raw[self.run + "/commands/" + result["call_id"] + "/RECEIPT.json"] = t.canonical(result)
                    if result["call_id"] == "0007_colab_run":
                        events[-1]["data"]["last_command_receipt"] = copy.deepcopy(result)
            previous, lines = None, []
            for index, event in enumerate(events):
                event.update(sequence=index, previous_sha256=previous)
                line = t.canonical(event)
                lines.append(line)
                previous = t.sha(line)
            raw[self.run + "/LEDGER.jsonl"] = b"".join(lines)
            raw[self.run + "/STOPPED.json"] = t.canonical({
                **events[-1]["data"], "last_ledger_event_sha256": previous})
        prior = copy.deepcopy(self.prior)
        for name, payload in raw.items():
            prior["files"][name] = {"bytes": len(payload), "sha256": t.sha(payload)}
        return raw, prior

    def events(self):
        return [json.loads(line) for line in self.raw[self.run + "/LEDGER.jsonl"].splitlines()]

    def admission(self):
        return t.verify_retired_queued_predecessor(self.raw, self.prior, self.protocol)

    def test_exact_recorded_retirement_and_cpu_binding(self):
        admitted = self.admission()
        self.assertEqual((admitted["ledger_events"], admitted["local_commands"]), (49, 8))
        self.assertEqual((admitted["original_job_state"], admitted["submit_attempts"]), ("cancelled", 0))
        self.assertFalse(admitted["cloud_execution_stopped"])
        self.assertTrue(admitted["all_local_process_groups_stopped"])
        self.assertTrue(admitted["prior_cost_is_separate_from_new_run"])
        self.assertFalse(admitted["old_owner0_response_reused"])
        result = t.verify_registered_cpu_binding(self.create, self.bind,
            self.protocol["registered_cpu"], self.protocol, admitted)
        self.assertEqual(result["binding"], self.protocol["registered_cpu"]["binding"])
        record = json.loads(json.loads(self.bind)["stdout"])
        self.assertEqual(result["binding"]["session_id"], record["client_session_id"])
        self.assertNotEqual(result["binding"]["session_id"], record["server_session_id"])
        self.assertFalse(result["automatic_runtime_replacement"])

    def test_exact_bytes_and_complete_file_set_are_required(self):
        missing = dict(self.raw)
        missing.pop(self.prior["cancellation_file"])
        with self.assertRaisesRegex(t.Stopped, "evidence_set"):
            t.verify_retired_queued_predecessor(missing, self.prior, self.protocol)
        changed = dict(self.raw)
        changed[self.run + "/STOPPED.json"] += b" "
        with self.assertRaisesRegex(t.Stopped, "hash_mismatch"):
            t.verify_retired_queued_predecessor(changed, self.prior, self.protocol)
        with self.assertRaisesRegex(t.Stopped, "hash_mismatch"):
            t.verify_registered_cpu_binding(self.create, self.bind + b"\n",
                self.protocol["registered_cpu"], self.protocol, self.admission())

    def test_rebound_unknown_or_unstopped_command_is_rejected(self):
        for change in ("unknown", "missing_exit", "group_running", "leader_held", "signal", "extra_command"):
            events = self.events()
            result = events[47]["data"]
            if change == "unknown":
                result["state"] = "unknown"
            elif change == "missing_exit":
                result["returncode"] = None
            elif change == "group_running":
                result["lifecycle"]["group_before_reap"]["running"] = True
            elif change == "leader_held":
                result["lifecycle"]["leader_held"] = True
            elif change == "signal":
                result["pending_signal"] = 15
            else:
                events[-1]["data"]["cost"]["local_commands"] = 9
            raw, prior = self.rebound(self.raw, events)
            with self.subTest(change=change), self.assertRaises(t.Stopped):
                t.verify_retired_queued_predecessor(raw, prior, self.protocol)

    def test_exact_failed_run_and_49_event_prefix_are_required(self):
        raw = dict(self.raw)
        error = t.canonical({"error": "IntegrityError", "code": "SOME_OTHER_ERROR"})
        name = self.run + "/commands/0007_colab_run/stdout.bin"
        raw[name] = error
        events = self.events()
        events[47]["data"]["stdout"].update(bytes=len(error), sha256=t.sha(error))
        rebound, prior = self.rebound(raw, events)
        with self.assertRaisesRegex(t.Stopped, "run_error_not_exact"):
            t.verify_retired_queued_predecessor(rebound, prior, self.protocol)
        events = self.events()
        events.insert(-1, {"kind": "colab_success_observed", "schema": "pft.physical-ce.transport-event.v1", "data": {}})
        rebound, prior = self.rebound(self.raw, events)
        with self.assertRaisesRegex(t.Stopped, "ledger_extent"):
            t.verify_retired_queued_predecessor(rebound, prior, self.protocol)

    def test_rebound_cancel_cannot_hide_dispatch_or_wrong_identity(self):
        for field, value in (
            ("state", "unknown"), ("submit_attempts", 1), ("dispatched_at", 1.0),
            ("worker_pid", 77), ("worker_start_ticks", 99), ("cloud_receipt", {}),
            ("cloud_execution_stopped", True), ("local_only_cancel", False),
            ("job_id", "00000000-0000-0000-0000-000000000000"),
            ("payload_sha256", "0" * 64), ("code_sha256", "0" * 64),
            ("session_id", "OTHER_SESSION"), ("remote_dir", "/different/job")):
            raw = dict(self.raw)
            outer = json.loads(raw[self.prior["cancellation_file"]])
            record = json.loads(outer["stdout"])
            record[field] = value
            outer["stdout"] = t.canonical(record).decode()
            raw[self.prior["cancellation_file"]] = t.canonical(outer)
            raw, prior = self.rebound(raw)
            with self.subTest(field=field), self.assertRaises(t.Stopped):
                t.verify_retired_queued_predecessor(raw, prior, self.protocol)

    def test_original_inspect_key_and_runtime_binding_cannot_be_substituted(self):
        for field, value in (("idempotency_key", "OTHER_KEY"), ("profile_hash", "f" * 64),
                             ("found", False), ("absence_verified", True), ("ledger_present", False)):
            raw = dict(self.raw)
            outer = json.loads(raw[self.prior["observation_file"]])
            record = json.loads(outer["stdout"]);record[field] = value
            outer["stdout"] = t.canonical(record).decode()
            raw[self.prior["observation_file"]] = t.canonical(outer)
            raw, prior = self.rebound(raw)
            with self.subTest(field=field), self.assertRaises(t.Stopped):
                t.verify_retired_queued_predecessor(raw, prior, self.protocol)

    def test_prebound_cpu_requires_owned_completed_registration(self):
        admitted = self.admission()
        for field, value in (("owned_runtime", False), ("owned_kernel", False),
                ("phase", "unknown"), ("kernel_submit_attempts", 2),
                ("client_session_id", "SERVER_SESSION_IS_NOT_CLIENT"),
                ("profile_hash", "f" * 64), ("key", "AUTOMATIC_REPLACEMENT_KEY"),
                ("actual_spec", {"accelerator": "GPU", "shape": "STANDARD", "variant": "DEFAULT"})):
            outer = json.loads(self.bind);record = json.loads(outer["stdout"])
            record[field] = value;outer["stdout"] = t.canonical(record).decode()
            raw = t.canonical(outer);spec = copy.deepcopy(self.protocol["registered_cpu"])
            spec["bind"].update(bytes=len(raw), sha256=t.sha(raw))
            with self.subTest(field=field), self.assertRaises(t.Stopped):
                t.verify_registered_cpu_binding(self.create, raw, spec, self.protocol, admitted)
        binding = self.protocol["registered_cpu"]["binding"]
        observed = {**binding, "idempotency_key": "SYNTHETIC_FRESH_ROUND_KEY",
            "found": False, "ledger_present": True, "absence_verified": True, "job": None}
        self.assertEqual(t.verify_absence(observed, observed["idempotency_key"], binding), binding)
        with self.assertRaisesRegex(t.Stopped, "provision_binding_changed"):
            t.verify_absence({**observed, "session_id": "SILENT_NEW_SESSION"},
                             observed["idempotency_key"], binding)

    def test_invalid_prior_or_registration_stops_before_any_command(self):
        class NeverRunner:
            receipts = []
            last_receipt = None
            calls = 0
            def run(self, *args, **kwargs):
                self.calls += 1
                raise AssertionError("a command ran before evidence admission")
        for invalid in ("cancel", "bind"):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve();protocol = copy.deepcopy(self.protocol)
                protocol["registered_output"] = str(root)
                runner = NeverRunner()
                supervisor = t.Supervisor(root, t.HERE.parent/"physical_ce_owners", protocol,
                    {"files": {}}, "a" * 64, protocol["registered_run_id"], runner=runner)
                supervisor.sources = lambda: None
                evidence_root = Path(self.prior["evidence_root"])
                mapping = {str(evidence_root/name):payload for name,payload in self.raw.items()}
                mapping[protocol["registered_cpu"]["create"]["path"]] = self.create
                mapping[protocol["registered_cpu"]["bind"]["path"]] = self.bind
                target = (str(evidence_root/self.prior["cancellation_file"]) if invalid == "cancel"
                          else protocol["registered_cpu"]["bind"]["path"])
                mapping[target] += b" "
                with patch.object(t, "regular_bytes", side_effect=lambda path, limit: mapping[str(path)]):
                    with self.assertRaises(t.Stopped):
                        supervisor.prepare()
                self.assertEqual(runner.calls, 0)
                self.assertFalse((root/"problem").exists())
                self.assertFalse((root/"controller").exists())
                self.assertEqual(supervisor.original_keys, [])


if __name__ == "__main__":
    unittest.main()

