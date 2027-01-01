"""One bound call, explicit face embedding, original GapWork and compute_gap."""
from fractions import Fraction
from math import gcd
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from joint_bounded_score_v1.inherited_work import Work
from joint_bounded_dag_v1.contract import need
from joint_bounded_dag_v1.tracing import Trace
from rectangular_tv_joint_bounded_v1 import bound, Progress as BoundProgress
from approximate_inner_gap_v1 import CallerScope, GapInput, GapWork, compute_gap
from .contract import PaidFace, Result, Progress

GAP_RESERVATION = 128
ADAPTER_RESERVATION_BOUND = 1024


def _fresh(progress):
    if type(progress) is not Progress:
        return False
    defaults = Progress().__dict__
    return progress.__dict__.keys() == defaults.keys() and all(
        type(progress.__dict__[key]) is type(value)
        and progress.__dict__[key] == value for key, value in defaults.items())


def _epsilon(value):
    need(type(value) is Fraction, "GAP_EPSILON_TYPE")
    n, d = value.numerator, value.denominator
    need(type(n) is int and type(d) is int and d > 0, "GAP_EPSILON_INTEGER")
    need(max(abs(n).bit_length(), d.bit_length()) <= 512, "GAP_EPSILON_BITS")
    need(0 <= n <= d and gcd(abs(n), d) == 1, "GAP_EPSILON_DOMAIN")
    return value


def _printable(value):
    return (type(value) is str and 1 <= len(value) <= 64 and value.isascii()
            and all(33 <= ord(c) <= 126 for c in value))


def _units(value, magnitude):
    need(type(value) is int and abs(value) <= magnitude * fixed.SCALE,
         "P256_ENDPOINT_DOMAIN")
    return Fraction(value, fixed.SCALE)


def _gap_accounting(work):
    names = ("started_ns", "deadline_ns", "operation_limit", "public_attempts",
             "public_returns", "attempts", "completed", "checkpoint_attempts",
             "checkpoint_completed", "last_clock_ns", "expired", "status",
             "pending", "admitted_input", "provisional_result", "primary")
    return (tuple((name, getattr(work, name)) for name in names)
            + (("by_kind", tuple(sorted(work.by_kind.items()))),
               ("trace", tuple(work.trace)), ("secondary", tuple(work.secondary))))


def evaluate(problem, *, expected_scope, epsilon, work, progress):
    if not _fresh(progress):
        raise TypeError("FRESH_PROGRESS_REQUIRED")
    p = progress
    p.entered, p.source, p.expected_scope = True, problem, expected_scope
    p.epsilon, p.work = epsilon, work
    try:
        need(isinstance(work, Work), "ORIGINAL_SHARED_WORK_REQUIRED")
        work.check()
        p.work_before = work.snapshot()
        work.check()
        p.completed.update(bound_attempts=0, bound_returns=0,
            gap_public_attempts=0, gap_public_returns=0, gap_outer_returns=0,
            gap_hook_attempts=0, gap_hook_completed=0)
        t = Trace(work, p)
        p.phase = "ADMISSION"
        t.step("gap_epsilon", lambda: _epsilon(epsilon), 8)
        t.step("gap_clock_domain", lambda: need(type(work.deadline_ns) is int
            and 0 <= work.deadline_ns < 2**64, "GAP_CLOCK_DOMAIN"))
        p.bound_progress = BoundProgress()
        p.phase = "BOUND"

        def bound_call():
            p.completed["bound_attempts"] += 1
            result = bound(problem, expected_scope=expected_scope,
                           work=work, progress=p.bound_progress)
            p.bound_result = result
            p.completed["bound_returns"] += 1
            return result

        b = t.step("gap_bound", bound_call)
        p.phase = "FACE"
        t.step("gap_bound_identity", lambda: need(b.source is problem
            and b.expected_scope is expected_scope
            and b.fixed_p0.source is problem
            and b.fixed_gradient is b.fixed_p0.gradient
            and b.target == "FIXED_GRAPH_PRODUCT_OF_NODE_TV_BALLS",
            "BOUND_SOURCE_LINK"), 8)
        k = len(problem.weights)
        indices = t.step("gap_paid_indices", lambda: tuple(
            i for i in range(k) if problem.paid_mask & (1 << i)), k)
        t.step("gap_face_domain", lambda: need(bool(indices)
            and epsilon <= Fraction(1, len(indices))
            and all(problem.weights[i] >= epsilon for i in indices),
            "PAID_FACE_EPSILON"), 2 * k + 4)

        def make_face():
            p.face = PaidFace(problem.scope.model_ids, problem.paid_mask,
                indices, tuple(problem.scope.model_ids[i] for i in indices),
                problem.weights, tuple(problem.weights[i] for i in indices), epsilon)
            return p.face

        face = t.step("gap_face_binding", make_face, 4 * k)
        s = expected_scope.dag_scope
        model = expected_scope.joint_model_id
        t.step("gap_model_label", lambda: need(_printable(model),
                                               "GAP_MODEL_LABEL"), 64)
        scope = t.step("gap_caller_scope", lambda: CallerScope(
            s.task_id, s.law_id, model, s.fee_catalog_id, s.point_id, s.epoch), 6)
        t.step("gap_profile", lambda: need(fixed.SCALE == 1 << 256
            and -9 * fixed.SCALE <= b.lower_units <= b.fixed_upper_units <= 0,
            "GAP_VALUE_PROFILE"), 4)
        lower = t.step("gap_lower_fraction", lambda: _units(b.lower_units, 9), 8)
        upper = t.step("gap_upper_fraction", lambda: _units(b.fixed_upper_units, 9), 8)
        lows, highs = [], []
        for i in indices:
            interval = b.fixed_gradient[i]
            lows.append(t.step("gap_gradient_lower", lambda: _units(interval.lo, 1),
                               8, arguments=(i,)))
            highs.append(t.step("gap_gradient_upper", lambda: _units(interval.hi, 1),
                                8, arguments=(i,)))

        def make_input():
            p.gap_input = GapInput(scope, Fraction(9), epsilon, face.weights,
                                  lower, upper, tuple(lows), tuple(highs))
            return p.gap_input

        t.step("gap_input", make_input, 8)
        count = len(indices)
        def plan():
            p.planned.update(bound_calls=1, gap_calls=1,
                gap_steps=4 * count * count + 7 * count + 22,
                gap_checkpoints=2 * (4 * count * count + 7 * count + 22) + 2,
                gap_reservation=GAP_RESERVATION,
                adapter_reserved_upper_bound=ADAPTER_RESERVATION_BOUND,
                reserved_units_upper_bound=dict(b.planned)["reserved_units_upper_bound"]
                    + ADAPTER_RESERVATION_BOUND)
        t.step("gap_plan", plan, 64)
        p.phase = "GAP"

        def checkpoint(stage):
            p.location = "gap_hook/" + stage
            p.completed["gap_hook_attempts"] += 1
            work.check()
            p.completed["gap_hook_completed"] += 1

        def gap_call(value):
            p.gap_work = GapWork(deadline_ns=work.deadline_ns,
                                operation_limit=GAP_RESERVATION, checkpoint=checkpoint)
            p.completed["gap_public_attempts"] += 1
            result = compute_gap(value, work=p.gap_work)
            p.gap_result = result
            p.completed["gap_public_returns"] += 1
            return result

        result = t.atomic("gap22_reserved", GAP_RESERVATION, gap_call, p.gap_input)
        p.gap_outer_completed = True
        p.completed["gap_outer_returns"] += 1
        p.phase = "FINAL"
        t.step("gap_inner_consistency", lambda: need(
            result.inner_error_upper == b.inner_gap
            and result.source is p.gap_input, "GAP_INNER_LINK"), 8)

        def accounting():
            p.gap_accounting = _gap_accounting(p.gap_work)
            return p.gap_accounting

        t.step("gap_accounting", accounting, 256)

        def finish():
            p.provisional = Result(b, face, result, p.gap_accounting,
                tuple(sorted(p.planned.items())), tuple(sorted(p.completed.items())),
                p.work_before, work.snapshot())
            return p.provisional

        final = t.step("gap_return", finish, 64)
        p.returned, p.phase = True, "RETURNED"
        return final
    except BaseException as error:
        p.primary, p.primary_traceback = error, error.__traceback__
        raise
