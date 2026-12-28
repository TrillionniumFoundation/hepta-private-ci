"""Exact bookkeeping and checks over actual native evidence.

This does not compute a Memory prediction or a tensor gain. It verifies native
results, constructs the registered router, and accounts for published map drift.
"""
from fractions import Fraction as F

from research.cell_federation.memory_router_adapter.records import MemoryOrigin, require
from research.cell_federation.memory_router_adapter.feedback.gain import encode_state
from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from .records_v1 import (D, P, Q, S, MAX_PREFIX, MAX_EDIT_NUMERATOR,
    LOCAL_COEFFICIENTS, SUPPORTS, WITNESS, WITNESS_QUERY,
    GainEvidence, Latest, NativeDecision, words)


def projected_rows(anchor, feedback, gain):
    require(type(anchor) is MemoryOrigin and type(feedback) is MemoryOrigin
            and type(gain) is GainEvidence, "editable_actual_projection_records")
    require(gain.model.contains(feedback.endpoint)
            and anchor.build_identity == feedback.build_identity == gain.build_identity
            and anchor.drive_q24 == gain.anchor_words,
            "editable_executed_map_anchor_and_build")
    drives = tuple((3*F(a, Q)+F(b, Q))/4
                   for a, b in zip(anchor.drive_q24, feedback.drive_q24, strict=True))
    require(len(drives) == 4 and all(-1 <= x <= 1 for x in drives),
            "editable_coupled_drive_domain")
    rows = []
    for cell, drive in enumerate(drives):
        feature = tuple(F(1, 4) if j == 2*cell+1 else F(0) for j in range(8))
        rows.append(router.Row(SUPPORTS[cell], (feature, tuple(-x for x in feature)),
                               (drive/8, -drive/8), F(1)))
    parameters = router.Version(LOCAL_COEFFICIENTS, tuple(rows))
    router.gain_bound(parameters)  # Conditional fixed-drive check, not the full gain.
    return parameters, drives


def materialize(history, clock, ages):
    require(type(ages) is tuple and len(ages) == 8
            and all(type(age) is int and 0 <= age <= min(clock, D) for age in ages),
            "editable_independent_bounded_read_ages")
    require(tuple(t for t, _ in history)
            == tuple(range(max(0, clock-D), clock+1)), "editable_complete_state_history")
    stored = dict(history)
    indices = tuple(clock-age for age in ages)
    value = words(tuple(stored[t][coordinate] for coordinate, t in enumerate(indices)))
    return indices, value


def separating_cell(decision):
    """Sufficient difference of the diagonal continuous F at one exact corner."""
    require(type(decision) is NativeDecision and len(decision.witness_origins) == 2,
            "editable_native_witness_pair_required")
    left, right = decision.witness_origins
    require(decision.active_model.contains(left.endpoint)
            and decision.candidate_model.contains(right.endpoint)
            and left.endpoint.query == right.endpoint.query == WITNESS_QUERY
            and left.build_identity == right.build_identity
                == decision.active_gain.build_identity == decision.candidate_gain.build_identity,
            "editable_same_corner_actual_models")
    for origin in (left, right):
        require(type(origin.raw_logits_q24) is tuple and len(origin.raw_logits_q24) >= 4
                and all(type(x) is int for x in origin.raw_logits_q24)
                and type(origin.drive_q24) is tuple and len(origin.drive_q24) == 4
                and origin.drive_q24 == tuple(max(-Q, min(Q, x))
                    for x in origin.raw_logits_q24[:4]), "editable_raw_witness_projection")
    for cell, (old, new) in enumerate(zip(left.drive_q24, right.drive_q24, strict=True)):
        if old == new:
            continue
        first, second = SUPPORTS[cell]
        delta = tuple(WITNESS[2*first+r]-WITNESS[2*second+r] for r in range(2))
        db, g, _, da, _ = LOCAL_COEFFICIENTS[cell]
        contrast = (db*delta[0]+g*delta[1], da*delta[1])
        if any(contrast):
            return cell
    return None


def verify_ready(decision, active, anchor, frontier):
    require(type(decision) is NativeDecision and decision.status == "ready"
            and decision.expected_frontier == frontier
            and decision.active_model == active.gain.model,
            "editable_native_active_frontier")
    require(decision.active_gain.model == active.gain.model
            and decision.candidate_gain.model == decision.candidate_model
            and decision.active_gain.function_digest == active.gain.function_digest
            and decision.active_gain.anchor_words == decision.candidate_gain.anchor_words
                == anchor.drive_q24
            and decision.active_gain.build_identity == decision.candidate_gain.build_identity
                == anchor.build_identity,
            "editable_complete_native_endpoint_gain_binding")
    require(0 < decision.numerator <= MAX_EDIT_NUMERATOR, "editable_uniform_active_drift_budget")
    witness = separating_cell(decision)
    require(witness is not None and type(decision.witness_cell) is int
            and decision.witness_cell == witness,
            "editable_no_proved_function_change")
    # Nonzero change at this point says nothing about fixed points or utility.
    return decision.candidate_gain, decision.numerator


def next_prefix(prefix, numerator):
    require(type(prefix) is int and type(numerator) is int
            and 0 <= prefix <= MAX_PREFIX and 0 <= numerator <= MAX_EDIT_NUMERATOR
            and prefix <= MAX_PREFIX-numerator, "editable_prefix_capacity_before_dispatch")
    return prefix+numerator


def residual(snapshot, latest, issuer):
    require(type(latest) is tuple and len(latest) == 4, "editable_latest_record_shape")
    if any(record is None for record in latest):
        return dict(available=False, passed=False, reason="not_all_cells_actually_updated",
                    new_model_calls=0, new_pair_calls=0)
    state = words(snapshot.state)
    numerators, details = [], []
    for cell, record in enumerate(latest):
        require(type(record) is Latest and record.issuer is issuer and record.cell == cell,
                "editable_actual_owned_latest_record")
        actual_map = record.executed_map
        require(1 <= record.published_at <= snapshot.transition
                and max(0, record.published_at-1-P) <= actual_map.clock < record.published_at
                and actual_map.prefix <= snapshot.prefix, "editable_latest_clock_and_prefix")
        request, response = record.pair_request, record.pair_response
        require(response.request is request
                and request.cell == cell and request.map_identity == actual_map.version.identity
                and request.local_transition == record.published_at-1
                and response.result == state[2*cell:2*cell+2]
                and record.feedback.identity == request.origin_identity
                and actual_map.version.gain.model.contains(record.feedback.endpoint),
                "editable_latest_materialized_output_and_map")
        require(type(record.indices) is tuple and len(record.indices) == 3
                and all(type(row) is tuple and len(row) == 8 for row in record.indices)
                and all(type(t) is int and max(0, record.published_at-1-D) <= t < record.published_at
                        for row in record.indices for t in row),
                "editable_latest_actual_read_clocks")
        require(encode_state(words(record.memory))[1] == record.feedback.endpoint.query,
                "editable_latest_actual_memory_query")
        distances = tuple(max(abs(x-y) for x, y in zip(state, words(old), strict=True))
                          for old in (record.values, record.features, record.memory))
        dv, df, dm = distances
        base = 96*dv+12*df+3*dm+6304
        difference = snapshot.prefix-actual_map.prefix
        numerator = 2*base+difference
        numerators.append(numerator)
        details.append(dict(cell=cell, actual_map_clock=actual_map.clock,
            actual_map_prefix=actual_map.prefix, current_prefix=snapshot.prefix,
            drift_prefix_difference=difference, distances=distances,
            numerator=numerator, latest_publication=record.published_at))
    maximum = max(numerators)
    return dict(available=True, passed=maximum <= 17*(1 << 21),
        bound=F(maximum, 34*Q), numerators=tuple(numerators), details=tuple(details),
        target=F(1, 16), feature_scope="conservative_full_vector",
        scope="current_continuous_fixed_point; not a fresh physical update comparison",
        new_model_calls=0, new_pair_calls=0)
