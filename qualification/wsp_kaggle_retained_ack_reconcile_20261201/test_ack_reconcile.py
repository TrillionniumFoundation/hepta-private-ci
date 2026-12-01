"""Public manufactured and original-response-shape parsing controls; no RPC."""
import copy
import hashlib
import json
import tempfile
import types
import sys
from pathlib import Path
from ack_reconcile import candidate, reconcile, canonical, digest, ReconcileError

SOURCE = "print('public fixture only')\n"
SOURCE_SHA = hashlib.sha256(SOURCE.encode()).hexdigest()


def base_record():
    intent = {"source_sha256": SOURCE_SHA, "is_private": True,
              "accelerator": "cpu", "internet": False, "kernel_type": "script",
              "language": "python", "timeout_seconds": 180, "dataset_sources": [],
              "kernel_sources": [], "model_sources": [], "competition_sources": []}
    rid = "wsp-fresh5-sample-profile-public-v1"
    nonce = "1234567890abcdef1234567890abcdef"
    # The first 18 normalized characters end with '-': the historical bug.
    import re
    stem = re.sub(r"[^a-z0-9]+", "-", rid.lower()).strip("-")[:18]
    assert stem.endswith("-"), stem
    return {"schema": "hepta-kaggle-job-v1", "provider": "kaggle",
            "creation_protocol": "SaveKernel.targetless-new-title.v1",
            "account": {"authenticated": True, "username": "fixture_owner", "user_id": 7},
            "request_id": rid, "request_nonce": nonce,
            "notebook_ref": "fixture_owner/hepta-" + stem + "-" + nonce[:24],
            "intent": intent, "input_digest": digest(intent),
            "submission_state": "UNKNOWN", "remote_submission_state": "MAY_HAVE_BEEN_SENT",
            "remote_effect_unknown": True, "last_error": {"code": "SUBMIT_IDENTITY_INCOMPLETE"},
            "identity_verified": False, "notebook_version": None, "kernel_id": None,
            "kernel_session_id": None}


def acknowledgement(record):
    actual = record["notebook_ref"].replace("--", "-")
    return {"kernelId": 1007, "ref": "/code/" + actual, "versionNumber": 1,
            "url": "https://www.kaggle.com/code/" + actual}


def test_ack_and_rejections():
    r = base_record()
    ack = acknowledgement(r)
    c = candidate(r, ack)
    assert c["notebook_ref"] == ack["ref"][6:] and c["notebook_version"] == 1
    assert not c["identity_verified"] and not c["kernel_session_id_inferred"]
    cases = []
    for key, value in (("versionNumber", 2), ("kernelId", True), ("kernel_id", 1008),
                       ("ref", ack["ref"].replace("fixture_owner", "other_owner")),
                       ("ref", ack["ref"][:-1] + "0"), ("url", "https://example.invalid/"),
                       ("error", "rejected"), ("invalidDatasetSources", ["bad"])):
        q = copy.deepcopy(ack); q[key] = value; cases.append((r, q))
    q = copy.deepcopy(r); q["request_nonce"] = "0" + q["request_nonce"][1:]; cases.append((q, ack))
    q = copy.deepcopy(r); q["intent"]["internet"] = True; cases.append((q, ack))
    for record, payload in cases:
        try: candidate(record, payload)
        except ReconcileError: pass
        else: raise AssertionError("contradictory original receipt admitted")
    return {"negative_cases": len(cases)}


class Ledger:
    def __init__(self, root, record, ack):
        self.root, self.record, self.ack = root, copy.deepcopy(record), ack
        self.events = []
        self.save()
        (root / "source.txt").write_text(SOURCE)
    def save(self):
        (self.root / "request.json").write_bytes(canonical(self.record))
    def locked(self, request_id):
        import contextlib
        return contextlib.nullcontext()
    def directory(self, request_id): return self.root
    def source(self, request_id): return self.root / "source.txt"
    def submission_responses(self, request_id): return [(4, copy.deepcopy(self.ack))]
    def event(self, record, kind, payload):
        self.events.append((kind, copy.deepcopy(payload)))
        self.record = copy.deepcopy(record); self.save()


class FakeAdapter:
    def __init__(self, root, record, ack, mismatch=False):
        self.ledger = Ledger(root, record, ack)
        self.transport = self
        self.calls = []
        self.auth = 0
        self.mismatch = mismatch
    def _account_for(self, record): self.auth += 1
    def ref_params(self, record):
        user, slug = record["notebook_ref"].split("/")
        return {"user_name": user, "kernel_slug": slug,
                "version_label": "v" + str(record["notebook_version"])}
    def call(self, operation, params):
        assert operation in ("get", "status"), "creation or unapproved RPC is forbidden"
        assert params["version_label"] == "v1"
        self.calls.append((operation, copy.deepcopy(params)))
        if operation == "status": return {"status": "COMPLETE"}
        return {"metadata": {"ref": params["user_name"] + "/" + params["kernel_slug"],
                             "id": 1007, "isPrivate": True},
                "blob": {"source": SOURCE + ("# mismatch" if self.mismatch else "")}}
    def _check_source_identity(self, record, reply):
        assert reply["metadata"]["ref"] == record["notebook_ref"]
        assert reply["metadata"]["id"] == record["kernel_id"]
        assert reply["metadata"]["isPrivate"] is True
        if hashlib.sha256(reply["blob"]["source"].encode()).hexdigest() != record["intent"]["source_sha256"]:
            raise ReconcileError("SOURCE_IDENTITY_MISMATCH", "Manufactured source mismatch.")
        record["identity_verified"] = True
    def _bind_explicit_session(self, record, reply, source):
        assert "kernelSessionId" not in reply
    def receipt(self, record, **extra): return {**record, **extra}


def test_pinned_recovery_and_failure_retention():
    original_module = sys.modules.get("kaggle_jobs")
    sys.modules["kaggle_jobs"] = types.SimpleNamespace(
        private_read=lambda path, cap: Path(path).read_bytes(),
        status_name=lambda reply: reply["status"], scrub=lambda x: x)
    try:
        observations = []
        for mismatch in (False, True):
            with tempfile.TemporaryDirectory() as folder:
                r = base_record(); ack = acknowledgement(r)
                adapter = FakeAdapter(Path(folder), r, ack, mismatch)
                before = (Path(folder) / "request.json").read_bytes()
                try:
                    out = reconcile(adapter, r["request_id"],
                                    expected_record_sha256=hashlib.sha256(before).hexdigest(),
                                    expected_source_sha256=SOURCE_SHA)
                except ReconcileError:
                    assert mismatch
                    assert adapter.ledger.record["submission_state"] == "UNKNOWN"
                    assert adapter.ledger.record["notebook_ref"] == r["notebook_ref"]
                    assert [x[0] for x in adapter.calls] == ["get"]
                    assert adapter.ledger.events[-2][0] == "canonical_ack_pinned_get_response"
                    assert adapter.ledger.events[-1][0] == "canonical_ack_reconcile_read_failed"
                else:
                    assert not mismatch and out["remote_state"] == "COMPLETE"
                    assert out["requested_notebook_ref"] == r["notebook_ref"]
                    assert out["notebook_ref"] == ack["ref"][6:]
                    assert out["notebook_version"] == 1 and out["kernel_id"] == 1007
                    assert out["kernel_session_id"] is None
                    assert out["remote_submission_replayed"] is False
                    assert [x[0] for x in adapter.calls] == ["get", "status"]
                assert adapter.auth == 1
                observations.append({"mismatch": mismatch, "mock_reads": len(adapter.calls)})
        return observations
    finally:
        if original_module is None: del sys.modules["kaggle_jobs"]
        else: sys.modules["kaggle_jobs"] = original_module


if __name__ == "__main__":
    print(json.dumps({"test": "ack_and_rejections", "status": "PASS",
                      "details": test_ack_and_rejections()}, sort_keys=True))
    print(json.dumps({"test": "pinned_recovery_and_failure_retention", "status": "PASS",
                      "details": test_pinned_recovery_and_failure_retention()}, sort_keys=True))
