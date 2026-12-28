"""One exact request/response-bound Cell update under both query-use guards."""
from fractions import Fraction as F
import time

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import _intervals, _pairs
from .epoch_records import PairRequest
from .records import require


def execute_pair(worker, worker_token, request, input_guard, model_guard, record):
    require(worker.quiescent() is True, "epoch_worker_not_quiescent_before_dispatch")
    dispatches, response, primary = [], None, None
    entered_worker = False
    try:
        for guard in (input_guard, model_guard):
            token = guard.dispatch("epoch_host_cell", request.identity)
            dispatches.append((guard, token))
        entered_worker = True
        response = worker.execute(request, token=worker_token)
    except BaseException as error:
        primary = error
    quiet = worker.quiescent() is True
    completion_errors = []
    if quiet:
        for guard, token in dispatches:
            try:
                guard.complete(token, status="returned" if response is not None
                               else "failed_confirmed_quiescent")
            except BaseException as error:
                completion_errors.append((type(error).__name__, str(error)[:1024]))
    if not quiet or completion_errors:
        record("pair_completion_unconfirmed", dict(request=request.identity,
            entered_worker=entered_worker, quiescent_observed=quiet,
            primary_error=None if primary is None else (type(primary).__name__, str(primary)[:1024]),
            guard_completion_errors=tuple(completion_errors)))
        error = RuntimeError("epoch_pair_governed_completion_or_recording_unconfirmed")
        if primary is not None:
            raise error from primary
        raise error
    if primary is not None:
        raise primary
    require(worker.owns_response(worker_token, request, response),
            "epoch_foreign_or_changed_response")
    return response


def block(worker, worker_token, slot, cell, context, invocation, global_sequence,
          cells, value_indices, feature_indices, values, features,
          input_guard, model_guard, record):
    version, k = context.fixed, context.transition
    value_pairs, feature_pairs = _pairs(values), _pairs(features)
    began, cpu = time.monotonic_ns(), time.thread_time_ns()
    row, coefficients = version.parameters.rows[cell], version.parameters.coefficients[cell]
    probability = router.probability_word(row, feature_pairs)
    weight = probability.word
    numerators = tuple(weight*value_pairs[row.support[0]][r]
                       +(Q-weight)*value_pairs[row.support[1]][r] for r in range(2))
    mixed = tuple((number+Q//2)//Q for number in numerators)
    routing = dict(wall_ns=time.monotonic_ns()-began,
                   thread_cpu_ns=time.thread_time_ns()-cpu)
    request = PairRequest(version.owner_label, context.identity, invocation,
        version.identity, version.origin.identity, version.origin.build_identity,
        context.input_scope_identity, k, global_sequence, cell, slot, cells,
        value_indices, feature_indices, context.state, values, features, mixed, coefficients)
    record("pair_intent", dict(request_identity=request.identity, request=request,
        probability_word=weight, probability_order=probability.order,
        probability_interval=(probability.lower, probability.upper), routing_cost=routing))
    response = execute_pair(worker, worker_token, request, input_guard, model_guard, record)
    began, cpu = time.monotonic_ns(), time.thread_time_ns()
    result = response.result
    require(type(result) is tuple and len(result) == 2
            and all(type(x) is int and 0 <= x <= Q for x in result), "epoch_pair_return_domain")
    record("pair_return", dict(request=request.identity, response=response.identity,
        execution=response.execution_identity, result=result))
    db, g, rb, da, ra = coefficients
    numbers = (db*mixed[0]+g*mixed[1]+rb*Q, da*mixed[1]+ra*Q)
    errors = tuple(F(result[r], Q)-F(numbers[r], Q*Q) for r in range(2))
    require(all(abs(error) <= F(1, 2*Q) for error in errors), "epoch_pair_rounding_bound")
    require(result == tuple((number+Q//2)//Q for number in numbers), "epoch_pair_half_up_profile")
    intervals = _intervals(row, coefficients, probability, value_pairs)
    physical_error = max(max(abs(F(word, Q)-lo), abs(F(word, Q)-hi))
                         for word, (lo, hi) in zip(result, intervals))
    require(physical_error <= router.EPSILON, "epoch_mixed_read_physical_error")
    return request, response, dict(probability=probability, mixed_state=mixed,
        rounding_errors=errors, ideal_intervals=intervals, physical_error=physical_error,
        routing_cost=routing, postcheck_cost=dict(wall_ns=time.monotonic_ns()-began,
            thread_cpu_ns=time.thread_time_ns()-cpu))
