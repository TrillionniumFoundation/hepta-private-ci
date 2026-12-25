"""Refold each saved trial and all negative rows; never run a model, gradient, q+ law or exp/log."""
from fractions import Fraction as F
import hashlib
import struct

ROLES = ("baseline", "candidate")
ROUTES = ("STOP", "T", "TI", "I", "IT")
METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
FLAGS = ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases",
         "reward_decreases", "MAC_increases", "correctness_decreases", "pixel_error_increases")
UNIT = {"reference": (0, 0, 0, 0), "witness": (10, 82, 111872, 34),
        "endpoint": (1024, 393216, 661946368, 144384)}


def check_trial(boot, inner, entry, proposed, ids, helper, arithmetic, work, visit, exact, array_checker):
    fraction, interval, minus, over = arithmetic
    seed, k = proposed["seed"], proposed["k"]
    actual_slot = exact.slot(proposed)
    prefix = str(seed) + "/k" + str(k) + "/"
    summary, roles, proposal, decision, saved_trial = [
        helper.read_json(inner / (prefix + name)) for name in
        ("SUMMARY.json", "MODEL_ROLES.json", "PROPOSAL.json", "DECISION.json", "TRIAL_RESULT.json")]
    boot.need(proposal == proposed and saved_trial == entry and entry["prefix"] == prefix
              and entry["summary"] == summary and entry["decision"] == decision
              and entry["seed"] == seed and entry["k"] == k
              and all(entry[field] is True for field in
                      ("complete", "restored", "observer_restored", "gradients_clean", "evidence_closed"))
              and entry["failure"] is None and not entry["cleanup_errors"]
              and entry["partial_preservation"] is None and entry["witnesses_compared"] == 10
              and all(type(entry[field]) is int and entry[field] >= 0 for field in
                      ("wall_before_trial_result_ns", "cpu_before_trial_result_ns")),
              "saved_complete_trial_identity_cost_and_closure")
    before = work.report()
    completed = helper.read_json(inner / (prefix + "WITNESSES_COMPLETE.json"))
    specs = [dict(seed=seed, weight_role=role, route=route, input_index=0, identifier=ids[0])
             for role in ROLES for route in ROUTES]
    boot.need(len(completed) == 10, "all_ten_trial_witnesses")

    def witness(index, row):
        item = completed[index]
        boot.need(row["spec"] == specs[index] and row["complete"] is True
                  and row["baseline_restored"] is True
                  and {n: v for n, v in item.items() if n != "full_endpoint_comparison"} == row
                  and item["full_endpoint_comparison"]["terminal_equal"] is True
                  and item["full_endpoint_comparison"]["actor_fields_equal"] is True,
                  "saved_trial_directed_witness")
        work.fold("witness", row, {"STOP": 2, "T": 4, "TI": 4, "I": 3, "IT": 4}[row["spec"]["route"]])
    visit(prefix + "WITNESSES_TRACE.jsonl.gz", 10, witness)
    negatives = {name: [] for name in FLAGS}
    moments = {role: [0, 0] for role in ROLES}
    means = {role: {name: F(0) for name in METRICS} for role in ROLES}
    conditional = [0, 0]
    for start in range(0, 512, 32):
        array_checker.load_volume(seed, k, start)
        def pair(offset, row):
            index = start + offset
            boot.need(row["complete"] is True and row["seed"] == seed and row["input_index"] == index
                      and row["identifier"] == ids[index] and set(row["endpoints"]) == set(ROLES),
                      "saved_trial_pair_order")
            values, ce = {}, {}
            for role in ROLES:
                endpoint = row["endpoints"][role]
                boot.need(endpoint["spec"] == dict(seed=seed, weight_role=role, input_index=index,
                                                   identifier=ids[index])
                          and endpoint["baseline_restored"] is True, "saved_trial_endpoint_role")
                work.fold("endpoint", endpoint, 141)
                values[role] = {name: fraction(boot, endpoint["metrics"]["expected"][name]) for name in METRICS}
                ce[role] = interval(boot, endpoint["metrics"]["qplus_CE"])
                for name in METRICS:
                    means[role][name] += values[role][name]
                moment = interval(boot, row["root_mixture_row_moments"][role])
                boot.need(moment[0] > 0, "positive_saved_trial_moment")
                for j in (0, 1):
                    moments[role][j] += moment[j]
            array_checker.row(row)
            delta = {name: values["candidate"][name] - values["baseline"][name] for name in METRICS}
            gain = minus(ce["candidate"], ce["baseline"])
            saved = row["paired"]
            boot.need(interval(boot, saved["paired_CE_gain"]) == gain
                      and all(fraction(boot, saved["expected_deltas"][name]) == value
                              for name, value in delta.items()), "saved_trial_pair_arithmetic")
            flags = dict(CE_upper_negative=gain[1] < 0, CE_lower_nonpositive=gain[0] <= 0,
                quality_decreases=delta["quality"] < 0, reward_decreases=delta["reward"] < 0,
                MAC_increases=delta["macs"] > 0, correctness_decreases=delta["correct"] < 0,
                pixel_error_increases=delta["pixel_error"] > 0)
            boot.need(saved["negative_or_unresolved"] == flags
                      and all(type(v) is bool for v in saved["negative_or_unresolved"].values()),
                      "every_trial_negative_or_unresolved_row")
            for name, flag in flags.items():
                if flag:
                    negatives[name].append(dict(input_index=index, identifier=ids[index]))
            for j in (0, 1):
                conditional[j] += gain[j]
        visit(prefix + "TRACE_" + str(start).zfill(3) + ".jsonl.gz", 32, pair)
        array_checker.finish_volume()
    boot.need(summary["seed"] == seed and summary["rows"] == 512 and summary["input_ids"] == ids
              and summary["negative_rows"] == negatives
              and summary["negative_counts"] == {n: len(v) for n, v in negatives.items()}
              and summary["pointwise_quality_nondecrease"] is (not negatives["quality_decreases"])
              and summary["pointwise_pixel_error_nonincrease"] is (not negatives["pixel_error_increases"])
              and summary["real_holdout_qualified"] is summary["production_adopted"] is False,
              "complete_saved_summary_and_negative_rows")
    for role, field in (("baseline", "mean_before"), ("candidate", "mean_after")):
        boot.need(interval(boot, summary["root_moment"][role]) == over(moments[role], 512)
                  and all(fraction(boot, summary[field][name]) == means[role][name] / 512 for name in METRICS),
                  "saved_trial_uniform_root_mixture_and_means")
    delta = {name: (means["candidate"][name] - means["baseline"][name]) / 512 for name in METRICS}
    gain = minus(interval(boot, summary["root_net_CE"]["candidate"]),
                 interval(boot, summary["root_net_CE"]["baseline"]))
    boot.need(interval(boot, summary["root_net_CE_gain"]) == gain
              and interval(boot, summary["mean_conditional_net_CE_gain"]) == over(conditional, 512)
              and all(fraction(boot, summary["mean_delta"][name]) == v for name, v in delta.items()),
              "root_objective_distinct_from_mean_conditional_objective")
    gates = dict(root_net_CE_strict_increase=gain[0] > 0,
                 mean_quality_nondecrease=delta["quality"] >= 0,
                 mean_pixel_error_nonincrease=delta["pixel_error"] <= 0)
    boot.need(summary["independent_acceptance_checks"] == gates
              and summary["accepted_for_retained_training_domain"] is all(gates.values()),
              "independent_three_actual_trial_gates")
    boot.need(summary["integer_MAC_identity_verified"] is True
              and fraction(boot, summary["mean_integer_MAC_delta"]) == delta["macs"],
              "full_saved_mean_integer_MAC_identity")
    prediction = exact.fraction(actual_slot["actual_directional_products"][0])
    gates["actual_reference_Armijo_quarter"] = F(gain[0], 1 << 160) >= prediction / 4
    gates["mean_path_MAC_nonincrease"] = delta["macs"] <= 0
    wanted = dict(checks=gates, accepted=all(gates.values()), actual_root_gain=summary["root_net_CE_gain"],
        reference_prediction=exact.record(prediction), armijo_rhs=exact.record(prediction / 4),
        finite_search_success_guaranteed=False, actual_qplus_gradient_claimed=False,
        real_holdout_qualified=False, production_adopted=False)
    boot.need(prediction > 0 and decision == wanted
              and all(type(v) is bool for v in decision["checks"].values())
              and type(decision["accepted"]) is bool, "independent_actual_reference_Armijo_gate")
    wanted_roles = [r for role in ROLES for _ in ROUTES for r in (role, "baseline")]
    wanted_roles += [r for _ in range(512) for role in ROLES for r in (role, "baseline")]
    wanted_roles += ["baseline"]
    boot.need(roles["current_identity"] == roles["original_identity"] and roles["assignments"] == 2069
              and roles["optimizer_steps"] == 0 and roles["analytic_proposals"] == 1
              and roles["assignment_events"] == [dict(index=i, role=role, copy_returned=True, validated=True)
                                                  for i, role in enumerate(wanted_roles)]
              and {n: v for n, v in roles["candidate_identity"].items() if n != helper.KEY}
                  == {n: v for n, v in roles["original_identity"].items() if n != helper.KEY},
              "full_model_role_copy_order_and_identity")
    original = struct.pack("<64d", *[float.fromhex(v) for v in actual_slot["original_bias_hex"]])
    boot.need(roles["original_identity"][helper.KEY] == dict(shape=[64], dtype="torch.float64",
              sha256=hashlib.sha256(original).hexdigest()), "actual_baseline_matches_frozen_direction")
    candidate = helper.candidate_bytes(boot, inner / (prefix + "CANDIDATE_BIAS.npz"), actual_slot, roles)
    boot.need(candidate["sha256"] == actual_slot["candidate_bias_sha256"], "candidate_word_identity")
    after = work.report()
    for phase, wanted in UNIT.items():
        values = {name: after["phases"][phase][name] - before["phases"][phase][name]
                  for name in after["phases"][phase]}
        boot.need((values["attempts"], values["dense_returned"], values["macs_returned"],
                   values["nodes_returned"]) == wanted and values["completed"] == wanted[0]
                  and values["reverse_attempted"] == values["reverse_returned"] == values["reverse_validated"] == 0,
                  "exact_saved_complete_trial_work:" + phase)
    return dict(candidate=candidate, decision=decision, negative_counts=summary["negative_counts"])
