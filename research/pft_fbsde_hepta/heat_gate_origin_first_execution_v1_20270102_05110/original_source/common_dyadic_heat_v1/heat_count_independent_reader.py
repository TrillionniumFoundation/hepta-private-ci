"""Independent post-gate posterior/count verification; no producer imports."""
import hashlib
import json
from .heat_contract_types import ParsedUpdateTask, PosteriorBackend
from .heat_contract_decode import decode_update_task, _load, _int_text
from .heat_gate_reference_codec import decode_gate_reference, validate_gate_reference
from .heat_independent_budget import require_budget, budget_for_task
from .heat_exact_posterior_oracle import (
    _row, factor_coordinates, exact_largest_remainder,
    posterior_error_numerator, backend_error_bound,
)

COUNT_SCHEMA = "hepta.heat-post-gate-counts.v1"
COUNT_FIELDS = {
    "schema", "backend", "task_sha256", "parent_sha256", "basis_sha256",
    "dataset_sha256", "gate_table_sha256", "covered_example_ids",
    "posterior_bits", "weight_bits", "total_weight_numerator",
    "count_numerators", "saved_posteriors", "accounting", "scope",
    "ideal_gaussian_source_verified", "numeric_precision_plan_verified", "native_execution",
}


def _nonnegative_text(value, bits, field, budget):
    number = _int_text(value, field, bits)
    budget.integer(number, field)
    budget.require(number >= 0, "count_numerator_sign", field, "nonnegative integer")
    return number


def _bound_record(task, gates, record, budget):
    b = require_budget(budget)
    b.require(type(task) is ParsedUpdateTask, "count_task_type", "task", "decoded task")
    validate_gate_reference(task, gates)
    b.require(b.temporary_bits <= task.limits.gate_temporary_bits and
              b.work_limit <= task.limits.gate_work_units,
              "oracle_task_budget", "budget", "must respect declared oracle budget")
    b.require(type(record) is dict and set(record) == COUNT_FIELDS,
              "count_record_keys", "record", "closed wire fields")
    expected = {
        "schema": COUNT_SCHEMA, "backend": task.backend.name.value,
        "task_sha256": task.artifact_sha256, "parent_sha256": task.model.artifact_sha256,
        "basis_sha256": task.model.basis_sha256, "dataset_sha256": task.dataset.artifact_sha256,
        "gate_table_sha256": gates.binding.gate_table_sha256,
        "scope": "conditional_on_supplied_dyadic_gate_rows",
    }
    for name, value in expected.items():
        b.require(type(record[name]) is str and record[name] == value,
                  "count_binding", name, "different bound input/objective")
    for name in ("ideal_gaussian_source_verified", "numeric_precision_plan_verified", "native_execution"):
        b.require(record[name] is False, "count_scope_upgrade", name, "not granted by this wire")
    for name, value in (("posterior_bits", task.grids.posterior_bits),
                        ("weight_bits", task.grids.weight_bits)):
        b.require(type(record[name]) is int and record[name] == value,
                  "count_grid_binding", name, "fixed common denominator")
    ids = [example.example_id for example in task.dataset.rows]
    b.require(type(record["covered_example_ids"]) is list and record["covered_example_ids"] == ids,
              "count_coverage", "examples", "include original zero-weight rows")
    total = _nonnegative_text(record["total_weight_numerator"],
                             task.limits.core_temporary_bits, "total_weight", b)
    b.require(total == task.dataset.total_weight_numerator and total > 0,
              "count_weight_binding", "Wnum", "positive original weight")
    b.require(type(record["accounting"]) is dict, "count_accounting_shape", "accounting", "opaque object")
    accounting = json.dumps(record["accounting"], ensure_ascii=True, sort_keys=True,
                            separators=(",", ":"), allow_nan=False).encode("ascii")
    b.require(len(accounting) <= 65536, "count_accounting_bytes", "accounting", "64KiB cap")
    rows = record["count_numerators"]
    b.require(type(rows) is list and len(rows) == task.model.rows,
              "count_shape", "count_numerators", "one pair per parent row")
    claimed = []
    maximum = b.mul(b.power_two(task.grids.posterior_bits), total)
    for row in rows:
        b.require(type(row) is list and len(row) == 2, "count_shape", "row", "binary pair")
        pair = tuple(_nonnegative_text(x, task.limits.core_temporary_bits, "count", b) for x in row)
        b.require(max(pair) <= maximum, "count_range", "row", "at most Qc Wnum")
        claimed.append(pair)
    saved = record["saved_posteriors"]
    b.require(type(saved) is list and len(saved) == len(task.dataset.rows),
              "saved_coverage", "posterior", "one slot per example")
    return tuple(claimed), saved, hashlib.sha256(accounting).hexdigest()


def verify_post_gate_counts(task, gates, producer_record, budget):
    """Check output math; the producer's running-cost claims remain unverified."""
    b = require_budget(budget)
    claimed, saved_rows, accounting_sha = _bound_record(task, gates, producer_record, b)
    coordinates = factor_coordinates(task.model)
    exact_backend = task.backend.name is PosteriorBackend.EXACT_COMMON_DENOMINATOR
    qc = b.power_two(task.grids.posterior_bits)
    oracle_bits = max(task.grids.posterior_bits, task.grids.gap_bits)
    qo, qw = b.power_two(oracle_bits), b.power_two(task.dataset.weight_bits)
    scale = b.power_two(oracle_bits - task.grids.posterior_bits)
    recomposed = [[0, 0] for _ in task.model.row_order]
    lower = [[0, 0] for _ in task.model.row_order]
    upper = [[0, 0] for _ in task.model.row_order]
    row_checks, positive = [], 0
    bounds = tuple(backend_error_bound(task, len(group), b) for group in coordinates)
    for index, example in enumerate(task.dataset.rows):
        saved_groups = saved_rows[index]
        if example.weight_numerator == 0:
            b.require(saved_groups is None, "zero_weight_posterior", "saved", "must be null")
            row_checks.append({"example_id": example.example_id, "zero_weight": True})
            b.reserve_evidence(256)
            continue
        positive += 1
        b.require(type(saved_groups) is list and len(saved_groups) == task.model.groups,
                  "saved_factor_shape", "saved", "one complete vector per factor")
        original = _row(task, gates, index, b)
        denominator, numerators = original["posterior_denominator"], original["posterior_numerators"]
        checks = []
        for g, group in enumerate(coordinates):
            values = saved_groups[g]
            b.require(type(values) is list and len(values) == len(group),
                      "saved_factor_shape", "saved", "all (s,k,u) coordinates")
            z = tuple(_nonnegative_text(x, task.grids.posterior_bits + 1, "saved_z", b) for x in values)
            exact = tuple(numerators[j][u] for j, u in group)
            error_num, error_den = posterior_error_numerator(
                z, exact, denominator, task.grids.posterior_bits, b)
            if exact_backend:
                wanted = exact_largest_remainder(exact, denominator, task.grids.posterior_bits, b)
                b.require(z == wanted, "exact_lr_mismatch", "saved", "independent LR and ties")
            bound = bounds[g]
            b.require(b.compare(b.mul(error_num, bound.denominator),
                                b.mul(error_den, bound.numerator)) <= 0,
                      "posterior_error_exceeded", "saved", "actual L1 exceeds profile")
            for (j, u), value in zip(group, z):
                recomposed[j][u] = b.add(recomposed[j][u], b.mul(example.weight_numerator, value))
            b.reserve_evidence(512 + (error_num.bit_length() + error_den.bit_length()) // 3)
            checks.append({"group": g, "coordinate_count": len(group),
                           "actual_l1": b.ratio(error_num, error_den),
                           "allowed_l1": bound, "actual_l1_verified": True})
        for j, pair in enumerate(numerators):
            for u, value in enumerate(pair):
                weighted = b.mul(example.weight_numerator, b.mul(qo, value))
                quotient, remainder = b.divmod(weighted, denominator)
                lower[j][u] = b.add(lower[j][u], quotient)
                upper[j][u] = b.add(upper[j][u], b.add(quotient, int(remainder != 0)))
        row_checks.append({"example_id": example.example_id, "zero_weight": False,
                           "token_numerator": original["token_numerator"],
                           "token_denominator_power": original["token_denominator_power"],
                           "groups": tuple(checks)})
        b.reserve_evidence(512 + denominator.bit_length() // 3)
    recomposed = tuple(tuple(row) for row in recomposed)
    b.require(recomposed == claimed, "count_recomposition_mismatch", "counts",
              "saved posterior and original weights do not produce Cnum")
    per_factor = b.mul(qc, task.dataset.total_weight_numerator)
    for group in coordinates:
        b.require(b.total(claimed[j][u] for j, u in group) == per_factor,
                  "count_factor_mass", "counts", "factor total must be Qc Wnum")
    error_numerator = 0
    for j, row in enumerate(claimed):
        for u, value in enumerate(row):
            scaled = b.mul(value, scale)
            error = max(abs(b.sub(scaled, lower[j][u])), abs(b.sub(upper[j][u], scaled)))
            error_numerator = b.add(error_numerator, error)
    raw_den, mean_den = b.mul(qo, qw), b.mul(qo, task.dataset.total_weight_numerator)
    b.reserve_evidence(4096 + 64 * task.model.rows)
    return {
        "schema": "hepta.heat-independent-count-review.v1", "reference_result": "verified",
        "scope": "conditional_on_supplied_dyadic_gate_rows",
        "task_sha256": task.artifact_sha256, "parent_sha256": task.model.artifact_sha256,
        "dataset_sha256": task.dataset.artifact_sha256,
        "gate_table_sha256": gates.binding.gate_table_sha256,
        "backend": task.backend.name.value, "actual_count_recomposition_verified": True,
        "exact_backend_lr_verified": exact_backend,
        "downward_saved_output_error_verified": not exact_backend,
        "producer_word_recipe_execution_verified": False,
        "producer_reported_cost_verified": False,
        "producer_accounting_sha256": accounting_sha, "count_numerators": claimed,
        "count_denominator": b.mul(qc, qw),
        "total_weight_numerator": task.dataset.total_weight_numerator,
        "oracle_count_bits": oracle_bits, "oracle_raw_count_denominator": raw_den,
        "oracle_count_lower_numerators": tuple(tuple(row) for row in lower),
        "oracle_count_upper_numerators": tuple(tuple(row) for row in upper),
        "reference_count_l1_error_upper": b.ratio(error_numerator, raw_den),
        "reference_count_l1_error_per_weight_upper": b.ratio(error_numerator, mean_den),
        "positive_weight_examples_verified": positive,
        "all_example_ids_verified": tuple(row.example_id for row in task.dataset.rows),
        "row_checks": tuple(row_checks), "ideal_gaussian_source_verified": False,
        "declared_tv_used_as_trusted_error": False, "numeric_precision_plan_verified": False,
        "source_digest_is_authenticity_proof": False, "native_execution": False,
        "economic_credit": 0, "oracle_accounting": b.record(),
    }


def verify_count_bytes(task_bytes, parent_bytes, dataset_bytes, gate_bytes, count_bytes, budget=None):
    """Reparse original bytes; no producer-certified task/counts are accepted."""
    task = decode_update_task(task_bytes, parent_bytes, dataset_bytes)
    gates = decode_gate_reference(gate_bytes, task)
    record, count_sha = _load(count_bytes, task.limits.document_bytes)
    b = budget_for_task(task) if budget is None else require_budget(budget)
    result = verify_post_gate_counts(task, gates, record, b)
    result.update(actual_count_bytes_sha256=count_sha,
                  original_byte_lengths=tuple(len(x) for x in
                      (task_bytes, parent_bytes, dataset_bytes, gate_bytes, count_bytes)),
                  actual_bytes_reparsed=True, disk_readback_performed=False)
    return result
