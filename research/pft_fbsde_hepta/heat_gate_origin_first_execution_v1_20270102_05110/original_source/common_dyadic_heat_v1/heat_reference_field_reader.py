"""Independent actual-byte field checks for the dyadic reference objective.

Ideal heat acceptance stays inconclusive until a separate gate-source reader is
supplied. Positive reference gains are not ideal-Gaussian or native PoN claims.
"""
import hashlib
from dataclasses import replace
from fractions import Fraction

from .heat_contract_types import CandidateBytes
from .heat_contract_decode import decode_update_task, decode_candidate_layout, _load
from .heat_gate_reference_codec import decode_gate_reference
from .heat_independent_budget import require_budget, budget_for_task
from .heat_count_independent_reader import verify_post_gate_counts
from .heat_exact_posterior_oracle import _row
from .heat_reference_log_bounds import log_ratio_bounds, qadd, qmul


def _fresh_reference_gap(task, count_review, b):
    """Use freshly reconstructed count intervals, never producer gap claims."""
    bits = count_review["oracle_count_bits"]
    qg = b.power_two(task.grids.gap_bits)
    mean_den = b.mul(b.power_two(bits), task.dataset.total_weight_numerator)
    low = count_review["oracle_count_lower_numerators"]
    high = count_review["oracle_count_upper_numerators"]
    lower_total = upper_total = 0
    rows = []
    for j, (m0, m1) in enumerate(task.model.readout):
        floor = task.model.floor_numerators[task.model.row_order[j][1]]
        delta_lo = b.sub(b.mul(low[j][0], m1), b.mul(high[j][1], m0))
        delta_hi = b.sub(b.mul(high[j][0], m1), b.mul(low[j][1], m0))
        denominator = b.mul(mean_den, b.mul(m0, m1))
        distance0, distance1 = b.sub(m0, floor), b.sub(m1, floor)
        if delta_lo >= 0:
            lo_num, hi_num = b.mul(delta_lo, distance1), b.mul(delta_hi, distance1)
        elif delta_hi <= 0:
            lo_num, hi_num = b.mul(-delta_hi, distance0), b.mul(-delta_lo, distance0)
        else:
            lo_num, hi_num = 0, max(b.mul(delta_hi, distance1), b.mul(-delta_lo, distance0))
        lo, unused = b.divmod(b.mul(qg, lo_num), denominator)
        hi, remainder = b.divmod(b.mul(qg, hi_num), denominator)
        hi = b.add(hi, int(remainder != 0))
        lower_total, upper_total = b.add(lower_total, lo), b.add(upper_total, hi)
        rows.append((lo, hi))
    lower, upper = b.ratio(lower_total, qg), b.ratio(upper_total, qg)
    b.reserve_evidence(2048 + 64 * task.model.rows)
    return {
        "lower": lower, "upper": upper, "row_gap_numerators": tuple(rows),
        "common_denominator": qg, "domain": "original_fixed_binary_floor_simplexes",
        "parent_sha256": task.model.artifact_sha256,
        "fresh_current_parent_counts": True, "moving_retention_domain_used": False,
        "first_order_only": True, "global_optimality_claimed": False,
        "scope": "conditional_on_supplied_dyadic_gate_rows",
    }


def _reference_gain(task, gates, candidate_model, terms, b):
    candidate_task = replace(task, model=candidate_model)
    lower, upper, rows = Fraction(0), Fraction(0), []
    for index, example in enumerate(task.dataset.rows):
        if example.weight_numerator == 0:
            rows.append({"example_id": example.example_id, "zero_weight": True})
            continue
        parent = _row(task, gates, index, b)
        candidate = _row(candidate_task, gates, index, b)
        b.require(parent["token_denominator_power"] == candidate["token_denominator_power"],
                  "reference_denominator_changed", "candidate", "basis/grid must stay fixed")
        bounds = log_ratio_bounds(candidate["token_numerator"], parent["token_numerator"], terms, b)
        weight = b.ratio(example.weight_numerator, task.dataset.total_weight_numerator)
        lower = qadd(lower, qmul(weight, bounds["lower"], b), b)
        upper = qadd(upper, qmul(weight, bounds["upper"], b), b)
        rows.append({"example_id": example.example_id, "zero_weight": False,
                     "parent_token_numerator": parent["token_numerator"],
                     "candidate_token_numerator": candidate["token_numerator"],
                     "common_token_denominator_power": parent["token_denominator_power"],
                     "log_ratio_bounds": bounds})
        b.reserve_evidence(1024 + (parent["token_numerator"].bit_length() +
                                 candidate["token_numerator"].bit_length()) // 3)
    return {"lower": lower, "upper": upper, "mean_weights_from_original_dataset": True,
            "scope": "conditional_on_supplied_dyadic_gate_rows", "rows": tuple(rows)}


def verify_field_bytes(task_bytes, parent_bytes, dataset_bytes, gate_bytes, count_bytes,
                       candidate_bytes=None, *, log_terms=32, budget=None):
    """Verify actual serialized inputs. Disk persistence belongs to the outer run."""
    task = decode_update_task(task_bytes, parent_bytes, dataset_bytes)
    gates = decode_gate_reference(gate_bytes, task)
    record, count_sha = _load(count_bytes, task.limits.document_bytes)
    b = budget_for_task(task) if budget is None else require_budget(budget)
    review = verify_post_gate_counts(task, gates, record, b)
    gap = _fresh_reference_gap(task, review, b)
    gap_pass = b.compare(b.mul(gap["upper"].numerator, task.epsilon.denominator),
                         b.mul(task.epsilon.numerator, gap["upper"].denominator)) <= 0
    result = {
        "schema": "hepta.heat-independent-field-review.v1",
        "task_sha256": task.artifact_sha256, "parent_sha256": task.model.artifact_sha256,
        "dataset_sha256": task.dataset.artifact_sha256,
        "gate_table_sha256": gates.binding.gate_table_sha256,
        "count_bytes_sha256": count_sha,
        "count_review": review, "reference_gap": gap,
        "reference_stopped_first_order": gap_pass,
        "reference_status": "stopped_first_order" if gap_pass else "candidate_required",
        "ideal_scientific_state": "inconclusive",
        "ideal_refusal_reason": "ideal_gaussian_gate_origin_and_error_not_verified",
        "ideal_nll_gain_lower": None, "reference_nll_gain": None,
        "reference_update_accepted": False, "candidate_sha256": None,
        "all_domain_retention_lower": None,
        "reference_selected_bytes": parent_bytes, "ideal_selected_bytes": parent_bytes,
        "actual_bytes_reparsed": True, "disk_readback_performed": False,
        "external_data_origin_authenticated": False,
        "declared_tv_used_as_trusted_error": False, "ideal_gaussian_source_verified": False,
        "producer_row_solver_execution_verified": False,
        "global_optimality_claimed": False, "native_execution": False, "economic_credit": 0,
    }
    if candidate_bytes is not None:
        b.require(type(candidate_bytes) is bytes, "candidate_bytes_type", "candidate", "actual bytes")
        wrapped = CandidateBytes(task.artifact_sha256, task.model.artifact_sha256,
                                 hashlib.sha256(candidate_bytes).hexdigest(), candidate_bytes)
        layout = decode_candidate_layout(task, wrapped)
        retained = Fraction(1)
        for unused in range(task.model.groups):
            retained = qmul(retained, task.retention, b)
        gain = _reference_gain(task, gates, layout.model, log_terms, b)
        accepted = gain["lower"] > 0
        result.update(
            candidate_sha256=layout.model.artifact_sha256,
            reference_nll_gain=gain, reference_update_accepted=accepted,
            reference_status=("accepted_update" if accepted else
                              "nonincrease_verified" if gain["lower"] == 0 else "gain_inconclusive"),
            all_domain_retention_lower=retained,
            coordinate_retention_verified=True,
            reference_selected_bytes=candidate_bytes if accepted else parent_bytes,
        )
    result["oracle_accounting"] = b.record()
    return result
