"""A posteriori and cold-envelope diagnostics, with no Cell or Memory call.

Only the continuing owner may supply its privately retained latest actual
materializations. This function does not authenticate records or grant use.
"""
from fractions import Fraction as F

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q
from .epoch_records import (EpochContext, EpochContract, MaterializedUpdate, PairRequest, PairResponse,
                            StopDiagnostic, TARGET, words)
from .records import require


def cold_envelope(contract, transition):
    require(type(contract) is EpochContract
            and type(transition) is int
            and 0 <= transition <= contract.transition_limit, "epoch_envelope_clock")
    blocks = transition//(contract.math.H+contract.math.D)
    radius = F(8, Q)
    return blocks, radius+(F(1, 2)-radius)*router.ALPHA**blocks


def stopping_diagnostic(contract, context, latest, *, materialization_issuer):
    require(type(contract) is EpochContract and type(context) is EpochContext,
            "epoch_diagnostic_types")
    words(context.state)
    require(type(latest) is tuple and len(latest) == 4, "epoch_latest_record_slots")
    require(context.fixed.contract_identity == contract.identity
            and context.fixed.context_identity == context.identity,
            "epoch_diagnostic_fixed_map")
    require(context.lifecycle in ("active", "converged"), "epoch_diagnostic_lifecycle")
    parameters = context.fixed.parameters
    require(parameters.coefficients == contract.math.base.coefficients,
            "epoch_diagnostic_frozen_local_profiles")
    for row, base in zip(parameters.rows, contract.math.base.rows, strict=True):
        require(row.support == base.support and row.features == base.features
                and row.temperature == base.temperature == F(1),
                "epoch_diagnostic_baseline_own_ready_features")
    router.gain_bound(parameters)
    numbers = []
    available = True
    for cell, record in enumerate(latest):
        if record is None:
            available = False
            numbers.append(None)
            continue
        require(type(record) is MaterializedUpdate
                and record.issuer is materialization_issuer, "epoch_record_not_owned")
        request, response = record.request, record.response
        require(type(request) is PairRequest and type(response) is PairResponse,
                "epoch_actual_request_response_types")
        words(request.prestate)
        require(record.context_identity == context.identity
                and record.map_identity == context.fixed.identity
                and request.context_identity == context.identity
                and request.map_identity == context.fixed.identity
                and request.owner_label == context.fixed.owner_label
                and request.origin_identity == context.fixed.origin.identity
                and request.build_identity == contract.build_identity
                and request.input_scope_identity == context.input_scope_identity
                and request.coefficients == parameters.coefficients[cell]
                and request.cell == cell
                and response.request is request
                and response.result == record.result
                and record.result == context.state[2*cell:2*cell+2],
                "epoch_latest_actual_pair_binding")
        require(type(record.completed_transition) is int
                and 1 <= record.completed_transition <= context.transition
                and request.local_transition+1 == record.completed_transition
                and type(record.publication_sequence) is int
                and request.global_open_sequence < record.publication_sequence
                <= context.publication_sequence
                and F(0) <= record.physical_error_upper <= router.EPSILON,
                "epoch_latest_commit_clock_or_error")
        for indices in (request.value_indices, request.feature_indices):
            require(type(indices) is tuple and len(indices) == 8
                    and all(type(t) is int
                            and max(0, request.local_transition-contract.math.D)
                            <= t <= request.local_transition for t in indices),
                    "epoch_materialized_read_clock")
        values, features = words(request.value_state), words(request.feature_state)
        value_coordinates = tuple(2*j+r for j in parameters.rows[cell].support
                                  for r in range(2))
        dv = max(abs(context.state[r]-values[r]) for r in value_coordinates)
        df = abs(context.state[2*cell+1]-features[2*cell+1])
        number = 24*dv+3*df+40
        require(0 <= number <= 27*Q+40 < 2**29, "epoch_residual_integer_range")
        numbers.append(number)
    bound = F(max(numbers), 5*Q) if available else None
    residual_pass = bool(available and 16*max(numbers) <= 5*Q)
    blocks, envelope = cold_envelope(contract, context.transition)
    envelope_pass = envelope <= TARGET
    return StopDiagnostic(context.identity, context.fixed.identity, context.transition,
        context.publication_sequence, available, tuple(numbers), bound, residual_pass,
        blocks, envelope, envelope_pass, residual_pass or envelope_pass)
