"""Reconstruct ideal heat-gate error from original rational states and model."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_contract_decode import decode_update_task
from common_dyadic_heat_v1.heat_gate_reference_codec import decode_gate_reference
from common_dyadic_heat_v1.heat_independent_budget import require_budget, budget_for_task
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from .origin_plan import decode_reader_plan
from .origin_rational_exp import (
    qcmp, qmin, qmax, total, midpoint, tv_distance, stable_exp_bounds,
)


def _product(values, budget):
    result = Fraction(1)
    for value in values:
        result = qmul(result, value, budget)
    return result


def _width(task, budget):
    model = task.model
    value = qadd(qmul(model.ell, model.ell, budget),
                 qmul(qmul(model.sigma, model.sigma, budget),
                      qsub(model.terminal_time, task.training_time, budget), budget), budget)
    budget.require(value.numerator > 0, "origin_width", "w(t)", "positive heat variance")
    return value


def _point(task, gates, index, plan, width, row_ids, budget):
    b, model, example = budget, task.model, task.dataset.rows[index]
    zero, one = Fraction(0), Fraction(1)
    twice_width = qmul(Fraction(2), width, b)
    qg = b.power_two(task.grids.gate_bits)
    largest_width = zero
    branches = {"zero_anchor": 0, "proved_tail": 0, "finite_taylor": 0}
    term_count = 0

    def exp_value(argument):
        nonlocal largest_width, term_count
        bounds = stable_exp_bounds(argument, plan["exp_bits"], b)
        largest_width = qmax(largest_width, bounds["width"], b)
        branches[bounds["branch"]] += 1
        term_count += bounds["taylor_terms"]
        return midpoint(bounds, b)

    component_shifts, component_q, component_anchor, component_tv = [], [], [], []
    smallest_anchor = one
    for s, component in enumerate(model.components):
        shifts, normalizers, anchors, distances_to_saved = [], [], [], []
        for g, factor in enumerate(component.factors):
            energies = []
            for center in factor.centers:
                squared = zero
                for local_axis, original_axis in enumerate(model.scopes[g]):
                    difference = qsub(example.inputs[original_axis], center[local_axis], b)
                    squared = qadd(squared, qmul(difference, difference, b), b)
                energies.append(qdiv(squared, twice_width, b))
            minimum = energies[0]
            for energy in energies[1:]:
                minimum = qmin(minimum, energy, b)
            shifted = tuple(qsub(energy, minimum, b) for energy in energies)
            anchor = total((mass for mass, d in zip(factor.masses, shifted)
                            if d.numerator == 0), b)
            b.require(anchor.numerator > 0, "origin_anchor", "local", "exact minimum attained")
            smallest_anchor = qmin(smallest_anchor, anchor, b)
            numerators = tuple(qmul(mass, exp_value(d), b)
                               for mass, d in zip(factor.masses, shifted))
            normalizer = total(numerators, b)
            b.require(qcmp(normalizer, anchor, b) >= 0,
                      "origin_anchor", "local_normalizer", "zero exponent preserved")
            probabilities = tuple(qdiv(value, normalizer, b) for value in numerators)
            b.require(qcmp(total(probabilities, b), one, b) == 0,
                      "origin_probability_mass", "local", "exact midpoint normalization")
            saved = tuple(b.ratio(gates.local_numerators[index][row_ids[s, g, k]], qg)
                          for k in range(len(factor.centers)))
            distances_to_saved.append(tv_distance(probabilities, saved, b))
            shifts.append(minimum); normalizers.append(normalizer); anchors.append(anchor)
        component_shifts.append(total(shifts, b))
        component_q.append(_product(normalizers, b))
        component_anchor.append(_product(anchors, b))
        component_tv.append(total(distances_to_saved, b))
    global_shift = component_shifts[0]
    for shift in component_shifts[1:]:
        global_shift = qmin(global_shift, shift, b)
    denominator_anchor = total((qmul(component.mass, anchor, b)
                                for component, anchor, shift in
                                zip(model.components, component_anchor, component_shifts)
                                if qcmp(shift, global_shift, b) == 0), b)
    b.require(denominator_anchor.numerator > 0,
              "origin_anchor", "mixture", "one component attains global minimum")
    outer = tuple(qmul(qmul(component.mass, exp_value(qsub(shift, global_shift, b)), b), q, b)
                  for component, shift, q in zip(model.components, component_shifts, component_q))
    outer_sum = total(outer, b)
    b.require(qcmp(outer_sum, denominator_anchor, b) >= 0,
              "origin_anchor", "mixture_normalizer", "both scale levels retained")
    mixture = tuple(qdiv(value, outer_sum, b) for value in outer)
    b.require(qcmp(total(mixture, b), one, b) == 0,
              "origin_probability_mass", "mixture", "exact midpoint normalization")
    saved_mixture = tuple(b.ratio(value, qg) for value in gates.mixture_numerators[index])
    mixture_tv = tv_distance(mixture, saved_mixture, b)
    local_tv = total((qmul(weight, distance, b)
                      for weight, distance in zip(saved_mixture, component_tv)), b)
    rho = qadd(mixture_tv, local_tv, b)
    amplification = qadd(qdiv(Fraction(model.groups + 1), denominator_anchor, b),
                         qdiv(Fraction(model.groups), smallest_anchor, b), b)
    eta = qmin(one, qadd(qmul(amplification, largest_width, b), rho, b), b)
    sufficient = qcmp(eta, plan["max_joint_tv"], b) <= 0
    supported_claim = qcmp(eta, gates.ideal_gate_tv_upper[index], b) <= 0
    rationals = (width, smallest_anchor, denominator_anchor, amplification,
                 largest_width, rho, eta, gates.ideal_gate_tv_upper[index])
    reserved = 3072 + sum((abs(x.numerator).bit_length() + x.denominator.bit_length()) // 3
                          + 32 for x in rationals)
    b.reserve_evidence(reserved)
    return {
        "example_id": example.example_id, "zero_weight": example.weight_numerator == 0,
        "heat_width": width, "minimum_local_anchor": smallest_anchor,
        "mixture_denominator_anchor": denominator_anchor, "amplification": amplification,
        "maximum_exp_interval_width": largest_width, "midpoint_to_saved_tv_upper": rho,
        "ideal_joint_tv_upper": eta, "source_precision_sufficient": sufficient,
        "declared_tv_upper": gates.ideal_gate_tv_upper[index],
        "declared_tv_supported_by_this_bound": supported_claim,
        "unsupported_claim_is_not_proved_false": True,
        "declared_tv_used_as_trusted_error": False,
        "exponential_branch_counts": branches, "taylor_terms_total": term_count,
    }


def _verify_parsed_origin(task, gates, reader_plan_bytes, b):
    plan = decode_reader_plan(reader_plan_bytes, task, b)
    width = _width(task, b)
    row_ids = {order: j for j, order in enumerate(task.model.row_order)}
    points, maximum, weighted = [], Fraction(0), Fraction(0)
    for index, example in enumerate(task.dataset.rows):
        point = _point(task, gates, index, plan, width, row_ids, b)
        eta = point["ideal_joint_tv_upper"]
        maximum = qmax(maximum, eta, b)
        weighted = qadd(weighted, qmul(Fraction(example.weight_numerator), eta, b), b)
        points.append(point)
    mean_eta = qdiv(weighted, Fraction(task.dataset.total_weight_numerator), b)
    enough = all(point["source_precision_sufficient"] for point in points)
    b.reserve_evidence(8192 + (mean_eta.numerator.bit_length() +
                              mean_eta.denominator.bit_length()) // 3)
    return {
        "schema": "hepta.heat-gate-origin-review.v1",
        "status": "verified_bound" if enough else "inconclusive_precision",
        "task_sha256": task.artifact_sha256, "parent_sha256": task.model.artifact_sha256,
        "basis_sha256": task.model.basis_sha256, "encoder_sha256": task.model.encoder_sha256,
        "dataset_sha256": task.dataset.artifact_sha256,
        "gate_table_sha256": gates.binding.gate_table_sha256,
        "training_time": task.training_time, "reader_plan": plan,
        "producer_precision_plan_sha256": gates.binding.precision_plan_sha256,
        "producer_plan_digest_matches_reader_plan": (
            gates.binding.precision_plan_sha256 == plan["actual_reader_plan_sha256"]),
        "actual_gate_bytes_reparsed": True, "all_original_query_rows_recomputed": True,
        "all_example_ids": gates.example_ids,
        "independent_ideal_gate_error_bound_computed": True,
        "source_precision_sufficient": enough, "maximum_joint_tv_upper": maximum,
        "mean_joint_tv_upper": mean_eta, "points": tuple(points),
        "original_weight_numerator": task.dataset.total_weight_numerator,
        "declared_tv_used_as_trusted_error": False, "disk_readback_performed": False,
        "producer_precision_plan_verified": False, "producer_recipe_execution_verified": False,
        "external_encoder_execution_verified": False, "external_data_origin_authenticated": False,
        "native_execution": False, "economic_credit": 0, "oracle_accounting": b.record(),
    }


def verify_gate_origin_bytes(task_bytes, parent_bytes, dataset_bytes, gate_bytes,
                             reader_plan_bytes, *, budget=None):
    """Recompute every original query; preserve spent budget on all later refusals."""
    task = decode_update_task(task_bytes, parent_bytes, dataset_bytes)
    gates = decode_gate_reference(gate_bytes, task)
    b = budget_for_task(task) if budget is None else require_budget(budget)
    try:
        return _verify_parsed_origin(task, gates, reader_plan_bytes, b)
    except Exception as error:
        error.origin_accounting_at_raise = b.record()
        raise
