"""Re-evaluate one complete feasible P0; keep both value/gradient/Gap pairs."""
from fractions import Fraction
from joint_bounded_score_v1.inherited_work import Work
from joint_bounded_dag_v1.contract import Progress as FixedProgress, need
from joint_bounded_dag_v1.tracing import Trace
from tv104_joint_bounded_dag_v1 import evaluate as evaluate_fixed, ScoreLeaf
from rectangular_tv_gap_v1 import evaluate as baseline_evaluate, Progress as BaselineProgress
from rectangular_tv_gap_v1.bridge import _units, _gap_accounting
from approximate_inner_gap_v1 import GapInput, GapWork, compute_gap
from .contract import Result, Progress, ModelPoint
from .model import assemble


def _fresh(progress):
    if type(progress) is not Progress:
        return False
    defaults = Progress().__dict__
    return progress.__dict__.keys() == defaults.keys() and all(
        type(progress.__dict__[key]) is type(value)
        and progress.__dict__[key] == value for key, value in defaults.items())



def _less(left, right):
    need(type(left) is Fraction and type(right) is Fraction, "SELECTION_FRACTION")
    need(max(abs(left.numerator).bit_length(), left.denominator.bit_length(),
             abs(right.numerator).bit_length(), right.denominator.bit_length())
         <= 2048, "SELECTION_BITS")
    return left < right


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
        p.completed.update(baseline_attempts=0, baseline_returns=0,
            reevaluation_attempts=0, reevaluation_returns=0,
            gap_public_attempts=0, gap_public_returns=0, gap_outer_returns=0,
            gap_hook_attempts=0, gap_hook_completed=0)
        t = Trace(work, p)
        p.phase = "BASELINE"
        p.baseline_progress = BaselineProgress()

        def base_call():
            p.completed["baseline_attempts"] += 1
            result = baseline_evaluate(problem, expected_scope=expected_scope,
                epsilon=epsilon, work=work, progress=p.baseline_progress)
            p.baseline = result
            p.completed["baseline_returns"] += 1
            return result

        base = t.step("refine_baseline", base_call)
        original_plan = dict(base.bound.fixed_p0.planned)
        n, edges = original_plan["nodes"], original_plan["edges"]

        def plan():
            p.planned.update(baseline_calls=1, extra_complete_P0_calls=1,
                extra_leaf_calls=original_plan["leaf_calls"],
                extra_backups=original_plan["backups"],
                extra_row_enclose=original_plan["tv_rows"],
                extra_gap_calls=1, extra_gap_reservation=128,
                extra_metadata_upper=4096 + 64 * n + 32 * edges,
                reserved_units_upper_bound=dict(base.planned)["reserved_units_upper_bound"]
                    + original_plan["reserved_units_upper_bound"]
                    + 4096 + 64 * n + 32 * edges)
        t.step("refine_plan", plan, 64)

        def lower_records():
            state, records = p.baseline_progress.bound_progress, []
            for i, node in enumerate(problem.nodes):
                interval = (state.leaves[i].value_interval if type(node) is ScoreLeaf
                            else state.node_records[i]["inverse"])
                need(interval.lo == base.bound.lower_nodes[i], "LOWER_ENCLOSURE_LINK")
                children = () if type(node) is ScoreLeaf else node.children
                records.append((i, children, interval.lo, interval.hi))
            return tuple(records)
        lower_enclosures = t.step("refine_lower_enclosures", lower_records, 8 * n)
        p.phase = "COMPLETE_MODEL"
        model = assemble(base, t)
        candidate = model.problem
        t.step("refine_same_point_and_fees", lambda: need(
            candidate.binding is problem.binding and candidate.weights is problem.weights
            and candidate.gamma == problem.gamma and candidate.eta is problem.eta
            and candidate.paid_mask == problem.paid_mask and candidate.fees is problem.fees,
            "POINT_FEE_SCOPE_CHANGED"), 8)
        p.reevaluation_progress = FixedProgress()
        p.phase = "REEVALUATION"

        def reestimate():
            p.completed["reevaluation_attempts"] += 1
            result = evaluate_fixed(candidate, expected_scope=expected_scope,
                work=work, progress=p.reevaluation_progress)
            p.reevaluation = result
            p.completed["reevaluation_returns"] += 1
            return result

        point = t.step("refine_complete_P0", reestimate)
        t.step("refine_evaluation_source", lambda: need(point.source is candidate
            and tuple(i for i, _ in point.tv_laws)
                == tuple(row.node_index for row in model.row_selections),
            "REEVALUATED_MODEL_SOURCE"), 8 + 2 * len(model.row_selections))
        original_input = base.gap.source
        upper = t.step("refine_upper_fraction", lambda: _units(point.value.hi, 9), 8)
        lows, highs = [], []
        for i in base.face.indices:
            interval = point.gradient[i]
            lows.append(t.step("refine_gradient_lower", lambda: _units(interval.lo, 1),
                               8, arguments=(i,)))
            highs.append(t.step("refine_gradient_upper", lambda: _units(interval.hi, 1),
                                8, arguments=(i,)))

        def make_input():
            p.gap_input = GapInput(original_input.scope, original_input.payoff_range,
                original_input.epsilon, original_input.weights, original_input.value_lower,
                upper, tuple(lows), tuple(highs))
            return p.gap_input
        t.step("refine_gap_input", make_input, 8)
        p.phase = "REFINED_GAP"

        def checkpoint(stage):
            p.location = "refined_gap_hook/" + stage
            p.completed["gap_hook_attempts"] += 1
            work.check()
            p.completed["gap_hook_completed"] += 1

        def gap_call(value):
            p.gap_work = GapWork(deadline_ns=work.deadline_ns,
                                operation_limit=128, checkpoint=checkpoint)
            p.completed["gap_public_attempts"] += 1
            result = compute_gap(value, work=p.gap_work)
            p.gap_result = result
            p.completed["gap_public_returns"] += 1
            return result

        gap = t.atomic("gap22_refined_reserved", 128, gap_call, p.gap_input)
        p.gap_outer_completed = True
        p.completed["gap_outer_returns"] += 1
        t.step("refine_gap_binding", lambda: need(gap.source is p.gap_input
            and gap.source.value_lower == original_input.value_lower
            and gap.source.weights is original_input.weights, "REFINED_GAP_SOURCE"), 8)
        p.phase = "SELECT"

        def retain():
            p.gap_accounting = _gap_accounting(p.gap_work)
            return (ModelPoint("INITIAL_COMPLETE_P0", base.bound.fixed_p0,
                              base.gap, base.gap_accounting),
                    ModelPoint("COMPLETE_LOWER_ENDPOINT_ROW_MODEL", point,
                              gap, p.gap_accounting))
        points = t.step("refine_paired_records", retain, 256)
        inner_index = t.step("refine_min_inner", lambda:
            1 if _less(gap.inner_error_upper, base.gap.inner_error_upper) else 0, 8)
        gap_index = t.step("refine_min_gap", lambda:
            1 if _less(gap.gap_upper, base.gap.gap_upper) else 0, 8)

        def finish():
            inner, chosen = points[inner_index].gap, points[gap_index].gap
            p.provisional = Result(base, model, lower_enclosures, points, inner_index,
                inner.inner_error_upper, gap_index, chosen.gap_upper,
                chosen.value_upper, tuple(sorted(p.planned.items())),
                tuple(sorted(p.completed.items())), p.work_before, work.snapshot())
            return p.provisional
        out = t.step("refine_return", finish, 64)
        p.returned, p.phase = True, "RETURNED"
        return out
    except BaseException as error:
        p.primary, p.primary_traceback = error, error.__traceback__
        raise
