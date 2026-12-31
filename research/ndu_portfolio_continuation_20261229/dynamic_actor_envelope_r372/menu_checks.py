"""Frozen saved-data comparisons; all functions run only via the reviewed owner."""
import copy
from fractions import Fraction as Q


def run_checks(record, saved, menu, actor, endpoint, check):
    expected_order = [(case, direction) for case in menu["case_order"]
                      for direction in menu["direction_order"]]
    actual_order = [(row["case"], row["direction_id"]) for row in saved["directional_rows"]]
    check("identity", "ordered-32-input-identities", actual_order == expected_order)
    chosen = set(menu["selected_directions"])
    excluded = set(menu["excluded_directions"])
    record["selected_rows"], record["excluded_rows"] = [], []
    for original in saved["directional_rows"]:
        key = original["case"] + ":" + original["direction_id"]
        record["current_case"] = key
        state, direction = original["state"], original["direction"]
        db, dd = actor.rational(direction["beta"]), actor.rational(direction["delta"])
        if original["direction_id"] in excluded:
            check("identity", key + ":changed-risk-exclusion", db != 0 or dd != 0)
            record["excluded_rows"].append({"id": key, "reason": menu["exclusion_reason"]})
            continue
        check("identity", key + ":fixed-risk", original["direction_id"] in chosen and db == dd == 0)
        p = tuple(map(actor.rational, state["p"]))
        y = tuple(map(actor.rational, state["y"]))
        q = tuple(map(actor.rational, state["q"]))
        dp = tuple(map(actor.rational, direction["p"]))
        dy = tuple(map(actor.rational, direction["y"]))
        dq = tuple(map(actor.rational, original["q_dot"]))
        k = actor.rational(state["kappa"])
        dk = actor.rational(original["kappa_dot"])
        beta, delta = actor.rational(state["beta"]), actor.rational(state["delta"])
        check("identity", key + ":aligned-normalized-state",
              len(p) == len(y) == len(q) == len(dp) == len(dy) == len(dq) > 0
              and all(pi > 0 for pi in p) and all(qi >= 0 for qi in q)
              and sum(p) == sum(q) == 1 and sum(dp) == sum(dq) == 0
              and beta > 0 and delta > 0 and k > 0)
        score = max(abs(dpi / pi) for dpi, pi in zip(dp, p))
        first = max(map(abs, dy))
        envelope = actor.law_envelope(beta, delta, max(y) - min(y), score, 0,
                                      first, 0, menu["sqrt_bits"])
        density = tuple(qi / pi for qi, pi in zip(q, p))
        density_dot = tuple(dqi / pi - di * dpi / pi
                            for dqi, pi, di, dpi in zip(dq, p, density, dp))
        a_dot = tuple(-di * ddi / k - (1 - di * di) * dk / (2 * k * k)
                      for di, ddi in zip(density, density_dot))
        second_value = sum((dqi * dyi for dqi, dyi in zip(dq, dy)), Q(0))
        second_value += sum((ai * dpi for ai, dpi in zip(a_dot, dp)), Q(0))
        q_squared = sum((dqi * dqi / pi for dqi, pi in zip(dq, p)), Q(0))
        q_l1 = sum(map(abs, dq), Q(0))
        first_value = actor.rational(original["value_dot"])
        row = {"id": key, "envelope": envelope, "saved_q_dot_l2_squared": q_squared,
               "saved_q_dot_l1": q_l1, "saved_value_first": first_value,
               "saved_value_second_one_sided": second_value,
               "local_curve": "affine p,Y; fixed beta,delta; not a neural whole curve"}
        record["selected_rows"].append(row)
        check("saved_bound", key + ":weighted-q-sensitivity",
              q_squared <= envelope["q_derivative_weighted_l2_upper"] ** 2)
        check("saved_bound", key + ":l1-q-sensitivity",
              q_l1 <= envelope["q_derivative_l1_upper"])
        check("saved_bound", key + ":full-first-credit",
              abs(first_value) <= envelope["risk_first_upper"])
        check("saved_bound", key + ":one-sided-second-credit",
              abs(second_value) <= envelope["risk_second_upper"])
    check("identity", "selected-count", len(record["selected_rows"]) == menu["expected_selected_rows"])
    check("identity", "excluded-count", len(record["excluded_rows"]) == menu["expected_excluded_rows"])

    def parameters(name):
        return {k: v for k, v in menu[name].items() if not k.startswith("expected_")}

    record["arithmetic_records"] = {}
    record["current_case"] = "mean_arithmetic"
    result = actor.law_envelope(**parameters("mean_example"))
    record["arithmetic_records"]["mean"] = result
    for field, expected in [("risk_first_upper", "expected_first"),
                            ("risk_second_upper", "expected_second"),
                            ("q_derivative_l1_upper", "expected_q")]:
        check("arithmetic", "mean:" + field, result[field] == Q(menu["mean_example"][expected]))

    record["current_case"] = "continue_arithmetic"
    result = actor.continue_envelope(**parameters("continue_example"))
    record["arithmetic_records"]["continue"] = result
    check("arithmetic", "continue:first", result["value_first_upper"] == Q(menu["continue_example"]["expected_first"]))
    check("arithmetic", "continue:second", result["value_second_upper"] == Q(menu["continue_example"]["expected_second"]))

    record["current_case"] = "critic_arithmetic"
    result = actor.critic_credit_envelope(**parameters("critic_example"))
    record["arithmetic_records"]["critic"] = result
    check("arithmetic", "critic:width", result["interpolation_width"] == Q(menu["critic_example"]["expected_width"]))
    check("arithmetic", "critic:error", result["credit_error_upper"] == Q(menu["critic_example"]["expected_error"]))

    record["current_case"] = "partition_arithmetic"
    result = actor.partitioned_s23(**parameters("partition_example"))
    record["arithmetic_records"]["partition"] = result
    check("arithmetic", "partition:gain", result["machine_gain_lower"] == Q(menu["partition_example"]["expected_gain"]))
    check("arithmetic", "partition:weights", result["weight_sum"] == Q(menu["partition_example"]["expected_weight_sum"]))

    record["current_case"] = "endpoint_residual_arithmetic"
    result = endpoint.endpoint_residual_gate(**parameters("endpoint_example"))
    record["arithmetic_records"]["endpoint"] = result
    indexed = {row["id"]: row for row in result["nodes"]}
    sample = menu["endpoint_example"]
    check("arithmetic", "endpoint:negative-transmission",
          indexed["negative_root"]["value_correction_lower"] == Q(sample["expected_negative_correction"]))
    check("arithmetic", "endpoint:positive-transmission",
          indexed["positive_root"]["value_correction_lower"] == Q(sample["expected_positive_correction"]))
    check("arithmetic", "endpoint:mixture-gain",
          result["machine_gain_lower"] == Q(sample["expected_machine_gain"]))
    check("arithmetic", "endpoint:conditional-status", result["premises_verified_by_this_module"] is False)

    record["negative_rejections"] = []
    for name in menu["negative_cases"]:
        record["current_case"] = "negative:" + name
        args = copy.deepcopy(parameters("endpoint_example"))
        try:
            if name == "non_topological_graph":
                args["nodes"] = [args["nodes"][2], *args["nodes"][:2], args["nodes"][3]]
                endpoint.endpoint_residual_gate(**args)
            elif name == "stop_with_child":
                args["nodes"][0]["children"] = [{"id": "leaf_b", "discount": "1"}]
                endpoint.endpoint_residual_gate(**args)
            elif name == "reversed_outer_slopes":
                args["nodes"][2]["inverse_lower"] = "3"
                endpoint.endpoint_residual_gate(**args)
            elif name == "unnormalized_contexts":
                args["root_weights"][0]["weight"] = "1"
                endpoint.endpoint_residual_gate(**args)
            elif name == "partition_gap":
                args = parameters("partition_example")
                args["slabs"] = [["0", "1/4", "0"], ["1/2", "1", "0"]]
                actor.partitioned_s23(**args)
            elif name == "negative_fixed_beta":
                args = parameters("mean_example")
                args["beta"] = "-1"
                actor.law_envelope(**args)
            else:
                raise AssertionError("unknown frozen rejection")
        except ValueError as error:
            record["negative_rejections"].append({"id": name, "message": str(error)})
            check("negative", name, True)
        else:
            check("negative", name, False)
    record["current_case"] = None
