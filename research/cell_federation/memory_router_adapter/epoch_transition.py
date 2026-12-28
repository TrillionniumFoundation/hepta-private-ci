"""Atomic fixed-context transitions and current-snapshot numerical stopping."""
from dataclasses import replace

from .epoch_diagnostic import stopping_diagnostic
from .epoch_records import EpochContext, EpochLive, MaterializedUpdate, words
from .epoch_step import block
from .records import digest, identity, require


def _context(owner, live, *, active):
    context = live.snapshot.context
    require(type(context) is EpochContext and owner._artifact is not None,
            "epoch_actual_context_required")
    allowed = ("active",) if active else ("active", "converged")
    require(context.lifecycle in allowed, "epoch_context_lifecycle")
    require(owner._inputs.owns(live.input_permit)
            and context.input_scope_identity == live.input_permit.identity
            and context.fixed.origin.endpoint == live.input_permit.grant.endpoint
            and owner._origins.get(context.fixed.origin.identity) is context.fixed.origin,
            "epoch_owned_complete_context")
    require(context.used_origins == (() if context.transition == 0
            else (context.fixed.origin.identity,)), "epoch_fixed_map_state_lineage")
    context.fixed.check(owner.contract, owner._artifact)
    words(context.state)
    return context


def _keys(owner, context):
    return tuple(sorted({owner._artifact.source_origin.authority_key,
                         context.fixed.origin.authority_key}))


def _poison(owner, live, observation, event, error, details):
    owner._live = replace(live, snapshot=replace(live.snapshot,
        risk_observation_json=observation, poisoned=True))
    context = live.snapshot.context
    owner._record(event, dict(error_type=type(error).__name__, error=str(error)[:1024],
        context=None if context is None else context.identity,
        preserved_transition=None if context is None else context.transition,
        preserved_state=None if context is None else context.state,
        preserved_history=live.states,
        preserved_latest=tuple(None if item is None else item.request.identity
                               for item in live.latest), **details))


def advance(owner, *, value_ages, feature_ages, expected):
    with owner._lock:
        live = owner._checked(expected)
        context = _context(owner, live, active=True)
        contract, k = owner.contract, context.transition
        require(k < contract.transition_limit, "epoch_fixed_transition_cap")
        for ages in (value_ages, feature_ages):
            require(type(ages) is tuple and len(ages) == 8
                    and all(type(age) is int and 0 <= age <= min(k, contract.math.D)
                            for age in ages), "epoch_independent_read_ages")
        owner._quiet()
        owner._room(12)
        value_indices = tuple(k-age for age in value_ages)
        feature_indices = tuple(k-age for age in feature_ages)
        history = dict(live.states)
        values = tuple(history[value_indices[r]][r] for r in range(8))
        features = tuple(history[feature_indices[r]][r] for r in range(8))
        cells = tuple(range((k % contract.math.H)*contract.math.B,
                            (k % contract.math.H+1)*contract.math.B))
        observation = live.snapshot.risk_observation_json
        verified = []
        try:
            observation = owner._observe_risk("before_epoch_transition")
            opened = owner._record("transition_open", dict(context=context.identity,
                local_transition=k, map=context.fixed.identity, updated_cells=cells,
                value_indices=value_indices, feature_indices=feature_indices,
                prestate=context.state, value_state=values, feature_state=features))
            invocation = identity(dict(owner=owner._label, context=context.identity,
                local_transition=k, open_sequence=opened))
            with owner._inputs.guard(live.input_permit, phase="epoch_advance",
                    attempt=owner._label+":"+str(opened)) as input_guard:
                with owner._registry.guard(_keys(owner, context), phase="epoch_advance",
                        attempt=owner._label+":"+str(opened)) as model_guard:
                    updated = list(context.state)
                    for slot, cell in enumerate(cells):
                        request, response, check = block(owner._workers[slot],
                            owner._worker_tokens[slot], slot, cell, context, invocation, opened,
                            cells, value_indices, feature_indices, values, features,
                            input_guard, model_guard, owner._record)
                        verified.append((request, response, check))
                        updated[2*cell:2*cell+2] = response.result
                    owner._quiet()
                    observation = owner._observe_risk("after_epoch_transition")
                    state = words(tuple(updated))
                    input_guard.publication()
                    model_guard.publication()
                    sequence = owner._record("transition_ready", dict(context=context.identity,
                        local_transition=k+1, invocation=invocation, next_state=state,
                        actual_response_ids=tuple(response.identity for _, response, _ in verified),
                        verified_blocks=len(verified), risk=digest(observation),
                        input_authority=input_guard.observation(),
                        model_authority=model_guard.observation()))
                    next_context = replace(context, transition=k+1,
                        publication_sequence=sequence, state=state,
                        used_origins=(context.fixed.origin.identity,))
                    latest = list(live.latest)
                    for request, response, check in verified:
                        latest[request.cell] = MaterializedUpdate(request, response,
                            context.identity, context.fixed.identity, k+1, sequence,
                            response.result, check["physical_error"], owner._materialization_issuer)
                    states = tuple((t, x) for t, x in (*live.states, (k+1, state))
                                   if t >= k+1-contract.math.D)
                    owner._live = EpochLive(replace(live.snapshot, context=next_context,
                        risk_observation_json=observation), states, tuple(latest),
                        live.input_permit, live.completed_contexts)
            owner._record("transition_returned", dict(context=context.identity,
                local_transition=k+1, publication_sequence=sequence, next_state=state))
            return dict(context=context.identity, index=k, invocation=invocation,
                map_identity=context.fixed.identity, publication_sequence=sequence,
                prestate=context.state, value_indices=value_indices,
                feature_indices=feature_indices, value_state=values, feature_state=features,
                next_state=state, updated_cells=cells,
                requests=tuple(request.identity for request, _, _ in verified),
                responses=tuple(response.identity for _, response, _ in verified),
                checks=tuple(check for _, _, check in verified))
        except BaseException as error:
            _poison(owner, live, observation, "transition_failed", error,
                dict(verified_blocks=len(verified),
                     actual_pair_counts_source="original_worker_files_and_status"))
            raise


def diagnose(owner, *, expected, close):
    with owner._lock:
        live = owner._checked(expected)
        context = _context(owner, live, active=close)
        owner._quiet()
        owner._room(5)
        observation = live.snapshot.risk_observation_json
        try:
            observation = owner._observe_risk("before_epoch_diagnostic")
            attempt = owner._label+":stop:"+str(len(owner._events))
            with owner._inputs.guard(live.input_permit, phase="epoch_diagnostic",
                    attempt=attempt) as input_guard:
                with owner._registry.guard(_keys(owner, context), phase="epoch_diagnostic",
                        attempt=attempt) as model_guard:
                    result = stopping_diagnostic(owner.contract, context, live.latest,
                        materialization_issuer=owner._materialization_issuer)
                    observation = owner._observe_risk("after_epoch_diagnostic")
                    owner._quiet()
                    closed = bool(close and result.numeric_target_pass)
                    next_context = replace(context, lifecycle="converged") if closed else context
                    completed = (*live.completed_contexts, (next_context, live.states, live.latest)) \
                        if closed else live.completed_contexts
                    input_guard.publication()
                    model_guard.publication()
                    owner._record("diagnostic_ready", dict(context=context.identity,
                        current_publication_sequence=context.publication_sequence,
                        diagnostic=result, close_requested=close, closed=closed,
                        risk=digest(observation), input_authority=input_guard.observation(),
                        model_authority=model_guard.observation(),
                        new_memory_predictions=0, new_cell_pair_calls=0))
                    owner._live = replace(live, snapshot=replace(live.snapshot,
                        context=next_context, risk_observation_json=observation),
                        completed_contexts=completed)
            owner._record("diagnostic_returned", dict(context=context.identity,
                local_transition=context.transition, closed=closed))
            return dict(diagnostic=result, closed=closed)
        except BaseException as error:
            _poison(owner, live, observation, "diagnostic_failed", error,
                    dict(new_memory_predictions=0, new_cell_pair_calls=0))
            raise
