"""Fixed-policy and gain replay using independently enumerated probability vertices."""
from fractions import Fraction as F
from r381_h_journal_audit import check
from nonlinear_history_reference import band, extrema, q
from nonlinear_history_saved_audit import audit_lp, pair, slopes

Z, O = F(0), F(1)


def audit_policy(case, row, report):
    p, j = case["problem"], row["candidate_journal"]
    order = sorted(p.histories, key=lambda k: (len(p.histories[k].prefix), k), reverse=True)
    check(report, row, j["history_order"] == order, case["id"]+".history_order")
    baseline, candidate, selected, margins, gains = {}, {}, {}, {}, {}
    lookup = {}
    for item in j["backups"]:
        key = (item["phase"], item["history"], item["action"])
        check(report, row, key not in lookup, case["id"]+".unique_backup_key."+str(len(lookup)))
        lookup[key] = band(item["result"])
    expected_keys = set()
    for key in order:
        node = p.histories[key]
        if node.terminal is not None:
            baseline[key], selected[key], margins[key] = pair(node.terminal), None, Z
            continue
        choices = {}
        for action in node.actions:
            item_key = ("BASELINE_CONTINUATION", key, action.label)
            expected_keys.add(item_key)
            choices[action.label] = lookup[item_key]
        baseline[key] = choices[node.baseline]
        chosen, margin = node.baseline, Z
        for action in node.actions:
            difference = choices[action.label][0]-baseline[key][1]
            if action.label != node.baseline and difference > margin:
                chosen, margin = action.label, difference
        selected[key], margins[key] = chosen, margin
    density = O-p.profile.beta*(p.profile.payoff.hi-p.profile.payoff.lo)
    check(report, row, q(j["density_lower"]) == density >= Z,
          case["id"]+".independent_density_lower")
    check(report, row, len(j["gain_rows"]) == len(order),
          case["id"]+".gain_rows_cover_histories")
    for key, item in zip(order, j["gain_rows"]):
        node = p.histories[key]
        check(report, row, item["history"] == key and item["status"] == "COMPLETE",
              case["id"]+"."+key+".gain_row_identity")
        if node.terminal is not None:
            candidate[key], gains[key] = pair(node.terminal), Z
            check(report, row, item["kind"] == "TERMINAL" and not item["lp"],
                  case["id"]+"."+key+".terminal_gain")
        else:
            action = next(a for a in node.actions if a.label == selected[key])
            item_key = ("SELECTED_POLICY", key, action.label)
            expected_keys.add(item_key)
            candidate[key] = lookup[item_key]
            minimum, factor = Z, Z
            if action.stop is None:
                local_slopes = slopes(p.profile.h.a, p.profile.h.b, pair(node.domain))
                factor = density/local_slopes[1]
                cs = tuple(o.discount.lo*gains[o.child] for o in action.outcomes)
                ps = tuple(pair(o.probability) for o in action.outcomes)
                minimum = extrema(ps, cs)[0]
                check(report, row, tuple(q(v) for v in item["slopes"]) == local_slopes and
                      tuple(q(v) for v in item["child_gain_coefficients"]) == cs and
                      len(item["lp"]) == 1 and not item["lp"][0]["maximize"],
                      case["id"]+"."+key+".gain_coefficients")
                audit_lp(item["lp"][0], ps, cs, "nonnegative-child-gain", report, row)
            else:
                check(report, row, not item["lp"], case["id"]+"."+key+".stop_no_gain_LP")
            gains[key] = margins[key]+factor*minimum
            check(report, row, item["kind"] == ("STOP" if action.stop is not None else "CONTINUE")
                  and item["selected_action"] == selected[key] and
                  q(item["local_margin"]) == margins[key] and q(item["gain_factor"]) == factor and
                  q(item["continuation_minimum"]) == minimum,
                  case["id"]+"."+key+".gain_recurrence")
        check(report, row, band(j["baseline"][key]) == baseline[key] and
              band(j["candidate"][key]) == candidate[key] and
              j["selected_policy"][key] == selected[key] and
              q(j["local_margin"][key]) == margins[key] and
              q(j["gain_lower"][key]) == gains[key] >= Z and
              band(item["candidate_value"]) == candidate[key] and
              q(item["gain_lower"]) == gains[key] <= candidate[key][1]-baseline[key][0],
              case["id"]+"."+key+".independent_policy_value_and_gain")
    check(report, row, set(lookup) == expected_keys and
          all(set(j[name]) == set(p.histories) for name in
              ("baseline", "candidate", "selected_policy", "local_margin", "gain_lower")),
          case["id"]+".complete_policy_coverage")
    result = j["result"]
    for name in ("objective_id", "epoch_id", "clock_id", "tariff_id", "information"):
        check(report, row, result[name] == getattr(p, name), case["id"]+".result."+name)
    for name in ("baseline", "candidate", "selected_policy", "local_margin", "gain_lower"):
        check(report, row, result[name] == j[name], case["id"]+".result."+name)
    check(report, row, q(result["initial_gain_lower"]) == gains[p.root] and
          result["operator_family"] == "VARIANCE_F_LOGCOSH_H_REAL" and
          result["h_target"] == p.profile.h.target and
          result["uncertainty_scope"] == "PER_TRUE_MODEL_ENVELOPE_NOT_RECTANGULAR_EQUALITY",
          case["id"]+".operator_scope")
    for name in ("actual_generator_admitted", "actual_R381_full_operator_admitted",
                 "global_optimum_claimed", "original_80step_float_H_admitted",
                 "machine_FP_or_score_bridge_established", "unmodeled_selector_cost_supported"):
        check(report, row, result[name] is False, case["id"]+".scope."+name)
    root = p.root
    upper = candidate[root][1]-baseline[root][0]
    assessment = result["setup_assessment"]
    if p.setup is None:
        check(report, row, assessment == dict(
            applied=False, net_gain_lower=j["gain_lower"][root],
            net_gain_upper=[str(upper.numerator), str(upper.denominator)],
            conditional_positive=gains[root] > Z), case["id"]+".no_setup_units")
    else:
        setup = p.setup
        m, M = slopes(p.profile.h.a, p.profile.h.b, pair(setup.domain))
        low, high = gains[root]-setup.incremental_candidate_cost.hi, upper-setup.incremental_candidate_cost.lo
        net_low = low/(M if low >= Z else m)
        net_high = high/(m if high >= Z else M)
        check(report, row, assessment == j["setup_evaluation"] and
              assessment["status"] == "COMPLETE" and
              band(assessment["common_cost"]) == pair(setup.common_cost) and
              band(assessment["incremental_candidate_cost"]) == pair(setup.incremental_candidate_cost) and
              band(assessment["common_rate"]) == pair(setup.common_rate) and
              band(assessment["domain"]) == pair(setup.domain) and
              tuple(q(x) for x in assessment["slopes"]) == (m, M),
              case["id"]+".setup_input_and_unit_identity")
        check(report, row, band(assessment["cancelled_rhs_difference"]) == (low, high) and
              q(assessment["net_gain_lower"]) == net_low and
              q(assessment["net_gain_upper"]) == net_high and
              assessment["conditional_positive"] is (net_low > Z) and
              assessment["proved_worse_with_declared_extra_fee"] is (net_high < Z),
              case["id"]+".signed_setup_transport")
        check(report, row,
              assessment["common_invoice_and_rate_cancellation_is_external_same_model_assumption"] and
              assessment["actual_fallback_cost_is_not_waived"],
              case["id"]+".setup_external_same_invoice_scope")
    return baseline, candidate, gains
