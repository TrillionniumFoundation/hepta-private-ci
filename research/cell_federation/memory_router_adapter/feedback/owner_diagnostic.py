"""Fixed full-map stopping from actual latest committed three-input updates.

This performs no Memory prediction, HCSN pair execution or fixed-point iteration.
The owner supplies privately retained materializations under current use guards.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from . import gain
from .owner_records import (Context, FEEDBACK_ALPHA, FEEDBACK_EPSILON,
                            Latest, TARGET, TRANSITIONS, projected_rows)
from ..epoch_records import PairRequest, PairResponse, words
from ..records import digest, identity, require


@dataclass(frozen=True)
class StopDiagnostic:
    context_identity: str
    full_map_identity: str
    local_transition: int
    publication_sequence: int
    residual_available: bool
    residual_numerators: tuple
    residual_bound: object
    residual_pass: bool
    coverage_blocks: int
    envelope_bound: F
    envelope_pass: bool
    numeric_target_pass: bool


def cold_envelope(transition):
    require(type(transition) is int and 0 <= transition <= TRANSITIONS,
            "feedback_envelope_local_clock")
    blocks = transition//4
    radius = FEEDBACK_EPSILON/(1-FEEDBACK_ALPHA)
    return blocks, radius+(F(1, 2)-radius)*FEEDBACK_ALPHA**blocks


def diagnostic(owner, lease, context, latest):
    require(type(context) is Context and context.lifecycle in ("active", "converged"),
            "feedback_diagnostic_context")
    words(context.state)
    require(type(latest) is tuple and len(latest) == 4, "feedback_latest_four_slots")
    require(lease.owns_origin(context.anchor), "feedback_actual_anchor_ownership")
    numbers = []
    available = True
    for cell, record in enumerate(latest):
        if record is None:
            available = False
            numbers.append(None)
            continue
        require(type(record) is Latest and record.issuer is owner._issuer,
                "feedback_latest_not_owned")
        request, response = record.pair_request, record.pair_response
        require(type(request) is PairRequest and type(response) is PairResponse,
                "feedback_actual_pair_types")
        require(record.context_identity == context.identity
                and record.full_map_identity == context.full_map_identity
                and request.context_identity == context.identity
                and request.map_identity == context.full_map_identity
                and request.owner_label == owner._label
                and request.build_identity == owner.contract.build_identity
                and request.input_scope_identity == context.input_permit.identity
                and request.cell == cell
                and request.slot in (0, 1)
                and request.origin_identity == record.feedback.identity
                and record.anchor is context.anchor
                and lease.owns_origin(record.feedback)
                and owner._origins.get(record.feedback.identity) is record.feedback
                and record.feedback.identity in context.used_readouts
                and response.request is request
                and response.result == context.state[2*cell:2*cell+2],
                "feedback_latest_complete_materialization")
        require(owner._workers[request.slot].owns_response(
                    owner._worker_tokens[request.slot], request, response),
                "feedback_latest_actual_owned_worker_response")
        require(type(record.local_transition_completed) is int
                and 1 <= record.local_transition_completed <= context.transition
                and request.local_transition+1 == record.local_transition_completed
                and type(record.global_publication_sequence) is int
                and request.global_open_sequence < record.global_publication_sequence
                <= context.publication_sequence, "feedback_latest_committed_clock")
        for indices in (request.value_indices, request.feature_indices, record.memory_indices):
            require(type(indices) is tuple and len(indices) == 8
                    and all(type(t) is int and max(0, request.local_transition-2)
                            <= t <= request.local_transition for t in indices),
                    "feedback_actual_materialization_ages")
        values, features = words(request.value_state), words(request.feature_state)
        memory = words(record.memory_state)
        _, encoded_query = gain.encode_state(memory)
        require(record.encoded_query == encoded_query == record.feedback.endpoint.query,
                "feedback_actual_memory_input")
        parameters, _ = projected_rows(owner.contract, record.anchor, record.feedback)
        expected_cells = tuple(range((request.local_transition % 2)*2,
                                     (request.local_transition % 2+1)*2))
        expected_binding = identity(dict(schema="hepta.memory-feedback.materialization.v1",
            invocation=record.invocation_identity, full_map=context.full_map_identity,
            anchor=context.anchor.identity, feedback=record.feedback.identity,
            memory_indices=record.memory_indices, memory_state=memory,
            actual_query_sha256=digest(encoded_query), parameters=parameters,
            selected_cell=cell, slot=request.slot))
        require(request.coefficients == parameters.coefficients[cell]
                and request.invocation_identity == expected_binding
                and request.updated_cells == expected_cells and cell in expected_cells
                and request.slot == cell % 2,
                "feedback_materialized_parameters_schedule_or_binding")
        require(F(0) <= record.fixed_drive_router_error <= F(5, 4*gain.Q)
                and record.full_feedback_error_bound == record.fixed_drive_router_error
                    +gain.KAPPA*owner.contract.gain_bound.coupled_noise
                and record.full_feedback_error_bound <= FEEDBACK_EPSILON,
                "feedback_materialized_error_bound")
        dv = max(abs(a-b) for a, b in zip(context.state, values, strict=True))
        df = max(abs(a-b) for a, b in zip(context.state, features, strict=True))
        dm = max(abs(a-b) for a, b in zip(context.state, memory, strict=True))
        number = 96*dv+12*df+3*dm+6304
        require(0 <= number <= 111*gain.Q+6304 < 2**31,
                "feedback_residual_integer_range")
        numbers.append(number)
    bound = F(max(numbers), 17*gain.Q) if available else None
    residual_pass = bool(available and 16*max(numbers) <= 17*gain.Q)
    blocks, envelope = cold_envelope(context.transition)
    envelope_pass = envelope <= TARGET
    return StopDiagnostic(context.identity, context.full_map_identity,
        context.transition, context.publication_sequence, available, tuple(numbers),
        bound, residual_pass, blocks, envelope, envelope_pass,
        residual_pass or envelope_pass)
