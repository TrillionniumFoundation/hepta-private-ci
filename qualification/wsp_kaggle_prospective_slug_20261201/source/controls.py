"""Four public, offline regressions for prospective Kaggle title generation.

These exercise the complete adapter and real Ledger using unchanged installed
dependencies. FakeTransport is the only provider. No source fixture is executed.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import socket
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "deps"), str(ROOT / "source")]
import kaggle_create_only as current
from kaggle_transport import AdapterError, RemoteError

spec = importlib.util.spec_from_file_location("original_create_only", ROOT / "original" / "kaggle_create_only.py")
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)

RID = "abcdefghijklmnopq-test"
NONCE = "00112233445566778899aabbccddeeff"
OLD_REF = "tester/hepta-abcdefghijklmnopq--00112233445566778899aabb"
NEW_REF = "tester/hepta-abcdefghijklmnopq-00112233445566778899aabb"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def denied(code, call):
    try:
        call()
    except AdapterError as exc:
        require(exc.code == code, "wrong refusal: " + exc.code + " != " + code)
        return exc.code
    raise AssertionError("expected refusal: " + code)


class FakeTransport:
    def __init__(self, submit_mode="canonical_ack"):
        self.mode = submit_mode
        self.calls = []

    def account(self):
        return {"username": "tester", "authenticated": True, "user_id": 17}

    def call(self, action, values, mutation=False):
        self.calls.append({"action": action, "values": dict(values), "mutation": mutation})
        if action == "submit":
            require(mutation is True, "submit must be marked as a mutation")
            require("id" not in values and "slug" not in values, "targetless request changed")
            require(values["is_private"] is True and values["enable_internet"] is False, "fixture intent changed")
            if self.mode == "lost_ack":
                raise RemoteError("NETWORK_AMBIGUOUS", "Manufactured lost acknowledgement.", ambiguous=True)
            ref = "tester/" + re.sub(r"-+", "-", values["new_title"])
            if self.mode == "wrong_ref":
                ref += "-different"
            return {"ref": "/code/" + ref, "versionNumber": 1, "kernelId": 31}
        if action in ("status", "get"):
            require(mutation is False, "absence observation cannot mutate")
            raise RemoteError("HTTP_ERROR", "Manufactured missing public fixture.", status=404,
                              diagnostics={"api_error_code": 404, "api_error_status": "NOT_FOUND", "rpc_action": action})
        if action == "list":
            require(mutation is False and values["group"] == "PROFILE" and values["user"] == "tester", "owned inventory scope")
            return {"kernels": [], "nextPageToken": ""}
        raise AssertionError("unexpected RPC: " + action)


def fixture(root, adapter_module, transport):
    source = root / "public_fixture.py"
    source.write_text("print('public fixture')\n", encoding="utf-8")
    source.chmod(0o600)
    return source, adapter_module.CreateOnlyKaggleAdapter(transport, root / "ledger")


def submit_once(adapter, source):
    with patch("secrets.token_hex", return_value=NONCE) as entropy:
        receipt = adapter.submit(request_id=RID, source=source)
    require(entropy.call_count == 1 and entropy.call_args.args == (16,), "one fixed test nonce")
    return receipt


def snapshot(adapter):
    folder = adapter.ledger.directory(RID)
    return {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def new_request_accepts_provider_canonical_ref():
    with tempfile.TemporaryDirectory() as directory:
        transport = FakeTransport()
        source, adapter = fixture(Path(directory), current, transport)
        receipt = submit_once(adapter, source)
        record = adapter.ledger.load(RID)
        require(receipt["submission_state"] == "ACCEPTED", "new canonical ACK must bind")
        require(receipt["notebook_ref"] == NEW_REF and record["request_nonce"] == NONCE, "new ref and original nonce")
        require(record["notebook_ref_generation"] == current.REFERENCE_GENERATION, "persist generation")
        require(record["notebook_version"] == 1 and record["kernel_id"] == 31, "ACK version and ID")
        require(record["kernel_session_id"] is None, "no invented session ID")
        require(record["remote_submission_state"] == "ACKNOWLEDGED" and not record["remote_effect_unknown"], "ACK state")
        require(len(transport.calls) == 1 and transport.calls[0]["values"]["new_title"] == NEW_REF.split("/", 1)[1], "exact one targetless submit")
        require(current.request_notebook_slug(RID, NONCE) == OLD_REF.split("/", 1)[1], "missing generation must stay legacy")
        return {"new_state": receipt["submission_state"], "submit_calls": 1, "session_id_invented": False,
                "legacy_ref": OLD_REF, "new_ref": NEW_REF}


def legacy_unknown_is_never_rekeyed_or_resubmitted():
    with tempfile.TemporaryDirectory() as directory:
        transport = FakeTransport()
        source, old = fixture(Path(directory), original, transport)
        receipt = submit_once(old, source)
        require(receipt["submission_state"] == "UNKNOWN" and receipt["notebook_ref"] == OLD_REF, "original bug reproduced")
        before = snapshot(old)
        new = current.CreateOnlyKaggleAdapter(transport, Path(directory) / "ledger")
        with patch("secrets.token_hex", side_effect=AssertionError("legacy reuse cannot draw a nonce")):
            reused = new.submit(request_id=RID, source=source)
        require(reused["reused"] and reused["remote_submission_replayed"] is False, "legacy reuse receipt")
        require(reused["submission_state"] == "UNKNOWN" and reused["notebook_ref"] == OLD_REF, "legacy unknown retained")
        require(snapshot(new) == before and len(transport.calls) == 1, "all legacy ledger bytes and RPC count unchanged")
        refused = denied("RETIREMENT_SUBMISSION_NOT_ELIGIBLE", lambda: new.reservation_absence(RID))
        require(snapshot(new) == before and len(transport.calls) == 1, "acknowledged legacy reservation is not retired")
        return {"original_state": "UNKNOWN", "reused_state": "UNKNOWN", "retained_files": len(before),
                "retained_request_sha256": hashlib.sha256(before["request.json"]).hexdigest(),
                "ledger_byte_identical": True, "submit_calls": 1, "retirement_refusal": refused}


def new_unknown_keeps_bound_absence_observation():
    with tempfile.TemporaryDirectory() as directory:
        transport = FakeTransport("lost_ack")
        source, adapter = fixture(Path(directory), current, transport)
        with patch("secrets.token_hex", return_value=NONCE):
            denied("NETWORK_AMBIGUOUS", lambda: adapter.submit(request_id=RID, source=source))
        before = snapshot(adapter)
        record = adapter.ledger.load(RID)
        require(record["submission_state"] == "UNKNOWN" and record["notebook_ref"] == NEW_REF, "new unknown bound to canonical target")
        observed = adapter.reservation_absence(RID)
        require(observed["notebook_ref"] == NEW_REF and observed["session_lookup"] == "typed_not_found"
                and observed["notebook_lookup"] == "typed_not_found", "exact target absence")
        require(observed["inventory"]["all_pages_completed"] is True, "complete owned inventory")
        require([x["action"] for x in transport.calls] == ["submit", "status", "get", "list"], "one submit and three reads")
        for call in transport.calls[1:3]:
            require(call["values"]["kernel_slug"] == NEW_REF.split("/", 1)[1], "canonical lookup target")
        require(snapshot(adapter) == before, "absence is an observation without ledger mutation")
        return {"new_state": "UNKNOWN", "submit_calls": 1, "read_calls": 3, "ledger_byte_identical": True,
                "target_bound": True, "inventory_complete": True}


def mismatched_ack_and_unknown_generation_remain_refused():
    with tempfile.TemporaryDirectory() as directory:
        transport = FakeTransport("wrong_ref")
        source, adapter = fixture(Path(directory), current, transport)
        receipt = submit_once(adapter, source)
        require(receipt["submission_state"] == "UNKNOWN" and receipt["notebook_version"] is None
                and receipt["kernel_id"] is None, "wrong ref cannot become accepted")
        require(receipt["last_error"]["code"] == "SUBMIT_IDENTITY_INCOMPLETE", "strict original ACK validator retained")
        codes = [denied("REFERENCE_GENERATION_UNSUPPORTED", lambda: current.request_notebook_slug(RID, NONCE, "invented")),
                 denied("REFERENCE_NONCE_INVALID", lambda: current.request_notebook_slug(RID, NONCE[:-1], current.REFERENCE_GENERATION))]
        record = adapter.ledger.load(RID)
        record["notebook_ref"] = OLD_REF
        codes.append(denied("CREATE_ONLY_REF_INVALID", lambda: current.create_only_preflight(record)))
        require(len(transport.calls) == 1, "refusal checks cannot submit")
        return {"mismatched_ack_state": "UNKNOWN", "strict_refusal_codes": codes, "submit_calls": 1}


def main():
    started, cpu = time.monotonic(), time.process_time()
    controls = [new_request_accepts_provider_canonical_ref, legacy_unknown_is_never_rekeyed_or_resubmitted,
                new_unknown_keeps_bound_absence_observation, mismatched_ack_and_unknown_generation_remain_refused]
    # Any unexpected networking attempt fails locally before a socket exists.
    with patch.object(socket, "socket", side_effect=AssertionError("offline controls prohibit networking")):
        for control in controls:
            evidence = control()
            print("HEPTA_CONTROL " + json.dumps({"name": control.__name__, "status": "PASS", "evidence": evidence},
                                               sort_keys=True, allow_nan=False), flush=True)
    print("HEPTA_CONTROL_SUMMARY " + json.dumps({"controls": 4, "passed": 4, "provider_calls": 0,
          "private_inputs": 0, "model_calls": 0, "fixture_source_executions": 0,
          "self_cpu_seconds_before_final_write": time.process_time() - cpu,
          "wall_seconds_before_final_write": time.monotonic() - started}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
