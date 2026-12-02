"""Exercise the real deployed Ledger/base adapter with a network-free transport."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import types
import unittest

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / "kaggle_jobs.original.py"
assert hashlib.sha256(ORIGINAL.read_bytes()).hexdigest() == "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef"


class AdapterError(Exception):
    def __init__(self, code, message, **kwargs):
        super().__init__(message)
        self.code, self.details = code, kwargs.get("details", {})

    def as_dict(self):
        return {"code": self.code, "message": str(self), "details": self.details}


class RemoteError(AdapterError):
    def __init__(self, code, message, **kwargs):
        super().__init__(code, message, **kwargs)
        self.status = kwargs.get("status")


def private_read(path, limit=16777216):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        assert stat.S_ISREG(info.st_mode) and info.st_size <= limit
        with os.fdopen(fd, "rb", closefd=False) as f:
            return f.read(limit + 1)
    finally:
        os.close(fd)


def atomic_json(path, value):
    path = Path(path)
    fd, name = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd, "w") as f:
        json.dump(value, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(name, path)


transport_module = types.ModuleType("kaggle_transport")
transport_module.AdapterError = AdapterError
transport_module.RemoteError = RemoteError
transport_module.atomic_json = atomic_json
transport_module.private_read = private_read
transport_module.scrub = lambda value: value
sys.modules["kaggle_transport"] = transport_module
base_spec = importlib.util.spec_from_file_location("kaggle_jobs", ORIGINAL)
base = importlib.util.module_from_spec(base_spec)
sys.modules["kaggle_jobs"] = base
base_spec.loader.exec_module(base)
spec = importlib.util.spec_from_file_location("candidate_kaggle_create_only", HERE / "kaggle_create_only.py")
patched = importlib.util.module_from_spec(spec)
spec.loader.exec_module(patched)

CODE = "print('immutable original fixture')\n"
OWNER = "fixture_user"
NONCE = "0123456789abcdef0123456789abcdef"
RID = "wsp3fa-icl-qwen05-public-delta-v1"


def fixture(request_id=RID):
    stem = re.sub(r"[^a-z0-9]+", "-", request_id.lower()).strip("-")[:18]
    requested = OWNER + "/hepta-" + stem + "-" + NONCE[:24]
    actual = OWNER + "/hepta-" + stem.rstrip("-") + "-" + NONCE[:24]
    intent = {"source_sha256": hashlib.sha256(CODE.encode()).hexdigest(), "is_private": True,
              "kernel_type": "script", "timeout_seconds": 3600}
    record = {"schema": base.SCHEMA, "provider": "kaggle", "request_id": request_id,
              "account": {"authenticated": True, "username": OWNER, "user_id": 123456},
              "intent": intent, "input_digest": base.digest(intent), "request_nonce": NONCE,
              "notebook_ref": requested, "notebook_version": None, "kernel_id": None,
              "kernel_session_id": None, "creation_protocol": patched.PROTOCOL,
              "submission_state": "UNKNOWN", "remote_submission_state": "MAY_HAVE_BEEN_SENT",
              "remote_effect_unknown": True, "remote_state": "UNKNOWN", "identity_verified": False}
    ack = {"ref": "/code/" + actual, "url": "https://www.kaggle.com/code/" + actual,
           "versionNumber": 1, "kernelId": 777777}
    return record, ack, actual


class NoNetworkTransport:
    def __init__(self, actual):
        self.actual, self.calls = actual, []
        self.account_value = {"authenticated": True, "username": OWNER, "user_id": 123456}
        self.pinned = {"metadata": {"ref": actual, "id": 777777, "isPrivate": True},
                       "blob": {"source": CODE}, "kernelSessionId": 888888}
        self.status_failure = False

    def account(self):
        self.calls.append(("account", {}))
        return copy.deepcopy(self.account_value)

    def call(self, action, params, **kwargs):
        assert kwargs.get("mutation", False) is False, "a mutation must never be attempted"
        assert action in ("get", "status"), "no submit, cancel, list, latest or allocation"
        user, slug = self.actual.split("/")
        assert params == {"user_name": user, "kernel_slug": slug, "version_label": "v1"}
        self.calls.append((action, copy.deepcopy(params)))
        if action == "get":
            return copy.deepcopy(self.pinned)
        if self.status_failure:
            raise RemoteError("READ_TIMEOUT", "read-only status unavailable")
        return {"status": "COMPLETE", "kernelSessionId": 888888}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.root.chmod(0o700)

    def tearDown(self):
        self.tmp.cleanup()

    def installed(self, mutate_record=None, mutate_ack=None, *, request_id=RID, extra_ack=None):
        record, ack, actual = fixture(request_id)
        if mutate_record:
            mutate_record(record)
        if mutate_ack:
            mutate_ack(ack)
        transport = NoNetworkTransport(actual)
        adapter = patched.CreateOnlyKaggleAdapter(transport, self.root / "state")
        adapter.ledger.write_source(request_id, CODE)
        adapter.ledger.event(record, "intent_persisted")
        adapter.ledger.event(record, "remote_submit_response", ack)
        if extra_ack:
            adapter.ledger.event(record, "remote_submit_response", extra_ack)
        adapter.ledger.event(record, "remote_submit_identity_unknown")
        event_dir = adapter.ledger.directory(request_id) / "events"
        snapshots = {p.name: p.read_bytes() for p in event_dir.glob("*.json")}
        return adapter, transport, record, snapshots

    def assert_rejected(self, adapter, record, snapshots):
        before = adapter.ledger.load(record["request_id"])
        with self.assertRaises((AdapterError, AssertionError)):
            adapter.resume(record["request_id"])
        self.assertEqual(before, adapter.ledger.load(record["request_id"]))
        event_dir = adapter.ledger.directory(record["request_id"]) / "events"
        self.assertEqual(snapshots, {p.name: p.read_bytes() for p in event_dir.glob("*.json")})

    def test_original_ack_recovers_exact_version_and_preserves_old_evidence(self):
        adapter, transport, record, snapshots = self.installed()
        result = adapter.resume(RID)
        self.assertEqual(result["submission_state"], "ACCEPTED")
        self.assertEqual((result["notebook_version"], result["kernel_id"], result["kernel_session_id"]),
                         (1, 777777, 888888))
        self.assertEqual(result["remote_state"], "COMPLETE")
        self.assertFalse(result["remote_submission_replayed"])
        self.assertEqual(result["canonical_title_binding"]["original_requested_reference"], record["notebook_ref"])
        self.assertEqual([a for a, _ in transport.calls], ["account", "get", "account", "get", "status"])
        self.assertEqual(adapter.ledger.source(RID).read_text(), CODE)
        for name, data in snapshots.items():
            self.assertEqual((adapter.ledger.directory(RID) / "events" / name).read_bytes(), data)
        count = sum(json.loads(p.read_text())["kind"] == "original_targetless_title_identity_reconciled"
                    for p in (adapter.ledger.directory(RID) / "events").glob("*.json"))
        self.assertEqual(count, 1)
        # Subsequent resume is the unchanged accepted-record read path.
        again = adapter.resume(RID)
        self.assertEqual(again["canonical_title_binding"], result["canonical_title_binding"])

    def test_original_canonical_title_keeps_legacy_base_resume(self):
        adapter, transport, record, snapshots = self.installed(request_id="short-fixed-request")
        result = adapter.resume(record["request_id"])
        self.assertEqual(result["submission_state"], "ACCEPTED")
        self.assertNotIn("canonical_title_binding", result)

    def test_no_original_ack_is_no_recovery(self):
        record, ack, actual = fixture()
        self.assertIsNone(patched.canonical_title_ack(record, []))

    def test_legacy_protocol_is_unchanged(self):
        record, ack, actual = fixture()
        record.pop("creation_protocol")
        self.assertIsNone(patched.canonical_title_ack(record, [(1, ack)]))

    def test_wrong_owner(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(ref=p["ref"].replace(OWNER, "other_user")))
        self.assert_rejected(a, r, s)

    def test_wrong_nonce(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(ref=p["ref"][:-1] + "f"))
        self.assert_rejected(a, r, s)

    def test_wrong_stem_same_nonce(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(ref=p["ref"].replace("qwen05", "qwen06")))
        self.assert_rejected(a, r, s)

    def test_arbitrary_reference_not_normalized(self):
        a, t, r, s = self.installed(mutate_record=lambda p: p.update(notebook_ref=p["notebook_ref"].replace("hepta-", "hepta---")))
        self.assert_rejected(a, r, s)

    def test_version_two(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(versionNumber=2))
        self.assert_rejected(a, r, s)

    def test_boolean_version(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(versionNumber=True))
        self.assert_rejected(a, r, s)

    def test_missing_id(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.pop("kernelId"))
        self.assert_rejected(a, r, s)

    def test_response_alias_conflict(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(kernel_id=123))
        self.assert_rejected(a, r, s)

    def test_url_query_not_stripped(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(url=p["url"] + "?version=2"))
        self.assert_rejected(a, r, s)

    def test_percent_decoded_reference_not_accepted(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(ref=p["ref"].replace("/code/", "/%63ode/")))
        self.assert_rejected(a, r, s)

    def test_provider_error_not_accepted(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(error="rejected"))
        self.assert_rejected(a, r, s)

    def test_contradictory_original_ids(self):
        _, other, _ = fixture()
        other["kernelId"] = 999999
        a, t, r, s = self.installed(extra_ack=other)
        self.assert_rejected(a, r, s)

    def test_original_digest_drift(self):
        a, t, r, s = self.installed(mutate_record=lambda p: p["intent"].update(timeout_seconds=3601))
        self.assert_rejected(a, r, s)

    def test_already_bound_record_not_reidentified(self):
        a, t, r, s = self.installed(mutate_record=lambda p: p.update(kernel_id=999))
        self.assert_rejected(a, r, s)

    def test_active_account_mismatch(self):
        a, t, r, s = self.installed()
        t.account_value["user_id"] = 999
        self.assert_rejected(a, r, s)

    def test_active_account_id_must_not_disappear(self):
        a, t, r, s = self.installed()
        t.account_value.pop("user_id")
        self.assert_rejected(a, r, s)

    def test_retained_source_tamper(self):
        a, t, r, s = self.installed()
        a.ledger.source(RID).write_text("different original bytes")
        self.assert_rejected(a, r, s)

    def test_pinned_remote_source_tamper(self):
        a, t, r, s = self.installed()
        t.pinned["blob"]["source"] = "different bytes"
        self.assert_rejected(a, r, s)

    def test_pinned_remote_privacy(self):
        a, t, r, s = self.installed()
        t.pinned["metadata"]["isPrivate"] = False
        self.assert_rejected(a, r, s)

    def test_pinned_remote_id(self):
        a, t, r, s = self.installed()
        t.pinned["metadata"]["id"] = 555
        self.assert_rejected(a, r, s)

    def test_session_conflict_before_any_recovery_event(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(kernelSessionId=111))
        self.assert_rejected(a, r, s)

    def test_different_sessions_across_original_acks(self):
        _, other, _ = fixture()
        other["kernelSessionId"] = 222
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(kernelSessionId=111), extra_ack=other)
        self.assert_rejected(a, r, s)

    def test_nested_and_flat_session_conflict_in_ack(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(kernelSessionId=888888, kernelSession={"id": 777}))
        self.assert_rejected(a, r, s)

    def test_nested_and_flat_session_conflict_in_pinned_response(self):
        a, t, r, s = self.installed()
        t.pinned["kernelSession"] = {"id": 777}
        self.assert_rejected(a, r, s)

    def test_agreed_later_ack_session_is_bound_and_all_responses_retained(self):
        _, other, _ = fixture()
        other["kernelSession"] = {"id": 888888}
        a, t, r, s = self.installed(extra_ack=other)
        result = a.resume(RID)
        self.assertEqual(result["kernel_session_id"], 888888)
        self.assertEqual(len(result["canonical_title_binding"]["original_submit_receipt_sequences"]), 2)

    def test_unauthenticated_fresh_account(self):
        a, t, r, s = self.installed()
        t.account_value["authenticated"] = False
        self.assert_rejected(a, r, s)

    def test_malformed_explicit_session_is_not_ignored(self):
        a, t, r, s = self.installed(mutate_ack=lambda p: p.update(kernelSessionId="invalid"))
        self.assert_rejected(a, r, s)

    def test_source_proven_status_timeout_is_not_scientific_completion(self):
        a, t, r, s = self.installed()
        t.status_failure = True
        with self.assertRaises(RemoteError):
            a.resume(RID)
        record = a.ledger.load(RID)
        self.assertEqual(record["submission_state"], "ACCEPTED")
        self.assertEqual(record["remote_state"], "UNKNOWN")
        self.assertFalse(record["remote_effect_unknown"])
        self.assertTrue(record["identity_verified"])


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main(verbosity=2)
