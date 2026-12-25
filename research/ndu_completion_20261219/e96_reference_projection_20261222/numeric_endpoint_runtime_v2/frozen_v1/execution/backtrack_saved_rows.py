"""Refold saved trials and all evaluated negatives; no model, gradient, F64 compiler or exp/log."""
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


def check_trial(boot, inner, entry, proposed, ids, helper, arithmetic, work, visit, exact, array_checker, history, baseline):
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
    reused_baseline=baseline.begin_trial(entry,roles)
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
    enabled = summary.get("CE_evaluation_status") == "evaluated"
    boot.need(summary.get("CE_evaluation_status") in ("evaluated", "not_evaluated")
              and summary.get("CE_rows_completed") == 512 * int(enabled)
              and summary.get("CE_staged_payload_bytes") == 13107200,
              "complete_saved_CE_stage_disposition")
    negatives = {name: ([] if enabled or name not in ("CE_upper_negative", "CE_lower_nonpositive")
                        else None) for name in FLAGS}
    moments = {role: [0, 0] for role in ROLES}
    means = {role: {name: F(0) for name in METRICS} for role in ROLES}
    conditional = [0, 0]
    for start in range(0, 512, 32):
        ce_rows = []
        if enabled:
            def stage(offset, row):
                boot.need(row["complete"] is True and row["seed"] == seed
                          and row["input_index"] == start + offset
                          and row["identifier"] == ids[start + offset]
                          and row["CE_evaluation_status"] == "evaluated"
                          and set(row["endpoints"]) == set(ROLES)
                          and all(type(row[key]) is int and row[key] >= 0
                                  for key in ("wall_before_trace_ns", "cpu_before_trace_ns")),
                          "complete_saved_optional_CE_row")
                ce_rows.append(row)
            visit(prefix + "CE_TRACE_" + str(start).zfill(3) + ".jsonl.gz", 32, stage)
        array_checker.load_volume(seed, k, start)
        history.open_volume(seed, k, start)
        def pair(offset, row):
            index = start + offset
            boot.need(row["complete"] is True and row["seed"] == seed and row["input_index"] == index
                      and row["identifier"] == ids[index] and set(row["endpoints"]) == set(ROLES)
                      and row["root_mixture_row_moments"] is None
                      and row["CE_evaluation_status"] == "not_evaluated", "saved_trial_pair_order")
            values = {}
            for role in ROLES:
                endpoint = row["endpoints"][role]
                boot.need(endpoint["spec"] == dict(seed=seed, weight_role=role, input_index=index,
                                                   identifier=ids[index])
                          and endpoint["baseline_restored"] is True
                          and endpoint["metrics"]["qplus_CE"] is None
                          and endpoint["metrics"]["CE_evaluation_status"] == "not_evaluated"
                          and endpoint["metrics"]["readiness"] == "cheap_ready",
                          "saved_actual_physical_role_without_fabricated_CE")
                if role=="baseline":
                    is_hit=baseline.endpoint(row,endpoint)
                    boot.need(is_hit is reused_baseline,"one_baseline_mode_for_whole_trial")
                    if not is_hit:
                        work.fold("endpoint",endpoint,141)
                else:
                    boot.need("baseline_evaluation" not in endpoint,"candidate_always_physically_evaluated")
                    work.fold("endpoint", endpoint, 141)
                values[role] = {name: fraction(boot, endpoint["metrics"]["expected"][name]) for name in METRICS}
                for name in METRICS:
                    means[role][name] += values[role][name]
            payloads = array_checker.row(row)
            delta = {name: values["candidate"][name] - values["baseline"][name] for name in METRICS}
            saved = row["paired"]
            boot.need(saved["paired_CE_gain"] is None and saved["CE_evaluation_status"] == "not_evaluated"
                      and all(fraction(boot, saved["expected_deltas"][name]) == value
                              for name, value in delta.items()), "saved_actual_cheap_pair_arithmetic")
            flags = dict(CE_upper_negative=None, CE_lower_nonpositive=None,
                quality_decreases=delta["quality"] < 0, reward_decreases=delta["reward"] < 0,
                MAC_increases=delta["macs"] > 0, correctness_decreases=delta["correct"] < 0,
                pixel_error_increases=delta["pixel_error"] > 0)
            boot.need(saved["negative_or_unresolved"] == flags
                      and all(type(saved["negative_or_unresolved"][key]) is bool
                              for key in FLAGS if key not in ("CE_upper_negative", "CE_lower_nonpositive"))
                      and all(saved["negative_or_unresolved"][key] is None
                              for key in ("CE_upper_negative", "CE_lower_nonpositive")),
                      "every_actual_cheap_negative_and_explicit_unknown")
            for name, flag in flags.items():
                if flag is True:
                    negatives[name].append(dict(input_index=index, identifier=ids[index]))
            if enabled:
                staged = ce_rows[offset]
                ce_values = {}
                for role in ROLES:
                    item = staged["endpoints"][role]
                    boot.need(set(item) == {"qplus_CE", "root_mixture_row_moment", "payload"}
                              and item["payload"] == payloads[role] == row["staged_CE_payload"][role],
                              "CE_consumes_actual_saved_reward_and_joint_count_words")
                    ce_values[role] = interval(boot, item["qplus_CE"])
                    moment = interval(boot, item["root_mixture_row_moment"])
                    boot.need(moment[0] > 0, "positive_saved_trial_moment")
                    for j in (0, 1):
                        moments[role][j] += moment[j]
                gain = minus(ce_values["candidate"], ce_values["baseline"])
                ce_flags = dict(CE_upper_negative=gain[1] < 0, CE_lower_nonpositive=gain[0] <= 0)
                boot.need(interval(boot, staged["paired_CE_gain"]) == gain
                          and staged["negative_or_unresolved"] == ce_flags
                          and all(type(v) is bool for v in staged["negative_or_unresolved"].values()),
                          "all_saved_optional_CE_negatives")
                for name, flag in ce_flags.items():
                    if flag:
                        negatives[name].append(dict(input_index=index, identifier=ids[index]))
                for j in (0, 1):
                    conditional[j] += gain[j]
            history.row(row, ce_rows[offset] if enabled else None)
        visit(prefix + "TRACE_" + str(start).zfill(3) + ".jsonl.gz", 32, pair)
        array_checker.finish_volume()
        history.finish_volume()
    boot.need(summary["schema"] == "hepta.root-law-bias.staged-actual-acceptance.v1"
              and summary["seed"] == seed and summary["rows"] == 512 and summary["input_ids"] == ids
              and summary["negative_rows"] == negatives
              and summary["negative_counts"] == {n: None if v is None else len(v) for n, v in negatives.items()}
              and summary["pointwise_quality_nondecrease"] is (not negatives["quality_decreases"])
              and summary["pointwise_pixel_error_nonincrease"] is (not negatives["pixel_error_increases"])
              and summary["real_holdout_qualified"] is summary["production_adopted"] is False,
              "complete_saved_summary_and_evaluated_negative_rows")
    for role, field in (("baseline", "mean_before"), ("candidate", "mean_after")):
        boot.need(all(fraction(boot, summary[field][name]) == means[role][name] / 512 for name in METRICS),
                  "same_exact_saved_mean_values")
    delta = {name: (means["candidate"][name] - means["baseline"][name]) / 512 for name in METRICS}
    cheap = dict(mean_quality_nondecrease=delta["quality"] >= 0,
                 mean_pixel_error_nonincrease=delta["pixel_error"] <= 0,
                 mean_path_MAC_nonincrease=delta["macs"] <= 0)
    boot.need(all(fraction(boot, summary["mean_delta"][name]) == value for name, value in delta.items())
              and summary["cheap_actual_checks"] == cheap
              and all(type(v) is bool for v in summary["cheap_actual_checks"].values())
              and enabled is all(cheap.values()), "all_512_means_determine_the_optional_CE_stage")
    boot.need(summary["integer_MAC_identity_verified"] is True
              and fraction(boot, summary["mean_integer_MAC_delta"]) == delta["macs"],
              "full_saved_mean_integer_MAC_identity")
    prediction = exact.fraction(actual_slot["actual_directional_products"][0])
    if enabled:
        for role in ROLES:
            boot.need(interval(boot, summary["root_moment"][role]) == over(moments[role], 512),
                      "same_rowwise_outward_root_mixture")
        gain = minus(interval(boot, summary["root_net_CE"]["candidate"]),
                     interval(boot, summary["root_net_CE"]["baseline"]))
        boot.need(interval(boot, summary["root_net_CE_gain"]) == gain
                  and interval(boot, summary["mean_conditional_net_CE_gain"]) == over(conditional, 512),
                  "root_objective_distinct_from_mean_conditional_objective")
        original = dict(root_net_CE_strict_increase=gain[0] > 0,
                        mean_quality_nondecrease=cheap["mean_quality_nondecrease"],
                        mean_pixel_error_nonincrease=cheap["mean_pixel_error_nonincrease"])
        boot.need(summary["independent_acceptance_checks"] == original
                  and summary["accepted_for_retained_training_domain"] is all(original.values()),
                  "independent_three_original_actual_gates")
        gates = dict(cheap, root_net_CE_strict_increase=gain[0] > 0,
                     actual_reference_Armijo_quarter=F(gain[0], 1 << 160) >= prediction / 4)
        accepted = all(gates.values())
        disposition = "accepted" if accepted else "evaluated_rejected"
        status = {key: "evaluated" for key in gates}
    else:
        boot.need(all(summary[key] is None for key in ("root_moment", "root_net_CE", "root_net_CE_gain",
                  "mean_conditional_net_CE_gain", "independent_acceptance_checks",
                  "accepted_for_retained_training_domain")), "no_fabricated_uncomputed_root")
        gates = dict(cheap, root_net_CE_strict_increase=None, actual_reference_Armijo_quarter=None)
        accepted, disposition = False, "cheap_rejected"
        status = {key: "not_evaluated" if value is None else "evaluated" for key, value in gates.items()}
    wanted = dict(checks=gates, accepted=accepted, actual_root_gain=summary["root_net_CE_gain"],
        reference_prediction=exact.record(prediction), armijo_rhs=exact.record(prediction / 4),
        finite_search_success_guaranteed=False, actual_qplus_gradient_claimed=False,
        real_holdout_qualified=False, production_adopted=False, disposition=disposition,
        check_evaluation=status, rejected_by=sorted(key for key, value in gates.items() if value is False))
    boot.need(prediction > 0 and decision == wanted and type(decision["accepted"]) is bool
              and all(type(decision["checks"][key]) is bool for key in cheap)
              and all((type(value) is bool if enabled else value is None)
                      for key, value in decision["checks"].items() if key not in cheap),
              "independent_five_gate_conjunction_and_exact_unevaluated_exit")
    wanted_roles = [r for role in ROLES for _ in ROUTES for r in (role, "baseline")]
    actual_roles=("candidate",) if reused_baseline else ROLES
    wanted_roles += [r for _ in range(512) for role in actual_roles for r in (role, "baseline")]
    wanted_roles += ["baseline"]
    boot.need(roles["current_identity"] == roles["original_identity"] and roles["assignments"] == (1045 if reused_baseline else 2069)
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
        if phase=="endpoint" and reused_baseline:
            wanted=tuple(v//2 for v in wanted)
        values = {name: after["phases"][phase][name] - before["phases"][phase][name]
                  for name in after["phases"][phase]}
        boot.need((values["attempts"], values["dense_returned"], values["macs_returned"],
                   values["nodes_returned"]) == wanted and values["completed"] == wanted[0]
                  and values["reverse_attempted"] == values["reverse_returned"] == values["reverse_validated"] == 0,
                  "exact_saved_complete_trial_work:" + phase)
    baseline.close_trial()
    return dict(candidate=candidate, decision=decision, negative_counts=summary["negative_counts"],
                cached_baseline=reused_baseline,
                CE_evaluated=enabled, CE_rows_checked=512*int(enabled))
