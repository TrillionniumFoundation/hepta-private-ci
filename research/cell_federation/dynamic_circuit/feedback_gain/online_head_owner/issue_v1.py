"""Prepare private records only after complete source-bound native verification."""
from dataclasses import dataclass

from research.cell_federation.memory_router_adapter.records import (
    MemoryOrigin, digest, identity, require)
from .math_v1 import separating_cell
from .records_v1 import GainEvidence, NativeDecision, NativeRefusal


@dataclass(frozen=True)
class Prepared:
    origins: tuple
    gains: tuple
    decision: object
    answer: object
    summary: dict


def prepare(port, observed, models, endpoints, rb, execution, frontier):
    result_digest, journal_digest = digest(rb.result_bytes), digest(rb.journal_bytes)
    origins, gains = {}, {}
    for role, raw in observed["origins"]:
        endpoint = endpoints[role]
        key = identity(dict(schema="hepta.editable-feedback.owned-origin.v1",
            port=port.identity, execution=execution, role=role, endpoint=endpoint.identity,
            rust_origin=raw.rust_identity, build=port.build_identity,
            result=result_digest, journal=journal_digest))
        require(key not in port._origins, "editable_duplicate_private_origin")
        origins[role] = MemoryOrigin(key, endpoint, raw.drive, raw.logits,
            raw.rust_identity, raw.body, port.build_identity, result_digest,
            journal_digest, execution, raw.call_id, port._issuer)
    for role, report in observed["gains"]:
        value = GainEvidence(models[role], tuple(report["anchor_q24"]),
            report["function_digest"], tuple(tuple(row) for row in report["products"]),
            tuple(report["noise"]), tuple(int(x) for x in report["physical_error_numerators"]),
            report["vertices_digest"], port.build_identity, execution,
            result_digest, journal_digest, port._issuer)
        require(value.identity not in port._gains, "editable_duplicate_private_gain")
        gains[role] = value
    decision, kind = None, observed["kind"]
    if kind == "anchor":
        answer = origins["initial"], gains["initial"]
    elif kind == "readout":
        answer = origins["initial"]
    elif kind == "candidate_refused":
        decision = NativeRefusal(models["active"], models["candidate"], frontier,
            observed["reason"], execution, result_digest, journal_digest, port._issuer)
        answer = decision
    else:
        require(kind == "decision", "editable_verified_nonfatal_outcome")
        decision = NativeDecision(observed["status"], observed["reason"],
            models["active"], models["candidate"], gains["active"], gains["candidate"],
            observed["raw_bounds"], observed["numerator"],
            tuple(origins[role] for role in ("active", "candidate") if role in origins),
            observed["witness_cell"], frontier, execution, result_digest,
            journal_digest, port._issuer)
        if decision.witness_origins:
            cell = separating_cell(decision)
            require((cell is None and decision.status == "refused"
                    and decision.witness_cell is None
                    and decision.reason == "no_proved_function_change_at_registered_corner")
                or (cell is not None and decision.status == "ready"
                    and type(decision.witness_cell) is int and decision.witness_cell == cell
                    and decision.reason == "uniform_bound_and_separating_witness"),
                "editable_actual_same_corner_local_contrast")
        answer = decision
    require(decision is None or decision.identity not in port._decisions,
            "editable_duplicate_private_decision")
    return Prepared(tuple(origins.values()), tuple(gains.values()), decision, answer,
        dict(kind=kind, origins={role:x.identity for role, x in origins.items()},
            gains={role:x.identity for role, x in gains.items()},
            decision=None if decision is None else decision.identity,
            validation_cost=observed["cost"]))


def publish(port, prepared):
    require(len(port._origins)+len(prepared.origins) <= 128
            and len(port._gains)+len(prepared.gains) <= 128
            and len(port._decisions)+(prepared.decision is not None) <= 64,
            "editable_private_record_capacity")
    # These are evidence records, not owner state. If interrupted between
    # insertions, the port fails closed and retains every issued prefix.
    for origin in prepared.origins:
        port._origins[origin.identity] = origin
    for gain in prepared.gains:
        port._gains[gain.identity] = gain
    if prepared.decision is not None:
        port._decisions[prepared.decision.identity] = prepared.decision
