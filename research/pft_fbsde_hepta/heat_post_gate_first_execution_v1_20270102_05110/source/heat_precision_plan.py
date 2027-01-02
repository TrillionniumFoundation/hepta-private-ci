"""Sufficient precision inequalities for the supplied dyadic reference problem.

This is a bounded rational assessment, not authenticated physical gate admission,
an execution permit, or proof that a submitted count artifact followed a recipe.
"""
from fractions import Fraction

from .heat_contract_types import ParsedUpdateTask, PosteriorBackend
from .heat_integer_budget import IntegerBudget, ArithmeticRefusal


def rational_record(value):
    if type(value) is not Fraction:
        raise ArithmeticRefusal("plan_input", "Fraction required")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 8192:
        raise ArithmeticRefusal("plan_record_budget", "rational output")
    return {"n": str(value.numerator), "d": str(value.denominator)}


def _minimum(left, right, budget):
    return left if budget.rcompare(left, right) <= 0 else right


def _reference_error(task, budget):
    rows, groups = task.model.rows, task.model.groups
    qc = budget.shift(1, task.grids.posterior_bits)
    quantization = budget.rational(budget.mul(2, rows), qc)
    if task.backend.name is PosteriorBackend.EXACT_COMMON_DENOMINATOR:
        if task.backend.parameters:
            raise ArithmeticRefusal("plan_backend", "unexpected exact parameters")
        return Fraction(0), quantization
    if task.backend.name is not PosteriorBackend.DOWNWARD_DYADIC:
        raise ArithmeticRefusal("plan_backend", "unknown backend")
    parameters = dict(task.backend.parameters)
    if set(parameters) != {"mantissa_bits", "sum_bits", "exponent_bits"}:
        raise ArithmeticRefusal("plan_backend", "downward parameter fields")
    p, ps = parameters["mantissa_bits"], parameters["sum_bits"]
    if type(p) is not int or not 2 <= p <= 256 or type(ps) is not int or not 1 <= ps <= 256:
        raise ArithmeticRefusal("plan_backend", "mantissa/sum bits")
    qs = budget.shift(1, ps)
    u = budget.rational(1, budget.shift(1, p - 1))
    operations = budget.add(budget.mul(2, groups), 4)
    first = budget.rmul(budget.rational(budget.mul(budget.mul(2, groups), operations)), u)
    scale = budget.rational(budget.mul(8, rows), qs)
    return budget.radd(first, scale), quantization


def assess_reference_precision(task, work_limit=None):
    """Evaluate sufficient inequalities for the reference; never upgrade source trust."""
    if type(task) is not ParsedUpdateTask:
        raise ArithmeticRefusal("plan_input", "decoded task")
    allowed = task.limits.core_work_units if work_limit is None else work_limit
    if type(allowed) is not int or not 1 <= allowed <= task.limits.core_work_units:
        raise ArithmeticRefusal("plan_input", "work cap must not exceed task limit")
    budget = IntegerBudget(task.limits.core_temporary_bits, allowed)
    try:
        budget.charge("reference_precision_api")
        one, half = Fraction(1), Fraction(1, 2)
        qb = budget.shift(1, task.model.readout_bits)
        delta = budget.rational(min(task.model.floor_numerators), qb)
        sstar, log_upper_int = one, 0
        for floor in task.model.floor_numerators:
            budget.integer(floor, "floor", True)
            if not 0 < floor < qb // 2:
                raise ArithmeticRefusal("plan_floor", "positive binary floor below one half")
            sstar = budget.rmul(sstar, budget.rational(floor, qb))
            # ln(Qb/f) <= ceil(log2(Qb/f)); only exact integer bit lengths used.
            term = task.model.readout_bits - floor.bit_length() + 1
            log_upper_int = budget.add(log_upper_int, term)
        log_upper = budget.rational(log_upper_int)
        epsilon = budget.checked_fraction(task.epsilon)
        c = budget.checked_fraction(task.retention)
        kappa = budget.checked_fraction(task.prox_weight)
        if epsilon <= 0 or not 0 < c < 1 or kappa < 0:
            raise ArithmeticRefusal("plan_parameter", "epsilon/c/kappa")
        one_plus = budget.radd(one, kappa)
        curvature = budget.rdiv(
            budget.rmul(budget.rational(2 * task.model.groups), one_plus),
            budget.rmul(delta, delta))
        epsilon_half = budget.rmul(half, epsilon)
        first = budget.rmul(budget.rsub(one, c), epsilon_half)
        second = budget.rdiv(budget.rmul(epsilon_half, epsilon_half), curvature)
        gain_d = budget.rmul(half, _minimum(first, second, budget))
        count_limit_a = budget.rdiv(budget.rmul(delta, epsilon), Fraction(8))
        count_limit_b = budget.rdiv(
            gain_d, budget.rmul(Fraction(4), budget.rmul(one_plus, log_upper)))
        count_limit = _minimum(count_limit_a, count_limit_b, budget)
        backend_error, quant_error = _reference_error(task, budget)
        count_error = budget.radd(backend_error, quant_error)
        save_error = budget.rdiv(
            budget.rmul(one_plus, Fraction(task.model.groups)),
            budget.rmul(delta, budget.rational(qb)))
        gap_grid_error = budget.rational(task.model.rows, budget.shift(1, task.grids.gap_bits))
        checks = {
            "reference_count_error_within_e_star": budget.rcompare(count_error, count_limit) <= 0,
            "saved_proxy_error_within_d_quarter":
                budget.rcompare(save_error, budget.rmul(gain_d, Fraction(1, 4))) <= 0,
            "gap_grid_error_within_epsilon_eighth":
                budget.rcompare(gap_grid_error, budget.rmul(epsilon, Fraction(1, 8))) <= 0,
        }
        update_bound = budget.rdiv(budget.rmul(Fraction(2), log_upper), gain_d)
        maximum_updates, unused = budget.divmod(update_bound.numerator, update_bound.denominator)
        values = {
            "delta_min": delta, "token_floor_product": sstar,
            "log_objective_upper": log_upper, "curvature_upper": curvature,
            "d_epsilon_half": gain_d, "e_star": count_limit,
            "backend_l1_per_weight_upper": backend_error,
            "count_rounding_l1_per_weight_upper": quant_error,
            "reference_count_l1_per_weight_upper": count_error,
            "saved_proxy_error_per_weight_upper": save_error,
            "gap_grid_width_upper": gap_grid_error,
            "conditional_gain_floor": budget.rmul(gain_d, half),
        }
        return {
            "schema": "hepta.heat-reference-precision-assessment.v1",
            "task_sha256": task.artifact_sha256,
            "reference": "supplied_dyadic_gate_rows",
            "rational_bounds": {key: rational_record(value) for key, value in values.items()},
            "sufficient_inequalities": checks,
            "sufficient_inequalities_satisfied": all(checks.values()),
            "conditional_maximum_adopted_updates": str(maximum_updates),
            "conditional_final_gap_check_additional": True,
            "requires_validated_recipe_and_independent_evidence": True,
            "fixed_first_order_objective_only": True,
            "ideal_gaussian_source_verified": False,
            "numeric_precision_plan_verified": False,
            "execution_permitted_by_this_assessment": False,
            "global_optimality_claim": False, "native_execution": False,
            "accounting": budget.record(),
        }
    except Exception as exc:
        exc.integer_accounting = budget.record()
        raise

