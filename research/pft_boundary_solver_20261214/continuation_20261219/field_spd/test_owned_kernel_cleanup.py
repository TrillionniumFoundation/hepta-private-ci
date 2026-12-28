"""Failure and ownership boundaries for an exact-kernel destructive operation."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest

from owned_kernel_cleanup import Refusal, cleanup_once, digest, locked_existing_ledger, validate_local


class FakeBackend:
    def __init__(self):
        self.kernels = [{"id": "owned", "execution_state": "idle", "connections": 0},
                        {"id": "foreign", "execution_state": "busy", "connections": 2}]
        self.sessions = [{"id": "server", "kernel": {"id": "owned"},
                          "path": "owned.ipynb", "name": "owner"}]
        self.deletes = []
        self.calls = []
        self.delete_error = False
        self.apply_delete = True
        self.persisted = None
        self.fail_after_delete_read = False

    def assignments(self):
        return [SimpleNamespace(endpoint="endpoint")]

    def jupyter(self, assignment, method, route, body=None):
        self.calls.append((method, route))
        if method == "DELETE":
            assert self.persisted() and self.persisted()["mutation_attempts"] == 1
            assert route == "/api/kernels/owned"
            self.deletes.append(route)
            if self.apply_delete:
                self.kernels = [x for x in self.kernels if x["id"] != "owned"]
            if self.delete_error:
                raise TimeoutError("uncertain response")
            return None
        if self.fail_after_delete_read and self.deletes:
            raise TimeoutError("post-read unavailable")
        assert method == "GET"
        return copy.deepcopy(self.kernels if route == "/api/kernels" else self.sessions)


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.record = {"kernel_id": "owned", "server_session_id": "server",
                       "kernel_path": "owned.ipynb", "session_name": "owner",
                       "endpoint": "endpoint"}
        self.identity = {"exact": "immutable-owned-kernel"}
        self.saved = None
        self.backend.persisted = lambda: self.saved

    def load(self):
        return copy.deepcopy(self.saved)

    def save(self, receipt):
        self.saved = copy.deepcopy(receipt)

    def run_cleanup(self, mode="execute"):
        return cleanup_once(self.identity, self.record, self.backend, object(),
                            self.load, self.save, mode)

    def test_persist_before_exact_delete_and_foreign_kernel_preserved(self):
        result = self.run_cleanup()
        self.assertEqual(result["state"], "kernel_absence_verified")
        self.assertEqual(result["mutation_attempts"], 1)
        self.assertTrue(result["other_kernels_unchanged"])
        self.assertEqual([x["id"] for x in self.backend.kernels], ["foreign"])
        self.run_cleanup("observe")
        self.run_cleanup("execute")
        self.assertEqual(len(self.backend.deletes), 1)

    def test_lost_delete_reply_can_be_resolved_only_by_independent_read(self):
        self.backend.delete_error = True
        result = self.run_cleanup()
        self.assertTrue(result["kernel_absence_verified"])
        self.assertEqual(result["mutation_exception_type"], "TimeoutError")

    def test_uncertain_delete_that_did_not_apply_is_never_replayed(self):
        self.backend.apply_delete = False
        self.backend.delete_error = True
        self.assertEqual(self.run_cleanup()["state"], "kernel_still_present_no_resubmit")
        self.assertEqual(self.run_cleanup()["state"], "kernel_still_present_no_resubmit")
        self.assertEqual(len(self.backend.deletes), 1)

    def test_failed_post_read_preserves_attempt_identity(self):
        self.backend.fail_after_delete_read = True
        with self.assertRaises(TimeoutError):
            self.run_cleanup()
        self.assertEqual(self.saved["mutation_attempts"], 1)
        self.backend.fail_after_delete_read = False
        self.assertTrue(self.run_cleanup("observe")["kernel_absence_verified"])
        self.assertEqual(len(self.backend.deletes), 1)

    def test_busy_or_connected_kernel_refuses_without_mutation(self):
        for change in ({"execution_state": "busy"}, {"connections": 1}, {"connections": None},
                       {"connections": False}, {"connections": 0.0}, {"connections": "0"}):
            with self.subTest(change=change):
                self.backend.kernels[0] = {"id": "owned", "execution_state": "idle", "connections": 0, **change}
                with self.assertRaises(Refusal):
                    self.run_cleanup()
                self.assertIsNone(self.saved)
                self.assertEqual(self.backend.deletes, [])

    def test_changed_or_shared_session_refuses(self):
        self.backend.sessions[0]["kernel"]["id"] = "replacement"
        with self.assertRaises(Refusal):
            self.run_cleanup()
        self.backend.sessions[0]["kernel"]["id"] = "owned"
        self.backend.sessions.append({"id": "another", "kernel": {"id": "owned"}, "path": "another.ipynb"})
        with self.assertRaises(Refusal):
            self.run_cleanup()
        self.assertEqual(self.backend.deletes, [])

    def test_identity_conflict_never_replays(self):
        self.run_cleanup()
        self.identity["exact"] = "changed"
        with self.assertRaises(Refusal):
            self.run_cleanup()
        self.assertEqual(len(self.backend.deletes), 1)

    def test_already_absent_uses_zero_mutations(self):
        self.backend.kernels = [self.backend.kernels[1]]
        result = self.run_cleanup()
        self.assertEqual(result["mutation_attempts"], 0)
        self.assertTrue(result["kernel_absence_verified"])
        self.assertEqual(self.backend.deletes, [])

    def test_inspection_does_not_create_mutation_receipt(self):
        self.assertEqual(self.run_cleanup("inspect")["state"], "ready")
        self.assertEqual(self.backend.deletes, [])
        self.assertIsNone(self.saved)
        self.assertEqual(self.backend.calls, [("GET", "/api/kernels"), ("GET", "/api/sessions")])

    def test_completed_absence_without_delete_never_reopens_mutation(self):
        original = copy.deepcopy(self.backend.kernels)
        self.backend.kernels = [self.backend.kernels[1]]
        completed = self.run_cleanup()
        self.assertEqual(completed["mutation_attempts"], 0)
        self.assertTrue(completed["mutation_closed"])
        self.backend.kernels = original
        self.assertEqual(self.run_cleanup("inspect")["state"], "kernel_still_present_no_resubmit")
        # Exceed the bounded history to ensure the closed decision remains sticky.
        for _ in range(18):
            self.assertEqual(self.run_cleanup()["state"], "kernel_still_present_no_resubmit")
        self.assertTrue(self.saved["mutation_closed"])
        self.assertEqual(self.backend.deletes, [])

    def test_malformed_or_contradictory_receipt_refuses_before_remote_reads(self):
        valid = self.run_cleanup("observe")
        for change in ({"schema": "other"}, {"mutation_attempts": False},
                       {"observations": None}, {"observations": []}, {"operation": "other"},
                       {"whole_runtime_release_attempted": True}, {"mutation_closed": "false"},
                       {"mutation_persisted_utc": "retained-attempt"}, {"state": "mutation_unknown"},
                       {"created_utc": None}, {"kernel_absence_verified": True},
                       {"shared_runtime_present": False}):
            with self.subTest(change=change):
                self.saved = {**copy.deepcopy(valid), **change}
                self.backend.calls.clear()
                with self.assertRaises(Refusal):
                    self.run_cleanup()
                self.assertEqual(self.backend.calls, [])
                self.assertEqual(self.backend.deletes, [])

    def test_failed_first_persistence_never_submits_delete(self):
        for committed in (False, True):
            with self.subTest(committed=committed):
                self.saved = None
                def failed_save(receipt):
                    if committed:
                        self.save(receipt)
                    raise OSError("persistence acknowledgement unavailable")
                with self.assertRaises(OSError):
                    cleanup_once(self.identity, self.record, self.backend, object(),
                                 self.load, failed_save, "execute")
                self.assertEqual(self.backend.deletes, [])
                if committed:
                    self.assertEqual(self.run_cleanup()["state"], "kernel_still_present_no_resubmit")
                    self.assertEqual(self.backend.deletes, [])

    def test_failed_second_persistence_keeps_original_attempt_and_never_replays(self):
        calls = 0
        def failed_save(receipt):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("post-mutation persistence unavailable")
            self.save(receipt)
        with self.assertRaises(OSError):
            cleanup_once(self.identity, self.record, self.backend, object(),
                         self.load, failed_save, "execute")
        self.assertEqual(self.saved["mutation_attempts"], 1)
        self.assertTrue(self.run_cleanup("observe")["kernel_absence_verified"])
        self.run_cleanup()
        self.assertEqual(len(self.backend.deletes), 1)

    def test_successful_delete_reply_without_absence_is_not_success(self):
        self.backend.apply_delete = False
        result = self.run_cleanup()
        self.assertTrue(result["mutation_returned"])
        self.assertFalse(result["kernel_absence_verified"])
        self.assertEqual(result["state"], "kernel_still_present_no_resubmit")
        self.run_cleanup()
        self.assertEqual(len(self.backend.deletes), 1)

    def test_absent_kernel_with_changed_stale_session_identity_refuses(self):
        self.backend.kernels = [self.backend.kernels[1]]
        original = copy.deepcopy(self.backend.sessions[0])
        for change in ({"name": "changed"}, {"path": "different.ipynb"}):
            with self.subTest(change=change):
                self.backend.sessions[0] = {**original, **change}
                with self.assertRaises(Refusal):
                    self.run_cleanup()
                self.assertEqual(self.backend.deletes, [])
                self.assertIsNone(self.saved)


def fixture():
    artifact = b"exact retained output"
    record = {"schema": 1, "owned_kernel": True, "owned_runtime": False,
              "kernel_submit_attempts": 1, "jobs_ledger_initialized_before_kernel": True,
              "phase": "bound", "key": "provision", "endpoint": "endpoint",
              "kernel_id": "owned", "client_session_id": "client",
              "server_session_id": "server", "session_name": "owner",
              "kernel_path": "owned.ipynb", "profile_path": "retained-profile.json",
              "jobs_state_dir": "retained-ledger", "bound_resource_contract_sha256": "contract",
              "account_email": "owner@example.invalid", "baseline_kernel_ids": ["foreign"]}
    profile = {"endpoint": "endpoint", "kernel_id": "owned", "session_id": "client",
               "expected_account_email": "owner@example.invalid", "session_name": "owner"}
    record["profile_hash"] = digest(profile)
    identity = {"job_id": "job", "payload_sha256": "payload", "code_sha256": "code",
                "profile_hash": record["profile_hash"], "endpoint": "endpoint",
                "kernel_id": "owned", "session_id": "client"}
    terminal = {k: identity[k] for k in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    terminal.update(state="succeeded", exit_code=0, execution_started=True,
                    cloud_execution_stopped=True, cloud_process_group_alive=False)
    expected_artifact = {"sha256": hashlib.sha256(artifact).hexdigest(), "size": len(artifact)}
    job = dict(identity, state="succeeded", submit_attempts=1,
               profile_json=json.dumps(profile), receipt_json=json.dumps(terminal),
               manifest_json=json.dumps({"entries": {"result.json": expected_artifact}}))
    plan = {"schema": "hepta.owned-kernel-cleanup-plan.v1",
            "record_identity": {k: record[k] for k in ("key", "account_email", "endpoint", "kernel_id",
                "server_session_id", "client_session_id", "kernel_path", "session_name", "profile_hash",
                "profile_path", "jobs_state_dir", "bound_resource_contract_sha256")},
            "job_identity": identity, "artifact": expected_artifact, "helper_sha256": "helper"}
    return plan, record, profile, [job], artifact


class OwnershipTests(unittest.TestCase):
    def test_original_complete_identity_is_admitted(self):
        self.assertEqual(validate_local(*fixture())["schema"], "hepta.owned-kernel-cleanup-identity.v1")

    def test_omitted_identity_pin_refuses(self):
        plan = fixture()[0]
        for field in ("record_identity", "job_identity"):
            for key in plan[field]:
                with self.subTest(field=field, key=key):
                    values = fixture()
                    del values[0][field][key]
                    with self.assertRaises(Refusal):
                        validate_local(*values)

    def test_job_and_record_identity_must_agree_even_when_separately_pinned(self):
        for field in ("endpoint", "kernel_id", "session_id"):
            with self.subTest(field=field):
                values = fixture()
                values[0]["job_identity"][field] = "different"
                values[3][0][field] = "different"
                terminal = json.loads(values[3][0]["receipt_json"])
                terminal[field] = "different"
                values[3][0]["receipt_json"] = json.dumps(terminal)
                with self.assertRaises(Refusal):
                    validate_local(*values)

    def test_unowned_preexisting_or_unbound_kernel_refuses(self):
        for change in ({"owned_kernel": False}, {"baseline_kernel_ids": ["owned"]},
                       {"phase": "kernel_unknown"}, {"kernel_submit_attempts": 0},
                       {"owned_runtime": True}, {"jobs_ledger_initialized_before_kernel": False}):
            with self.subTest(change=change):
                values = fixture(); values[1].update(change)
                with self.assertRaises(Refusal): validate_local(*values)

    def test_active_unknown_or_extra_jobs_refuse(self):
        for state in ("queued", "running", "dispatched", "unknown", "cancel_requested"):
            values = fixture(); values[3][0]["state"] = state
            with self.assertRaises(Refusal): validate_local(*values)
        values = fixture(); values[3].append(copy.deepcopy(values[3][0]))
        with self.assertRaises(Refusal): validate_local(*values)

    def test_unverified_cloud_stop_or_changed_output_refuses(self):
        values = list(fixture()); values[4] = b"changed"
        with self.assertRaises(Refusal): validate_local(*values)
        values = fixture(); r = json.loads(values[3][0]["receipt_json"])
        r["cloud_execution_stopped"] = False; values[3][0]["receipt_json"] = json.dumps(r)
        with self.assertRaises(Refusal): validate_local(*values)

    def test_database_is_not_created_and_other_writer_is_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); path = root / "jobs.sqlite3"
            def parent(p): return os.open(root, os.O_RDONLY | os.O_DIRECTORY), Path(p).name
            with self.assertRaises(FileNotFoundError):
                with locked_existing_ledger(path, parent): pass
            self.assertFalse(path.exists())
            con = sqlite3.connect(path); con.execute("CREATE TABLE jobs (n INTEGER)"); con.commit(); con.close(); path.chmod(0o600)
            with locked_existing_ledger(path, parent):
                other = sqlite3.connect(path, timeout=0)
                try:
                    with self.assertRaises(sqlite3.OperationalError): other.execute("BEGIN IMMEDIATE")
                finally: other.close()


if __name__ == "__main__":
    unittest.main()
