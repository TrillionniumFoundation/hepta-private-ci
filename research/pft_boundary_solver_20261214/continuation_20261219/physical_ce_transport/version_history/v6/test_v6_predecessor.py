"""Fixed v5 failure and owner registration gates; no model, owner or cloud."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import supervise as t


class V6AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.protocol = json.loads((t.HERE / "PROTOCOL.json").read_bytes())
        self.prior = self.protocol["failed_controller_predecessor"]
        self.run = self.prior["relative_run"]
        fixture = t.HERE / "test_fixtures/v5_failed_controller"
        self.raw = {name: (fixture / name).read_bytes() for name in self.prior["files"]}
        old = self.protocol["retired_queued_predecessor"]
        old_fixture = t.HERE / "test_fixtures/v4_retired"
        self.old_raw = {name: (old_fixture / name).read_bytes() for name in old["files"]}
        self.create, self.bind = [(old_fixture / name).read_bytes()
                                 for name in ("CPU_CREATE.json", "CPU_BIND.json")]
        self.retirement = t.verify_retired_queued_predecessor(self.old_raw, old, self.protocol)
        self.registered = t.verify_registered_cpu_binding(self.create, self.bind,
            self.protocol["registered_cpu"], self.protocol, self.retirement)

    def admit(self, raw=None, prior=None):
        return t.verify_failed_controller_predecessor(
            self.raw if raw is None else raw, self.prior if prior is None else prior,
            self.protocol, self.retirement, self.registered)

    def events(self):
        return [json.loads(line) for line in self.raw[self.run + "/LEDGER.jsonl"].splitlines()]

    def rebound(self, events, raw=None):
        raw = dict(self.raw if raw is None else raw)
        for start in (6, 11):
            intent, result = events[start]["data"], events[start + 2]["data"]
            folder = self.run + "/commands/" + result["call_id"]
            raw[folder + "/INTENT.json"] = t.canonical(intent)
            for stream in ("stdout", "stderr"):
                payload = raw[folder + "/" + stream + ".bin"]
                result[stream].update(bytes=len(payload), sha256=t.sha(payload))
            raw[folder + "/RECEIPT.json"] = t.canonical(result)
        events[-1]["data"]["last_command_receipt"] = copy.deepcopy(events[13]["data"])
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

    def test_exact_14_files_and_15_event_known_stop_are_admitted(self):
        result = self.admit()
        self.assertEqual(len(self.raw), 14)
        self.assertEqual((result["ledger_events"], result["local_commands"]), (15, 2))
        self.assertEqual(result["known_exit_codes"], [0, 1])
        self.assertEqual(result["original_keys"], [])
        self.assertEqual(result["original_identity"], {})
        self.assertEqual(result["owner_evaluations"], 0)
        self.assertTrue(result["all_local_process_groups_stopped"])
        self.assertFalse(result["prepared_problem_or_packets_reused"])
        self.assertEqual(result["prior_cost"]["sum_local_command_wall_seconds"], 1.7380234519951046)
        self.assertEqual(result["prior_cost"]["sum_local_command_cpu_seconds"], 1.498519)

    def test_fixed_file_set_and_exact_bytes_required(self):
        for change in ("missing", "changed"):
            raw = dict(self.raw)
            name = self.run + "/commands/0001_controller_init/stderr.bin"
            if change == "missing":
                del raw[name]
            else:
                raw[name] += b"\n"
            with self.subTest(change=change), self.assertRaises(t.Stopped):
                self.admit(raw)

    def test_rebound_unknown_running_wrong_exit_or_new_dispatch_are_rejected(self):
        for field in ("unknown", "no_exit", "running", "leader_held", "signal", "key", "job", "command", "cost"):
            events = self.events()
            result, stopped = events[13]["data"], events[-1]["data"]
            if field == "unknown":
                result["state"] = "unknown"
            elif field == "no_exit":
                result["returncode"] = None
            elif field == "running":
                result["lifecycle"]["group_before_reap"]["running"] = True
            elif field == "leader_held":
                result["lifecycle"]["leader_held"] = True
            elif field == "signal":
                result["pending_signal"] = 15
            elif field == "key":
                stopped["original_keys"] = ["SYNTHETIC_DISPATCH_KEY"]
            elif field == "job":
                stopped["original_identity"] = {"job_id": "SYNTHETIC_JOB"}
            elif field == "command":
                stopped["cost"]["local_commands"] = 3
            else:
                stopped["cost"]["sum_local_command_cpu_seconds"] += 1
            raw, prior = self.rebound(events)
            with self.subTest(field=field), self.assertRaises(t.Stopped):
                self.admit(raw, prior)

    def test_rebound_different_error_is_not_registration_failure(self):
        events, raw = self.events(), dict(self.raw)
        raw[self.run + "/commands/0001_controller_init/stderr.bin"] = b"ValueError: different failure\n"
        raw, prior = self.rebound(events, raw)
        with self.assertRaisesRegex(t.Stopped, "error_not_exact"):
            self.admit(raw, prior)

    def test_historical_source_identity_must_not_be_current_science(self):
        self.assertNotEqual(self.prior["scientific_freeze_sha256"], t.SCIENCE_SHA)
        prior = copy.deepcopy(self.prior)
        prior["scientific_freeze_sha256"] = t.SCIENCE_SHA
        with self.assertRaisesRegex(t.Stopped, "source_or_ancestor"):
            self.admit(prior=prior)
        old = copy.deepcopy(self.protocol["retired_queued_predecessor"])
        old["scientific_freeze_sha256"] = t.SCIENCE_SHA
        with self.assertRaisesRegex(t.Stopped, "source_or_history"):
            t.verify_retired_queued_predecessor(self.old_raw, old, self.protocol)

    def test_cross_protocol_registration_accepts_current_rejects_old_and_unknown(self):
        science = t.HERE.parent / "physical_ce_owners"
        raw = (science / "PROTOCOL.json").read_bytes()
        admitted = t.verify_science_owner_registration(raw, t.sha(raw), self.protocol)
        self.assertEqual(admitted["owner1"], "colab:" + self.protocol["provision_key"])
        old = (science / "version_history/v2/PROTOCOL.json").read_bytes()
        with self.assertRaisesRegex(t.Stopped, "owner_pair_mismatch"):
            t.verify_science_owner_registration(old, t.sha(old), self.protocol)
        with self.assertRaisesRegex(t.Stopped, "owner_pair_mismatch"):
            t.verify_science_owner_registration(raw, t.sha(raw),
                {**self.protocol, "provision_key": "SYNTHETIC_UNREGISTERED_KEY"})

    def test_full_prefix_precedes_first_scientific_command(self):
        class PreparationBoundary(Exception):
            pass
        source = self.events()[4]["data"]
        science = t.HERE.parent / "physical_ce_owners"
        manifest_raw = (t.HERE / "TRANSPORT_SOURCE_FREEZE.json").read_bytes()
        original_read = t.regular_bytes
        for corrupt in (False, True):
            with self.subTest(corrupt=corrupt), tempfile.TemporaryDirectory(prefix="pft_v6_gate_") as temporary:
                root = Path(temporary).resolve()
                protocol = copy.deepcopy(self.protocol)
                protocol["registered_output"] = str(root)
                supervisor = t.Supervisor(root, science, protocol, json.loads(manifest_raw),
                    t.sha(manifest_raw), protocol["registered_run_id"])
                supervisor.cli_source = lambda: source["bootstrap_chain"]
                calls = []
                def science_call(stage, script, args, context=None):
                    calls.append((stage, script, args))
                    raise PreparationBoundary()
                supervisor.science_call = science_call
                old = protocol["retired_queued_predecessor"]
                mapping = {str(Path(old["evidence_root"]) / name): payload for name, payload in self.old_raw.items()}
                mapping.update({str(Path(self.prior["evidence_root"]) / name): payload for name, payload in self.raw.items()})
                mapping[protocol["registered_cpu"]["create"]["path"]] = self.create
                mapping[protocol["registered_cpu"]["bind"]["path"]] = self.bind
                if corrupt:
                    mapping[str(Path(self.prior["evidence_root"]) / self.run / "STOPPED.json")] += b" "
                def read(path, limit):
                    return mapping[str(path)] if str(path) in mapping else original_read(path, limit)
                def record(path, limit):
                    if str(path) == protocol["training_path"]:
                        return protocol["predecessor_failed_preparation_stop"]["training_record"]
                    self.assertEqual(str(path), protocol["local_python"])
                    return source["local_interpreter"]
                with patch.object(t, "regular_bytes", side_effect=read), patch.object(t, "file_record", side_effect=record):
                    with self.assertRaises(t.Stopped if corrupt else PreparationBoundary):
                        supervisor.prepare()
                self.assertEqual(len(calls), 0 if corrupt else 1)
                self.assertEqual(supervisor.original_keys, [])
                self.assertEqual(supervisor.runner.receipts, [])
                self.assertFalse((root / "problem").exists())
                self.assertFalse((root / "controller").exists())
                if not corrupt:
                    self.assertEqual(calls[0][:2], ("preparation", "prepare_problem.py"))
                    self.assertIn(t.SCIENCE_SHA, calls[0][2])
                    self.assertEqual(supervisor.registered_binding, self.registered["binding"])


if __name__ == "__main__":
    unittest.main()
