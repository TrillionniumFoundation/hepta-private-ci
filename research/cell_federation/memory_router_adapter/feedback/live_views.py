"""Capability-free observations of actual feedback owners; no execution."""
from dataclasses import asdict

from ..model_observation import origin_view
from ..records import decoded, digest


def context_view(context):
    if context is None:
        return None
    return dict(identity=context.identity, label=context.label, ordinal=context.ordinal,
        full_map=context.full_map_identity, anchor=origin_view(context.anchor),
        input_scope=context.input_permit.identity,
        input_source=context.input_permit.grant.input_source,
        external_query=list(context.input_permit.grant.query),
        local_transition=context.transition, publication_sequence=context.publication_sequence,
        state=context.state, lifecycle=context.lifecycle, used_readouts=context.used_readouts)


def latest_view(item):
    if item is None:
        return None
    request, response = item.pair_request, item.pair_response
    return dict(context=item.context_identity, full_map=item.full_map_identity,
        completed_transition=item.local_transition_completed,
        publication_sequence=item.global_publication_sequence,
        invocation=item.invocation_identity, memory_indices=item.memory_indices,
        memory_state=item.memory_state, encoded_query=list(item.encoded_query),
        anchor=item.anchor.identity, feedback=item.feedback.identity,
        fixed_drive_router_error=item.fixed_drive_router_error,
        full_feedback_error_bound=item.full_feedback_error_bound,
        request_identity=request.identity, request=asdict(request),
        response_identity=response.identity, actual_execution=response.execution_identity,
        result=response.result, original_receipt_sha256=digest(response.receipt_json),
        original_receipt=decoded(response.receipt_json))


def owner_view(owner):
    with owner._lock:
        live, snap = owner._live, owner._live.snapshot
        return dict(owner=snap.owner_label, contract=snap.contract_identity,
            context=context_view(snap.context), consumed_contexts=snap.consumed_contexts,
            readout_attempts=snap.readout_attempts, consumed_readouts=snap.consumed_readouts,
            risk_observation=decoded(snap.risk_observation_json), poisoned=snap.poisoned,
            retained_states=live.states, latest=tuple(latest_view(x) for x in live.latest),
            closed_contexts=tuple(dict(context=context_view(context), states=states,
                latest=tuple(latest_view(x) for x in latest))
                for context, states, latest in live.closed_contexts),
            global_origins=tuple(origin_view(x) for x in owner._origins.values()),
            global_publications=tuple(owner._publications),
            adopted_origin=None if owner._adopted is None else owner._adopted.identity,
            last_failure=owner._last_failure)


def publication_counts(value):
    rows = value["global_publications"]
    kinds = {name:sum(row[2] == name for row in rows)
             for name in ("cold_context", "transition", "closure", "diagnostic")}
    return dict(cold_initializations=kinds["cold_context"],
        transition_publications=kinds["transition"], closure_publications=kinds["closure"],
        other_diagnostic_publications=kinds["diagnostic"], total_publications=len(rows))
