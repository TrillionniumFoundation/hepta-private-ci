"""One actual host pair, using the gain of the version really dispatched."""
from fractions import Fraction as F
import time

from research.cell_federation.memory_router_adapter.epoch_records import PairRequest
from research.cell_federation.memory_router_adapter.epoch_step import execute_pair
from research.cell_federation.memory_router_adapter.records import digest, identity, require
from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import _intervals, _pairs
from .records_v1 import EPSILON, Q, S
from .views_v1 import map_view


def block(owner, lease, slot, cell, current, actual_map, invocation, opened, cells,
          indices, states, feedback, parameters, query):
    values, features, memory = states
    value_pairs, feature_pairs = _pairs(values), _pairs(features)
    began, cpu = time.monotonic_ns(), time.thread_time_ns()
    row, coefficients = parameters.rows[cell], parameters.coefficients[cell]
    probability = router.probability_word(row, feature_pairs)
    weight = probability.word
    numerators = tuple(weight*value_pairs[row.support[0]][r]
                       +(Q-weight)*value_pairs[row.support[1]][r] for r in range(2))
    mixed = tuple((number+Q//2)//Q for number in numerators)
    routing = dict(wall_ns=time.monotonic_ns()-began,
                   thread_cpu_ns=time.thread_time_ns()-cpu)
    binding = identity(dict(schema="hepta.editable-feedback.materialization.v1",
        invocation=invocation, version=actual_map.version.identity,
        actual_map_clock=actual_map.clock, actual_map_prefix=actual_map.prefix,
        anchor=current.anchor.identity, feedback=feedback.identity,
        memory_indices=indices[2], memory=memory, query=digest(query),
        parameters=parameters, cell=cell, slot=slot))
    request = PairRequest(owner._label, current.context_identity, binding,
        actual_map.version.identity, feedback.identity, feedback.build_identity,
        owner._input_scope, current.transition, opened, cell, slot, cells,
        indices[0], indices[1], current.state, values, features, mixed, coefficients)
    owner._record("editable_pair_intent", dict(request_identity=request.identity,
        request=request, enclosing_invocation=invocation, materialization=binding,
        memory_indices=indices[2], memory_state=memory, actual_map=map_view(actual_map),
        anchor=current.anchor.identity, feedback=feedback.identity,
        probability_word=weight, probability_order=probability.order,
        probability_interval=(probability.lower, probability.upper), routing_cost=routing))
    response = execute_pair(owner._workers[slot], owner._worker_tokens[slot],
        request, lease.input_guard, lease.model_guard, owner._record)
    began, cpu = time.monotonic_ns(), time.thread_time_ns()
    result = response.result
    require(type(result) is tuple and len(result) == 2
            and all(type(x) is int and 0 <= x <= Q for x in result),
            "editable_pair_return_domain")
    owner._record("editable_pair_return", dict(request=request.identity,
        response=response.identity, execution=response.execution_identity, result=result))
    db, g, rb, da, ra = coefficients
    numbers = (db*mixed[0]+g*mixed[1]+rb*Q, da*mixed[1]+ra*Q)
    errors = tuple(F(result[r], Q)-F(numbers[r], Q*Q) for r in range(2))
    require(all(abs(error) <= F(1, 2*Q) for error in errors),
            "editable_pair_rounding_bound")
    require(result == tuple((number+Q//2)//Q for number in numbers),
            "editable_pair_half_up_profile")
    intervals = _intervals(row, coefficients, probability, value_pairs)
    fixed_errors = tuple(max(abs(F(word, Q)-lo), abs(F(word, Q)-hi))
        for word, (lo, hi) in zip(result, intervals, strict=True))
    gain, row_sums = actual_map.version.gain, (db+g, da)
    memory_bounds = tuple(F(c*gain.noise[cell], 128*Q*Q*S) for c in row_sums)
    full_bounds = tuple(fixed+memory for fixed, memory
                        in zip(fixed_errors, memory_bounds, strict=True))
    native_bounds = tuple(F(gain.physical_error_numerators[2*cell+r], 128*Q*Q*S)
                          for r in range(2))
    require(all(fixed_errors[r] <= F(row_sums[r], Q*Q)+F(1, 2*Q)
                and full_bounds[r] <= native_bounds[r] <= EPSILON for r in range(2)),
            "editable_actual_old_gain_physical_error")
    return request, response, dict(probability=probability, mixed_state=mixed,
        rounding_errors=errors, fixed_drive_ideal_intervals=intervals,
        fixed_drive_errors=fixed_errors, memory_rounding_upper=memory_bounds,
        full_feedback_error_upper=full_bounds, native_physical_error_upper=native_bounds,
        gain_evidence=gain.identity, feedback_error_is_bound_not_direct_measurement=True,
        routing_cost=routing, postcheck_cost=dict(wall_ns=time.monotonic_ns()-began,
            thread_cpu_ns=time.thread_time_ns()-cpu))
