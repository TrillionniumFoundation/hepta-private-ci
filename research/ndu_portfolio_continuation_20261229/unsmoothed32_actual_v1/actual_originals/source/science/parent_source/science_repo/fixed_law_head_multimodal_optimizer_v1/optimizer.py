"""Finite support enumeration with interval Frank-Wolfe bounds and one shared budget."""
from dataclasses import dataclass
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as f
from .contract import FLOOR, MAX_EVALUATIONS, validate
from .control import Work, BudgetStop
from .interval_math import Arithmetic
from .evaluation import enclose


def _ratio(value):
    return None if value is None else [str(value.numerator), str(value.denominator)]


@dataclass(frozen=True)
class PointBound:
    evaluation: object
    lower: Fraction
    tangent_upper: Fraction
    upper: Fraction
    gradient_center: tuple
    gradient_error_inf: Fraction
    fw_linear_upper: Fraction

    def record(self):
        return dict(evaluation=self.evaluation.record(), lower=_ratio(self.lower),
            tangent_upper=_ratio(self.tangent_upper), upper=_ratio(self.upper),
            gradient_center=[_ratio(x) for x in self.gradient_center],
            gradient_error_inf=_ratio(self.gradient_error_inf),
            fw_linear_upper=_ratio(self.fw_linear_upper))


def _point_bound(evaluation, work):
    weights, gradient = evaluation.weights, evaluation.gradient
    vertices = [i for i in range(len(weights)) if evaluation.mask & (1 << i)]
    candidates = []
    for i in vertices:
        work.check()
        value = (1 - weights[i]) * Fraction(gradient[i].hi, f.SCALE)
        for j in range(len(weights)):
            if j != i:
                value -= weights[j] * Fraction(gradient[j].lo, f.SCALE)
        candidates.append(value)
    gap = max(candidates)
    if gap < 0:
        raise ArithmeticError("simplex linear upper bound became negative")
    lower = Fraction(evaluation.value.lo, f.SCALE)
    raw_upper = Fraction(evaluation.value.hi, f.SCALE) + gap
    center = tuple(Fraction(x.lo + x.hi, 2 * f.SCALE) for x in gradient)
    error = max(Fraction(x.hi - x.lo, 2 * f.SCALE) for x in gradient)
    return PointBound(evaluation, lower, raw_upper, min(Fraction(0), raw_upper),
                      center, error, gap)


def _result(problem, states, history, status, work):
    completed = [s["best"] for s in states if s["best"] is not None]
    chosen = None if not completed else max(completed, key=lambda x: x.lower)
    lower = None if chosen is None else chosen.lower
    upper = max(s["upper"] for s in states)
    if lower is not None and lower > upper:
        raise ArithmeticError("inconsistent global objective enclosure")
    return dict(schema="fixed-law-head-multimodal-optimizer.v1", status=status,
        declared_input=problem.record(), task_id=problem.task_id, law_id=problem.law_id,
        fee_catalog_id=problem.fee_catalog_id, utility_id=problem.utility_id,
        utility_coefficients_optimized=False,
        declared_probability_floor=_ratio(FLOOR), producer_binding_verified=False,
        source_word_transfer_error=None, ideal_head_error=None,
        selected=None if chosen is None else chosen.record(),
        global_lower=_ratio(lower), global_upper=_ratio(upper),
        gap=None if lower is None else _ratio(upper - lower),
        support_bounds=[dict(mask=s["support"].mask, upper=_ratio(s["upper"]),
            lower=None if s["best"] is None else _ratio(s["best"].lower),
            completed=s["completed"]) for s in states],
        completed_points=[x.record() for x in history], completed_evaluations=len(history),
        work=work.snapshot(), profile_words=dict(f.PROFILE_WORDS),
        objective_scope="DECLARED_PAIRED_DAG_AND_PAID_MODEL_BUNDLE_CATALOG",
        information_scope=problem.information_scope, natural_calibration_error=None,
        actual_online_planning_fee=None, actual_model_invocations=0,
        execution_permission="DENY_ALL")


def _finish(problem, states, history, status, work):
    result = _result(problem, states, history, status, work)
    try:
        work.check()
    except BaseException as primary:
        try:
            primary.optimizer_partial = result
        except BaseException:
            pass
        raise
    result["work"] = work.snapshot()
    return result


def optimize(problem, *, tolerance, max_evaluations=MAX_EVALUATIONS,
             operation_limit=80_000_000, deadline_ns):
    work = Work(operation_limit, deadline_ns)
    states, history, pending = None, [], None
    try:
        k = validate(problem, work)
        if (type(tolerance) is not Fraction or tolerance <= 0
                or abs(tolerance.numerator).bit_length() > 64
                or tolerance.denominator.bit_length() > 64):
            raise ValueError("positive exact tolerance of at most 64 bits required")
        if type(max_evaluations) is not int or not 0 <= max_evaluations <= MAX_EVALUATIONS:
            raise ValueError("evaluation cap outside [0,8]")
        states = []
        for support in problem.supports:
            members = [i for i in range(k) if support.mask & (1 << i)]
            weights = tuple(Fraction(1, len(members)) if i in members else Fraction(0)
                            for i in range(k))
            states.append(dict(support=support, members=members, weights=weights,
                               completed=0, best=None, upper=Fraction(0)))
        arithmetic, cursor = Arithmetic(work), 0
        try:
            while len(history) < max_evaluations:
                work.check()
                state = states[cursor % len(states)]
                work.take("point_bound_reserved", 128)
                pending = enclose(problem, state["support"], state["weights"], k, arithmetic)
                bound = _point_bound(pending, work)
                if bound.lower > bound.upper:
                    raise ArithmeticError("inconsistent same-point enclosure")
                new_upper = min(state["upper"], bound.upper)
                best = bound if state["best"] is None or bound.lower > state["best"].lower else state["best"]
                if best.lower > new_upper:
                    raise ArithmeticError("inconsistent per-support enclosure")
                state["upper"], state["best"] = new_upper, best
                state["completed"] += 1
                history.append(bound)
                pending = None
                lower = max(s["best"].lower for s in states if s["best"] is not None)
                if max(s["upper"] for s in states) - lower <= tolerance:
                    return _finish(problem, states, history, "GAP_REACHED", work)
                work.take("frank_wolfe_update")
                vertex = max(state["members"],
                             key=lambda i: bound.gradient_center[i])
                step = Fraction(2, state["completed"] + 2)
                state["weights"] = tuple((1 - step) * w + (step if i == vertex else 0)
                                         for i, w in enumerate(state["weights"]))
                cursor += 1
            return _finish(problem, states, history, "EVALUATION_LIMIT", work)
        except BudgetStop:
            return _finish(problem, states, history, "RESERVATION_LIMIT", work)
    except BaseException as primary:
        try:
            primary.optimizer_work = work.snapshot()
            if states is not None:
                partial = _result(problem, states, history, "FAILED", work)
                partial["uncommitted_evaluation"] = None if pending is None else pending.record()
                primary.optimizer_partial = partial
        except BaseException:
            pass
        raise


def evaluate_at(problem, *, mask, weights, operation_limit=80_000_000, deadline_ns):
    work = Work(operation_limit, deadline_ns)
    point = None
    try:
        k = validate(problem, work)
        if type(mask) is not int:
            raise TypeError("exact support mask required")
        support = next((s for s in problem.supports if s.mask == mask), None)
        if support is None:
            raise ValueError("point support is absent from the declared legal catalog")
        work.take("point_bound_reserved", 128)
        point = enclose(problem, support, weights, k, Arithmetic(work))
        bound = _point_bound(point, work)
        result = dict(schema="fixed-law-head-multimodal-point.v1", point=bound.record(),
            declared_input=problem.record(), bound_scope="ONE_DECLARED_PAID_MODEL_BUNDLE_FACE",
            utility_coefficients_optimized=False,
            declared_probability_floor=_ratio(FLOOR), producer_binding_verified=False,
            source_word_transfer_error=None, ideal_head_error=None,
            profile_words=dict(f.PROFILE_WORDS), actual_online_planning_fee=None,
            natural_calibration_error=None, execution_permission="DENY_ALL")
        work.check()
        result["work"] = work.snapshot()
        return result
    except BaseException as primary:
        try:
            primary.optimizer_work = work.snapshot()
            primary.returned_evaluation = None if point is None else point.record()
        except BaseException:
            pass
        raise
