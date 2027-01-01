"""Original exact GapWork on an explicit paid face and this one complete model."""
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as f
from joint_bounded_dag_v1.contract import need
from rectangular_tv_gap_v1.contract import PaidFace
from rectangular_tv_gap_v1.bridge import _printable, _units, _gap_accounting
from approximate_inner_gap_v1 import CallerScope, GapInput, GapWork, compute_gap


def bind_face(problem, expected_scope, epsilon, t):
    p, k = t.p, len(problem.weights)
    indices = t.step("two_pass_paid_indices", lambda: tuple(
        i for i in range(k) if problem.paid_mask & (1 << i)), k)
    t.step("two_pass_face_domain", lambda: need(bool(indices)
        and epsilon <= Fraction(1, len(indices))
        and all(problem.weights[i] >= epsilon for i in indices),
        "PAID_FACE_EPSILON"), 2 * k + 4)

    def retain():
        p.face = PaidFace(problem.scope.model_ids, problem.paid_mask, indices,
            tuple(problem.scope.model_ids[i] for i in indices), problem.weights,
            tuple(problem.weights[i] for i in indices), epsilon)
        return p.face

    t.step("two_pass_face_binding", retain, 4 * k)
    model, scope = expected_scope.joint_model_id, expected_scope.dag_scope
    t.step("two_pass_model_label", lambda: need(_printable(model), "GAP_MODEL_LABEL"), 64)
    p.caller_scope = t.step("two_pass_caller_scope", lambda: CallerScope(
        scope.task_id, scope.law_id, model, scope.fee_catalog_id, scope.point_id, scope.epoch), 6)


def evaluate_gap(t):
    p, work, point = t.p, t.work, t.p.point
    lower_units = p.lower_units[len(p.model.nodes) - 1]
    t.step("two_pass_gap_profile", lambda: need(
        -9 * f.SCALE <= lower_units <= point.value.hi <= 0, "GAP_VALUE_PROFILE"), 4)
    lower = t.step("two_pass_lower_fraction", lambda: _units(lower_units, 9), 8)
    upper = t.step("two_pass_upper_fraction", lambda: _units(point.value.hi, 9), 8)
    lows, highs = [], []
    for index in p.face.indices:
        interval = point.gradient[index]
        lows.append(t.step("two_pass_gradient_lower", lambda: _units(interval.lo, 1),
                           8, arguments=(index,)))
        highs.append(t.step("two_pass_gradient_upper", lambda: _units(interval.hi, 1),
                            8, arguments=(index,)))

    def retain():
        p.gap_input = GapInput(p.caller_scope, Fraction(9), p.epsilon, p.face.weights,
                              lower, upper, tuple(lows), tuple(highs))
        return p.gap_input

    t.step("two_pass_gap_input", retain, 8)

    def checkpoint(stage):
        p.location = "two_pass_gap_hook/" + stage
        p.completed["gap_hook_attempts"] += 1
        work.check()
        p.completed["gap_hook_completed"] += 1

    def invoke(value):
        p.gap_work = GapWork(deadline_ns=work.deadline_ns,
                            operation_limit=128, checkpoint=checkpoint)
        p.completed["gap_public_attempts"] += 1
        result = compute_gap(value, work=p.gap_work)
        p.gap_result = result
        p.completed["gap_public_returns"] += 1
        return result

    result = t.atomic("gap22_two_pass_reserved", 128, invoke, p.gap_input)
    p.gap_outer_completed = True
    p.completed["gap_outer_returns"] += 1
    t.step("two_pass_gap_binding", lambda: need(result.source is p.gap_input
        and point.source is p.model and p.gap_input.weights is p.face.weights
        and p.gap_input.scope is p.caller_scope, "GAP_MODEL_POINT_BINDING"), 8)

    def accounting():
        p.gap_accounting = _gap_accounting(p.gap_work)
        return p.gap_accounting

    t.step("two_pass_gap_accounting", accounting, 256)
    return result
