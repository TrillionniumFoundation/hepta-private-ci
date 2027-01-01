# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Native policy hooks over the ORIGINAL PagedF32Owner and SQLite tables.
SOURCE ONLY; no AST, compiler, native or test execution has occurred.
Real evidence issuers are explicit Runtime dependencies, absent by default.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol
import owner_metadata_v2
from owner_metadata_v2 import OwnerRejected, wire
from paged_owner import PagedF32Owner

U64 = (1 << 64) - 1
SQL_GENERATION_MAX = (1 << 63) - 1
FACT_ROLES = ("provenance", "numerics", "frozen_evaluation", "retention", "net_cost")
RECOVERY_ROLES = ("closed_original_execution_scope", "complete_invocation_set_terminated",
                  "complete_active_parent")
CONTROL_SOURCES = {
    "wsp_transition": "a65cd780a52246a683323fa1a00dfdf357c760c85e107ae220c19cf21efe9a1e",
    "wsp_acceptance": "c5b5f1d85661bfd3d2cea8c59db3a280127286fa6323fdc7dc2415baac5da5d8",
}

def frozen(value):
    return json.loads(wire(value))

def require(condition, code, message):
    if not condition:
        raise OwnerRejected(code, message)

def unsigned(value, maximum=U64):
    require(type(value) is int and 0 <= value <= maximum,
            "E_WSP_COUNTER", "exact bounded unsigned integer required")
    return value

@dataclass(frozen=True)
class NativeAnswer:
    value: int
    receipt: dict

class NativeControl(Protocol):
    @property
    def identity(self) -> dict: ...
    def transition(self, arguments: tuple[int, ...]) -> NativeAnswer: ...
    def acceptance(self, arguments: tuple[int, ...]) -> NativeAnswer: ...

class LeasedNativeControl:
    """Adapter to existing backend.invoke; root supplies ACTUAL qualified leases.
    Receipt refs bind custody; this adapter does not invent a proof consumer.
    Real qualification/lease admission remains the existing Runtime authority.
    Construction makes no service calls, so completed replies remain replayable.
    """
    def __init__(self, backend, *, transition_lease, acceptance_lease, admission_receipts):
        require(type(admission_receipts) is dict
                and set(admission_receipts) == {"wsp_transition", "wsp_acceptance"},
                "E_WSP_NATIVE_ADMISSION_MISSING", "root must bind both real qualification receipts")
        self.backend = backend
        self._leases = frozen({"wsp_transition": transition_lease,
                               "wsp_acceptance": acceptance_lease})
        self._admission = frozen(admission_receipts)
        for lease in self._leases.values():
            require(type(lease) is dict and "artifact" in lease and "generation" in lease,
                    "E_WSP_NATIVE_LEASE", "complete actual retained lease required")
        self._identity = wire({"schema": "hepta.wsp.native-control-binding.v1",
            "sources": CONTROL_SOURCES, "leases": self._leases,
            "root_qualification_receipts": self._admission,
            "proof_semantics_rechecked_by_this_adapter": False})

    @property
    def identity(self):
        return json.loads(self._identity)

    def _call(self, function, arguments):
        require(type(arguments) is tuple and len(arguments) == 6,
                "E_WSP_NATIVE_ARGUMENTS", "exact six-word native call required")
        for value in arguments:
            unsigned(value)
        ref = self._admission[function]
        data = self.backend.read(ref)
        require(type(data) is bytes and sha256(data).hexdigest() == ref["sha256"],
                "E_WSP_NATIVE_ADMISSION", "retained qualification artifact changed")
        lease = frozen(self._leases[function])
        result = self.backend.invoke(lease, function, list(arguments))
        if (type(result) is not dict or result.get("termination_confirmed") is not True
                or result.get("status") != "returned"
                or wire(result.get("artifact")) != wire(lease["artifact"])
                or wire(result.get("generation")) != wire(lease["generation"])):
            raise RuntimeError("NATIVE_CONTROL_UNKNOWN_OR_CHANGED_RETAINED_IDENTITY")
        values = result.get("values")
        if (type(values) is not list or len(values) != 1 or type(values[0]) is not int
                or not 0 <= values[0] <= (7 if function == "wsp_transition" else 1)):
            raise RuntimeError("NATIVE_CONTROL_NONCANONICAL_RETURN")
        return NativeAnswer(values[0], frozen({"function": function,
            "arguments": list(arguments), "binding": self.identity, "invocation": result}))

    def transition(self, arguments):
        return self._call("wsp_transition", arguments)

    def acceptance(self, arguments):
        return self._call("wsp_acceptance", arguments)

@dataclass(frozen=True)
class VerifiedQuality:
    """Only trusted issuer constructs this after COMPLETE semantic validation.
    numbers=(new,b_new,old,b_old,positive_margin); no caller accepted/mask field.
    facts bind the five complete original artifact roles; numerical_contract is
    (id,digest,parent_effective_anchor_digest), or None for a flat representation.
    """
    binding: bytes
    numbers: tuple[int, int, int, int, int]
    facts: tuple[tuple[str, dict], ...]
    numeric_contract: tuple[str, str, str] | None

@dataclass(frozen=True)
class VerifiedRejection:
    """Trusted COMPLETE evaluation proved a frozen condition failed."""
    binding: bytes
    reason: str
    facts: tuple[tuple[str, dict], ...]

@dataclass(frozen=True)
class VerifiedQuiescentParent:
    """Original controller cannot continue; call set CLOSED, ALL calls terminated;
    complete active parent verified. One terminated invocation is insufficient.
    """
    binding: bytes
    facts: tuple[tuple[str, dict], ...]

class QualityIssuer(Protocol):
    @property
    def identity(self) -> dict: ...
    def verify(self, raw: bytes, reference: dict, binding: dict
               ) -> VerifiedQuality | VerifiedRejection: ...

class RecoveryIssuer(Protocol):
    @property
    def identity(self) -> dict: ...
    def verify(self, raw: bytes, reference: dict, binding: dict
               ) -> VerifiedQuiescentParent: ...

def unavailable_legacy_validator(_raw):
    raise OwnerRejected("E_WSP_NATIVE_EVIDENCE_REQUIRED",
                        "legacy caller accepted flags are not an evidence issuer")

class NativeControlledPagedF32Owner(PagedF32Owner):
    """Same original database/lease/head owner; no imitation state database.
    stage() remains inherited; bound private proposal admitted in _finish hook.
    Completed reply keeps intent3/5; observe_control gives post-COMMIT4/6
    separately and NEVER changes original replay bytes.
    """
    def __init__(self, database, backend, *, native_control: NativeControl | None = None,
                 quality_issuer: QualityIssuer | None = None,
                 recovery_issuer: RecoveryIssuer | None = None):
        require(getattr(owner_metadata_v2, "WSP_FINISH_GUARD_HOOK", None) == 1,
                "E_WSP_OWNER_HOOK_MISSING", "apply the exact original-owner finish guard patch")
        self.control = native_control
        self._control_identity = None if native_control is None else wire(native_control.identity)
        self.issuer = quality_issuer
        self.recovery_issuer = recovery_issuer
        self._issuer_identity = None if quality_issuer is None else wire(quality_issuer.identity)
        self._recovery_identity = None if recovery_issuer is None else wire(recovery_issuer.identity)
        super().__init__(database, backend, quality_validator=unavailable_legacy_validator)

    def _control_binding(self):
        require(self.control is not None, "E_WSP_NATIVE_CONTROL_MISSING",
                "root-frozen qualified native callbacks are unavailable")
        require(wire(self.control.identity) == self._control_identity,
                "E_WSP_NATIVE_BINDING", "constructor-frozen native binding changed")
        return json.loads(self._control_identity)

    def _step(self, phase, event, epoch, evidence, outcome, expected):
        self._control_binding()
        observed_epoch = unsigned(self.inspect()["epoch"])
        answer = self.control.transition((phase, event, unsigned(epoch),
                                          observed_epoch, evidence, outcome))
        self._control_binding()
        if type(answer) is not NativeAnswer or type(answer.value) is not int or answer.value != expected:
            raise RuntimeError("NATIVE_TRANSITION_DID_NOT_MATCH_FROZEN_CONTRACT")
        return frozen(answer.receipt)

    def _counts(self, head, *, advance_epoch=False, advance_generation=False):
        generation = unsigned(head["generation"], SQL_GENERATION_MAX)
        epoch = unsigned(head["epoch"])
        require(not advance_epoch or epoch < U64, "E_WSP_EPOCH_EXHAUSTED", "epoch cannot wrap")
        require(not advance_generation or generation < SQL_GENERATION_MAX,
                "E_WSP_GENERATION_EXHAUSTED", "SQLite INTEGER generation cannot overflow")
        return generation + int(advance_generation), epoch + int(advance_epoch)

    def _begin(self, key, request, expected, state):
        if request.get("action") == "f32-paged-stage-v1":
            # A repeated original request retains its ORIGINAL control binding.
            # Complete replay works even when no native service is now available.
            old = self.db.execute("SELECT request FROM operations WHERE request_key=?", (key,)).fetchone()
            if old is None:
                binding = self._control_binding()
            else:
                binding = json.loads(old["request"]).get("native_control_binding")
            request = {**request, "native_control_binding": binding}
        self._counts(expected)
        return super()._begin(key, request, expected, state)

    def _guard_finish_locked(self, key, original, result, updated):
        if result.get("status") != "original_unknown_quiescent_parent_recovered":
            return None
        # Called by the original _finish INSIDE its BEGIN IMMEDIATE transaction.
        row = self.db.execute("SELECT * FROM operations WHERE request_key=?", (key,)).fetchone()
        require(row is not None, "E_WSP_RECOVERY_CHANGED", "original operation disappeared")
        guard = result["recovery_guard"]
        require(row["request_sha256"] == guard["request_sha256"]
                and row["request"] == guard["request"],
                "E_WSP_RECOVERY_CHANGED", "original request identity changed during observation")
        if row["phase"] == "complete":
            return json.loads(row["reply"])
        require(row["phase"] == guard["phase"] and row["phase"] in ("intent", "unknown"),
                "E_WSP_RECOVERY_CHANGED", "original operation changed during trusted observation")
        return None  # Original _finish now repeats full reserved-head CAS.

    def _finish(self, key, original, result, updated=None):
        self._counts(original)
        if updated is not None:
            self._counts(updated)
        if result.get("status") == "staged":
            require(updated is not None and wire(updated["artifact"]) == wire(original["artifact"]),
                    "E_WSP_STAGE", "private staging must retain active parent")
            self.read(result["candidate_artifact"])
            parent = self.read(original["artifact"])
            require(len(parent) == original["byte_length"], "E_WSP_PARENT_EXTENT",
                    "whole parent changed before proposal admission")
            receipt = self._step(0, 1, original["epoch"], 1, 1, 1)
            control = {"binding": self._control_binding(), "stage_key": key,
                       "native_intent_phase": 1, "receipts": [receipt]}
            updated = {**updated, "native_control": control}
            result = {**result, "native_control": control,
                      "native_proposal_scope": "admission_of_already_bound_private_candidate"}
        return super()._finish(key, original, result, updated)

    def _stage(self, expected, *, check_current=True):
        row = self.db.execute("SELECT * FROM operations WHERE request_key=?",
                              (expected.get("pending_stage"),)).fetchone()
        require(row is not None and row["phase"] == "complete" and row["reply"] is not None,
                "E_WSP_STAGE", "original complete stage provenance required")
        stage = json.loads(row["reply"])
        control = stage.get("native_control")
        require(stage.get("status") == "staged" and wire(stage["head"]) == wire(expected)
                and wire(stage["candidate_artifact"]) == wire(expected.get("candidate_artifact"))
                and wire(stage["parent"]["artifact"]) == wire(expected["artifact"]),
                "E_WSP_STAGE_BINDING", "full head does not bind original private stage")
        require(type(control) is dict and wire(control.get("binding")) == wire(self._control_binding())
                and control.get("native_intent_phase") == 1
                and type(control.get("receipts")) is list and len(control["receipts"]) == 1,
                "E_WSP_NATIVE_BINDING", "legacy/unbound stage lacks this original native proposal")
        if check_current:
            require(wire(self.inspect()) == wire(expected), "E_WSP_STALE",
                    "full typed head changed before evidence validation")
            require(expected["reservation"] is None and expected["state"] == "quality_pending",
                    "E_WSP_BUSY", "original owner is reserved or not quality_pending")
        return stage, row["request_sha256"]

    def evidence_binding(self, key, expected, decision_artifact):
        """Only describes binding; it issues NO truth or authorization."""
        expected, decision_artifact = frozen([expected, decision_artifact])
        stage, stage_request = self._stage(expected)
        return {"schema": "hepta.wsp.bound-quality-context.v1", "request_key": key,
            "expected_head": expected, "stage_key": expected["pending_stage"],
            "stage_request_sha256": stage_request, "parent": stage["parent"]["artifact"],
            "candidate": stage["candidate_artifact"], "parameter_code_lease": stage["code_lease"],
            "parameter_mode": stage["mode"], "write_set_sha256": sha256(wire(stage["edits"])).hexdigest(),
            "tensor_binding": expected["tensor_binding"], "control_binding": self._control_binding(),
            "decision_artifact": decision_artifact}

    def _facts(self, facts, roles):
        require(type(facts) is tuple and all(type(x) is tuple and len(x) == 2 for x in facts)
                and tuple(x[0] for x in facts) == roles,
                "E_WSP_EVIDENCE_FACTS", "complete ordered typed evidence artifacts required")
        refs = []
        for role, ref in facts:
            detached = frozen(ref)
            raw = self.read(detached)
            refs.append({"role": role, "artifact": detached,
                         "bytes": len(raw), "sha256": sha256(raw).hexdigest()})
        return refs

    def _verified_quality(self, reference, binding):
        require(self.issuer is not None, "E_WSP_QUALITY_ISSUER_MISSING",
                "no genuine complete quality evidence issuer is installed")
        require(wire(self.issuer.identity) == self._issuer_identity,
                "E_WSP_ISSUER_CHANGED", "trusted issuer identity changed")
        value = self.issuer.verify(self.read(reference), frozen(reference), frozen(binding))
        require(type(value) in (VerifiedQuality, VerifiedRejection)
                and type(value.binding) is bytes and value.binding == wire(binding),
                "E_WSP_EVIDENCE_BINDING", "trusted result does not bind entire original transaction")
        require(wire(self.issuer.identity) == self._issuer_identity,
                "E_WSP_ISSUER_CHANGED", "issuer changed during verification")
        if type(value) is VerifiedRejection:
            require(type(value.reason) is str and 1 <= len(value.reason) <= 1024,
                    "E_WSP_EVIDENCE_REJECTION", "completed rejection reason required")
            return value, self._facts(value.facts, ("completed_rejection",))
        require(type(value.numbers) is tuple and len(value.numbers) == 5,
                "E_WSP_EVIDENCE_NUMBERS", "five exact metric words required")
        for number in value.numbers:
            unsigned(number)
        require(value.numbers[4] > 0, "E_WSP_POSITIVE_MARGIN", "positive frozen margin required")
        facts = self._facts(value.facts, FACT_ROLES)
        tensor = binding["tensor_binding"]
        if tensor["inference_representation"] == "nested_factor":
            required = (tensor.get("numeric_contract_id"), tensor.get("numeric_contract_sha256"),
                        tensor.get("parent_effective_anchor_sha256"))
            require(all(type(x) is str and x for x in required)
                    and type(value.numeric_contract) is tuple and value.numeric_contract == required,
                    "E_WSP_NUMERIC_CONTRACT", "real parent-bound nested numerical proof missing")
        return value, facts

    def decide(self, key, expected, decision_artifact):
        expected, decision_artifact = frozen([expected, decision_artifact])
        # Exact original replay is independent of current issuer/native availability.
        old_binding = expected.get("native_control", {}).get("binding")
        request = {"action": "f32-paged-native-decide-v1", "expected": expected,
                   "decision_artifact": decision_artifact, "native_control_binding": old_binding}
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        stage, _ = self._stage(expected)
        binding = self.evidence_binding(key, expected, decision_artifact)
        verified, fact_records = self._verified_quality(decision_artifact, binding)
        generation, epoch = self._counts(expected, advance_epoch=True)
        replay = self._begin(key, request, expected, "quality_pending")
        if replay is not None:
            return replay
        try:
            receipts = []
            if type(verified) is VerifiedQuality:
                self._control_binding()
                gate = self.control.acceptance((*verified.numbers, 31))
                self._control_binding()
                if type(gate) is not NativeAnswer or type(gate.value) is not int or gate.value not in (0, 1):
                    raise RuntimeError("NATIVE_ACCEPTANCE_NONCANONICAL_RETURN")
                receipts.append(frozen(gate.receipt))
                accepted = gate.value == 1
                reason = "strict_native_advantage" if accepted else "strict_native_advantage_not_established"
            else:
                accepted, reason = False, verified.reason
            parent = stage["parent"]
            if accepted:
                generation, epoch = self._counts(expected, advance_epoch=True, advance_generation=True)
                receipts.append(self._step(1, 2, expected["epoch"], 2, 1, 2))
                receipts.append(self._step(2, 3, expected["epoch"], 2, 1, 3))
                self.read(stage["candidate_artifact"])
                head = {**expected, "generation": generation, "artifact": stage["candidate_artifact"]}
                status, intent, pages, restored_artifact = "quality_accepted", 3, [], None
            else:
                receipts.append(self._step(1, 2, expected["epoch"], 0, 2, 5))
                candidate = self.read(stage["candidate_artifact"])
                inverse = [[index, new, old] for index, old, new in stage["edits"]]
                restored, pages = self._apply(stage["mode"], stage["code_lease"], candidate, inverse)
                if restored != self.read(parent["artifact"]):
                    raise RuntimeError("NATIVE_INVERSE_DID_NOT_RESTORE_COMPLETE_PARENT")
                restored_artifact = self.backend.put(restored, "wsp-native-complete-restoration", {
                    "original_decision_key": key, "stage_key": expected["pending_stage"],
                    "parent": parent["artifact"], "code_lease": stage["code_lease"]})
                require(self.read(restored_artifact) == self.read(parent["artifact"]),
                        "E_WSP_RESTORATION", "complete restored artifact changed")
                head = dict(expected)
                status, intent = "quality_rejected_rolled_back", 5
            control = {"binding": self._control_binding(), "stage_key": expected["pending_stage"],
                       "native_intent_phase": intent, "receipts": receipts}
            head.update(epoch=epoch, state="ready", reservation=None, pending_stage=None,
                        candidate_artifact=None, native_control=control)
            return self._finish(key, expected, {
                "status": status, "decision_artifact": decision_artifact,
                "trusted_issuer": json.loads(self._issuer_identity), "fact_artifacts": fact_records,
                "reason": reason, "parent": parent["artifact"],
                "candidate_artifact": stage["candidate_artifact"], "pages": pages,
                "restored_artifact": restored_artifact, "complete_parent_restored": not accepted,
                "native_control": control, "terminal_native_ack": "observe_control_after_real_COMMIT",
                "production_applied": False, "model_quality_admitted": False,
                "inference_equivalence_attested": False,
            }, head)
        except BaseException:
            self._unknown(key)
            raise

    def observe_control(self, key):
        """Read-only original-DB observation; never changes completed reply/head."""
        self.db.execute("BEGIN")
        try:
            row = self.db.execute("SELECT * FROM operations WHERE request_key=?", (key,)).fetchone()
            require(row is not None and row["phase"] == "complete" and row["reply"] is not None,
                    "E_WSP_UNKNOWN", "original operation has no durable completed reply")
            reply = json.loads(row["reply"])
            observed = self.inspect()
            require(wire(observed) == wire(reply["head"]), "E_WSP_OBSERVATION_STALE",
                    "current complete head no longer matches this operation")
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise
        control = reply.get("native_control")
        require(type(control) is dict
                and wire(control["binding"]) == wire(self._control_binding()),
                "E_WSP_NATIVE_BINDING", "original control binding unavailable")
        phase = control["native_intent_phase"]
        if phase == 3:
            require(reply["status"] == "quality_accepted"
                    and wire(observed["artifact"]) == wire(reply["candidate_artifact"]),
                    "E_WSP_PUBLICATION", "complete reply does not prove this publication")
            self.read(reply["candidate_artifact"])
            event, evidence, terminal = 4, 3, 4
        elif phase in (5, 7):
            require(reply["complete_parent_restored"] is True
                    and wire(observed["artifact"]) == wire(reply["parent"]),
                    "E_WSP_RESTORATION", "complete reply does not bind active parent")
            parent = self.read(reply["parent"])
            if phase == 5:
                require(self.read(reply["restored_artifact"]) == parent,
                        "E_WSP_RESTORATION", "complete inverse differs from parent")
            event, evidence, terminal = (6, 4, 6) if phase == 5 else (8, 4, 6)
        else:
            raise OwnerRejected("E_WSP_NO_TERMINAL_ACK", "not a completed decision/recovery")
        receipt = self._step(phase, event, observed["epoch"], evidence, 1, terminal)
        return {"schema": "hepta.wsp.native-postcommit-observation.v1",
            "original_key": key, "request_sha256": row["request_sha256"],
            "original_reply_sha256": sha256(wire(reply)).hexdigest(),
            "observed_head": observed, "native_terminal_phase": terminal,
            "native_receipt": receipt, "reply_or_head_modified": False,
            "observation_scope": "original durable snapshot; no new effect authorization"}

    def recovery_binding(self, key):
        row = self.db.execute("SELECT * FROM operations WHERE request_key=?", (key,)).fetchone()
        require(row is not None and row["phase"] in ("intent", "unknown"),
                "E_WSP_RECOVERY_STATE", "original unresolved operation required")
        request = json.loads(row["request"])
        require(request.get("action") in ("f32-paged-stage-v1", "f32-paged-native-decide-v1"),
                "E_WSP_RECOVERY_ACTION", "unsupported historical operation")
        expected = request["expected"]
        observed = self.inspect()
        require(wire(observed) == wire({**expected, "reservation": key}),
                "E_WSP_RECOVERY_HEAD", "original operation lost its complete reserved parent")
        require(wire(request["native_control_binding"]) == wire(self._control_binding()),
                "E_WSP_NATIVE_BINDING", "original control identity required")
        return {"schema": "hepta.wsp.original-quiescent-recovery-context.v1",
            "request_key": key, "request_sha256": row["request_sha256"],
            "original_request": request, "original_request_text": row["request"],
            "original_phase": row["phase"], "reserved_head": observed,
            "active_parent": expected["artifact"], "control_binding": self._control_binding(),
            "required_observation": "original controller terminal, closed call set, all calls terminated"}

    def recover_original(self, key, observation_artifact):
        row = self.db.execute("SELECT * FROM operations WHERE request_key=?", (key,)).fetchone()
        require(row is not None, "E_WSP_RECOVERY_STATE", "unknown original operation")
        if row["phase"] == "complete":
            return json.loads(row["reply"])
        require(self.recovery_issuer is not None, "E_WSP_RECOVERY_OBSERVER_MISSING",
                "closed original execution scope and ALL invocations must be observed")
        binding = self.recovery_binding(key)
        require(wire(self.recovery_issuer.identity) == self._recovery_identity,
                "E_WSP_RECOVERY_ISSUER", "frozen recovery issuer changed")
        proof = self.recovery_issuer.verify(self.read(observation_artifact),
                                            frozen(observation_artifact), frozen(binding))
        require(type(proof) is VerifiedQuiescentParent and type(proof.binding) is bytes
                and proof.binding == wire(binding), "E_WSP_RECOVERY_BINDING",
                "verified closed original execution and whole parent binding required")
        facts = self._facts(proof.facts, RECOVERY_ROLES)
        require(wire(self.recovery_issuer.identity) == self._recovery_identity,
                "E_WSP_RECOVERY_ISSUER", "recovery issuer changed during observation")
        expected = binding["original_request"]["expected"]
        parent = self.read(expected["artifact"])
        require(len(parent) == expected["byte_length"], "E_WSP_PARENT_EXTENT",
                "whole active parent extent changed")
        generation, epoch = self._counts(expected, advance_epoch=True)
        control = {"binding": self._control_binding(), "stage_key": expected.get("pending_stage"),
                   "native_intent_phase": 7, "receipts": [],
                   "phase_origin": "original unresolved durable row; no native return invented"}
        head = {**expected, "generation": generation, "epoch": epoch, "state": "ready",
                "reservation": None, "pending_stage": None, "candidate_artifact": None,
                "native_control": control}
        try:
            return self._finish(key, expected, {
                "status": "original_unknown_quiescent_parent_recovered",
                "parent": expected["artifact"], "complete_parent_restored": True,
                "observation_artifact": frozen(observation_artifact),
                "recovery_issuer": json.loads(self._recovery_identity),
                "fact_artifacts": facts, "native_control": control,
                "recovery_guard": {"phase": binding["original_phase"],
                    "request_sha256": binding["request_sha256"],
                    "request": binding["original_request_text"]},
                "native_inverse_replayed": False,
                "restoration_basis": "observed original active parent after execution scope closed",
                "terminal_native_ack": "observe_control_after_real_COMMIT",
                "production_applied": False, "model_quality_admitted": False,
            }, head)
        except BaseException:
            self._unknown(key)
            raise
