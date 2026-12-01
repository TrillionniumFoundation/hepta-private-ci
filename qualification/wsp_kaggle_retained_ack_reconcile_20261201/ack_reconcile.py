"""Narrow recovery of a retained targetless SaveKernel acknowledgement.

This module never submits, retries creation, reads credentials or invents a
session ID. A returned canonical ref is only a candidate until the existing
adapter authenticates the account and checks a version-pinned GetKernel reply.
"""
from __future__ import annotations
import copy
import hashlib
import json
import re

PROTOCOL = "SaveKernel.targetless-new-title.v1"


class ReconcileError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message

    def as_dict(self):
        return {"code": self.code, "message": self.message}


def require(ok, code, message):
    if not ok:
        raise ReconcileError(code, message)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def positive(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        value = int(value)
    return value if type(value) is int and value > 0 else None


def field(payload, camel, snake):
    values = [payload[k] for k in (camel, snake) if k in payload]
    require(bool(values), "ACK_FIELD_MISSING", "A required acknowledgement field is absent.")
    parsed = [positive(x) for x in values]
    require(all(x is not None for x in parsed) and len(set(parsed)) == 1,
            "ACK_FIELD_CONFLICT", "Acknowledgement aliases are invalid or disagree.")
    return parsed[0]


def candidate(record, payload):
    """Pure admission of an ACK-derived candidate; this does not bind a job."""
    require(isinstance(record, dict) and isinstance(payload, dict),
            "INVALID_OBJECT", "Record and acknowledgement must be objects.")
    require(record.get("schema") == "hepta-kaggle-job-v1"
            and record.get("provider") == "kaggle"
            and record.get("creation_protocol") == PROTOCOL,
            "PROTOCOL_MISMATCH", "Only the original targetless protocol is supported.")
    rid, nonce = record.get("request_id"), record.get("request_nonce")
    require(isinstance(rid, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", rid)
            and isinstance(nonce, str) and re.fullmatch(r"[0-9a-f]{32}", nonce),
            "NONCE_UNBOUND", "The original request and full nonce must be retained.")
    account = record.get("account", {})
    owner = account.get("username")
    require(account.get("authenticated") is True and isinstance(owner, str)
            and re.fullmatch(r"[A-Za-z0-9_-]+", owner),
            "ACCOUNT_UNBOUND", "The retained owner was not authenticated.")
    intent = record.get("intent")
    require(isinstance(intent, dict) and intent.get("is_private") is True
            and isinstance(intent.get("source_sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", intent["source_sha256"])
            and digest(intent) == record.get("input_digest"),
            "INTENT_MISMATCH", "The complete original intent must retain its digest.")
    stem = re.sub(r"[^a-z0-9]+", "-", rid.lower()).strip("-")[:18]
    requested = owner + "/hepta-" + stem + "-" + nonce[:24]
    require(record.get("notebook_ref") == requested
            and record.get("requested_notebook_ref") in (None, requested),
            "REQUESTED_REF_MISMATCH", "The original requested ref must match its nonce.")
    require(not payload.get("error")
            and not any(v for k, v in payload.items() if k.startswith("invalid")),
            "ACK_REJECTED", "A rejected or invalid-input response cannot authorize recovery.")
    version = field(payload, "versionNumber", "version_number")
    kernel_id = field(payload, "kernelId", "kernel_id")
    require(version == 1, "ACK_VERSION_CONFLICT", "A targetless creation must acknowledge version one.")
    raw_ref = payload.get("ref")
    require(isinstance(raw_ref, str), "ACK_REF_MISSING", "The original response ref is required.")
    actual = raw_ref[6:] if raw_ref.startswith("/code/") else raw_ref
    require(re.fullmatch(r"[A-Za-z0-9_-]+/[a-z0-9]+(?:-[a-z0-9]+)*", actual)
            and actual.split("/")[0] == owner
            and actual.endswith("-" + nonce[:24]),
            "ACK_REF_UNBOUND", "The ACK ref must retain the owner and all 96 sent nonce bits.")
    # This is a necessary narrow relationship, never sufficient identity proof.
    # The actual ref comes only from the immutable ACK, not this transformation.
    require(actual == re.sub(r"-{2,}", "-", requested),
            "ACK_REF_RELATION", "The ACK differs beyond consecutive-hyphen canonicalization.")
    require(payload.get("url") in (None, "https://www.kaggle.com/code/" + actual),
            "ACK_URL_CONFLICT", "The acknowledgement URL contradicts its ref.")
    return {"requested_notebook_ref": requested, "notebook_ref": actual,
            "notebook_version": version, "kernel_id": kernel_id,
            "submit_response_sha256": digest(payload),
            "nonce_bits_sent_and_checked": 96, "identity_verified": False,
            "kernel_session_id_inferred": False}


def reconcile(adapter, request_id, *, expected_record_sha256, expected_source_sha256):
    """One existing-account, pinned-read recovery; no SaveKernel path exists."""
    from kaggle_jobs import private_read, status_name, scrub
    with adapter.ledger.locked(request_id):
        directory = adapter.ledger.directory(request_id)
        before = private_read(directory / "request.json", 1048576)
        before_bytes = before.encode() if isinstance(before, str) else before
        require(hashlib.sha256(before_bytes).hexdigest() == expected_record_sha256,
                "RECORD_CHANGED", "The request record changed since the retained review.")
        record = json.loads(before_bytes)
        require(record.get("request_id") == request_id
                and record.get("submission_state") == "UNKNOWN"
                and record.get("remote_submission_state") == "MAY_HAVE_BEEN_SENT"
                and record.get("last_error", {}).get("code") == "SUBMIT_IDENTITY_INCOMPLETE"
                and record.get("notebook_version") is None
                and record.get("kernel_id") is None
                and record.get("kernel_session_id") is None,
                "RECOVERY_STATE_MISMATCH", "This is not the reviewed incomplete-identity state.")
        require(record.get("intent", {}).get("source_sha256") == expected_source_sha256,
                "SOURCE_PIN_MISMATCH", "The original source pin differs from the reviewed input.")
        source = private_read(adapter.ledger.source(request_id), 2 * 1024 * 1024)
        source_bytes = source.encode() if isinstance(source, str) else source
        require(hashlib.sha256(source_bytes).hexdigest() == expected_source_sha256,
                "SOURCE_BYTES_MISMATCH", "The retained source is not byte-identical.")
        adapter._account_for(record)
        receipts = adapter.ledger.submission_responses(request_id)
        require(1 <= len(receipts) <= 16, "ACK_COUNT", "One bounded retained ACK set is required.")
        admitted = [(seq, payload, candidate(record, payload)) for seq, payload in receipts]
        identities = {(p["notebook_ref"], p["notebook_version"], p["kernel_id"])
                      for _, _, p in admitted}
        require(len(identities) == 1, "ACK_CONFLICT", "Retained acknowledgements disagree.")
        seq, acknowledged, proof = admitted[0]
        proposed = copy.deepcopy(record)
        proposed.update(notebook_ref=proof["notebook_ref"], notebook_version=1,
                        kernel_id=proof["kernel_id"])
        params = adapter.ref_params(proposed)
        require(params.get("version_label") == "v1", "VERSION_NOT_PINNED",
                "The read request must explicitly select the acknowledged version.")
        adapter.ledger.event(record, "canonical_ack_reconcile_read_intent",
                             {"original_record_sha256": expected_record_sha256,
                              "submit_receipt_sequence": seq, **proof,
                              "read_params": params, "provider_mutation_performed": False})
        try:
            response = adapter.transport.call("get", params)
            # Retain the complete returned response before any downstream gate.
            adapter.ledger.event(record, "canonical_ack_pinned_get_response", response)
            adapter._check_source_identity(proposed, response)
            adapter._bind_explicit_session(proposed, acknowledged, "SaveKernel.durable_response")
            adapter._bind_explicit_session(proposed, response, "GetKernel.pinned.response")
        except BaseException as exc:
            error = exc.as_dict() if hasattr(exc, "as_dict") else {"type": type(exc).__name__}
            adapter.ledger.event(record, "canonical_ack_reconcile_read_failed", {"error": error})
            raise
        record["requested_notebook_ref"] = proof["requested_notebook_ref"]
        record["notebook_ref"] = proof["notebook_ref"]
        record["notebook_version"] = 1
        record["kernel_id"] = proof["kernel_id"]
        record["identity_verified"] = True
        record["kernel_session_id"] = proposed.get("kernel_session_id")
        if "session_binding" in proposed:
            record["session_binding"] = proposed["session_binding"]
        record["submission_state"] = "ACCEPTED"
        record["remote_submission_state"] = "ACKNOWLEDGED"
        record["remote_effect_unknown"] = False
        record.pop("last_error", None)
        adapter.ledger.event(record, "original_canonical_submission_reconciled",
                             {"original_record_sha256": expected_record_sha256,
                              "submit_receipt_sequence": seq, **proof,
                              "identity_verified": True,
                              "pinned_get_response_sha256": digest(response),
                              "remote_submission_replayed": False})
        # Only exact-version observation follows. A session ID remains absent
        # unless one of the actual responses supplies an explicit session field.
        status = adapter.transport.call("status", params)
        adapter._bind_explicit_session(record, status, "GetKernelSessionStatus.response")
        record["remote_state"] = status_name(status)
        record["last_status_response"] = scrub(status)
        adapter.ledger.event(record, "remote_status_observed", status)
        return adapter.receipt(record, observed_remote=True, reconciled=True,
                               remote_submission_replayed=False)
