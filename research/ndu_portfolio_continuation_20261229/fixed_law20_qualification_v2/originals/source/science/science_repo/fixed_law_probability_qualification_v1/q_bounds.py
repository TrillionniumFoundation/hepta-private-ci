"""Rebuild face and catalog bounds from saved complete same-point records."""
from fractions import Fraction as F
from .q_contract import CASE_IDS, PROFILE_WORDS
from .q_points import check_point, declared, pair, ratio, require


def inspect_result(case, result):
    require(result["declared_input"] == declared(case.problem), "DECLARED_INPUT_CROSSLINK")
    require(result["profile_words"] == PROFILE_WORDS, "EXACT_PROFILE_WORDS")
    require(result["natural_calibration_error"] is None
        and result["actual_online_planning_fee"] is None
        and result["execution_permission"] == "DENY_ALL", "UNKNOWN_SCOPE")
    if case.kind == "point":
        require(result["schema"] == "fixed-law-probability-point.v1"
            and result["bound_scope"] == "ONE_DECLARED_PAID_FACE", "POINT_BOUND_SCOPE")
        point = check_point(result["point"], case.problem)
        require(point["mask"] == case.mask and point["weights"] == case.weights,
                "REQUESTED_POINT")
        require(case.name == "P10_boundary_point" and point["mask"] == 3
            and point["weights"] == (F(1), F(0))
            and case.problem.supports[0].fees[-1] == F(1, 32), "PAID_ZERO_WEIGHT")
        return [point], dict(passed=True, scope="ONE_PAID_FACE", points=1)
    require(result["schema"] == "fixed-law-probability-optimizer.v1"
        and result["objective_scope"] == "DECLARED_FIXED_DAG_AND_PAID_SUPPORT_CATALOG"
        and result["information_scope"] == "OFFLINE_FIXED_MATRIX"
        and result["actual_model_invocations"] == 0, "OPTIMIZER_SCOPE")
    for key in ("task_id", "law_id", "fee_catalog_id"):
        require(result[key] == getattr(case.problem, key), "RESULT_INPUT_IDENTITY")
    points = [check_point(row, case.problem) for row in result["completed_points"]]
    require(result["completed_evaluations"] == len(points)
        and len(points) <= case.max_evaluations, "COMPLETED_POINT_COUNT")
    masks = [s.mask for s in case.problem.supports]
    expected_faces, best_by_face = [], []
    for mask in masks:
        members = [p for p in points if p["mask"] == mask]
        best = max(members, key=lambda p: p["lower"]) if members else None
        upper = min([F(0)] + [p["upper"] for p in members])
        lower = None if best is None else best["lower"]
        require(lower is None or lower <= upper, "FACE_BOUND_ORDER")
        expected_faces.append(dict(mask=mask, lower=None if lower is None else pair(lower),
                                   upper=pair(upper), completed=len(members)))
        if best is not None:
            best_by_face.append(best)
    require(result["support_bounds"] == expected_faces, "ALL_FACE_BOUND_RECOMPUTATION")
    chosen = max(best_by_face, key=lambda p: p["lower"]) if best_by_face else None
    lower = None if chosen is None else chosen["lower"]
    upper = max(ratio(row["upper"]) for row in expected_faces)
    gap = None if lower is None else upper - lower
    require(result["global_lower"] == (None if lower is None else pair(lower))
        and ratio(result["global_upper"]) == upper
        and result["gap"] == (None if gap is None else pair(gap))
        and result["selected"] == (None if chosen is None else chosen["record"]),
        "GLOBAL_BOUND_AND_SAME_POLICY_RECOMPUTATION")
    status = result["status"]
    require(status in ("GAP_REACHED", "EVALUATION_LIMIT", "RESERVATION_LIMIT"), "STATUS")
    if status == "GAP_REACHED":
        require(gap is not None and 0 <= gap <= F(1, 1 << 40), "CLOSED_GAP")
    elif status == "EVALUATION_LIMIT":
        require(len(points) == case.max_evaluations, "FINITE_BUDGET_STOP")
    else:
        require(case.name == "P08_reservation_stop" and not points, "RESERVATION_STOP")
    if case.name in ("P01_interior", "P03_degenerate_tie", "P04_paid_support"):
        require(status == "GAP_REACHED", "PREDECLARED_CLOSED_CASE")
    if case.name in ("P01_interior", "P03_degenerate_tie"):
        require(len(points) == 1 and chosen["weights"] == (F(1, 2), F(1, 2)),
                "INITIAL_UNIFORM_AND_TIE")
    if case.name == "P04_paid_support":
        require(len(points) == 3 and chosen["mask"] == 1, "PAID_SUPPORT_SELECTION")
    if case.name == "P05_unvisited_upper":
        require(status == "EVALUATION_LIMIT" and len(points) == 1
            and upper == 0 and gap > F(1, 1 << 40)
            and [r["completed"] for r in expected_faces] == [1, 0, 0],
            "UNVISITED_SUPPORTS_RETAINED")
    if case.name == "P06_no_evaluation":
        require(status == "EVALUATION_LIMIT" and not points
            and chosen is None and lower is None and gap is None and upper == 0,
            "NO_EVALUATION_UNKNOWN_LOWER")
    return points, dict(passed=True, scope="FULL_DECLARED_CATALOG",
        points=len(points), status=status, global_upper=pair(upper),
        global_lower=None if lower is None else pair(lower),
        gap=None if gap is None else pair(gap))
