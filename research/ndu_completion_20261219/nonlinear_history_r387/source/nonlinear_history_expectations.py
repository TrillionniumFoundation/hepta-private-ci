"""Fixed analytic expectations and direct finite-law reference scenarios."""
from fractions import Fraction as F
from r381_h_journal_audit import check
from nonlinear_history_reference import band, coefficients, q

Z, O = F(0), F(1)


def root_rows(journal):
    return {r["phase"]: r for r in journal["backups"]
            if r["history"] == "root" and "F_enclosure" in r}


def contains(report, row, enclosure, reference, label):
    check(report, row, enclosure[0] <= reference[0] <= reference[1] <= enclosure[1], label)


def reference_scenarios(case, row, report, independent):
    ident, p, j = case["id"], case["problem"], row["candidate_journal"]
    target, cs = coefficients(ident)
    check(report, row, p.profile.h.target == target and
          (p.profile.h.a, p.profile.h.b) == cs, ident+".independent_declared_coefficients")
    records = row["direct_scenario_indices"]
    risks = root_rows(j)
    if ident in ("N01", "N02"):
        laws = (("BASELINE_CONTINUATION", (F(-1, 2), F(-1, 2))),
                ("SELECTED_POLICY", (F(-1, 4), F(-1, 2))))
        for phase, ys in laws:
            records.append(len(independent.journal["scenario_rows"]))
            value = independent.moments((F(1, 2), F(1, 2)), ys, p.profile.beta, O, ident+"."+phase)
            contains(report, row, band(risks[phase]["F_enclosure"]), value["F"],
                     ident+"."+phase+".direct_F_containment")
            expected = (F(-1, 2), F(1, 4), Z) if phase == "BASELINE_CONTINUATION" else (
                F(-3, 8), F(5, 32), F(1, 64))
            check(report, row, (value["mean"], value["second"], value["variance"]) == expected,
                  ident+"."+phase+".analytic_centered_moments")
        selected = independent.journal["scenario_rows"][records[-1]]
        true_gain = selected["F"][0]/2+F(1, 4), selected["F"][1]/2+F(1, 4)
        row["analytic_gain_reference"] = true_gain
        check(report, row, true_gain[0] > Z, ident+".true_improvement_positive")
        if ident == "N01":
            check(report, row, F(15, 256) <= true_gain[0] <= true_gain[1] < F(1, 16),
                  ident+".density_bound_and_invalid_affine_gain")
        return
    if ident in ("N03", "N05", "N06"):
        for left in (F(1, 4), F(3, 4)):
            records.append(len(independent.journal["scenario_rows"]))
            value = independent.moments((left, O-left), (-O, -O),
                                        F(1, 4), O, ident+".p="+str(left))
            check(report, row, (value["mean"], value["second"], value["variance"], value["F"]) ==
                  (-O, O, Z, (-O, -O)), ident+".constant_law."+str(left))
            for phase, actual in risks.items():
                contains(report, row, band(actual["F_enclosure"]), value["F"],
                         ident+"."+phase+".direct_constant_law")
        return
    if ident == "N04":
        menu = [(p0, g0, g1) for p0 in (F(1, 4), F(3, 4))
                for g0 in (F(1, 2), O) for g1 in (F(1, 2), O)]
        menu += [(F(1, 2), F(1, 2), O), (F(1, 2), O, F(1, 2))]
        references = []
        for ordinal, (p0, g0, g1) in enumerate(menu):
            records.append(len(independent.journal["scenario_rows"]))
            value = independent.moments((p0, O-p0), (-g0, -g1), F(1, 4), O,
                                        ident+".scenario."+str(ordinal))
            references.append(value)
            for phase, actual in risks.items():
                contains(report, row, band(actual["mean"]), (value["mean"], value["mean"]),
                         ident+"."+phase+".mean."+str(ordinal))
                contains(report, row, band(actual["second_moment"]),
                         (value["second"], value["second"]), ident+"."+phase+".second."+str(ordinal))
                contains(report, row, band(actual["variance"]),
                         (value["variance"], value["variance"]), ident+"."+phase+".variance."+str(ordinal))
                contains(report, row, band(actual["F_enclosure"]), value["F"],
                         ident+"."+phase+".F."+str(ordinal))
        check(report, row, len(references) == 10 and
              min(x["mean"] for x in references) == -O and
              max(x["mean"] for x in references) == F(-1, 2) and
              min(x["variance"] for x in references) == Z and
              max(x["variance"] for x in references) == F(1, 16) and
              all(x["variance"] == F(1, 16) for x in references[-2:]),
              ident+".interior_variance_attainers_and_global_box")
        for phase, actual in risks.items():
            check(report, row, band(actual["F_enclosure"]) == (-O, F(-1, 2)),
                  ident+"."+phase+".exact_safe_outer_F_range")
        row["continuous_box_argument"] = (
            "All Y in [-1,-1/2], beta*D=1/8, so monotonicity puts F in this range; "
            "equal-event discount endpoints attain both ends. Probability vertices alone "
            "do not give the variance maximum; the two p=1/2 scenarios attain 1/16.")
        return
    if ident == "N08":
        den = ((1 << 202)-1, (1 << 202)+1, (1 << 200)+1)
        ys = tuple(F(-1, d) for d in den)
        records.append(len(independent.journal["scenario_rows"]))
        value = independent.moments((F(1, 3),)*3, ys, Z, O, ident+".exact_three_atom_mean")
        mean = -sum((F(1, d) for d in den), Z)/3
        check(report, row, all(F(den[i], den[k]).denominator == den[k]
                              for i in range(3) for k in range(i+1, 3)) and
              mean.denominator.bit_length() == 606 and value["F"] == (mean, mean),
              ident+".coprime_606bit_mean")
        for phase, actual in risks.items():
            check(report, row, band(actual["F_enclosure"]) == (mean, mean),
                  ident+"."+phase+".exact_uncompressed_F")
        return
    check(report, row, ident == "N07" and not risks, ident+".direct_STOP_has_no_F_law")


def fixed_assertions(case, row, report):
    ident, j = case["id"], row["candidate_journal"]
    r = j["result"]
    old, new = band(j["baseline"]["root"]), band(j["candidate"]["root"])
    gain = q(r["initial_gain_lower"])
    expected = {"N01": F(15, 256), "N02": Z, "N07": Z, "N08": Z}
    if ident in expected:
        check(report, row, gain == expected[ident], ident+".independent_exact_gain")
    check(report, row, r["selected_policy"]["root"] ==
          ("CONT" if ident in ("N01", "N02") else "F" if ident == "N07" else "C"),
          ident+".independent_selected_root")
    if ident in ("N01", "N02"):
        check(report, row, j["selected_policy"] == {"R": "F", "L": "A", "root": "CONT"} and
              q(j["local_margin"]["L"]) == F(1, 4) and old == (F(-1, 4), F(-1, 4)),
              ident+".full_policy_and_child_margin")
        check(report, row, q(j["density_lower"]) == (F(15, 16) if ident == "N01" else Z),
              ident+".betaD_boundary")
    if ident in ("N03", "N05", "N06"):
        _, (a, _) = coefficients(ident)
        check(report, row, old == (-O, -O) and gain > F(1, 128) and
              new[1]+O <= O-O/a+F(1, 1 << 48) < F(1, 32),
              ident+".strict_root_gain_and_independent_upper")
    if ident == "N04":
        check(report, row, gain > F(1, 4) and old == (-O, -O) and
              tuple(q(x) for x in j["domain_records"]["root"]["slopes"]) == (F(3, 2), F(7, 4)) and
              new[1]-new[0] <= F(2, 5)+F(1, 1 << 48),
              ident+".negative_b_slopes_and_inherited_width")
    if ident == "N05":
        _, (a, _) = coefficients(ident)
        s = r["setup_assessment"]
        check(report, row, q(s["net_gain_lower"]) == gain/a > Z and
              band(s["common_cost"]) == (F(2), F(3)) and s["conditional_positive"],
              ident+".common_uncertain_invoice_cancels_in_same_model")
    if ident == "N06":
        s = r["setup_assessment"]
        check(report, row, gain > Z and q(s["net_gain_upper"]) < Z and
              not s["conditional_positive"] and s["proved_worse_with_declared_extra_fee"],
              ident+".declared_extra_fee_eliminates_gain")
    if ident == "N07":
        s = r["setup_assessment"]
        check(report, row, (q(s["net_gain_lower"]), q(s["net_gain_upper"])) == (F(-2), -O) and
              band(s["baseline_value"]) == (Z, Z) and band(s["candidate_value"])[1] < -O,
              ident+".negative_difference_requires_lower_slope")
        row["invalid_shortcut_counterexample"] = dict(
            negative_rhs_difference=F(-2), upper_slope=F(2),
            invalid_lower_using_upper_slope=-O,
            independently_checked_true_inverse_below_invalid_lower=True)
    if ident == "N08":
        check(report, row, old == new == (F(-1, 1 << 129), Z), ident+".compressed_root_band")
        actuals = [x for x in j["rhs_compressions"] if x["label"].endswith(".ACTUAL")]
        check(report, row, len(actuals) == 2 and all(x["applied"] and
              band(x["compressed"]) == (F(-1, 1 << 128), Z) and
              band(x["original"])[0].denominator.bit_length() == 606 for x in actuals),
              ident+".retained_exact_and_outward_dyadic_RHS")
