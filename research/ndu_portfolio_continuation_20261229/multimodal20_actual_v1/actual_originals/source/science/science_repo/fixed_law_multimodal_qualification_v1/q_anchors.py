"""Frozen closed-form anchors and cross-case checks; no extra solve or FD."""
from decimal import Decimal, FloatOperation, localcontext
from fractions import Fraction as F
from .q_contract import CASE_IDS, DECIMAL_TOLERANCE
from .q_numeric import contains, decimal_fraction, decimal_text
from .q_points import ratio, require


def run(cases, points, references, results, checkpoint, work):
    checks = []
    def log(value):
        checkpoint()
        work["log_attempts"] += 1
        answer = value.ln()
        work["logs"] += 1
        return answer
    def exp(value):
        checkpoint()
        work["exp_attempts"] += 1
        answer = value.exp()
        work["exps"] += 1
        return answer
    def keep(row):
        checks.append(row)
        work["checks"] = len(checks)
    def close(label, bounds, expected):
        keep(contains(bounds, expected, checkpoint, label))
    with localcontext() as context:
        context.prec = 110
        context.traps[FloatOperation] = True
        half, good, bad, floor = (log(Decimal(n) / Decimal(d))
            for n, d in ((1, 2), (3, 4), (1, 4), (1, 4096)))
        rho = decimal_fraction(F(5764607523034235, 288230376151711744))
        lam = decimal_fraction(F(5764607523034235, 1152921504606846976))
        beta = decimal_fraction(F(3602879701896397, 36028797018963968))
        anchors = (
            (CASE_IDS[0], half, (Decimal(3) / 2, Decimal(1) / 2)),
            (CASE_IDS[1], half, (Decimal(1), Decimal(1))),
            (CASE_IDS[2], good, (Decimal(1), Decimal(1) / 3)),
            (CASE_IDS[3], half, (Decimal(1), Decimal(1))),
            (CASE_IDS[6], half, (Decimal(3) / 2, Decimal(1) / 2)),
            (CASE_IDS[7], floor, (Decimal(1),)))
        for name, value, gradient in anchors:
            p = points[name][0]
            close(name + ":closed_value", p["values"][-1], value)
            for i, expected in enumerate(gradient):
                close(name + ":closed_gradient:%d" % i, p["gradient"][i], expected)
        opposite, aligned = CASE_IDS[4], CASE_IDS[5]
        mean, log_three = (good + bad) / 2, good - bad
        work["sqrt_attempts"] += 1
        checkpoint()
        scale = (1 + log_three ** 2 / 4).sqrt()
        work["sqrts"] += 1
        for name, leaf_values in ((opposite, (mean, mean)), (aligned, (good, bad))):
            point = points[name][0]
            for i, value in enumerate(leaf_values):
                close(name + ":closed_leaf:%d" % i, point["values"][i], value)
            root = decimal_text(references[name][0]["value"])
            plus, minus = exp(root), exp(-root)
            slope = 1 + rho + lam * (plus - minus) / (plus + minus)
            expected_second = Decimal(5) / 3
            if name == aligned:
                expected_second += 2 * beta * log_three / (3 * scale)
            for i, expected in enumerate((1 / slope, expected_second / slope)):
                close(name + ":paired_gradient:%d" % i, point["gradient"][i], expected)
        require(points[opposite][0]["values"][-1][0]
            > points[aligned][0]["values"][-1][1], "PAIRED_RISK_STRICT_ORDER")
        keep(dict(label="paired_risk_strict_order", passed=True,
                  independent_mean=str(mean), opposite_variance="0",
                  aligned_variance=str(log_three ** 2 / 4)))
        a, b = cases[opposite].problem, cases[aligned].problem
        require(a.eta == b.eta and a.modalities == b.modalities
            and a.nodes[-1].probabilities == b.nodes[-1].probabilities
            and [n.outcomes for n in a.nodes[:-1]] == [(0, 1), (1, 0)]
            and [n.outcomes for n in b.nodes[:-1]] == [(0, 0), (1, 1)],
            "SAME_MARGINALS_DIFFERENT_COMPLETE_PAIRED_LAWS")
        keep(dict(label="same_marginals_complete_joint_laws", passed=True))
        cost = CASE_IDS[8]
        for i, point in enumerate(points[cost]):
            close(cost + ":same_delivered_leaf:%d" % i, point["values"][0], good)
        v = [decimal_text(row["value"]) for row in references[cost]]
        require(v[0] == v[1], "IDENTICAL_SINGLETON_VALUES")
        keep(dict(label="identical_singleton_values", passed=True))
        require(points[cost][0]["values"][-1][0] > points[cost][2]["values"][-1][1],
                "COMPLETE_DOUBLE_SUPPORT_FEE_IS_CHARGED")
        keep(dict(label="complete_double_support_fee", passed=True,
                  declared_fee=["1", "64"]))
        close("paid_catalog_analytic_optimum",
            (ratio(results[cost]["global_lower"]), ratio(results[cost]["global_upper"])), v[0])
        stopped = results[CASE_IDS[9]]
        require(stopped["global_lower"] is None and stopped["gap"] is None
            and stopped["selected"] is None and not stopped["completed_points"],
            "BUDGET_STOP_DOES_NOT_INVENT_A_POLICY_OR_LOWER_VALUE")
        keep(dict(label="budget_stop_unknown_lower_and_policy", passed=True))
        require(work == dict(log_attempts=4, logs=4, exp_attempts=4, exps=4,
            sqrt_attempts=1, sqrts=1, checks=34), "FIXED_ANALYTIC_RELATION_WORK")
        checkpoint()
    return dict(passed=True, checks=checks, work=dict(work),
        additional_candidate_calls=0, additional_root_solves=0, finite_differences=0,
        tolerance=DECIMAL_TOLERANCE, outward_roundoff_proof=False,
        strictly_positive_double_support_fee_at_zero_weight_executed=False,
        extra_scope="Finite declared anchors; no general numerical proof or natural calibration")
