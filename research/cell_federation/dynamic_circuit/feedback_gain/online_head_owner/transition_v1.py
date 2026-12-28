"""One atomic batch under the real retained map clock and cumulative drift."""
from dataclasses import replace
import time

from research.cell_federation.memory_router_adapter.feedback.gain import encode_state
from research.cell_federation.memory_router_adapter.model_observation import origin_view
from research.cell_federation.memory_router_adapter.records import digest, identity, require
from .math_v1 import materialize, next_prefix, projected_rows, residual
from .records_v1 import (D, P, MAX_TRANSITIONS, OPERATION_DEADLINE_NS,
    Latest, Live, MapAtClock, Version, words)
from .step_v1 import block
from .views_v1 import map_view


def _history(owner, old):
    current = old.snapshot
    require(current.anchor is not None
            and owner._origins.get(current.anchor.identity) is current.anchor
            and owner._gains.get(current.active.gain.identity) is current.active.gain,
            "editable_actual_anchor_and_active_gain")
    k = current.transition
    require(type(k) is int and 0 <= k <= MAX_TRANSITIONS
            and tuple(t for t, _ in old.states) == tuple(range(max(0, k-D), k+1))
            and old.states[-1][1] == words(current.state),
            "editable_actual_state_history")
    require(tuple(m.clock for m in old.maps) == tuple(range(max(0, k-P), k+1))
            and old.maps[-1].version is current.active
            and old.maps[-1].prefix == current.prefix
            and all(old.maps[i].prefix <= old.maps[i+1].prefix
                    for i in range(len(old.maps)-1)), "editable_actual_map_history")
    require(all(key in owner._models for key in old.state_models)
            and len(set(old.state_models)) == len(old.state_models),
            "editable_retained_used_source_lineage")
    if current.pending is not None:
        require(current.pending.active_version == current.active.identity
                and current.pending.native.active_model == current.active.gain.model,
                "editable_pending_actual_active_anchor")
    return current


def advance(owner, *, value_ages, feature_ages, memory_ages, parameter_age, expected):
    with owner._lock:
        old = owner._checked(expected)
        current = _history(owner, old)
        k = current.transition
        require(k < MAX_TRANSITIONS, "editable_transition_capacity")
        require(type(parameter_age) is int and 0 <= parameter_age <= min(k, P),
                "editable_actual_parameter_read_age")
        for ages in (value_ages, feature_ages, memory_ages):
            require(type(ages) is tuple and len(ages) == 8
                    and all(type(age) is int and 0 <= age <= min(k, D) for age in ages),
                    "editable_three_independent_read_ages")
        actual_map = next(m for m in old.maps if m.clock == k-parameter_age)
        next_active, next_c = current.active, current.prefix
        if current.pending is not None:
            candidate = current.pending.native
            next_c = next_prefix(current.prefix, candidate.numerator)
            next_active = Version(current.active.generation+1, k+1,
                                  current.active.identity, candidate.candidate_gain)
        owner._quiet()
        owner._room(18)
        owner._resources(1)
        label = owner._operation("transition")
        deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
        observation, published, verified = current.risk_observation_json, False, []
        feedback = None
        try:
            observation = owner._risk.observe(owner._risk_token, phase="before_editable_transition")
            with owner._port.governed(owner._port_token, owner._inputs, (owner._input_key,),
                    owner._model_keys(actual_map.version.gain.model), attempt=label) as lease:
                lease.check("before_actual_historical_map_and_state_use")
                if current.pending is not None:
                    require(lease.owns_decision(current.pending.native)
                            and lease.owns_gain(current.pending.native.candidate_gain),
                            "editable_pending_original_private_issuance")
                owner._deadline(deadline, "before_memory_materialization")
                materialized = tuple(materialize(old.states, k, ages)
                    for ages in (value_ages, feature_ages, memory_ages))
                indices = tuple(item[0] for item in materialized)
                states = tuple(item[1] for item in materialized)
                memory_words, query = encode_state(states[2])
                cells = (2*(k % 2), 2*(k % 2)+1)
                opened = owner._record("editable_transition_open", dict(
                    frontier=current.frontier, context=current.context_identity,
                    transition=k, active=current.active.identity, actual_map=map_view(actual_map),
                    parameter_age=parameter_age, cells=cells, prestate=current.state,
                    indices=indices, states=states, memory_query_words=memory_words,
                    query=digest(query), operation=label, deadline_ns=deadline))
                invocation = identity(dict(owner=owner._label, frontier=current.frontier,
                    actual_map=map_view(actual_map), open_sequence=opened, indices=indices,
                    query=digest(query)))
                model = actual_map.version.gain.model
                feedback = lease.readout(model, query, label=label)
                owner._claim_origin(lease, feedback, model)
                require(feedback.endpoint.query == query, "editable_actual_encoded_memory_readout")
                parameters, drives = projected_rows(current.anchor, feedback, actual_map.version.gain)
                owner._record("editable_readout_returned", dict(invocation=invocation,
                    actual_map=map_view(actual_map), feedback=origin_view(feedback), coupled_drives=drives,
                    parameters=parameters, materialization_is_not_parameter_edit=True))
                updated = list(current.state)
                for slot, cell in enumerate(cells):
                    owner._deadline(deadline, "before_host_pair_dispatch")
                    request, response, check = block(owner, lease, slot, cell,
                        current, actual_map, invocation, opened, cells, indices, states,
                        feedback, parameters, query)
                    verified.append((request, response, check))
                    updated[2*cell:2*cell+2] = response.result
                owner._quiet()
                state = words(tuple(updated))
                observation = owner._risk.observe(owner._risk_token, phase="after_editable_transition")
                sequence = owner._record("editable_transition_publication_ready", dict(
                    previous_frontier=current.frontier, actual_map=map_view(actual_map),
                    next_transition=k+1, next_active=next_active.identity, next_prefix=next_c,
                    previous_prefix=current.prefix, new_state=state, feedback=feedback.identity,
                    pending_adopted=current.pending is not None,
                    verified_blocks=len(verified), risk=digest(observation),
                    input_authority=lease.input_guard.observation(),
                    model_authority=lease.model_guard.observation()))
                latest = list(old.latest)
                for request, response, _ in verified:
                    latest[request.cell] = Latest(request.cell, k+1, actual_map,
                        states[0], states[1], states[2], indices, feedback, request, response,
                        sequence, owner._issuer)
                snapshot = replace(current, revision=current.revision+1, transition=k+1,
                    active=next_active, pending=None, prefix=next_c, state=state,
                    risk_observation_json=observation)
                retained_states = tuple((t, x) for t, x in (*old.states, (k+1, state))
                                        if t >= k+1-D)
                retained_maps = tuple(m for m in (*old.maps, MapAtClock(k+1, next_active, next_c))
                                      if m.clock >= k+1-P)
                lineage = tuple(sorted(set(old.state_models) | {model.identity}))
                require(all(name in owner._models for name in lineage),
                        "editable_actual_executed_model_retained")
                live = Live(snapshot, retained_states, retained_maps, tuple(latest), lineage)
                lease.publication()
                owner._deadline(deadline, "before_atomic_state_and_map_publication")
                owner._live = live
                published = True
                owner._mark("transition")
            owner._record("editable_transition_returned", dict(sequence=sequence,
                frontier=snapshot.frontier, transition=k+1, prefix=next_c,
                actual_map_clock=actual_map.clock, actual_feedback=feedback.identity,
                actual_readout_returns=1, host_pair_returns=2, hia_calls=0))
            return dict(snapshot=snapshot, actual_map=map_view(actual_map), invocation=invocation,
                publication_sequence=sequence, prestate=current.state, indices=indices,
                states=states, memory_query_words=memory_words, query=digest(query),
                feedback=origin_view(feedback), coupled_drives=drives,
                blocks=tuple(dict(request=request, response=response.identity, **check)
                             for request, response, check in verified))
        except BaseException as error:
            owner._failed(old, observation, error, published, operation="transition",
                attempted_transition=k, actual_map_clock=actual_map.clock,
                actual_map_version=actual_map.version.identity, verified_blocks=len(verified),
                readout_label=label, actual_counts_source="raw_Rust_prefix_and_owned_pair_files")
            raise


def diagnose(owner, *, expected):
    with owner._lock:
        old = owner._checked(expected)
        current = _history(owner, old)
        owner._quiet()
        owner._room(8)
        label = owner._operation("diagnostic")
        deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
        observation, published = current.risk_observation_json, False
        try:
            observation = owner._risk.observe(owner._risk_token, phase="before_editable_diagnostic")
            with owner._port.governed(owner._port_token, owner._inputs, (owner._input_key,),
                    owner._model_keys(), attempt=label) as lease:
                lease.check("before_actual_latest_materialization_use")
                owner._deadline(deadline, "before_residual")
                for latest in old.latest:
                    if latest is not None:
                        require(lease.owns_origin(latest.feedback)
                                and owner._origins.get(latest.feedback.identity) is latest.feedback
                                and lease.owns_gain(latest.executed_map.version.gain),
                                "editable_retained_actual_latest_source")
                result = residual(current, old.latest, owner._issuer)
                observation = owner._risk.observe(owner._risk_token, phase="after_editable_diagnostic")
                owner._quiet()
                sequence = owner._record("editable_diagnostic_publication_ready", dict(
                    current_frontier=current.frontier, result=result,
                    transition=current.transition, prefix=current.prefix,
                    current_active=current.active.identity, risk=digest(observation),
                    input_authority=lease.input_guard.observation(),
                    model_authority=lease.model_guard.observation(),
                    new_model_calls=0, new_pair_calls=0, convergence_required=False))
                snapshot = replace(current, revision=current.revision+1,
                                   risk_observation_json=observation)
                lease.publication()
                owner._deadline(deadline, "before_diagnostic_metadata_publication")
                owner._live = replace(old, snapshot=snapshot)
                published = True
                owner._mark("diagnostic_metadata")
            owner._record("editable_diagnostic_returned", dict(
                sequence=sequence, frontier=snapshot.frontier, result=result))
            return dict(snapshot=snapshot, diagnostic=result, publication_sequence=sequence)
        except BaseException as error:
            owner._failed(old, observation, error, published, operation="diagnostic",
                          new_model_calls=0, new_pair_calls=0)
            raise
