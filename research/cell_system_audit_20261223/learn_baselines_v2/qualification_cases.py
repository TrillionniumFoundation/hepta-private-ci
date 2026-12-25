"""Literal 34-case fixtures for the frozen plan. No package imports or solver calls."""
from fractions import Fraction

Q = 1 << 24
REVERSE_IDS = (
    "bias_balanced", "bias_all_one", "bias_all_zero", "signed_all_coordinates_dyadic",
    "rational_non_dyadic", "regularizer_grid_tiny", "box_projection", "fixed_parent_differs",
)
BVLS_IDS = ("bias_balanced", "bias_all_one", "bias_all_zero", "two_coordinate_active_box", "full_rank_walsh")
GATE_IDS = (
    "solver_status_zero", "solver_success_false", "raw_x_nan", "raw_x_inf", "primal_violation_1e_minus6",
    "interior_bad_kkt_bias_quarter_on_balanced", "status_boolean", "iteration_count_526",
    "small_raw_primal_tolerance",
)
REFUSAL_IDS = (
    "reverse_15_rows", "reverse_24_coordinates", "reverse_float_instead_of_Fraction",
    "reverse_feature_out_of_bound", "reverse_theta_boolean", "reverse_parent_wrong_width",
    "reverse_target_boolean", "reverse_reader_score_out_of_range", "bvls_255_rows",
    "bvls_nan_float_feature", "bvls_nonbinary_target", "bvls_parent_out_of_box",
)


def bias_phi(count):
    return [[Fraction(0) for _ in range(24)] + [Fraction(1)] for _ in range(count)]


def reverse_case(name):
    if name not in REVERSE_IDS:
        raise ValueError("undeclared reverse case")
    phi = bias_phi(16)
    targets = [0] * 8 + [1] * 8
    theta = [0] * 24 + [Q // 2]
    parent = list(theta)
    expected = None
    if name == "bias_balanced":
        expected = list(theta)
    elif name in ("bias_all_one", "bias_all_zero"):
        one = name == "bias_all_one"
        targets = [int(one)] * 16
        expected = [0] * 24 + [3 * Q // 4 if one else Q // 4]
    elif name == "signed_all_coordinates_dyadic":
        phi = [[Fraction((-1) ** (i + j), 128) for j in range(24)] + [Fraction(1)] for i in range(16)]
        targets = [i % 2 for i in range(16)]
        theta = [(-1) ** j * (Q // 64) for j in range(24)] + [Q // 2]
    elif name == "rational_non_dyadic":
        phi = [[Fraction((-1) ** (i + j), 257 + j) for j in range(24)] + [Fraction(1)] for i in range(16)]
        targets = [int((3 * i + 1) % 7 < 3) for i in range(16)]
        theta = [(-1) ** j * (Q // 64) for j in range(24)] + [Q // 2]
    elif name == "regularizer_grid_tiny":
        theta[0] = 1
        expected = list(theta)
    elif name == "box_projection":
        for row in phi:
            row[0] = Fraction(1, 128)
        targets = [1] * 16
        theta[0], theta[24] = Q, 3 * Q // 4
        parent = list(theta)
        expected = list(theta)
    elif name == "fixed_parent_differs":
        theta = [Q // 32] * 24 + [Q // 2]
        parent = [-Q // 16] * 24 + [Q // 2]
        expected = [Q // 32 - 768] * 24 + [Q // 2]
    return {"group": "reverse", "id": name, "phi": phi, "targets": targets, "theta": theta,
            "parent": parent, "expected_q24": expected}


def bvls_case(name):
    if name not in BVLS_IDS:
        raise ValueError("undeclared BVLS case")
    phi = bias_phi(256)
    targets = [0] * 128 + [1] * 128
    parent = [0] * 24 + [Q // 2]
    expected = None
    if name == "bias_balanced":
        expected = list(parent)
    elif name in ("bias_all_one", "bias_all_zero"):
        one = name == "bias_all_one"
        targets = [int(one)] * 256
        expected = [0] * 24 + [3 * Q // 4 if one else Q // 4]
    elif name == "two_coordinate_active_box":
        targets = []
        for i, row in enumerate(phi):
            sign = (-1) ** i
            row[0] = row[12] = Fraction(sign, 128)
            targets.append((1 + sign) // 2)
        expected = list(parent)
        expected[0] = expected[12] = Q
    elif name == "full_rank_walsh":
        phi = [[Fraction((-1) ** ((i & (j + 1)).bit_count()), 256) for j in range(24)]
               + [Fraction(1)] for i in range(256)]
        targets = [int((17 * i + 5) % 29 < 13) for i in range(256)]
    return {"group": "bvls", "id": name, "phi": phi, "targets": targets, "parent": parent,
            "expected_q24": expected}


def gate_case(name):
    if name not in GATE_IDS:
        raise ValueError("undeclared gate case")
    case = bvls_case("bias_balanced")
    case.update(group="gate", id=name, x=[0.0] * 24 + [0.5], success=True, status=3, iterations=0,
                expected_status="FAILED_NO_CANDIDATE")
    reasons = {
        "solver_status_zero": "solver did not report bounded successful convergence",
        "solver_success_false": "solver did not report bounded successful convergence",
        "raw_x_nan": "nonfinite or malformed raw solution",
        "raw_x_inf": "nonfinite or malformed raw solution",
        "primal_violation_1e_minus6": "raw solution outside declared primal tolerance",
        "interior_bad_kkt_bias_quarter_on_balanced": "independently recomputed projected gradient exceeds threshold",
        "status_boolean": "invalid solver status types",
        "iteration_count_526": "solver did not report bounded successful convergence",
        "small_raw_primal_tolerance": "solver success, primal and independent KKT gates passed",
    }
    case["expected_reason"] = reasons[name]
    if name == "solver_status_zero":
        case["status"] = 0
    elif name == "solver_success_false":
        case["success"] = False
    elif name == "raw_x_nan":
        case["x"][0] = float("nan")
    elif name == "raw_x_inf":
        case["x"][0] = float("inf")
    elif name == "primal_violation_1e_minus6":
        case["x"][0] = 1.0 + 1e-6
    elif name == "interior_bad_kkt_bias_quarter_on_balanced":
        case["x"][24] = 0.25
    elif name == "status_boolean":
        case["status"] = True
    elif name == "iteration_count_526":
        case["iterations"] = 526
    elif name == "small_raw_primal_tolerance":
        case["parent"][0] = -Q
        case["x"][0] = -1.0 - 5e-13
        case["expected_status"] = "NUMERIC_CANDIDATE_ONLY"
        case["expected_q24"] = list(case["parent"])
    return case


def refusal_case(name, artificial_scores):
    if name not in REFUSAL_IDS:
        raise ValueError("undeclared input refusal")
    if name.startswith("reverse_"):
        case = reverse_case("bias_balanced")
        case["scores"] = list(artificial_scores)
        if name == "reverse_15_rows":
            case["phi"].pop()
        elif name == "reverse_24_coordinates":
            case["phi"][0].pop()
        elif name == "reverse_float_instead_of_Fraction":
            case["phi"][0][0] = 0.0
        elif name == "reverse_feature_out_of_bound":
            case["phi"][0][0] = Fraction(1, 64)
        elif name == "reverse_theta_boolean":
            case["theta"][0] = True
        elif name == "reverse_parent_wrong_width":
            case["parent"].pop()
        elif name == "reverse_target_boolean":
            case["targets"][0] = True
        elif name == "reverse_reader_score_out_of_range":
            case["scores"][0] = Q + 1
        case["method"] = "reverse"
    else:
        case = bvls_case("bias_balanced")
        if name == "bvls_255_rows":
            case["phi"].pop()
        elif name == "bvls_nan_float_feature":
            case["phi"][0][0] = float("nan")
        elif name == "bvls_nonbinary_target":
            case["targets"][0] = 2
        elif name == "bvls_parent_out_of_box":
            case["parent"][0] = Q + 1
        case["method"] = "bvls"
    case.update(group="refusal", id=name)
    return case
