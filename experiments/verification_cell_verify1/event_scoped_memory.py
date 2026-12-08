"""Content-bound suite memory with event-local priors and append-only disputes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re

from .model_protocol import canonical, digest, file_sha
from .source_key_memory import SourceKeyMemory
from .source_memory_domain.contracts import fields, sha256
from .source_memory_domain.finite_event import aggregate_observed_checks, validate_finite_contract_v3
from .source_memory_service_artifact import runtime_identity, source_manifest


def _copy(value):
    encoded = canonical(value)
    if len(encoded) > 4_000_000:
        raise ValueError("bounded research ledger required")
    return json.loads(encoded)


def _event(value):
    event = validate_finite_contract_v3(value)
    if event["domain"]["status"] != "declared" or event["test_protocol"]["status"] != "declared":
        raise ValueError("declared complete event required; legacy evidence stays unbound")
    return event


def _empty_cell():
    return dict(count=0, errors=0, exposure=0, unknown=0, conflicted=0, withdrawn=0)


def _same_value(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is list:
        return len(left) == len(right) and all(_same_value(a, b) for a, b in zip(left, right))
    if type(left) is dict:
        return set(left) == set(right) and all(_same_value(left[key], right[key]) for key in left)
    return left == right


def _typed_value(node, depth=0):
    fields(node, ("type", "value"))
    if depth > 16 or type(node["type"]) is not str:
        raise ValueError("bounded explicit builtin value tags required")
    tag, value = node["type"], node["value"]
    primitives = dict(int=int, float=float, bool=bool, str=str, null=type(None))
    if tag in primitives:
        if type(value) is not primitives[tag]:
            raise ValueError("value differs from exact builtin type tag")
    elif tag in ("list", "tuple", "dict"):
        if type(value) is not (dict if tag == "dict" else list) or tag == "dict" and any(type(key) is not str for key in value):
            raise ValueError("exact tagged container required")
        for item in value.values() if tag == "dict" else value:
            _typed_value(item, depth+1)
    else:
        raise ValueError("unregistered value cannot produce observed credit")


def _receipt(value, expected_sha256):
    sha256(expected_sha256)
    if digest(value) != expected_sha256:
        raise ValueError("complete original receipt content digest required")
    value = _copy(value)
    fields(value, ("schema", "operation_id", "public", "event", "source_group", "split", "origin", "checks"))
    if value["schema"] != "hepta.event-scoped-observation.v1" or value["split"] != "train":
        raise ValueError("registered research training receipt required")
    sha256(value["operation_id"])
    if type(value["source_group"]) is not str or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", value["source_group"]) is None:
        raise ValueError("bounded source group required")
    fields(value["public"], ("schema", "context", "specification", "source"))
    if value["public"]["schema"] != "hepta.software-view.v1" or any(type(x) is not str or not 1 <= len(x) <= 4096 for x in value["public"].values()):
        raise ValueError("bounded exact public software view required")
    event = _event(value["event"])
    if event["test_protocol"]["checker"]["public_specification_sha256"] != digest(value["public"]["specification"]):
        raise ValueError("checker specification must bind the exact public specification")
    fields(value["origin"], ("attempt_sha256", "execution_receipt_sha256"))
    for item in value["origin"].values():
        sha256(item)
    if value["operation_id"] != value["origin"]["attempt_sha256"]:
        raise ValueError("stable pre-outcome operation identity required")
    checks = value["checks"]
    if type(checks) is not list or len(checks) > event["test_protocol"]["planned_check_count"]:
        raise ValueError("bounded original check records required")
    labels = []
    for check in checks:
        if type(check) is not dict:
            raise ValueError("explicit check record required")
        kind = check.get("kind")
        if kind == "returned":
            fields(check, ("kind", "input_sha256", "actual", "expected"))
            _typed_value(check["actual"])
            _typed_value(check["expected"])
            label = "value_match" if _same_value(check["actual"], check["expected"]) else "value_mismatch"
        elif kind in ("exception", "timeout", "transport_error"):
            fields(check, ("kind", "input_sha256", "exception_type") if kind == "exception" else ("kind", "input_sha256"))
            if kind == "exception" and (type(check["exception_type"]) is not str or not check["exception_type"].isidentifier()):
                raise ValueError("explicit exception type required")
            label = kind
        else:
            raise ValueError("caller boolean is not an observed value or exception")
        sha256(check["input_sha256"])
        labels.append(label)
    return value, aggregate_observed_checks(event, labels)


class EventScopedMemory:
    def __init__(self, mode, legacy_checkpoint_sha256):
        sha256(legacy_checkpoint_sha256)
        self.projector = SourceKeyMemory(mode)
        self._legacy = legacy_checkpoint_sha256
        self._log = []
        self._identity = dict(sources=source_manifest(), runtime=runtime_identity())

    def _state(self):
        variants, withdrawn = {}, set()
        for entry in self._log:
            if entry["kind"] == "observe":
                row = entry["receipt"]
                variants.setdefault(row["operation_id"], {})[entry["receipt_sha256"]] = (row, entry["event_state"])
            else:
                withdrawn.add(entry["operation_id"])
        conflicts = sorted(key for key, values in variants.items() if len(values) > 1)
        cells, priors = {}, {}
        for operation, values in variants.items():
            row, state = next(iter(values.values()))
            disposition = ("withdrawn" if operation in withdrawn else "conflicted" if len(values) > 1
                           else "unknown" if state == "unknown" else "resolved")
            events, keys = set(), set()
            for claim, _ in values.values():
                event = digest(claim["event"])
                events.add(event)
                keys.add(digest([event, self.projector.project(claim["public"])["key"]]))
            for table, indexes in ((cells, keys), (priors, events)):
                for index in indexes:
                    target = table.setdefault(index, _empty_cell())
                    target["exposure"] += 1
                    if disposition == "resolved":
                        target["count"] += 1
                        target["errors"] += int(state == "failure")
                    else:
                        target[disposition] += 1
        return dict(cells=cells, priors=priors, conflicted_operations=conflicts,
                    withdrawn_operations=sorted(withdrawn), recorded_operations=len(variants))

    def observe(self, receipt, expected_sha256):
        row, state = _receipt(receipt, expected_sha256)
        self.projector.project(row["public"])
        if any(entry.get("receipt_sha256") == expected_sha256 for entry in self._log):
            return "IDEMPOTENT"
        entry = dict(kind="observe", receipt=row, receipt_sha256=expected_sha256, event_state=state)
        self._log = _copy(self._log+[entry])
        derived = self._state()
        return ("RETRACTED" if row["operation_id"] in derived["withdrawn_operations"] else
                "CONFLICT_QUARANTINED" if row["operation_id"] in derived["conflicted_operations"] else "RECORDED_UNANCHORED")

    def retract(self, operation_id, reason, evidence_sha256):
        sha256(operation_id)
        sha256(evidence_sha256)
        if type(reason) is not str or not 1 <= len(reason) <= 256:
            raise ValueError("bounded explicit withdrawal reason required")
        if not any(entry.get("receipt", {}).get("operation_id") == operation_id for entry in self._log):
            raise ValueError("withdrawal must reference an existing operation")
        entry = dict(kind="retract", operation_id=operation_id, reason=reason, evidence_sha256=evidence_sha256)
        if entry not in self._log:
            self._log = _copy(self._log+[entry])

    def forecast(self, public, event):
        event = _event(event)
        if event["test_protocol"]["checker"]["public_specification_sha256"] != digest(public["specification"]):
            raise ValueError("query specification differs from declared checker")
        event_sha = digest(event)
        key = digest([event_sha, self.projector.project(public)["key"]])
        state = self._state()
        cell = state["cells"].get(key, _empty_cell())
        prior = state["priors"].get(event_sha, _empty_cell())
        selected = cell if cell["count"] else prior
        return dict(event_sha256=event_sha, key=key, known=bool(cell["count"]),
                    content_bound_suites=cell["count"], failure_suites=cell["errors"],
                    event_prior_suites=prior["count"], event_prior_failures=prior["errors"],
                    exposure_suites=cell["exposure"], unknown_suites=cell["unknown"],
                    conflicted_suites=cell["conflicted"], withdrawn_suites=cell["withdrawn"],
                    event_exposure_suites=prior["exposure"], event_unknown_suites=prior["unknown"],
                    event_conflicted_suites=prior["conflicted"], event_withdrawn_suites=prior["withdrawn"],
                    empirical_mixture=0 < cell["errors"] < cell["count"],
                    score=(selected["errors"]+1)/(selected["count"]+2),
                    calibrated_risk=False, qualified_risk=None, origin_authority="UNANCHORED",
                    native_authority=False, adoption_status="NO_ADOPTION")

    def counterfactual(self, public, event, hypothetical_outcome):
        if hypothetical_outcome not in ("pass", "failure"):
            raise ValueError("explicit hypothetical outcome required")
        result = self.forecast(public, event)
        result.update(counterfactual=True, additional_observed_credit=0,
                      hypothetical_score=(result["failure_suites"]+int(hypothetical_outcome == "failure")+1)/(result["content_bound_suites"]+3))
        return result

    def snapshot(self):
        return _copy(dict(schema="hepta.event-scoped-memory.v1", mode=self.projector.mode, source_identity=self._identity,
            legacy_namespace=dict(checkpoint_sha256=self._legacy, event_status="UNBOUND", copied_labels=0, calibration_reused=False),
            journal=self._log, derived=self._state(), qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION"))

    def save(self, path):
        if self._identity != dict(sources=source_manifest(), runtime=runtime_identity()):
            raise ValueError("source or runtime changed before checkpoint")
        with Path(path).open("x", encoding="utf-8") as stream:
            stream.write(canonical(self.snapshot())+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        return file_sha(path)

    @classmethod
    def restore(cls, saved):
        fields(saved, ("schema", "mode", "source_identity", "legacy_namespace", "journal", "derived",
                       "qualified_risk", "native_authority", "adoption_status"))
        if saved["schema"] != "hepta.event-scoped-memory.v1":
            raise ValueError("registered scoped memory codec required")
        memory = cls(saved["mode"], saved["legacy_namespace"]["checkpoint_sha256"])
        if memory._identity != saved["source_identity"] or type(saved["journal"]) is not list:
            raise ValueError("exact source/runtime and original journal required")
        for entry in saved["journal"]:
            if entry.get("kind") == "observe":
                fields(entry, ("kind", "receipt", "receipt_sha256", "event_state"))
                memory.observe(entry["receipt"], entry["receipt_sha256"])
            elif entry.get("kind") == "retract":
                fields(entry, ("kind", "operation_id", "reason", "evidence_sha256"))
                memory.retract(entry["operation_id"], entry["reason"], entry["evidence_sha256"])
            else:
                raise ValueError("registered journal operation required")
        if memory.snapshot() != saved:
            raise ValueError("checkpoint differs from original receipt and withdrawal replay")
        return memory

    @classmethod
    def load(cls, path, expected_sha256):
        sha256(expected_sha256)
        with Path(path).open("rb") as stream:
            data = stream.read(4_000_001)
        if len(data) > 4_000_000 or hashlib.sha256(data).hexdigest() != expected_sha256:
            raise ValueError("bounded complete checkpoint SHA required")
        saved = json.loads(data)
        if data != (canonical(saved)+"\n").encode():
            raise ValueError("canonical complete checkpoint bytes required")
        return cls.restore(saved)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("checkpoint", "expected-sha", "request"):
        parser.add_argument("--"+field, required=True)
    args = parser.parse_args()
    restored = EventScopedMemory.load(args.checkpoint, args.expected_sha)
    query = json.loads(Path(args.request).read_text())
    print(canonical(dict(pid=os.getpid(), checkpoint_sha256=args.expected_sha,
        restored_snapshot_sha256=digest(restored.snapshot()), forecast=restored.forecast(query["public"], query["event"]),
        model_forwards=0, actual_program_executions=0, native_authority=False, adoption_status="NO_ADOPTION")))
