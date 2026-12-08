"""Count update from exact stdin source bytes; native currentness stays external."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time

from .event_memory_dev_io import admit_original
from .event_scoped_memory import EventScopedMemory, _receipt
from .model_protocol import canonical, digest
from .source_memory_domain.contracts import fields, sha256
from .source_memory_service_artifact import runtime_identity, source_manifest


def content_sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON source field")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("nonfinite source JSON")
    return json.loads(text, object_pairs_hook=unique, parse_constant=nonfinite)


def current_identity():
    return dict(sources=source_manifest(), runtime=runtime_identity())


def imported_source(item):
    fields(item, ("source_id", "body_utf8", "body_sha256"))
    if (type(item["source_id"]) is not str or not 1 <= len(item["source_id"]) <= 256
            or any(ord(c) < 32 for c in item["source_id"]) or type(item["body_utf8"]) is not str):
        raise ValueError("bounded source identifier and actual body bytes required")
    raw = item["body_utf8"].encode()
    sha256(item["body_sha256"])
    if not 1 <= len(raw) <= 65536 or content_sha(raw) != item["body_sha256"]:
        raise ValueError("actual live-entry body differs from complete source pin")
    outer = strict_json(raw)
    fields(outer, ("schema", "source_body", "reception_payload", "observer_evidence"))
    if (outer["schema"] != "hepta.native-received-external-observation.v1"
            or type(outer["source_body"]) is not str or type(outer["reception_payload"]) is not str
            or type(outer["observer_evidence"]) is not dict):
        raise ValueError("exact externally received source envelope required")
    strict_json(outer["reception_payload"])
    body = strict_json(outer["source_body"])
    manifest = dict(source_id=item["source_id"], body_sha256=item["body_sha256"], body_bytes=len(raw),
        source_body_sha256=content_sha(outer["source_body"].encode()),
        reception_payload_sha256=content_sha(outer["reception_payload"].encode()),
        observer_evidence_content_sha256=digest(outer["observer_evidence"]), native_signatures_verified_by_child=False)
    if body.get("schema") == "hepta.external-event-memory-retraction.import-source.v1":
        fields(body, ("schema", "origin", "original_withdrawal"))
        if body["origin"] != "content-bound-external-unanchored" or type(body["original_withdrawal"]) is not str:
            raise ValueError("external state-mechanism withdrawal source required")
        withdrawal = strict_json(body["original_withdrawal"])
        fields(withdrawal, ("operation_id", "prior_snapshot_sha256", "protocol_sha256", "reason"))
        for key in ("operation_id", "prior_snapshot_sha256", "protocol_sha256"):
            sha256(withdrawal[key])
        evidence = content_sha(body["original_withdrawal"].encode())
        manifest.update(kind="retract", operation_id=withdrawal["operation_id"], original_withdrawal_sha256=evidence)
        return dict(kind="retract", withdrawal=withdrawal, evidence_sha256=evidence, manifest=manifest)
    fields(body, ("schema", "origin", "native_execution_custody", "independent_science_n", "adoption_status",
                  "operation_sha256", "event_sha256", "receipt_content_sha256", "suite_result",
                  "original_plan", "original_attempt", "original_execution", "original_observation"))
    if (body["schema"] != "hepta.external-finite-observation.import-source.v1"
            or body["origin"] != "content-bound-external-unanchored" or body["native_execution_custody"] is not False
            or type(body["independent_science_n"]) is not int or body["independent_science_n"] != 0
            or body["adoption_status"] != "NO_ADOPTION"):
        raise ValueError("import cannot retroactively grant native execution custody")
    originals, pins = {}, {}
    for name in ("plan", "attempt", "execution", "observation"):
        text = body["original_"+name]
        if type(text) is not str:
            raise ValueError("full original UTF8 document required")
        originals[name], pins[name] = strict_json(text), content_sha(text.encode())
    with tempfile.TemporaryDirectory(prefix="hepta-imported-feedback-") as temporary:
        root = Path(temporary)
        for name in ("attempt", "execution"):
            (root/(name+".json")).write_bytes(body["original_"+name].encode())
        admitted = admit_original(originals["plan"], pins["plan"], root/"attempt.json", pins["attempt"],
                                  root/"execution.json", pins["execution"])
    if canonical(admitted) != canonical(originals["observation"]):
        raise ValueError("imported observation differs from actual original-document join")
    row, outcome = _receipt(admitted["receipt"], admitted["receipt_content_sha256"])
    if (body["operation_sha256"] != pins["attempt"] or body["event_sha256"] != digest(row["event"])
            or body["receipt_content_sha256"] != digest(row)
            or body["suite_result"] != {"pass": "no_observed_failure", "failure": "failure", "unknown": "unknown"}[outcome]):
        raise ValueError("imported wrapper changed the original finite event")
    manifest.update(kind="observe", operation_id=row["operation_id"], original_file_sha256=pins,
        event_sha256=digest(row["event"]), receipt_content_sha256=digest(row), suite_result=body["suite_result"],
        historical_source_manifest_sha256=digest(originals["plan"]["sources"]),
        historical_runtime_semantics_sha256=digest(originals["plan"]["runtime"]))
    return dict(kind="observe", receipt=row, manifest=manifest)


def apply_request(data, expected_sha256):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    sha256(expected_sha256)
    if type(data) is not bytes or len(data) > 16*1024*1024 or content_sha(data) != expected_sha256:
        raise ValueError("bounded complete native-input bytes required")
    request = strict_json(data)
    fields(request, ("schema", "transaction_id", "mode", "legacy_checkpoint_sha256", "expected_source_identity",
                     "prior_checkpoint", "sources", "operations"))
    if (request["schema"] != "hepta.event-memory-live-import-request.v1" or type(request["transaction_id"]) is not str
            or not 1 <= len(request["transaction_id"]) <= 256 or request["mode"] not in ("identity", "alpha")
            or type(request["sources"]) is not list or not 1 <= len(request["sources"]) <= 64
            or type(request["operations"]) is not list or not 1 <= len(request["operations"]) <= 128):
        raise ValueError("bounded exact update transaction required")
    identity = current_identity()
    if canonical(request["expected_source_identity"]) != canonical(identity):
        raise ValueError("new child implementation epoch differs from pinned identity")
    sources = [imported_source(item) for item in request["sources"]]
    if len({item["manifest"]["source_id"] for item in sources}) != len(sources):
        raise ValueError("distinct actual live source ids required")
    for operation in request["operations"]:
        fields(operation, ("kind", "source_index"))
        index = operation["source_index"]
        if type(index) is not int or not 0 <= index < len(sources) or operation["kind"] != sources[index]["kind"]:
            raise ValueError("operation must use the supplied actual source kind")
    prior = request["prior_checkpoint"]
    if prior is None:
        memory = EventScopedMemory(request["mode"], request["legacy_checkpoint_sha256"])
    else:
        fields(prior, ("utf8", "sha256"))
        if type(prior["utf8"]) is not str or content_sha(prior["utf8"].encode()) != prior["sha256"]:
            raise ValueError("exact previous checkpoint bytes required")
        saved = strict_json(prior["utf8"])
        if prior["utf8"] != canonical(saved)+"\n":
            raise ValueError("canonical prior checkpoint required")
        memory = EventScopedMemory.restore(saved)
        if memory.projector.mode != request["mode"] or saved["legacy_namespace"]["checkpoint_sha256"] != request["legacy_checkpoint_sha256"]:
            raise ValueError("explicit memory mode and legacy pointer cannot drift")
    before = memory.snapshot()["derived"]
    operations = []
    for operation in request["operations"]:
        source = sources[operation["source_index"]]
        if operation["kind"] == "observe":
            status = memory.observe(source["receipt"], digest(source["receipt"]))
        else:
            withdrawal = source["withdrawal"]
            memory.retract(withdrawal["operation_id"], withdrawal["reason"], source["evidence_sha256"])
            status = "RESEARCH_STATE_RETRACTED"
        operations.append(dict(operation, status=status, operation_id=source["manifest"]["operation_id"]))
    snapshot = memory.snapshot()
    if snapshot["source_identity"] != identity or current_identity() != identity:
        raise ValueError("child implementation changed during actual update")
    checkpoint = canonical(snapshot)+"\n"
    return dict(schema="hepta.event-memory-live-import-result.v1", status="COMPLETED_UNANCHORED",
        transaction_id=request["transaction_id"], request_sha256=expected_sha256, pid=os.getpid(),
        current_source_identity=identity, read_manifest=[source["manifest"] for source in sources], operations=operations,
        before=before, after=snapshot["derived"], checkpoint_utf8=checkpoint,
        checkpoint_sha256=content_sha(checkpoint.encode()), checkpoint_content_sha256=digest(snapshot),
        wall_ns_before_serialization=time.perf_counter_ns()-started, cpu_ns_before_serialization=time.process_time_ns()-cpu,
        executed_source_programs=0, model_forwards=0, independent_science_n=0,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--request-sha256")
    group.add_argument("--describe", action="store_true")
    args = parser.parse_args()
    if args.describe:
        print(canonical(dict(schema="hepta.event-memory-live-import-description.v1", source_identity=current_identity(), native_authority=False)))
    else:
        try:
            result = apply_request(sys.stdin.buffer.read(16*1024*1024+1), args.request_sha256)
        except Exception as error:
            print(canonical(dict(schema="hepta.event-memory-live-import-result.v1", status="FAILED", error_type=type(error).__name__,
                error=str(error), request_sha256=args.request_sha256, checkpoint_utf8=None, qualified_risk=None,
                native_authority=False, adoption_status="NO_ADOPTION")))
            raise SystemExit(1)
        print(canonical(result))
