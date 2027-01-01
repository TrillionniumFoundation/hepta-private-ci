"""Concrete journal fence: Session evidence, durable probe done, final seal done.

This is a local worker contract. It adds no model, helper, external promotion
authority or distributed generation lease. Failed publication consumes it.
"""
from pathlib import Path
import time

from .errors import canonical, digest, loads, need
from .pythia_field_contract import read_exact
from .pythia_held_contract import error_record


class HeldDeliveryFence:
    def __init__(self, provider):
        self.provider = provider
        self.active = self.prepared = None
        self.probes, self.failures = [], []
        self.poisoned = False

    def begin(self, request, request_hash, pending_path, done_path):
        need(self.active is None, "HELD_DELIVERY_BUSY", "Prior request lacks durable completion")
        op = request["op"]
        if op in ("probe", "seal"):
            need(not self.poisoned and not self.provider.poisoned and
                 not self.provider.held_router.accepted,
                 "HELD_DELIVERY_POISONED", "No compute/seal after publication failure or seal")
        self.active = {"request_id": request["id"], "request_sha256": request_hash,
                       "operation": op, "pending_path": str(pending_path),
                       "done_path": str(done_path)}
        self.prepared = None

    def require_probe(self):
        need(self.active is not None and self.active["operation"] == "probe" and
             not self.poisoned, "HELD_DISPATCH_REQUIRED",
             "Held probes require the real Dispatcher pending/done lifetime")

    def fail(self, stage, error):
        if self.provider.held_router.accepted:
            # Failed delivery of a committed outcome cannot undo it or authorize
            # new computation. Its original done is the only replayable answer.
            return {"after_committed_seal": True, "error": error_record(error, stage)}
        self.poisoned = self.provider.poisoned = True
        record = {"schema": "hepta.weight.held-delivery-failure.v1", "stage": stage,
                  "request": self.active, "error": error_record(error, stage),
                  "accepted_queries": 0, "generation_finalized": False,
                  "retry_allowed": False, "retention_complete": False}
        try:
            self.provider.held_router.abort("runtime_delivery_failed", error)
        except BaseException as secondary:
            record["abort_error"] = error_record(secondary, "delivery_abort")
        try:
            record["artifact"] = self.provider.store.put_json(record, "held-delivery-failure")
            record["retention_complete"] = True
        except BaseException as secondary:
            record["retention_error"] = error_record(secondary, "delivery_failure_record")
        if len(self.failures) < 16:
            self.failures.append(record)
        return record

    def prepare_done(self, response):
        need(self.active is not None, "HELD_DELIVERY_STATE", "Missing pending request")
        value = loads(canonical(response))
        op = self.active["operation"]
        if value["ok"] and op == "probe":
            result = value["result"]
            need(result.get("generation_acceptance", {}).get("provisional") is True and
                 result["generation_acceptance"].get("generation_finalized") is False,
                 "HELD_PROBE_PUBLICATION", "Probe cannot finalize a generation")
            for key in ("evidence", "outputs", "generation_receipt"):
                need(type(result.get(key)) is dict and
                     type(result[key].get("artifact_id")) is str,
                     "HELD_PROBE_PUBLICATION", "Missing full probe artifact", field=key)
            self.prepared = {"request": dict(self.active), "response_sha256": digest(value),
                "evidence": result["evidence"], "outputs": result["outputs"],
                "generation_receipt": result["generation_receipt"]}
        elif value["ok"] and op == "seal":
            result = value["result"]
            need(not self.poisoned and result.get("status") == "eligible_pending_request_done" and
                 self.provider.held_router.state == "seal_prepared" and
                 result.get("generation_finalized") is False,
                 "HELD_SEAL_PUBLICATION", "Seal is not eligible for commitment")
            # Prospective response: never returned before atomic_create(done)
            # confirms durability. Candidate artifacts remain provisional.
            result.update(generation_finalized=True, provisional=False,
                status="locally_committed_by_durable_done",
                accepted_queries=self.provider.held_router.attempted,
                acceptance_record={"kind": "Runtime Dispatcher durable done",
                    "path": self.active["done_path"],
                    "request_id": self.active["request_id"],
                    "external_runtime_generation_authority": False})
            self.prepared = {"request": dict(self.active), "response_sha256": digest(value)}
        else:
            self.prepared = {"request": dict(self.active), "response_sha256": digest(value)}
        return value

    def budget_for_done(self, response):
        value = self.provider.retained_budget()
        if response["ok"] and self.active["operation"] == "seal":
            value = {**value, "held_state": "sealed", "generation_finalized": True}
        return value

    def done_durable(self, response, identity):
        """In-memory bookkeeping only after journal fsync; lock lives until close."""
        need(self.active is not None and self.prepared is not None and
             self.prepared["response_sha256"] == digest(response),
             "HELD_DONE_BINDING", "Completion response changed after encoding")
        if response["ok"] and self.active["operation"] == "probe":
            self.probes.append({**self.prepared, "done": identity})
        elif response["ok"] and self.active["operation"] == "seal":
            self.provider.held_router.mark_done_committed(identity)
            self.provider.final_seal = response["result"]
        self.active = self.prepared = None

    def verify_probe_custody(self, counts):
        need(self.active is not None and self.active["operation"] == "seal" and
             not self.poisoned and not self.failures,
             "HELD_DELIVERY_NOT_SEALABLE", "Failed or missing request publication")
        n = len(self.probes)
        need(0 < n <= 152 and all(counts[k] == n for k in
             ("attempted", "admitted", "invoked", "returned", "validated")),
             "HELD_PROBE_PREFIX", "Every attempted model probe needs a durable completion")
        io, artifacts, roles, response_ids = {}, {}, {"field": 0, "parent_counterfactual": 0}, set()
        root = self.provider.store.root

        def reference(ref):
            need(type(ref) is dict and type(ref.get("artifact_id")) is str,
                 "HELD_EVIDENCE_REFERENCE", "Expected complete artifact reference")
            aid = ref["artifact_id"]
            if aid in artifacts:
                need(artifacts[aid] == ref, "HELD_EVIDENCE_REFERENCE", "Conflicting reference")
                return None
            need(len(artifacts) < 8192, "HELD_EVIDENCE_CAP", "Artifact closure exceeds bound")
            actual = self.provider.store.ref(aid)
            need(actual == ref and Path(actual["path"]).stat().st_size == actual["byte_length"],
                 "HELD_EVIDENCE_REFERENCE", "Retained artifact changed or is incomplete")
            io["artifact_ref_calls"] = io.get("artifact_ref_calls", 0) + 1
            io["payload_bytes_validated"] = io.get("payload_bytes_validated", 0) + actual["byte_length"]
            artifacts[aid] = actual
            if actual["path"].endswith(".json"):
                raw = read_exact(Path(actual["path"]),
                    {"bytes": actual["byte_length"], "sha256": actual["sha256"]}, io)
                return loads(raw)
            return None

        def walk(value, depth=0):
            need(depth <= 64, "HELD_EVIDENCE_CAP", "Artifact nesting exceeds bound")
            if isinstance(value, dict):
                if {"artifact_id", "path", "sha256", "byte_length", "kind", "metadata"} <= set(value):
                    nested = reference(value)
                    if nested is not None:
                        walk(nested, depth + 1)
                else:
                    for child in value.values():
                        walk(child, depth + 1)
            elif isinstance(value, list):
                for child in value:
                    walk(child, depth + 1)

        for row in self.probes:
            request = row["request"]
            need(request["request_id"] not in response_ids, "HELD_PROBE_PREFIX", "Repeated request")
            response_ids.add(request["request_id"])
            path = Path(request["done_path"])
            need(path.parent == root / "requests" and
                 path.name == digest(request["request_id"]) + ".done.json",
                 "HELD_DONE_PATH", "Completion escaped current worker ledger")
            done = loads(read_exact(path, row["done"], io))
            need(done["request_sha256"] == request["request_sha256"] and
                 digest(done["response"]) == row["response_sha256"] and
                 done["response"]["ok"] is True,
                 "HELD_DONE_BINDING", "Durable completion differs")
            evidence = reference(row["evidence"])
            if evidence is None:
                evidence = self.provider.store.load_json(row["evidence"]["artifact_id"])
                io["reused_json_loads"] = io.get("reused_json_loads", 0) + 1
            receipt = reference(row["generation_receipt"])
            if receipt is None:
                receipt = self.provider.store.load_json(row["generation_receipt"]["artifact_id"])
                io["reused_json_loads"] = io.get("reused_json_loads", 0) + 1
            need(evidence["outputs"] == row["outputs"] and
                 receipt.get("session_evidence") == row["evidence"] and
                 receipt.get("status") == "provisional_restored" and
                 receipt.get("provider_poisoned") is False and
                 receipt.get("computation", {}).get("all_76_restored") is True,
                 "HELD_EVIDENCE_CHAIN", "Session evidence or restoration is incomplete")
            role = evidence["computation"]["role"]
            need(role in roles, "HELD_EVIDENCE_ROLE", "Unexpected saved role")
            roles[role] += 1
            walk(evidence)
            walk(receipt)
        need(all(roles[r] == counts[r + "_reserved"] for r in roles) and
             roles["field"] == self.provider.held_router.attempted,
             "HELD_ROLE_COMPLETENESS", "Parent/field probes or native queries are missing")
        return {"schema": "hepta.weight.held-probe-custody.v1", "probes": n,
            "roles": roles, "done_records": list(self.probes),
            "artifact_count": len(artifacts), "verification_io": io,
            "io_scope": "ArtifactStore ref reads full bytes; payload_bytes_validated is not an OS syscall counter",
            "model_or_native_reexecution": False,
            "validated_before_commit_ns": str(time.monotonic_ns())}
