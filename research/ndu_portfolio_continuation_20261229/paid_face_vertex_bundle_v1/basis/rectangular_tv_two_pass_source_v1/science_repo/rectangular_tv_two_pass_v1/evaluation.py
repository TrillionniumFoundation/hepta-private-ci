"""Shared admission and leaves, scalar lower, one whole selected model, one Gap."""
from categorical256_ndu_interval_v1 import interval_fixed as f
from joint_bounded_score_v1.inherited_work import Work
from joint_bounded_dag_v1.contract import need
from joint_bounded_dag_v1.tracing import Trace, TracedArithmetic
from rectangular_tv_gap_v1.bridge import _epsilon
from .contract import Progress, Result
from .preparation import admit_all, prepare_rows, evaluate_leaves
from .lower import prepare_schema, evaluate_lower
from .model import freeze_model, evaluate_model
from .gap import bind_face, evaluate_gap

COUNTERS = ("leaf_attempts", "leaf_calls", "backups_started", "backups",
    "phi_started", "phi_calls", "moments_started", "moments", "inverse_attempts",
    "inverse_calls", "tv_row_attempts", "tv_row_returns", "extrema_attempts",
    "extrema_returns", "row_enclose_attempts", "row_enclose_returns",
    "lower_backups_started", "lower_backups", "lower_inverse_attempts",
    "lower_inverse_calls", "lower_point_started", "lower_point_returns",
    "complete_models_attempted", "complete_models_completed", "gap_public_attempts",
    "gap_public_returns", "gap_outer_returns", "gap_hook_attempts", "gap_hook_completed")
THIN_STEPS = ("entry", "epsilon", "clock_domain", "plan", "paid_indices",
    "face_domain", "face_binding", "model_label", "caller_scope", "model_catalog",
    "model_node", "model_row", "model_binding", "complete_model_begin", "model_point",
    "gap_profile", "lower_fraction", "upper_fraction", "gradient_lower",
    "gradient_upper", "gap_input", "gap_binding", "gap_accounting", "return")


def _fresh(progress):
    if type(progress) is not Progress:
        return False
    defaults = Progress().__dict__
    return progress.__dict__.keys() == defaults.keys() and all(
        type(progress.__dict__[key]) is type(value)
        and progress.__dict__[key] == value for key, value in defaults.items())


def _plan(k, t):
    p, original = t.p, t.p.original_plan
    n, edges, j, r, et = (original[name] for name in
                          ("nodes", "edges", "backups", "tv_rows", "tv_edges"))
    count = len(p.face.indices)
    lower = 4096 + 128 * n + 128 * edges + 100064 * j + 94 * r + 24 * et + p.extrema_reservation
    envelope, thin = 16 * j + 32, 4096 + 64 * n + 32 * edges

    def retain():
        p.planned.clear()
        p.planned.update(nodes=n, edges=edges, tv_rows=r, tv_edges=et,
            leaf_calls=original["leaf_calls"], full_backups=j,
            nominal_full_evaluator_calls=0, complete_selected_models=1,
            lower_backups=j, total_backups=2 * j, phi_calls=3 * j, moments=4 * j,
            inverse_calls=2 * j, lower_point_inverse_calls=j, full_inverse_calls=j,
            nominal_row_enclose=r, selected_row_enclose=r, total_row_enclose=2 * r,
            probability_enclosures=2 * et, extrema_calls=r,
            gap_calls=1, gap_steps=4 * count * count + 7 * count + 22,
            gap_checkpoints=2 * (4 * count * count + 7 * count + 22) + 2,
            shared_component_upper=original["reserved_units_upper_bound"],
            lower_component_upper=lower, envelope_component_upper=envelope,
            thin_reserved_upper=thin,
            thin_reserved_exact=727 + 19 * n + 44 * r + 8 * et + 7 * k + 16 * count,
            reserved_units_upper_bound=original["reserved_units_upper_bound"]
                + lower + envelope + thin)
    t.step("two_pass_plan", retain, 64)


def _finish(t):
    p, work = t.p, t.work
    n, r = len(p.model.nodes), len(p.row_ids)

    def retain():
        before = p.work_before["by_kind"]
        kinds = tuple("bounded_dag.two_pass_" + name for name in THIN_STEPS)
        kinds += ("gap22_two_pass_reserved",)
        p.thin_reserved_units = sum(work.by_kind.get(name, 0) - before.get(name, 0)
                                    for name in kinds)
        need(p.thin_reserved_units == p.planned["thin_reserved_exact"]
            and p.thin_reserved_units <= p.planned["thin_reserved_upper"],
            "THIN_RESERVATION_ACCOUNTING")
        p.provisional = Result(p.source, p.expected_scope, p.uncertainty_spec, p.model,
            tuple(p.row_selections), tuple((i, p.nominal_rows[i]) for i in p.row_ids),
            tuple(p.lower_units[i] for i in range(n)), tuple(p.lower_records.items()),
            p.point, p.face, p.gap_result, p.gap_accounting,
            tuple(sorted(p.planned.items())), tuple(sorted(p.completed.items())),
            p.work_before, work.snapshot(), p.thin_reserved_units)
        return p.provisional

    return t.step("two_pass_return", retain, 64 + 2 * n + 2 * r)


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
        t = Trace(work, p)
        a = TracedArithmetic(t)
        t.step("two_pass_entry", lambda: p.completed.update(
            {name: 0 for name in COUNTERS}), 32)
        t.step("two_pass_epsilon", lambda: _epsilon(epsilon), 8)
        t.step("two_pass_clock_domain", lambda: need(type(work.deadline_ns) is int
            and 0 <= work.deadline_ns < 2**64, "GAP_CLOCK_DOMAIN"))
        p.phase = "ADMISSION"
        t.step("profile", lambda: need(f.BITS == 256 and f.SCALE == 1 << 256
            and f.DELTA == f.ONE and f.M.lo == f.M.hi == 9 * f.SCALE
            and f.BETA.lo == f.BETA.hi and 0 <= 9 * f.BETA.lo <= f.SCALE
            and 0 <= f.LAMBDA.hi < f.RHO.lo, "FIXED_MONOTONE_PROFILE"), 8)
        k = admit_all(problem, expected_scope, t)
        prepare_schema(problem, t)
        bind_face(problem, expected_scope, epsilon, t)
        _plan(k, t)
        p.phase = "NOMINAL_ROW_PREPARATION"
        prepare_rows(problem, expected_scope, a, p)
        p.phase = "SHARED_LEAVES"
        evaluate_leaves(problem, a, p)
        p.phase = "LOWER"
        evaluate_lower(problem, expected_scope, a, p)
        p.phase = "SELECTED_MODEL_BINDING"
        freeze_model(problem, t)
        p.phase = "COMPLETE_SELECTED_MODEL"
        evaluate_model(k, a, p)
        p.phase = "GAP"
        evaluate_gap(t)
        p.phase = "FINAL"
        out = _finish(t)
        p.returned, p.phase = True, "RETURNED"
        return out
    except BaseException as error:
        p.primary, p.primary_traceback = error, error.__traceback__
        raise
