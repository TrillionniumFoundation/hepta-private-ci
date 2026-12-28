"""One guarded block using the unchanged physical HCSN update rules."""
from fractions import Fraction as F
import time

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import HybridBlock, _intervals, _pairs


def block(worker, slot, cell, logical, executed, snapshot, cells, parameter_time,
          value_indices, feature_indices, values, features, guard, record):
    value_pairs, feature_pairs = _pairs(values), _pairs(features)
    began, cpu = time.perf_counter_ns(), time.thread_time_ns()
    row = executed.parameters.rows[cell]
    coefficients = executed.parameters.coefficients[cell]
    probability = router.probability_word(row, feature_pairs)
    weight = probability.word
    numerators = tuple(weight*value_pairs[row.support[0]][r]
                       +(Q-weight)*value_pairs[row.support[1]][r] for r in range(2))
    mixed = tuple((number+Q//2)//Q for number in numerators)
    routing_wall, routing_cpu = time.perf_counter_ns()-began, time.thread_time_ns()-cpu
    location = dict(owner=snapshot.owner_label, transition=snapshot.transition, cell=cell,
        worker=slot, updated_cells=cells, parameter_transition=parameter_time,
        value_indices=value_indices, feature_indices=feature_indices,
        value_state=values, feature_state=features,
        logical_version=logical.identity, executed_version=executed.identity,
        logical_origin=logical.origin.identity, executed_origin=executed.origin.identity,
        executed_source_set=executed.origin.authority_key.source_set,
        executed_build=executed.origin.build_identity, probability_word=weight,
        probability_interval=(str(probability.lower), str(probability.upper)),
        probability_order=probability.order, mixed_state=mixed,
        router_wall_ns=routing_wall, router_thread_cpu_ns=routing_cpu)
    record("backend_intent", location)
    if worker.quiescent() is not True:
        raise RuntimeError("backend_not_quiescent_before_dispatch")
    token = guard.dispatch("hcsn_cell", executed.identity+":"+str(cell))
    completion = "failed_confirmed_quiescent"
    try:
        result = worker.step(mixed, coefficients, location=location)
        completion = "returned"
    finally:
        if worker.quiescent() is not True:
            raise RuntimeError("backend_governed_use_not_confirmed_quiescent")
        guard.complete(token, status=completion)
    began, cpu = time.perf_counter_ns(), time.thread_time_ns()
    if (type(result) is not tuple or len(result) != 2
            or any(type(x) is not int or not 0 <= x <= Q for x in result)):
        record("backend_return_rejected", dict(cell=cell, result_type=type(result).__name__))
        raise ArithmeticError("bound_backend_state_domain")
    record("backend_return", dict(location=location, result=result))
    db, g, rb, da, ra = coefficients
    numbers = (db*mixed[0]+g*mixed[1]+rb*Q, da*mixed[1]+ra*Q)
    errors = tuple(F(result[r], Q)-F(numbers[r], Q*Q) for r in range(2))
    if any(abs(error) > F(1, 2*Q) for error in errors):
        raise ArithmeticError("bound_native_rounding_budget")
    if result != tuple((number+Q//2)//Q for number in numbers):
        raise ArithmeticError("bound_native_half_up_rule")
    intervals = _intervals(row, coefficients, probability, value_pairs)
    error = max(max(abs(F(word, Q)-lo), abs(F(word, Q)-hi))
                for word, (lo, hi) in zip(result, intervals))
    if error > router.EPSILON:
        raise ArithmeticError("bound_two_input_physical_error")
    return HybridBlock(cell, slot, probability, mixed, result, errors, intervals, error,
        routing_wall, routing_cpu, time.perf_counter_ns()-began, time.thread_time_ns()-cpu)
