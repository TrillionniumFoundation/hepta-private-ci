"""Twelve fixed operator cases, sixty named checks; no fit/encoder/teacher execution."""
import math
from english_pair_math import Q24, Q32, controls, nominal_budget, f64words, r
from english_critic_conditioned import (
    l1_projection_exact, project_l1, project_l2, project_bias, lipschitz_bounds,
    column_objective, zero_objective, descent_gate, rat_add, rat_sub, rat_le)
from english_critic_certificates import selected_gap, local_regret_upper


def run_checks(record):
    if type(record) is not dict or record:
        raise ValueError("fresh operator record")
    record.update(schema="hepta.english384.conditioned-operator-cases.v1",
                  passed=False, checks=[], first_error=None, model_calls=0, fits=0)
    def check(name, value):
        record["checks"].append({"name": name, "passed": bool(value)})
        if not value:
            raise ValueError(name)
    def feasible_l2(xs, radius):
        values = [x.as_integer_ratio() for x in xs]
        total = (0, 1)
        for n, d in values:
            total = rat_add(total, r(n * n, d * d))
        n, d = radius.as_integer_ratio()
        return rat_le(total, r(n * n, d * d))
    try:
        p, c = l1_projection_exact([1 / 8, -1 / 4], 1 / 2)
        check("C01_01_exact_inside", p == [(1, 8), (-1, 4)])
        check("C01_02_inactive", c["active"] is False)
        check("C01_03_support", c["support"] == 2)
        check("C01_04_threshold", c["threshold"] == ["0", "1"])
        f, d = project_l1([1 / 8, -1 / 4], 1 / 2)
        check("C01_05_float_exact", f == [1 / 8, -1 / 4] and d["actual_l2_error_upper"] == ["0", "1"])

        p, c = l1_projection_exact([2.0, 1.0], 1.0)
        check("C02_01_euclidean", p == [(1, 1), (0, 1)])
        check("C02_02_threshold", c["threshold"] == ["1", "1"])
        check("C02_03_support", c["support"] == 1)
        check("C02_04_exact_distance", (2 - 1) ** 2 + (1 - 0) ** 2 == 2)
        check("C02_05_radial_worse", rat_le((2, 1), (20, 9)) and (2, 1) != (20, 9))

        p, c = l1_projection_exact([2.0, -2.0, 0.0], 1.0)
        check("C03_01_equal_threshold", p == [(1, 2), (-1, 2), (0, 1)])
        check("C03_02_threshold", c["threshold"] == ["3", "2"])
        check("C03_03_support", c["support"] == 2)
        f, d = project_l1([2.0, -2.0, 0.0], 1.0)
        check("C03_04_actual", f == [.5, -.5, 0.0])
        check("C03_05_no_rounding_error", d["actual_l2_error_upper"] == ["0", "1"])

        p, c = l1_projection_exact([-0.0, -1.0, 1.0], 0.0)
        check("C04_01_zero_ball", p == [(0, 1)] * 3)
        check("C04_02_no_support", c["support"] == 0)
        f, d = project_l1([-0.0, -1.0, 1.0], 0.0)
        check("C04_03_signs", f64words(f) == ["0000000000000080", "0000000000000080", "0000000000000000"])
        check("C04_04_feasible", d["actual_feasible"])
        check("C04_05_error_zero", d["actual_l2_error_upper"] == ["0", "1"])

        f, c = project_l2([3 / 32, 4 / 32], 5 / 32)
        check("C05_01_boundary_unchanged", f == [3 / 32, 4 / 32])
        check("C05_02_boundary_feasible", feasible_l2(f, 5 / 32))
        check("C05_03_inactive", not c["active"])
        check("C05_04_exact", c["exact_real_projection"])
        check("C05_05_error_zero", c["actual_l2_error_upper"] == ["0", "1"])

        f, c = project_l2([3.0, 4.0], 1.0)
        e = (0, 1)
        for value, ideal in zip(f, [(3, 5), (4, 5)]):
            n, d = value.as_integer_ratio()
            diff = rat_sub(ideal, (n, d))
            e = rat_add(e, diff)
        check("C06_01_feasible", feasible_l2(f, 1.0))
        check("C06_02_inward", f[0].as_integer_ratio()[0] * 5 <= 3 * f[0].as_integer_ratio()[1]
              and f[1].as_integer_ratio()[0] * 5 <= 4 * f[1].as_integer_ratio()[1])
        check("C06_03_active", c["active"])
        check("C06_04_perfect_bracket", c["sqrt_lower"] == c["sqrt_upper"])
        check("C06_05_rounding_bound", rat_le(e, tuple(map(int, c["actual_l2_error_upper"]))))

        f, c = project_l2([1.0, 1.0], 1.0)
        check("C07_01_feasible", feasible_l2(f, 1.0))
        check("C07_02_symmetry", f64words(f)[0] == f64words(f)[1])
        check("C07_03_nonzero", 0 < f[0] < 1)
        check("C07_04_irrational_enclosure", int(c["sqrt_upper"]) == int(c["sqrt_lower"]) + 1)
        check("C07_05_error_positive", int(c["actual_l2_error_upper"][0]) > 0 and not c["exact_real_projection"])

        check("C08_01_bias_upper", project_bias(1.0, 1 / 8) == 1 / 8)
        check("C08_02_bias_lower", project_bias(-1.0, 1 / 8) == -1 / 8)
        check("C08_03_bias_inside", project_bias(1 / 32, 1 / 8) == 1 / 32)
        check("C08_04_bias_negative_zero", f64words([project_bias(-0.0, 1 / 8)])[0] == "0000000000000080")
        check("C08_05_interior_unchanged", project_bias(1.0, (1 / 8) * (65535 / 65536)) == 65535 / 524288)

        b = lipschitz_bounds([[0], [Q24]], [[1, 1], [0, 1]])
        check("C09_01_mask_counts", [x["n"] for x in b] == [1, 2])
        check("C09_02_bias_in_L0", b[0]["L_upper"] == ["1025", "512"])
        check("C09_03_column_L1", b[1]["L_upper"] == ["1537", "512"])
        check("C09_04_binary_steps", [x["step_f64"] for x in b] == [.25, .25])
        check("C09_05_safe_steps", all((1 << x["step_power"]) * int(x["L_upper"][1]) >= int(x["L_upper"][0]) for x in b))

        work = {}
        start = zero_objective([1 / 16])
        lower = column_objective([[Q24]], [1 / 16], [0.0], 1 / 32, work, lambda: None)
        higher = column_objective([[Q24]], [1 / 16], [0.0], -1 / 32, work, lambda: None)
        penalized = column_objective([[Q24]], [1 / 16], [1 / 32], 0.0, work, lambda: None)
        check("C10_01_initial", start == (1, 256))
        check("C10_02_bias_unpenalized", lower == (1, 1024))
        check("C10_03_increase_rejected", higher == (9, 1024) and not descent_gate(start, higher))
        check("C10_04_ridge_correct", penalized == (1025, 1048576))
        check("C10_05_descent_and_work", descent_gate(start, lower) and work["dot_terms_completed"] == 3 and work["objective_returns"] == 3)

        a = controls((), [0, 0], nominal_budget(()), 0) + [Q24]
        b = controls((1,), [0, 0], nominal_budget((1,)), 1) + [Q24]
        A, B, C = sum(x*x for x in a), sum(x*x for x in b), sum(x*y for x,y in zip(a,b))
        quotient = r((A+C)**2 + (B+C)**2, Q24*Q24*(A+B+2*C))
        check("C11_01_root_energy", r(A, Q24*Q24) == (17, 2))
        check("C11_02_once_energy", r(B, Q24*Q24) == (2703332588825259, 281474976710656))
        check("C11_03_cross", r(C, Q24*Q24) == (120236715, 16777216))
        check("C11_04_exact_rayleigh", quotient == (41729892822508629502154338700857, 2569963524704693866428670935040))
        check("C11_05_original_eta_unstable_direction", quotient[0] > 16 * quotient[1])

        alpha = selected_gap([Q32, Q32, 0, -Q32], [True] * 4, 3)
        check("C12_01_tie_abstain_is_not_argmax", alpha == (2, 1))
        check("C12_02_alpha_cannot_be_omitted", local_regret_upper((0, 1), (0, 1), alpha) == (2, 1))
        check("C12_03_unit_consistent_bound", local_regret_upper((1, 8), (1, 8), (0, 1)) == (1, 2))
        check("C12_04_unique_gap", selected_gap([Q32, 0, 0, 0], [True] * 4, 0) == (0, 1))
        rejected = False
        try:
            selected_gap([Q32, 0, 0, 0], [True, True, False, False], 3)
        except ValueError:
            rejected = True
        check("C12_05_invalid_selected_mask_rejected", rejected)
        record["expected_cases"] = record["completed_cases"] = 12
        record["expected_checks"] = 60
        if len(record["checks"]) != 60:
            raise ValueError("exact sixty checks")
        record["passed"] = True
        return record
    except BaseException as error:
        record["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
