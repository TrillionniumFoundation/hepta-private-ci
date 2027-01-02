"""Binary row proposal and saved-count gap; neither verifies count origin."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

from .heat_contract_types import ParsedUpdateTask, CandidateBytes
from .heat_contract_decode import _load, decode_candidate_layout
from .heat_integer_budget import IntegerBudget, ArithmeticRefusal
from .heat_word_posterior import RawCountResult


@dataclass(frozen=True)
class RowProposal:
    readout: tuple
    rows: tuple
    accounting: dict
    count_origin_verified: bool = False
    ideal_objective_verified: bool = False
    native_execution: bool = False


def _budget(task, work_limit):
    if type(task) is not ParsedUpdateTask:
        raise ArithmeticRefusal("row_input", "decoded task")
    allowed = task.limits.core_work_units if work_limit is None else work_limit
    if type(allowed) is not int or not 1 <= allowed <= task.limits.core_work_units:
        raise ArithmeticRefusal("row_input", "work cap must not exceed task limit")
    return IntegerBudget(task.limits.core_temporary_bits, allowed)


def _validate_counts(task, counts, budget):
    if type(counts) is not RawCountResult:
        raise ArithmeticRefusal("row_input", "RawCountResult required")
    expected = {
        "task_sha256": task.artifact_sha256,
        "parent_sha256": task.model.artifact_sha256,
        "basis_sha256": task.model.basis_sha256,
        "dataset_sha256": task.dataset.artifact_sha256,
        "backend": task.backend.name.value,
        "posterior_bits": task.grids.posterior_bits,
        "weight_bits": task.grids.weight_bits,
        "total_weight_numerator": task.dataset.total_weight_numerator,
        "covered_example_ids": tuple(x.example_id for x in task.dataset.rows),
    }
    if any(getattr(counts, key) != value for key, value in expected.items()):
        raise ArithmeticRefusal("row_count_binding", "identity/grid/coverage/weight")
    if (counts.scope != "conditional_on_supplied_dyadic_gate_rows" or
            counts.ideal_gaussian_source_verified is not False or
            counts.numeric_precision_plan_verified is not False or
            counts.native_execution is not False):
        raise ArithmeticRefusal("row_count_scope", "unsupported source claim")
    if type(counts.count_numerators) is not tuple or len(counts.count_numerators) != task.model.rows:
        raise ArithmeticRefusal("row_count_shape", "one pair per latent row")
    maximum = budget.shift(task.dataset.total_weight_numerator, task.grids.posterior_bits)
    totals = [0] * task.model.groups
    for j, pair in enumerate(counts.count_numerators):
        if type(pair) is not tuple or len(pair) != 2:
            raise ArithmeticRefusal("row_count_shape", "count pair")
        for value in pair:
            budget.integer(value, "count", True)
            if value > maximum:
                raise ArithmeticRefusal("row_count_mass", "single count exceeds Qc Wnum")
            g = task.model.row_order[j][1]
            totals[g] = budget.add(totals[g], value)
            if totals[g] > maximum:
                raise ArithmeticRefusal("row_count_mass", "factor overflow")
    if any(value != maximum for value in totals):
        raise ArithmeticRefusal("row_count_mass", "each factor must total Qc Wnum")
    return maximum


def _ceil_ratio(numerator, denominator, budget):
    value, remainder = budget.divmod(numerator, denominator)
    return budget.add(value, 1) if remainder else value


def _nearest_even(numerator, denominator, budget):
    value, remainder = budget.divmod(numerator, denominator)
    comparison = budget.compare(budget.mul(2, remainder), denominator)
    if comparison > 0 or (comparison == 0 and value % 2):
        value = budget.add(value, 1)
    return value


def _row(parent, raw, floor, qb, c, kappa, budget):
    """Exact rational optimum, then nearest-even and integer feasible clipping."""
    for value in parent + raw + (floor, qb):
        budget.integer(value, "binary row", True)
    if budget.total(parent) != qb or min(parent) < floor or floor <= 0:
        raise ArithmeticRefusal("row_parent", "simplex/floor")
    cn, cd = c.numerator, c.denominator
    kn, kd = kappa.numerator, kappa.denominator
    for value in (cn, cd, kn, kd):
        budget.integer(value, "row parameter", True)
    if not 0 < cn < cd or kn < 0 or kd <= 0:
        raise ArithmeticRefusal("row_parameter", "c/kappa")
    lo = max(floor, _ceil_ratio(budget.mul(cn, parent[1]), cd, budget))
    hi = budget.sub(qb, max(floor, _ceil_ratio(budget.mul(cn, parent[0]), cd, budget)))
    if not lo <= parent[1] <= hi:
        raise ArithmeticRefusal("row_feasibility", "parent must anchor the grid interval")
    count_mass = budget.total(raw)
    if count_mass == 0:
        return parent, {"zero_count_row_preserved": True,
                        "lower_one": str(lo), "upper_one": str(hi)}
    coefficients = []
    for value, old in zip(raw, parent):
        raw_part = budget.mul(budget.mul(value, qb), kd)
        prox_part = budget.mul(budget.mul(kn, count_mass), old)
        coefficients.append(budget.add(raw_part, prox_part))
    mass = budget.total(coefficients)
    if mass <= 0:
        raise ArithmeticRefusal("row_coefficients", "positive count must give positive mass")
    numerator = budget.mul(qb, coefficients[1])
    unconstrained = _nearest_even(numerator, mass, budget)
    one = min(hi, max(lo, unconstrained))
    saved = (budget.sub(qb, one), one)
    for old, value in zip(parent, saved):
        if value < floor or budget.compare(budget.mul(cd, value), budget.mul(cn, old)) < 0:
            raise ArithmeticRefusal("row_save_constraint", "floor or cP violated")
    return saved, {
        "zero_count_row_preserved": False,
        "integer_coefficients": [str(x) for x in coefficients],
        "lower_one": str(lo), "upper_one": str(hi),
        "unconstrained_nearest_even_one": str(unconstrained),
        "saved_one": str(one),
        "algorithm": "nearest_even_unconstrained_then_clip_grid_interval",
    }


def propose_rows(task, counts, work_limit=None):
    budget = _budget(task, work_limit)
    try:
        budget.charge("row_proposal_api")
        _validate_counts(task, counts, budget)
        qb = budget.shift(1, task.model.readout_bits)
        readout, records = [], []
        for j, (parent, raw) in enumerate(zip(task.model.readout, counts.count_numerators)):
            budget.charge("binary_row")
            floor = task.model.floor_numerators[task.model.row_order[j][1]]
            saved, record = _row(parent, raw, floor, qb, task.retention,
                                 task.prox_weight, budget)
            readout.append(saved)
            records.append(record)
        return RowProposal(tuple(readout), tuple(records), budget.record())
    except Exception as exc:
        exc.integer_accounting = budget.record()
        raise


def serialize_candidate(task, parent_bytes, proposal):
    """Bind exact parent bytes, preserve basis, save and reread actual candidate."""
    if type(task) is not ParsedUpdateTask or type(proposal) is not RowProposal:
        raise ArithmeticRefusal("candidate_input", "task and row proposal required")
    if (proposal.count_origin_verified is not False or
            proposal.ideal_objective_verified is not False or proposal.native_execution is not False):
        raise ArithmeticRefusal("candidate_scope", "writer cannot grant scientific acceptance")
    try:
        parent, digest = _load(parent_bytes, task.limits.document_bytes)
        if digest != task.model.artifact_sha256:
            raise ArithmeticRefusal("candidate_parent_binding", "exact original parent bytes")
        if len(proposal.readout) != task.model.rows:
            raise ArithmeticRefusal("candidate_shape", "one row per latent row")
        qb = 1 << task.model.readout_bits
        for pair in proposal.readout:
            if type(pair) is not tuple or len(pair) != 2:
                raise ArithmeticRefusal("candidate_shape", "pair")
            if any(type(value) is not int or not 0 <= value <= qb for value in pair):
                raise ArithmeticRefusal("candidate_value", "bounded numerator")
        parent["readout"] = [[str(x) for x in row] for row in proposal.readout]
        raw = json.dumps(parent, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(raw) > task.limits.document_bytes:
            raise ArithmeticRefusal("candidate_byte_budget", "candidate exceeds task cap")
        candidate = CandidateBytes(task.artifact_sha256, task.model.artifact_sha256,
                                   hashlib.sha256(raw).hexdigest(), raw)
        decode_candidate_layout(task, candidate)
        return candidate
    except Exception as exc:
        exc.completed_row_accounting = proposal.accounting
        raise


def saved_count_gap(task, counts, work_limit=None):
    """Outward gap for saved counts. Fresh-reference and ideal errors not included."""
    budget = _budget(task, work_limit)
    try:
        budget.charge("saved_count_gap_api")
        common = _validate_counts(task, counts, budget)
        qgap = budget.shift(1, task.grids.gap_bits)
        lower_num = upper_num = 0
        for j, ((m0, m1), (c0, c1)) in enumerate(zip(task.model.readout, counts.count_numerators)):
            budget.charge("binary_gap_row")
            floor = task.model.floor_numerators[task.model.row_order[j][1]]
            delta = budget.sub(budget.mul(c0, m1), budget.mul(c1, m0))
            distance = budget.sub(m1 if delta >= 0 else m0, floor)
            numerator = budget.mul(abs(delta), distance)
            denominator = budget.mul(budget.mul(common, m0), m1)
            row_lo, remainder = budget.divmod(budget.mul(qgap, numerator), denominator)
            row_hi = budget.add(row_lo, 1) if remainder else row_lo
            lower_num = budget.add(lower_num, row_lo)
            upper_num = budget.add(upper_num, row_hi)
        return {
            "schema": "hepta.heat-saved-count-gap.v1",
            "task_sha256": task.artifact_sha256,
            "parent_sha256": task.model.artifact_sha256,
            "gap_bits": task.grids.gap_bits,
            "lower_numerator": str(lower_num), "upper_numerator": str(upper_num),
            "scope": "saved_quantized_counts_only",
            "domain": "fixed_binary_row_floor_product",
            "count_origin_verified": False, "reference_count_error_included": False,
            "ideal_gaussian_source_verified": False,
            "global_optimality_claim": False, "native_execution": False,
            "accounting": budget.record(),
        }
    except Exception as exc:
        exc.integer_accounting = budget.record()
        raise

