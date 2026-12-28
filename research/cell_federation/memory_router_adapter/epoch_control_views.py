"""Capability-free views of original query records; no model is reevaluated."""
from dataclasses import asdict

from .model_observation import origin_view
from .records import decoded, digest, require


def context_view(context):
    if context is None:
        return None
    version = context.fixed
    return dict(identity=context.identity, label=context.label, ordinal=context.ordinal,
        input_scope=context.input_scope_identity, local_transition=context.transition,
        publication_sequence=context.publication_sequence, state=context.state,
        lifecycle=context.lifecycle, used_origins=context.used_origins,
        fixed=dict(identity=version.identity, owner=version.owner_label,
            contract=version.contract_identity, artifact=version.artifact_identity,
            context=version.context_identity, origin=origin_view(version.origin),
            parameters=asdict(version.parameters)))


def update_view(update):
    if update is None:
        return None
    response = update.response
    return dict(context=update.context_identity, map=update.map_identity,
        completed_transition=update.completed_transition,
        publication_sequence=update.publication_sequence, result=update.result,
        physical_error_upper=update.physical_error_upper,
        request_identity=update.request.identity, request=asdict(update.request),
        response=dict(identity=response.identity, request=response.request.identity,
            execution=response.execution_identity, result=response.result,
            original_receipt_sha256=digest(response.receipt_json),
            original_receipt=decoded(response.receipt_json)))


def owner_view(owner):
    # One snapshot, including complete histories, while the exact owner is locked.
    with owner._lock:
        live, artifact = owner._live, owner._artifact
        snap = live.snapshot
        return dict(owner=snap.owner_label, artifact_identity=snap.artifact_identity,
            context=context_view(snap.context), claimed_labels=snap.claimed_labels,
            claimed_origins=snap.claimed_origins, risk_observation=decoded(snap.risk_observation_json),
            poisoned=snap.poisoned, states=live.states,
            latest=tuple(update_view(item) for item in live.latest),
            completed_contexts=tuple(dict(context=context_view(context), states=states,
                latest=tuple(update_view(item) for item in latest))
                for context, states, latest in live.completed_contexts),
            origins=tuple(origin_view(origin) for origin in owner._origins.values()),
            artifact=None if artifact is None else dict(identity=artifact.identity,
                generation=artifact.generation, source_origin=origin_view(artifact.source_origin)),
            input_scope=None if live.input_permit is None else live.input_permit.identity)


def live_preserved(before, after, *, claims_changed=False):
    left, right = dict(before), dict(after)
    require(left.pop("poisoned") is False and right.pop("poisoned") is True,
            "query_failure_must_retain_poison")
    left.pop("risk_observation")
    right.pop("risk_observation")
    if claims_changed:
        for key in ("claimed_labels", "claimed_origins", "origins"):
            left.pop(key)
            right.pop(key)
    require(left == right, "query_failure_changed_previous_whole_live_state")


def publication_counts(view):
    completed = view["completed_contexts"]
    state_publications = sum(item["context"]["local_transition"] for item in completed)
    context = view["context"]
    active = int(context is not None and context["lifecycle"] == "active")
    if active:
        state_publications += context["local_transition"]
    return dict(cell_state_publications=state_publications,
        context_publications=len(completed)+active, closed_contexts=len(completed),
        local_artifact_adoptions=int(view["artifact"] is not None))
