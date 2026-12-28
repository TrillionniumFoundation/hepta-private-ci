"""One real host HCSN pair, bound to a real Memory feedback materialization."""
from fractions import Fraction as F
import time

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import _intervals, _pairs
from . import gain
from .owner_records import FEEDBACK_EPSILON
from ..epoch_records import PairRequest
from ..epoch_step import execute_pair
from ..records import digest, identity, require


def block(owner, lease, slot, cell, context, invocation, opened, cells,
          indices, states, feedback, parameters, query_bytes):
    value_indices, feature_indices, memory_indices = indices
    values, features, memory = states
    value_pairs, feature_pairs = _pairs(values), _pairs(features)
    began, cpu = time.monotonic_ns(), time.thread_time_ns()
    row, coefficients = parameters.rows[cell], parameters.coefficients[cell]
    probability = router.probability_word(row, feature_pairs)
    weight = probability.word
    numerators = tuple(weight*value_pairs[row.support[0]][r]
                       +(gain.Q-weight)*value_pairs[row.support[1]][r] for r in range(2))
    mixed = tuple((number+gain.Q//2)//gain.Q for number in numerators)
    routing = dict(wall_ns=time.monotonic_ns()-began,
                   thread_cpu_ns=time.thread_time_ns()-cpu)
    binding = identity(dict(schema="hepta.memory-feedback.materialization.v1",
        invocation=invocation, full_map=context.full_map_identity,
        anchor=context.anchor.identity, feedback=feedback.identity,
        memory_indices=memory_indices, memory_state=memory,
        actual_query_sha256=digest(query_bytes), parameters=parameters,
        selected_cell=cell, slot=slot))
    request = PairRequest(owner._label, context.identity, binding,
        context.full_map_identity, feedback.identity, feedback.build_identity,
        context.input_permit.identity, context.transition, opened, cell, slot, cells,
        value_indices, feature_indices, context.state, values, features, mixed, coefficients)
    owner._record("feedback_pair_intent", dict(request_identity=request.identity,
        request=request, enclosing_invocation=invocation, full_materialization=binding,
        memory_indices=memory_indices, memory_state=memory,
        query_sha256=digest(query_bytes), anchor=context.anchor.identity,
        feedback=feedback.identity, probability_word=weight,
        probability_order=probability.order,
        probability_interval=(probability.lower, probability.upper), routing_cost=routing))
    response = execute_pair(owner._workers[slot], owner._worker_tokens[slot],
        request, lease.input_guard, lease.model_guard, owner._record)
    began, cpu = time.monotonic_ns(), time.thread_time_ns()
    result = response.result
    require(type(result) is tuple and len(result) == 2
            and all(type(x) is int and 0 <= x <= gain.Q for x in result),
            "feedback_pair_return_domain")
    owner._record("feedback_pair_return", dict(request=request.identity,
        response=response.identity, execution=response.execution_identity, result=result))
    db, g, rb, da, ra = coefficients
    numbers = (db*mixed[0]+g*mixed[1]+rb*gain.Q, da*mixed[1]+ra*gain.Q)
    errors = tuple(F(result[r], gain.Q)-F(numbers[r], gain.Q*gain.Q) for r in range(2))
    require(all(abs(error) <= F(1, 2*gain.Q) for error in errors),
            "feedback_pair_rounding_bound")
    require(result == tuple((number+gain.Q//2)//gain.Q for number in numbers),
            "feedback_pair_half_up_profile")
    intervals = _intervals(row, coefficients, probability, value_pairs)
    fixed_drive_error = max(max(abs(F(word, gain.Q)-lo), abs(F(word, gain.Q)-hi))
                           for word, (lo, hi) in zip(result, intervals, strict=True))
    require(fixed_drive_error <= router.EPSILON, "feedback_fixed_drive_router_error")
    memory_error_bound = gain.KAPPA*owner.contract.gain_bound.coupled_noise
    total_bound = fixed_drive_error+memory_error_bound
    require(total_bound <= FEEDBACK_EPSILON, "feedback_full_mixed_input_error_bound")
    return request, response, dict(probability=probability, mixed_state=mixed,
        rounding_errors=errors, fixed_drive_ideal_intervals=intervals,
        fixed_drive_router_error=fixed_drive_error,
        memory_rounding_contribution_upper=memory_error_bound,
        full_feedback_error_bound=total_bound,
        feedback_ideal_error_is_bound_not_direct_measurement=True,
        routing_cost=routing, postcheck_cost=dict(wall_ns=time.monotonic_ns()-began,
            thread_cpu_ns=time.thread_time_ns()-cpu))
