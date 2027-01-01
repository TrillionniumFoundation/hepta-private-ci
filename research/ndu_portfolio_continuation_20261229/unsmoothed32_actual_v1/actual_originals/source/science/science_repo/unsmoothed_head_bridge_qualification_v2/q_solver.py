"""Saved same-point bounds, new probability floor and exact gradient anchors."""
from fractions import Fraction as F
from .q_contract import PROFILE_WORDS, POINT_IDS
from .q_points import check_point, declared, require, ratio


def inspect(case, result):
    require(result["schema"] == "fixed-law-head-multimodal-point.v1"
        and result["bound_scope"] == "ONE_DECLARED_PAID_MODEL_BUNDLE_FACE",
        "NEW_HEAD_POINT_SCOPE")
    require(result["declared_input"] == declared(case.problem)
        and result["profile_words"] == PROFILE_WORDS, "POINT_INPUT_PROFILE")
    require(result["natural_calibration_error"] is None
        and result["actual_online_planning_fee"] is None
        and result["utility_coefficients_optimized"] is False
        and result["producer_binding_verified"] is False
        and result["source_word_transfer_error"] is None
        and result["ideal_head_error"] is None
        and result["execution_permission"] == "DENY_ALL", "POINT_UNKNOWN_SCOPE")
    require(ratio(result["declared_probability_floor"]) == F(585, 1 << 22),
            "ACTUAL_NEW_PROBABILITY_GATE")
    point = check_point(result["point"], case.problem)
    require(point["mask"] == 3 and point["weights"] == case.weights == (F(1), F(0)),
            "FIXED_NEW_DOMAIN_POINT")
    require(point["gradient"][1][0] > 4096 and point["gradient"][1][1] <= 8192,
            "NEW_GRADIENT_DOMAIN_ACTUALLY_USED")
    floor = F(585, 1 << 22)
    if case.name == POINT_IDS[0]:
        exact = (F(1), (1 - floor) / floor)
        require(len(point["values"]) == 1
            and all(lo <= x <= hi for (lo, hi), x in zip(point["gradient"], exact)),
            "P25_EXACT_DIRECTION_ANCHORS")
    elif case.name == POINT_IDS[1]:
        require(len(point["values"]) == 3
            and case.problem.nodes[-1].children == (0, 1)
            and case.problem.nodes[-1].probabilities == (F(1), F(0))
            and case.problem.supports[0].fees == (F(0), F(0), F(1, 32)),
            "P26_ZERO_EDGE_AND_ACTUAL_FEE")
    else:
        raise AssertionError("UNDECLARED_POINT_REFERENCE")
    return point
