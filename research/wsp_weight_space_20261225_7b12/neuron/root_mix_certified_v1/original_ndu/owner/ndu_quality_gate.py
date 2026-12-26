# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Evidence-bound finite-study NDU decisions through an admitted HIA lease.

This checker is constructed by the trusted owner with already verified, frozen
research evidence. An Agent supplies an exact request, never a quality boolean.
The native selector checks numerical intervals; neither it nor this integration
proves population coverage or assigns an unknown production compute price.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ndu_budget"))
from budget_contract import canonical, digest, pack, reference, decode, OUT_HEADER, OUT_ROW
from generate_ndu_hia import TARGET as NDU_TARGET
from wsp_parameter_owner import OwnerRejected, wire
from word_patch import finite

Q_DOMAIN = tuple(range(144)) + (192, 193, 194)
SCOPE = "finite-development177-evidence"


def checked_edits(parent, candidate):
    """The actual Actor readout layout: Q rows 0..2; Belief row 3 is frozen."""
    if type(parent) is not bytes or type(candidate) is not bytes or len(parent) != 1568 or len(candidate) != 1568:
        raise OwnerRejected("E_WSP_DOMAIN", "complete 196-word Actor readouts required")
    before, after = struct.unpack("<196Q", parent), struct.unpack("<196Q", candidate)
    if not all(finite(word) for word in before + after):
        raise OwnerRejected("E_WSP_DOMAIN", "finite binary64 Actor parameters required")
    edits = [[i, old, new] for i, (old, new) in enumerate(zip(before, after)) if old != new]
    if not 1 <= len(edits) <= 147 or any(i not in Q_DOMAIN for i, _, _ in edits):
        raise OwnerRejected("E_WSP_DOMAIN", "candidate escapes the frozen 147-word Q domain")
    return edits


class NduQualityGate:
    """A trusted finite-study callback for the existing durable SnapshotOwner.

    owner_binding binds the owner namespace, policy, retained scientific bundle,
    and both code leases. current_head must read that owner, not a caller object.
    Completed operation replay is handled by SnapshotOwner before this callback.
    """

    def __init__(self, *, backend, selection_lease, owner_binding, policy, evidence,
                 current_head, observation_sink=None):
        self.backend = backend
        self.selection_lease, self.binding, self.policy, self.evidence = json.loads(
            wire([selection_lease, owner_binding, policy, evidence]))
        self.current_head = current_head
        self.observation_sink = observation_sink
        self.calls = 0
        self.native_calls = 0
        self.reports = []
        if self.policy.get("scope") != SCOPE or self.evidence.get("scope") != SCOPE:
            raise OwnerRejected("E_WSP_NDU_SCOPE", "this gate admits only the explicit finite development study")
        if self.policy.get("production_adoption") is not False or self.evidence.get("production_adoption") is not False:
            raise OwnerRejected("E_WSP_NDU_SCOPE", "production adoption is outside the frozen study")
        if (self.binding.get("policy_sha256") != digest(self.policy)
                or self.binding.get("evidence_sha256") != digest(self.evidence)
                or wire(self.binding.get("selection_lease")) != wire(self.selection_lease)
                or self.binding.get("mutable_domain") != list(Q_DOMAIN)
                or self.binding.get("parameter_words") != 196):
            raise OwnerRejected("E_WSP_NDU_BINDING", "trusted owner binding does not match frozen inputs")
        identity = self.binding.get("parameter_owner")
        if (type(identity) is not dict or set(identity) != {"schema", "id", "namespace"}
                or identity.get("schema") != "hepta.wsp.parameter-owner-identity.v1"
                or type(identity.get("id")) is not str or len(identity["id"]) != 32
                or any(c not in "0123456789abcdef" for c in identity["id"])
                or identity.get("namespace") != self.binding.get("namespace")):
            raise OwnerRejected("E_WSP_NDU_OWNER", "database-bound persistent parameter owner identity required")
        if self.policy.get("law_names") != ["learned", "independent"]:
            raise OwnerRejected("E_WSP_NDU_LAWS", "both frozen evaluation laws are required")
        if (self.evidence.get("risk_definition") != "pooled loss-CVaR95 of the uniform 177-world mixture"
                or self.evidence.get("numeric_scope") != "exact finite-study rational statistics; no population confidence interval"
                or self.evidence.get("full_Actor_development_qualified") is not True):
            raise OwnerRejected("E_WSP_NDU_EVIDENCE", "finite-study interpretation is incomplete")
        if self.policy.get("compute_price") != {"kind":"research_hypothesis", "edit_cost":"0", "production_price_known":False}:
            raise OwnerRejected("E_WSP_NDU_PRICE", "the explicit research price is required")
        # Complete finite study + registered research price + verified binding.
        # Generalization coverage is deliberately absent.
        self.flags = 7

    @property
    def owner_sha256(self):
        return digest(self.binding)

    def request(self, stage_head, *, parent_sha256, candidate_sha256):
        return {"schema":"hepta.wsp.ndu-owner-request.v1", "owner_sha256":self.owner_sha256,
                "policy_sha256":digest(self.policy), "evidence_sha256":digest(self.evidence),
                "selection_lease_sha256":digest(self.selection_lease),
                "expected_stage":json.loads(wire(stage_head)),
                "parent_sha256":parent_sha256, "candidate_sha256":candidate_sha256}

    def _native(self, raw):
        extent = OUT_HEADER + OUT_ROW
        reply = self.backend.invoke(self.selection_lease, NDU_TARGET,
                                    [{"bytes_hex":raw.hex()}, {"byte_length":extent, "fill_byte":165}])
        self.native_calls += 1
        if (reply.get("termination_confirmed") is not True or reply.get("status") != "returned"
                or reply.get("values") != [0] or reply.get("artifact") != self.selection_lease["artifact"]
                or reply.get("generation") != self.selection_lease["generation"]):
            raise OwnerRejected("E_WSP_NDU_NATIVE", "selection has no complete matching native lease observation")
        buffers = reply.get("buffers", [])
        if (len(buffers) != 2 or [b.get("argument") for b in buffers] != [0, 1]
                or [b.get("kind") for b in buffers] != ["readbuf", "mutbuf"]):
            raise OwnerRejected("E_WSP_NDU_NATIVE", "selection omitted the exact owned buffers")
        observed = []
        for buffer in buffers:
            body = self.backend.read(buffer["artifact"])
            if sha256(body).hexdigest() != buffer["artifact"]["sha256"]:
                raise OwnerRejected("E_WSP_NDU_NATIVE", "retained selection buffer changed")
            observed.append(body)
        expected_code, expected = reference(raw, extent)
        if expected_code != 0 or observed != [raw, expected]:
            raise OwnerRejected("E_WSP_NDU_NATIVE", "native selection differs from the exact admitted interval contract")
        return decode(observed[1]), reply

    def __call__(self, raw):
        self.calls += 1
        request = json.loads(raw)
        if type(request) is not dict:
            raise OwnerRejected("E_WSP_NDU_BINDING", "typed decision request required")
        parent_sha, candidate_sha = request.get("parent_sha256"), request.get("candidate_sha256")
        head = self.current_head()
        expected = self.request(head, parent_sha256=parent_sha, candidate_sha256=candidate_sha)
        if wire(head.get("owner_identity")) != wire(self.binding["parameter_owner"]):
            raise OwnerRejected("E_WSP_NDU_OWNER", "current parameter database is not the frozen owner")
        if (wire(request) != wire(expected) or head.get("state") != "quality_pending"
                or head["artifact"]["sha256"] != candidate_sha or head.get("reservation") is not None):
            raise OwnerRejected("E_WSP_NDU_BINDING", "decision does not bind the current owner stage and frozen contract")
        models = self.evidence["models"]
        if parent_sha not in models or candidate_sha not in models or parent_sha == candidate_sha:
            raise OwnerRejected("E_WSP_NDU_MODEL", "both distinct parameter objects must be in the verified study")
        # Reading the current retained object closes a metadata-only association.
        current = self.backend.read(head["artifact"])
        if sha256(current).hexdigest() != candidate_sha or len(current) != 1568:
            raise OwnerRejected("E_WSP_NDU_MODEL", "current owner bytes differ from the scientific candidate")
        law_reports = {}
        for law in self.policy["law_names"]:
            baseline = models[parent_sha]["laws"][law]
            candidate = {**models[candidate_sha]["laws"][law], "sha256":candidate_sha,
                         "edit_cost":["0", "0"], "flags":self.flags}
            law_identity = {"scope":SCOPE, "name":law, "dataset":self.evidence["dataset"],
                            "risk_definition":self.evidence["risk_definition"]}
            packed = pack(self.policy["numeric_policy"], baseline, [candidate],
                          policy_sha256=digest(self.policy), evidence_sha256=digest(self.evidence),
                          parent_sha256=parent_sha, law_sha256=digest(law_identity))
            decoded, invocation = self._native(packed)
            if self.observation_sink is not None:
                self.observation_sink(law, packed, decoded, invocation)
            law_reports[law] = {"selection":decoded, "law_sha256":digest(law_identity),
                                "native_code_sha256":invocation["artifact"]["sha256"]}
        accepted = all(r["selection"]["selected_index"] == 1 for r in law_reports.values())
        report = {"schema":"hepta.wsp.ndu-owner-decision.v1", "accepted":accepted,
                  "evaluation_complete":True, "scope":SCOPE,
                  "parent_sha256":parent_sha, "candidate_sha256":candidate_sha,
                  "owner_sha256":self.owner_sha256, "policy_sha256":digest(self.policy),
                  "evidence_sha256":digest(self.evidence), "laws":law_reports,
                  "research_price_only":True, "production_price_known":False,
                  "population_coverage_verified":False, "production_applied":False,
                  "global_optimality_claim":False}
        self.reports.append(report)
        return report
