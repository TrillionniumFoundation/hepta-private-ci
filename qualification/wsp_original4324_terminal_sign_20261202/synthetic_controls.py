"""Terminal-sign witnesses and exact kernel controls without any optimizer."""
from fractions import Fraction as F
import json
import plan_math as pm
import support_math as sm


def main():
    cases = []
    first = [-1.] + [0.] * 47 + [-1.]
    second = [-1.] + [0.] * 47 + [1.]
    separator = [1.] + [0.] * 48
    ratios = pm.ratios(separator)
    assert all(-pm.dyadic_dot(row, ratios) == 1 for row in (first, second))
    report, weights = sm.normalized_kernel([first, second], [F(1), F(1)])
    assert weights is None and report["status"] == "NO_NORMALIZED_KERNEL_ON_THIS_SUPPORT"
    cases.append("exact_positive_margin_and_no_conflicting_kernel")
    hidden = [F(1, 4)] + [F(0)] * 47 + [F(1)]
    rows = [hidden, [-value for value in hidden]]
    report, weights = sm.normalized_kernel(rows, [F(2), F(3)])
    assert weights == [F(1, 2), F(1, 2)] and sm.strict_terminal_witness(rows, weights)
    assert not sm.strict_terminal_witness(rows, [F(1, 3), F(2, 3)])
    cases.append("opposing_terminal_labels_positive_exact_kernel_and_corruption_rejected")
    tiny = float.fromhex("0x0.0000000000001p-1022")
    row = [-tiny] + [0.] * 48
    assert -pm.dyadic_dot(row, ratios) == F(1, 2**1074)
    assert -pm.dyadic_dot([0.] * 49, ratios) == 0
    cases.append("strictness_checked_exactly_at_subnormal_and_zero_margins")
    rows = [[F(1)] + [F(0)] * 48, [F(2)] + [F(0)] * 48]
    report, weights = sm.normalized_kernel(rows, [F(1), F(1)])
    assert weights == [F(2), F(-1)] and not sm.strict_terminal_witness(rows, weights)
    cases.append("negative_reconstruction_not_a_strict_sign_certificate")
    report, weights = sm.normalized_kernel([], [])
    assert weights is None and not sm.strict_terminal_witness([], weights)
    cases.append("empty_dual_support_cannot_certify")
    print(json.dumps({"pass": True, "cases": cases, "solver_calls": 0, "model_calls": 0}))


if __name__ == "__main__":
    main()
