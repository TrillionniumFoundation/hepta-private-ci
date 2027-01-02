"""Recompute gate origin and transport reference checks to the ideal heat field."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_contract_decode import decode_update_task
from common_dyadic_heat_v1.heat_independent_budget import require_budget, budget_for_task
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from common_dyadic_heat_v1.heat_reference_field_reader import verify_field_bytes
from .origin_rational_exp import qcmp, qmin, qmax
from .origin_reconstruct import verify_gate_origin_bytes


def _verify_ideal(task, task_bytes, parent_bytes, dataset_bytes, gate_bytes, count_bytes,
                  reader_plan_bytes, candidate_bytes, log_terms, b):
    origin = verify_gate_origin_bytes(task_bytes, parent_bytes, dataset_bytes, gate_bytes,
                                      reader_plan_bytes, budget=b)
    reference = verify_field_bytes(task_bytes, parent_bytes, dataset_bytes, gate_bytes,
                                   count_bytes, candidate_bytes, log_terms=log_terms, budget=b)
    b.require(origin["gate_table_sha256"] == reference["gate_table_sha256"] and
              origin["task_sha256"] == reference["task_sha256"] and
              origin["parent_sha256"] == reference["parent_sha256"] and
              origin["dataset_sha256"] == reference["dataset_sha256"],
              "origin_reference_binding", "originals", "same actual task,parent,data,gates")
    zero, one = Fraction(0), Fraction(1)
    qb = b.power_two(task.model.readout_bits)
    floor_product, delta = one, one
    for numerator in task.model.floor_numerators:
        value = b.ratio(numerator, qb)
        floor_product = qmul(floor_product, value, b)
        delta = qmin(delta, value, b)
    mean_eta = origin["mean_joint_tv_upper"]
    gate_count_mean = qdiv(qmul(Fraction(4 * task.model.groups), mean_eta, b), floor_product, b)
    error_mean = qadd(reference["count_review"]["reference_count_l1_error_per_weight_upper"],
                     gate_count_mean, b)
    original_weight = b.ratio(task.dataset.total_weight_numerator,
                              b.power_two(task.dataset.weight_bits))
    error_raw = qmul(original_weight, error_mean, b)
    gap_fee = qdiv(gate_count_mean, delta, b)
    old_gap = reference["reference_gap"]
    gap_lower = qmax(zero, qsub(old_gap["lower"], gap_fee, b), b)
    gap_upper = qadd(old_gap["upper"], gap_fee, b)
    gap_pass = qcmp(gap_upper, task.epsilon, b) <= 0
    gain_fee = qdiv(qmul(Fraction(2), mean_eta, b), floor_product, b)
    source_pass = origin["source_precision_sufficient"]
    gain, accepted, worse = None, False, False
    if candidate_bytes is not None:
        old_gain = reference["reference_nll_gain"]
        lower = qsub(old_gain["lower"], gain_fee, b)
        upper = qadd(old_gain["upper"], gain_fee, b)
        b.require(qcmp(lower, upper, b) <= 0,
                  "ideal_gain_interval", "gain", "ordered containing interval")
        accepted = source_pass and qcmp(lower, zero, b) > 0
        worse = qcmp(upper, zero, b) < 0
        gain = {"lower": lower, "upper": upper, "reference_to_ideal_fee": gain_fee,
                "mean_nll": True, "same_original_weights": True,
                "candidate_sha256": reference["candidate_sha256"]}
    stopped = source_pass and gap_pass
    state = "accepted_update" if accepted else "stopped_first_order" if stopped else "inconclusive"
    if accepted or stopped:
        reason = None
    elif not source_pass:
        reason = "independently_computed_gate_error_exceeds_reader_plan"
    elif candidate_bytes is None:
        reason = "current_ideal_gap_not_stopped_and_no_candidate"
    else:
        reason = "candidate_ideal_gain_lower_not_strictly_positive"
    b.reserve_evidence(8192 + sum((abs(x.numerator).bit_length() + x.denominator.bit_length()) // 3
                                 + 32 for x in (error_raw, error_mean, gap_fee, gap_lower,
                                               gap_upper, gain_fee)))
    return {
        "schema": "hepta.heat-ideal-field-review.v1",
        "task_sha256": task.artifact_sha256, "parent_sha256": task.model.artifact_sha256,
        "basis_sha256": task.model.basis_sha256, "dataset_sha256": task.dataset.artifact_sha256,
        "gate_table_sha256": origin["gate_table_sha256"],
        "actual_reader_plan_sha256": origin["reader_plan"]["actual_reader_plan_sha256"],
        "candidate_sha256": reference["candidate_sha256"],
        "scope": "ideal_gaussian_heat_field_on_bound_rational_states",
        "independent_numerical_gate_bound_verified": True,
        "source_precision_sufficient": source_pass,
        "ideal_scientific_state": state, "ideal_refusal_reason": reason,
        "ideal_update_accepted": accepted,
        "ideal_current_parent_stopped_first_order": stopped,
        "ideal_current_parent_gap": {
            "lower": gap_lower, "upper": gap_upper, "gate_fee": gap_fee,
            "parent_sha256": task.model.artifact_sha256,
            "domain": "original_fixed_binary_floor_simplexes",
            "first_order_only": True, "candidate_gap_recomputed": False,
        },
        "ideal_count_l1_error_upper": error_raw,
        "ideal_count_l1_error_per_weight_upper": error_mean,
        "gate_count_l1_error_per_weight_upper": gate_count_mean,
        "ideal_nll_gain": gain, "ideal_candidate_proved_worse": worse,
        "token_probability_floor": floor_product, "minimum_binary_floor": delta,
        "all_domain_retention_lower": reference["all_domain_retention_lower"],
        "ideal_selected_bytes": candidate_bytes if accepted else parent_bytes,
        "origin_review": origin, "reference_review": reference,
        "reference_review_original_state_preserved": True,
        "declared_tv_used_as_trusted_error": False,
        "producer_precision_plan_verified": False, "producer_recipe_execution_verified": False,
        "external_encoder_execution_verified": False, "external_data_origin_authenticated": False,
        "actual_bytes_reparsed": True, "disk_readback_performed": False,
        "global_optimality_claimed": False, "native_execution": False, "economic_credit": 0,
        "oracle_accounting": b.record(),
    }


def verify_ideal_field_bytes(task_bytes, parent_bytes, dataset_bytes, gate_bytes, count_bytes,
                             reader_plan_bytes, candidate_bytes=None, *,
                             log_terms=32, budget=None):
    """Recompute originals; no caller-supplied verified counts or TV can bypass work."""
    task = decode_update_task(task_bytes, parent_bytes, dataset_bytes)
    b = budget_for_task(task) if budget is None else require_budget(budget)
    try:
        return _verify_ideal(task, task_bytes, parent_bytes, dataset_bytes, gate_bytes,
                             count_bytes, reader_plan_bytes, candidate_bytes, log_terms, b)
    except Exception as error:
        error.origin_accounting_at_raise = b.record()
        raise
