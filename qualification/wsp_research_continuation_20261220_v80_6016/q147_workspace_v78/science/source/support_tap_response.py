"""SOURCE_ONLY: fixed five observable taps, two readout heads, saved 99-row proof."""
from tap_exact import need, pack
from observable_taps import TAP_NAMES

HEADS = (1, 2)

def compute_responses(rows, weights, features, exact, count, emit):
    """All original group members participate; no feature/weight selection or fit.

    emit(name, object) must save a complete bounded object atomically or poison.
    A caller records the current stage and retains errors and completed prefixes.
    """
    need(len(rows) == len(weights) == 99 and len(features) == 129,
         "the sole saved positive support and all selected states")
    sums = {(f, h): exact.make(0, 1, "response_zero_constructions")
            for f in TAP_NAMES for h in HEADS}
    lower_sums = {(f, h): exact.make(0, 1, "extreme_response_zero_constructions")
                  for f in TAP_NAMES for h in HEADS}
    upper_sums = {(f, h): exact.make(0, 1, "extreme_response_zero_constructions")
                  for f in TAP_NAMES for h in HEADS}
    constant = {f: True for f in TAP_NAMES}
    member_occurrences = 0
    action_incidences = 0
    for position, (row, weight) in enumerate(zip(rows, weights)):
        exact.checkpoint("support_row", position)
        need(weight > 0, "saved exact positive support weight")
        keys = [(m["ordinal"], m["state"]) for m in row["all_bound_members"]]
        need(1 <= len(keys) <= 92 and len(set(keys)) == len(keys),
             "complete unique members of this original constraint")
        need(all(k in features and len(features[k]) == 5 for k in keys),
             "all five values for every original member")
        member_occurrences += len(keys)
        means, extrema = [], []
        row_constant = {}
        for j, name in enumerate(TAP_NAMES):
            total = exact.make(0, 1, "mean_zero_constructions")
            for key in keys:
                total = exact.add(total, features[key][j], "member_feature_additions")
            mean = exact.divide_positive_integer(total, len(keys),
                                                  "group_mean_divisions", cap=8192)
            same = True
            lower = upper = features[keys[0]][j]
            lower_member = upper_member = keys[0]
            for key in keys[1:]:
                value = features[key][j]
                if exact.compare(value, lower, "member_extreme_order_comparisons") < 0:
                    lower, lower_member = value, key
                if exact.compare(value, upper, "member_extreme_order_comparisons") > 0:
                    upper, upper_member = value, key
                same = exact.equal(value, features[keys[0]][j],
                                   "within_group_feature_equalities") and same
            extrema.append({"lower": lower, "upper": upper,
                            "first_lower_member": lower_member,
                            "first_upper_member": upper_member})
            row_constant[name] = same
            constant[name] = constant[name] and same
            means.append(mean)
        target, opponent = row["target_or_witness"], row["opponent"]
        need(type(target) is int and type(opponent) is int
             and target in range(6) and opponent in range(6) and target != opponent,
             "original action comparison")
        contributions = []
        for head in HEADS:
            incidence = int(target == head)-int(opponent == head)
            if incidence == 0:
                continue
            action_incidences += 1
            for j, (name, mean) in enumerate(zip(TAP_NAMES, means)):
                product = exact.multiply(weight, mean, "weighted_feature_products",
                                         cap=16384)
                term = exact.sign(product, incidence, "action_incidence_signs")
                sums[(name, head)] = exact.add(sums[(name, head)], term,
                                               "weighted_response_additions")
                low = extrema[j]["lower" if incidence == 1 else "upper"]
                high = extrema[j]["upper" if incidence == 1 else "lower"]
                low_product = exact.multiply(weight, low, "weighted_extreme_products", cap=16384)
                high_product = exact.multiply(weight, high, "weighted_extreme_products", cap=16384)
                low_term = exact.sign(low_product, incidence, "weighted_extreme_signs")
                high_term = exact.sign(high_product, incidence, "weighted_extreme_signs")
                lower_sums[(name, head)] = exact.add(lower_sums[(name, head)], low_term,
                                                      "weighted_extreme_additions")
                upper_sums[(name, head)] = exact.add(upper_sums[(name, head)], high_term,
                                                      "weighted_extreme_additions")
                contributions.append({"feature": name, "head": head,
                                      "incidence": incidence, "term": pack(term),
                                      "lower_term": pack(low_term), "upper_term": pack(high_term)})
        emit("SUPPORT_ROW_%03d.json" % position, {
            "support_position": position, "original_row": row["original_row"],
            "original_identity_reference": row["original_identity_reference"],
            "role": row["role"], "subrole": row["subrole"],
            "target_or_witness": target, "opponent": opponent,
            "members": row["all_bound_members"],
            "original_weight": pack(weight),
            "uniform_member_split_is_analytical_not_a_second_lambda_solve": True,
            "number_of_members": len(keys),
            "mean_features": {name: pack(v) for name, v in zip(TAP_NAMES, means)},
            "within_group_feature_constant": row_constant,
            "member_extrema": {name: {
                "minimum": pack(item["lower"]), "maximum": pack(item["upper"]),
                "first_minimum_member": list(item["first_lower_member"]),
                "first_maximum_member": list(item["first_upper_member"])}
                for name, item in zip(TAP_NAMES, extrema)},
            "weighted_contributions": contributions,
        })
        count["support_rows_completed"] = position+1
    need(member_occurrences == 129 and action_incidences == 147,
         "frozen metadata membership and Q1/Q2 incidence counts")
    need(count.get("member_feature_additions") == 645
         and count.get("group_mean_divisions") == 495
         and count.get("within_group_feature_equalities") == 150
         and count.get("weighted_feature_products") == 735
         and count.get("weighted_response_additions") == 735,
         "fixed exact arithmetic cardinalities")
    need(count.get("member_extreme_order_comparisons") == 300
         and count.get("weighted_extreme_products") == 1470
         and count.get("weighted_extreme_signs") == 1470
         and count.get("weighted_extreme_additions") == 1470,
         "fixed added full-member extrema arithmetic")
    strict_rows = sum(int(r["O_original_strict"]) for r in rows)
    need(strict_rows == 12, "unchanged original strict comparison flags")
    responses = []
    for feature in TAP_NAMES:
        for head in HEADS:
            q = sums[(feature, head)]
            sign = (q.numerator > 0)-(q.numerator < 0)
            lower, upper = lower_sums[(feature, head)], upper_sums[(feature, head)]
            need(exact.compare(lower, q, "response_order_checks") <= 0
                 and exact.compare(q, upper, "response_order_checks") <= 0
                 and exact.compare(lower, upper, "response_order_checks") <= 0,
                 "positive lambda implies L <= average response <= U")
            positive_direction = lower.numerator > 0
            negative_direction = upper.numerator < 0
            need(not (positive_direction and negative_direction), "L <= U direction consistency")
            record = {"feature": feature, "head": head,
                      "exact_Ct_lambda": pack(q), "sign": sign,
                      "within_every_old_alias_group_constant": constant[feature],
                      "nonzero_certifies_not_in_original_A_column_span": sign != 0,
                      "rank99_claim_is_only_for_the_averaged_99_row_subsystem": True,
                      "exact_L": pack(lower), "exact_U": pack(upper),
                      "positive_scalar_direction_feasible": positive_direction,
                      "negative_scalar_direction_feasible": negative_direction,
                      "single_column_129_row_unbounded_q_feasible":
                          positive_direction or negative_direction,
                      "single_column_129_row_all_real_z_excluded":
                          not (positive_direction or negative_direction),
                      "parameter_budget_formula":
                          "rho*max(0,L,-U) > saved_g_O for |z|<=rho",
                      "numeric_rho_or_g_budget_test_performed": False,
                      "scope": "only this 129-row full-member system; q unbounded; no other gates"}
            emit("RESPONSE_%s_HEAD%d.json" % (feature, head), record)
            responses.append(record)
    all_zero = all(r["sign"] == 0 for r in responses)
    any_scalar_feasible = any(r["single_column_129_row_unbounded_q_feasible"]
                              for r in responses)
    need(count.get("response_order_checks") == 30, "all L/mean/U relations checked")
    need(not (all_zero and any_scalar_feasible), "zero averages cannot have eligible scalar slope")
    count["responses_reported"] = len(responses)
    count["all_member_occurrences"] = member_occurrences
    count["nonzero_Q1_Q2_action_incidences"] = action_incidences
    return {
        "schema": "saved99-five-observable-taps-two-head-extrema-v2",
        "features": list(TAP_NAMES), "heads": list(HEADS),
        "support_rows": 99, "expanded_member_comparisons": 129,
        "responses": responses, "within_group_constant": constant,
        "all_ten_responses_zero": all_zero,
        "some_single_column_unbounded_129_row_extension_feasible": any_scalar_feasible,
        "all_ten_single_column_extensions_excluded": not any_scalar_feasible,
        "conclusion": ("SAVED_OBSTRUCTION_PERSISTS_FOR_FULL_MEMBER_TEN_COLUMN_EXTENSION"
                       if all_zero else
                       ("SOME_SINGLE_COLUMN_EXTENSIONS_THEORETICALLY_FEASIBLE_ON_129_ROWS_ONLY"
                        if any_scalar_feasible else
                        "TEN_SINGLE_COLUMN_EXTENSIONS_EXCLUDED_JOINT_COLUMNS_UNDECIDED")),
        "single_column_theorem_uses_saved_rank98_and_strictly_positive_lambda": True,
        "all_other_18545_constraints_or_box_or_RN_feasibility_proved": False,
        "multi_column_feasibility_proved": False,
        "new_q_or_z_or_checkpoint_constructed": False,
        "old_q_is_unbounded_in_this_subsystem_theorem": True,
        "original_strict_support_rows": strict_rows,
        "original_full_Actor_or_NDU_conclusion": False,
        "no_parameter_proposal_or_tap_selection": True,
        "Q3_absent_from_saved_support_not_numerically_retested": True,
    }

