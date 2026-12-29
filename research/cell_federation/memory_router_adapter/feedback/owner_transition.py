"""Atomic actual-Memory feedback updates with three separately aged inputs."""
from dataclasses import replace
import time

from . import gain
from .owner_diagnostic import diagnostic
from .owner_records import (Context, Latest, Live, OPERATION_DEADLINE_NS,
                            TRANSITIONS, projected_rows)
from .owner_step import block
from ..epoch_records import words
from ..model_observation import origin_view
from ..records import digest, identity, require


def _context(owner, live, *, active):
    context = live.snapshot.context
    require(type(context) is Context and owner._adopted is not None,
            "feedback_actual_adopted_context_required")
    require(context.lifecycle in (("active",) if active else ("active", "converged")),
            "feedback_context_lifecycle")
    require(owner._inputs.owns(context.input_permit)
            and owner._origins.get(context.anchor.identity) is context.anchor
            and context.anchor.endpoint.query == context.input_permit.grant.query
            and owner.contract.same_model(context.anchor.endpoint)
            and context.anchor.build_identity == owner.contract.build_identity,
            "feedback_complete_context_anchor")
    expected_map = identity(dict(schema="hepta.memory-feedback.context-map.v1",
        contract=owner.contract.identity, artifact_function=owner.contract.function.identity,
        anchor_values=context.anchor.drive_q24, anchor_origin=context.anchor.identity,
        context=context.identity, parameter_generation=0, parameter_age=0))
    require(context.full_map_identity == expected_map
            and type(context.transition) is int and 0 <= context.transition <= TRANSITIONS
            and type(context.used_readouts) is tuple
            and len(context.used_readouts) == context.transition
            and len(set(context.used_readouts)) == context.transition
            and all(name in owner._origins for name in context.used_readouts),
            "feedback_fixed_full_map_and_lineage")
    require(tuple(t for t, _ in live.states)
            == tuple(range(max(0, context.transition-2), context.transition+1)),
            "feedback_retained_history_clock")
    require(live.states[-1][1] == words(context.state), "feedback_current_state_history")
    return context


def advance(owner, *, value_ages, feature_ages, memory_ages, parameter_age, expected):
    with owner._lock:
        old = owner._checked(expected)
        context = _context(owner, old, active=True)
        k = context.transition
        require(k < TRANSITIONS, "feedback_fixed_transition_cap")
        require(type(parameter_age) is int and parameter_age == 0,
                "feedback_fixed_map_parameter_age_zero")
        for ages in (value_ages, feature_ages, memory_ages):
            require(type(ages) is tuple and len(ages) == 8
                    and all(type(age) is int and 0 <= age <= min(k, 2) for age in ages),
                    "feedback_three_independent_age_vectors")
        owner._quiet()
        owner._room(16)
        deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
        label = owner._label+".feedback."+str(context.ordinal)+"."+str(k)
        owner._consume_readout(label)
        observation, published = old.snapshot.risk_observation_json, False
        verified = []
        try:
            observation = owner._risk.observe(owner._risk_token, phase="before_feedback_transition")
            attempt = owner._label+":step:"+str(context.ordinal)+":"+str(k)
            with owner._port.governed(owner._port_token, owner._inputs.registry,
                    (context.input_permit.key,), owner._model_keys(context),
                    attempt=attempt) as lease:
                owner._deadline(deadline, "before_aged_input_use")
                lease.check("before_aged_state_materialization")
                indices = tuple(tuple(k-age for age in ages)
                                for ages in (value_ages, feature_ages, memory_ages))
                history = dict(old.states)
                states = tuple(tuple(history[index[r]][r] for r in range(8))
                               for index in indices)
                values, features, memory = states
                memory_words, query = gain.encode_state(memory)
                cells = tuple(range((k % 2)*2, (k % 2+1)*2))
                opened = owner._record("feedback_transition_open", dict(
                    context=context.identity, full_map=context.full_map_identity,
                    local_transition=k, updated_cells=cells, prestate=context.state,
                    value_indices=indices[0], feature_indices=indices[1],
                    memory_indices=indices[2], value_state=values, feature_state=features,
                    memory_state=memory, memory_query_words=memory_words,
                    memory_query_sha256=digest(query), parameter_generation=0,
                    parameter_age=0, readout_label=label, deadline_ns=deadline))
                invocation = identity(dict(owner=owner._label, context=context.identity,
                    full_map=context.full_map_identity, local_transition=k,
                    open_sequence=opened, materialized_indices=indices,
                    memory_query_sha256=digest(query)))
                feedback = lease.readout(owner.contract.endpoint(query),
                    label=label, scheduler="atomic_batch")
                owner._claim_readout(lease, feedback)
                require(feedback.endpoint.query == query, "feedback_actual_encoded_state_readout")
                parameters, drives = projected_rows(owner.contract, context.anchor, feedback)
                owner._record("feedback_readout_returned", dict(context=context.identity,
                    invocation=invocation, full_map=context.full_map_identity,
                    anchor=context.anchor.identity, feedback=origin_view(feedback),
                    coupled_drives=drives, parameters=parameters,
                    materialization_is_not_parameter_edit=True))
                updated = list(context.state)
                for slot, cell in enumerate(cells):
                    owner._deadline(deadline, "before_cell_dispatch")
                    request, response, check = block(owner, lease, slot, cell, context,
                        invocation, opened, cells, indices, states, feedback, parameters, query)
                    verified.append((request, response, check))
                    updated[2*cell:2*cell+2] = response.result
                owner._quiet()
                state = words(tuple(updated))
                observation = owner._risk.observe(owner._risk_token, phase="after_feedback_transition")
                sequence = owner._record("feedback_transition_publication_ready", dict(
                    context=context.identity, full_map=context.full_map_identity,
                    local_transition=k+1, invocation=invocation, next_state=state,
                    actual_feedback_origin=feedback.identity, verified_blocks=len(verified),
                    response_ids=tuple(response.identity for _, response, _ in verified),
                    risk=digest(observation), input_authority=lease.input_guard.observation(),
                    model_authority=lease.model_guard.observation()))
                next_context = replace(context, transition=k+1,
                    publication_sequence=sequence, state=state,
                    used_readouts=(*context.used_readouts, feedback.identity))
                latest = list(old.latest)
                for request, response, check in verified:
                    latest[request.cell] = Latest(context.identity, context.full_map_identity,
                        k+1, sequence, invocation, indices[2], memory, query,
                        context.anchor, feedback, request, response,
                        check["fixed_drive_router_error"], check["full_feedback_error_bound"],
                        owner._issuer)
                retained = tuple((t, x) for t, x in (*old.states, (k+1, state)) if t >= k-1)
                next_snapshot = replace(old.snapshot, context=next_context,
                    readout_attempts=tuple(owner._readout_labels),
                    consumed_readouts=tuple(owner._origins), risk_observation_json=observation)
                next_live = Live(next_snapshot, retained, tuple(latest), old.closed_contexts)
                lease.publication()
                owner._deadline(deadline, "before_transition_publication")
                owner._live = next_live
                published = True
                owner._mark_publication("transition", next_context)
            owner._record("feedback_transition_publication_returned", dict(
                context=context.identity, local_transition=k+1, publication_sequence=sequence,
                next_state=state, actual_rust_readouts=1, host_pair_returns=2, hia_calls=0))
            return dict(context=context.identity, index=k, invocation=invocation,
                full_map=context.full_map_identity, publication_sequence=sequence,
                prestate=context.state, value_indices=indices[0], feature_indices=indices[1],
                memory_indices=indices[2], value_state=values, feature_state=features,
                memory_state=memory, memory_query_words=memory_words,
                memory_query_sha256=digest(query), feedback=origin_view(feedback),
                coupled_drives=drives, state=state,
                blocks=tuple(dict(request=request, response=response.identity, **check)
                             for request, response, check in verified))
        except BaseException as error:
            owner._failed(old, observation, "feedback_transition_failed", error, published,
                dict(context=context.identity, attempted_local_transition=k,
                     verified_blocks=len(verified), actual_readout_label=label,
                     actual_counts_source="original_Rust_prefix_and_owned_worker_files"))
            raise


def diagnose(owner, *, expected, close):
    require(type(close) is bool, "feedback_close_boolean")
    with owner._lock:
        old = owner._checked(expected)
        context = _context(owner, old, active=close)
        owner._quiet()
        owner._room(6)
        deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
        observation, published = old.snapshot.risk_observation_json, False
        try:
            observation = owner._risk.observe(owner._risk_token, phase="before_feedback_diagnostic")
            attempt = owner._label+":diagnostic:"+str(len(owner._events))
            with owner._port.governed(owner._port_token, owner._inputs.registry,
                    (context.input_permit.key,), owner._model_keys(context),
                    attempt=attempt) as lease:
                owner._deadline(deadline, "before_diagnostic_state_use")
                lease.check("before_actual_latest_materialization_use")
                result = diagnostic(owner, lease, context, old.latest)
                require(not close or result.numeric_target_pass, "feedback_numeric_target_not_met")
                observation = owner._risk.observe(owner._risk_token, phase="after_feedback_diagnostic")
                owner._quiet()
                sequence = owner._record("feedback_diagnostic_publication_ready", dict(
                    context=context.identity, full_map=context.full_map_identity,
                    local_transition=context.transition, prior_publication=context.publication_sequence,
                    diagnostic=result, close_requested=close, risk=digest(observation),
                    input_authority=lease.input_guard.observation(),
                    model_authority=lease.model_guard.observation(),
                    new_memory_predictions=0, new_host_pair_calls=0))
                next_context = replace(context, publication_sequence=sequence,
                    lifecycle="converged" if close else context.lifecycle)
                closed = (*old.closed_contexts, (next_context, old.states, old.latest)) \
                    if close else old.closed_contexts
                next_live = replace(old, snapshot=replace(old.snapshot, context=next_context,
                    risk_observation_json=observation), closed_contexts=closed)
                lease.publication()
                owner._deadline(deadline, "before_diagnostic_publication")
                owner._live = next_live
                published = True
                owner._mark_publication("closure" if close else "diagnostic", next_context)
            owner._record("feedback_diagnostic_publication_returned", dict(
                context=context.identity, local_transition=context.transition,
                publication_sequence=sequence, closed=close, diagnostic_publications=1))
            return dict(diagnostic=result, closed=close, publication_sequence=sequence)
        except BaseException as error:
            owner._failed(old, observation, "feedback_diagnostic_failed", error, published,
                dict(context=context.identity, new_memory_predictions=0, new_host_pair_calls=0))
            raise
