"""Exact saved-point and complete paid-catalog bounds; no candidate calls."""
from fractions import Fraction as F
from .q_contract import POINT_COUNTS, PROFILE_WORDS
from .q_points import check_point, declared, pair, ratio, require


def inspect_result(case, result):
    require(result["declared_input"] == declared(case.problem), "DECLARED_INPUT_CROSSLINK")
    require(result["profile_words"] == PROFILE_WORDS, "EXACT_M9_PROFILE_WORDS")
    require(result["natural_calibration_error"] is None
        and result["actual_online_planning_fee"] is None
        and result["utility_coefficients_optimized"] is False
        and result["execution_permission"] == "DENY_ALL", "UNKNOWN_SCOPE_AND_FIXED_ETA")
    if case.operation == "evaluate":
        require(result["schema"] == "fixed-law-multimodal-point.v2"
            and result["bound_scope"] == "ONE_DECLARED_PAID_MODEL_BUNDLE_FACE",
            "POINT_BOUND_SCOPE")
        point = check_point(result["point"], case.problem)
        require(point["mask"] == case.mask and point["weights"] == case.weights,
                "REQUESTED_POINT")
        require(POINT_COUNTS[case.name] == 1, "FIXED_POINT_CASE")
        return [point], dict(passed=True, scope="ONE_PAID_FACE", points=1)
    require(case.operation == "optimize"
        and result["schema"] == "fixed-law-multimodal-optimizer.v2"
        and result["objective_scope"] == "DECLARED_PAIRED_DAG_AND_PAID_MODEL_BUNDLE_CATALOG"
        and result["information_scope"] == "OFFLINE_FIXED_MATRIX"
        and result["actual_model_invocations"] == 0, "OPTIMIZER_SCOPE")
    for key in ("task_id", "law_id", "fee_catalog_id", "utility_id"):
        require(result[key] == getattr(case.problem, key), "RESULT_INPUT_IDENTITY")
    points = [check_point(row, case.problem) for row in result["completed_points"]]
    require(result["completed_evaluations"] == len(points)
        and len(points) == POINT_COUNTS[case.name]
        and len(points) <= case.max_evaluations, "FIXED_COMPLETED_POINT_COUNT")
    expected_faces, best_by_face = [], []
    for support in case.problem.supports:
        members = [p for p in points if p["mask"] == support.mask]
        best = max(members, key=lambda p: p["lower"]) if members else None
        upper = min([F(0)] + [p["upper"] for p in members])
        lower = None if best is None else best["lower"]
        require(lower is None or lower <= upper, "FACE_BOUND_ORDER")
        expected_faces.append(dict(mask=support.mask,
            lower=None if lower is None else pair(lower),
            upper=pair(upper), completed=len(members)))
        if best is not None:
            best_by_face.append(best)
    require(result["support_bounds"] == expected_faces, "COMPLETE_PAID_CATALOG")
    chosen = max(best_by_face, key=lambda p: p["lower"]) if best_by_face else None
    lower = None if chosen is None else chosen["lower"]
    upper = max(ratio(row["upper"]) for row in expected_faces)
    gap = None if lower is None else upper - lower
    require(result["global_lower"] == (None if lower is None else pair(lower))
        and ratio(result["global_upper"]) == upper
        and result["gap"] == (None if gap is None else pair(gap))
        and result["selected"] == (None if chosen is None else chosen["record"]),
        "SAME_POINT_GLOBAL_BOUNDS")
    if case.name == "P10_reservation_stop":
        require(result["status"] == "RESERVATION_LIMIT" and not points
            and chosen is None and lower is None and gap is None and upper == 0,
            "PRE_EVALUATION_STOP_UNKNOWN_LOWER")
    else:
        require(result["status"] == "GAP_REACHED" and gap is not None
            and 0 <= gap <= F(1, 1 << 40), "FIXED_CLOSED_CASE")
    if case.name == "P02_joint_interior":
        require(chosen["weights"] == (F(1, 2), F(1, 2)) and chosen["mask"] == 3,
                "JOINT_INTERIOR_SELECTED")
    if case.name == "P09_paid_support_choice":
        require([p["mask"] for p in points] == [1, 2, 3]
            and chosen["mask"] == 1
            and case.problem.supports[2].fees[-1] == F(1, 64),
            "ACTUAL_PAID_SUPPORT_SELECTION")
    return points, dict(passed=True, scope="FULL_DECLARED_CATALOG", points=len(points),
        status=result["status"], global_upper=pair(upper),
        global_lower=None if lower is None else pair(lower),
        gap=None if gap is None else pair(gap))
