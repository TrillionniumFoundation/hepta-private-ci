# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Lower exact target words to existing Scorer3AOwner.stage arguments.

Definitions only. No files, SQL, SDK, model, lease, native or stage calls.
Requires an independently admitted ORIGINAL FixedPlan supplied by that owner.
The real owner's full typed-head CAS and AlwaysRestoreIssuer remain authoritative.
This module is deliberately not named word_patch.py.
"""
from __future__ import annotations
import hashlib
import json
import struct
from pocket_scorer3_bytes import FixedPlan

CHILD_SHA = "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
SELECTED = {
    "DIRECT_RIDGE": "02c7c02a25a8326ebc491ac0e3d96f202359c561bee89feec25ad152e4132d86",
    "BP_FIXED_BRIER": "9b2b4be00825c0767f614de6eb310839bd8605f10d63eeb6309b119152f40ceb",
}
A_NAME = "model.scorer.3.A"
IR_SCHEMA = "hepta.pocket.scorer3.target-word-ir.v1"

class IRRejected(ValueError):
    pass

def require(value, message):
    if not value:
        raise IRRejected(message)

def owner_wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def digest_string(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))

def unique_object(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON field")
        result[key] = value
    return result

def reject_constant(value):
    raise IRRejected("nonfinite JSON constant")

def bounded_words(raw):
    require(type(raw) is bytes and len(raw) == 3072, "exact 768-word A extent")
    words = tuple(w for (w,) in struct.iter_unpack("<I", raw))
    require(all(w & 0x7f800000 != 0x7f800000 for w in words), "finite F32 words")
    return words

def lower_ir(raw_ir, *, original_fixed_plan, observed_ready_head):
    """Return DATA for the existing stage. This grants no permission.

    original_fixed_plan must come from the admitted Scorer3AOwner.plan, whose
    exact type/constructor/full adapter binding is checked by the original owner.
    The caller obtains observed_ready_head from that same owner.inspect().
    No actual lease or service URI is accepted from this IR. An existing trusted
    controller supplies its fresh admitted lease when calling the original stage.
    """
    require(type(raw_ir) is bytes and 1 <= len(raw_ir) <= 131072, "bounded IR bytes")
    ir = json.loads(raw_ir, object_pairs_hook=unique_object, parse_constant=reject_constant)
    fields = {"schema", "selection", "stage_key", "expected_head", "factor", "edits",
              "candidate_a_sha256", "selected_adapter_sha256", "starting_child_adapter_sha256",
              "fixed_plan_write_set_sha256", "owner_write_set_sha256",
              "numeric_contract_sha256", "supplemental_numeric_evidence_sha256",
              "mode", "always_restore", "production_adoption_admitted"}
    require(type(ir) is dict and set(ir) == fields, "exact IR field set")
    require(raw_ir == owner_wire(ir), "canonical owner-wire IR; no newline")
    require(ir["schema"] == IR_SCHEMA and ir["mode"] == "buffer", "exact IR version/mode")
    require(ir["always_restore"] is True and ir["production_adoption_admitted"] is False,
            "negative-only scope")
    require(type(ir["stage_key"]) is str and 1 <= len(ir["stage_key"]) <= 200, "stage key")
    plan = original_fixed_plan
    require(type(plan) is FixedPlan, "exact frozen original FixedPlan class")
    require(plan.name in SELECTED and ir["selection"] == plan.name, "one of two frozen arms")
    require(type(plan.before_adapter) is bytes and type(plan.selected_adapter) is bytes
            and len(plan.before_adapter) == len(plan.selected_adapter) == 9988
            and digest(plan.before_adapter) == CHILD_SHA
            and digest(plan.selected_adapter) == SELECTED[plan.name], "complete original containers")
    fixed = json.loads(owner_wire(plan.binding))
    before = bounded_words(plan.before_a)
    after = bounded_words(plan.selected_a)
    expected_edits = [[i, x, y] for i, (x, y) in enumerate(zip(before, after)) if x != y]
    require(1 <= len(expected_edits) <= 768, "nonempty exact frozen write set")
    edits = ir["edits"]
    require(type(edits) is list and all(type(x) is list and len(x) == 3
            and all(type(v) is int for v in x) for x in edits), "exact integer triples; no bool")
    require(all(0 <= i < 768 and 0 <= old <= 0xffffffff and 0 <= new <= 0xffffffff
                for i, old, new in edits), "bounded index and unsigned F32 words")
    require(all((old & 0x7f800000) != 0x7f800000
                and (new & 0x7f800000) != 0x7f800000 for _, old, new in edits),
            "no nonfinite expected or target word")
    require(owner_wire(edits) == owner_wire(expected_edits)
            and owner_wire(edits) == owner_wire([list(x) for x in plan.edits]),
            "indices/expected words/target words equal original FixedPlan")
    require(owner_wire(ir["factor"]) == owner_wire({
        "name": A_NAME, "dtype": "f32le", "shape": [1, 768], "bytes": 3072,
        "adapter_byte_span": [plan.a_start, plan.a_end]}), "actual factor span")
    require(plan.before_adapter[plan.a_start:plan.a_end] == plan.before_a
            and plan.selected_adapter[plan.a_start:plan.a_end] == plan.selected_a
            and plan.before_adapter[:plan.a_start] == plan.selected_adapter[:plan.a_start]
            and plan.before_adapter[plan.a_end:] == plan.selected_adapter[plan.a_end:],
            "all non-A container bytes unchanged")
    require(ir["starting_child_adapter_sha256"] == CHILD_SHA
            and ir["selected_adapter_sha256"] == SELECTED[plan.name]
            and ir["candidate_a_sha256"] == digest(plan.selected_a), "full and factor identity")
    require(ir["owner_write_set_sha256"] == digest(owner_wire(edits)), "owner write-set encoding")
    require(ir["fixed_plan_write_set_sha256"] == digest(owner_wire(edits) + b"\n")
            == fixed["write_set_sha256"], "FixedPlan newline encoding is distinct")
    head = json.loads(owner_wire(observed_ready_head))
    head_fields = {"generation", "epoch", "artifact", "byte_length", "tensor_binding",
                   "state", "reservation", "pending_stage", "candidate_artifact"}
    require(type(head) is dict and head_fields <= set(head)
            and set(head) <= head_fields | {"native_control"}, "complete known owner head shape")
    require(type(ir["expected_head"]) is dict
            and owner_wire(head) == owner_wire(ir["expected_head"]), "entire typed observed head")
    require(type(head["artifact"]) is dict and digest_string(head["artifact"].get("sha256")),
            "typed active artifact SHA")
    require(type(head["tensor_binding"]) is dict, "typed tensor binding")
    require(type(head["generation"]) is int and 0 <= head["generation"] < (1 << 63)
            and type(head["epoch"]) is int and 0 <= head["epoch"] < (1 << 64) - 2,
            "exact counters reserve both stage and rollback epoch increments")
    # Original private stage: generation unchanged, epoch +1. Original
    # VerifiedRejection/AlwaysRestore: generation unchanged, epoch +1 again.
    # Only a separately authorized VerifiedQuality acceptance increments the
    # SQLite signed generation. This owner and this lowering prohibit that path.
    require(head["state"] == "ready" and head["reservation"] is None
            and head["pending_stage"] is None and head["candidate_artifact"] is None
            and type(head["byte_length"]) is int and head["byte_length"] == 3072
            and head["artifact"]["sha256"] == digest(plan.before_a), "same active starting A")
    sealed = head["tensor_binding"]
    require(set(sealed) == set(fixed) | {"independent_admission_sha256"}, "existing factor binding")
    for name, value in fixed.items():
        if name not in ("numeric_contract_id", "numeric_contract_sha256"):
            require(owner_wire(sealed[name]) == owner_wire(value), "unchanged binding: " + name)
    require(type(sealed["numeric_contract_id"]) is str and bool(sealed["numeric_contract_id"])
            and digest_string(sealed["numeric_contract_sha256"])
            and digest_string(sealed["independent_admission_sha256"])
            and sealed["numeric_contract_sha256"] == ir["numeric_contract_sha256"],
            "original independently admitted numeric contract")
    require(digest_string(ir["supplemental_numeric_evidence_sha256"]), "sidecar byte identity")
    stage_arguments = {"key": ir["stage_key"], "expected": head, "edits": edits,
                       "candidate_sha256": digest(plan.selected_a), "mode": "buffer"}
    # The original stage still snapshots these values and repeats the SQL CAS.
    # A supplemental digest is an identity, NOT a verified numerical assertion.
    sidecar = {
        "schema": "hepta.pocket.scorer3.target-word-lowering.v1",
        "ir_sha256": digest(raw_ir),
        "expected_head_sha256": digest(owner_wire(head)),
        "stage_key": ir["stage_key"],
        "starting_child_adapter_sha256": CHILD_SHA,
        "selected_adapter_sha256": SELECTED[plan.name],
        "candidate_a_sha256": digest(plan.selected_a),
        "owner_write_set_sha256": digest(owner_wire(edits)),
        "fixed_plan_write_set_sha256": digest(owner_wire(edits) + b"\n"),
        "supplemental_numeric_evidence_sha256": ir["supplemental_numeric_evidence_sha256"],
        "numeric_evidence_verified_by_this_function": False,
        "stage_or_native_called": False,
        "fresh_lease_must_be_supplied_by_existing_controller": True,
        "production_adoption_admitted": False,
        "always_restore": True,
    }
    return {"original_stage_arguments": stage_arguments, "binding_sidecar": sidecar}
