"""Bounded observations; raw model bytes and private issuers are never serialized."""
from research.cell_federation.memory_router_adapter.records import digest


def map_view(value):
    return dict(clock=value.clock, prefix=value.prefix, version=value.version.identity,
        generation=value.version.generation, adopted_at=value.version.adopted_at,
        parent=value.version.parent, gain=value.version.gain.identity,
        model=value.version.gain.model.identity, function=value.version.gain.function_digest)


def snapshot_view(value):
    return dict(owner=value.owner_label, revision=value.revision,
        frontier=value.frontier, context=value.context_identity, transition=value.transition,
        active=None if value.active is None else dict(identity=value.active.identity,
            generation=value.active.generation, adopted_at=value.active.adopted_at,
            model=value.active.gain.model.identity, gain=value.active.gain.identity),
        pending=None if value.pending is None else dict(identity=value.pending.identity,
            active_version=value.pending.active_version, decision=value.pending.native.identity,
            original_frontier=value.pending.native.expected_frontier,
            numerator=value.pending.native.numerator,
            candidate=value.pending.native.candidate_model.identity),
        prefix=value.prefix, state=value.state,
        anchor=None if value.anchor is None else value.anchor.identity,
        poisoned=value.poisoned, risk_observation=digest(value.risk_observation_json))


def latest_view(value):
    if value is None:
        return None
    return dict(cell=value.cell, published_at=value.published_at,
        actual_map=map_view(value.executed_map), values=value.values,
        features=value.features, memory=value.memory, indices=value.indices,
        feedback=value.feedback.identity, pair_request=value.pair_request,
        pair_response=value.pair_response.identity,
        publication_sequence=value.publication_sequence)
